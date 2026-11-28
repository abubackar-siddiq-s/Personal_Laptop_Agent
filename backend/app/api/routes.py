from __future__ import annotations
from typing import Optional, Any, Callable, Dict, List, Set, Tuple, Union
import asyncio
import json
import logging
import re
from fastapi import APIRouter, HTTPException, Query, Request, Depends, Response

logger = logging.getLogger("laptop_ai.api")
from fastapi.responses import FileResponse, StreamingResponse
from pydantic import BaseModel, Field
from dotenv import set_key
from app.core.config import BASE, settings
from app.core.db import conn
from app.core.security import audit
from app.core.agent import agent_engine
from app.core.approval import ApprovalLifecycle, ApprovalError
from app.providers.router import status
from app.tools.registry import registry
from app.tools.mcp_manager import mcp
from app.browser import browser, search_web
from app.memory import memory_engine, MemoryCreate, MemoryUpdate
from app.planner import task_planner, task_executor, task_scheduler, TaskPlanCreate, TaskPlanUpdate
import asyncio
from app.core.emergency import is_emergency_stopped, trigger_emergency_stop, clear_emergency_stop, get_emergency_status
from app.core.conversation_intelligence import (
    maybe_summarize_conversation,
    generate_conversation_title,
    summarize_conversation,
    get_historical_decisions,
    get_project_context,
)

ALLOWED_ORIGINS = {
    "http://127.0.0.1:5173",
    "http://localhost:5173",
    "http://127.0.0.1:8000",
    "http://localhost:8000",
}

ALLOWED_HOSTS = {
    "127.0.0.1",
    "localhost",
    "127.0.0.1:8000",
    "localhost:8000",
    "testclient",
    "testserver",
}


def verify_local_origin(request: Request):
    """
    Enforce strict access control:
    1. Host header validation to prevent DNS rebinding attacks.
    2. Loopback client IP only.
    3. Exact scheme, hostname, and port matching on Origin.
    4. Referer and Sec-Fetch-Site checks to prevent CSRF and cross-origin state changes.
    5. Real session token validation on ALL mutating routes (no testclient bypass).
    """
    # 1. Host header validation
    host = request.headers.get("host", "").lower().strip()
    if host:
        host_without_port = host.split(":")[0]
        if host_without_port not in ("127.0.0.1", "localhost", "testclient", "testserver"):
            raise HTTPException(
                400,
                f"Host Header Security Violation: Untrusted host header '{host}'. Access blocked.",
            )

    # 2. Loopback client verification
    client_host = request.client.host if request.client else ""
    if client_host not in ("127.0.0.1", "::1", "localhost", "testclient"):
        raise HTTPException(
            403,
            f"Security Violation: Remote access from host '{client_host}' is blocked.",
        )

    # 3. Exact Origin header validation (Exact scheme, hostname, and port)
    origin = request.headers.get("origin")
    if origin:
        if origin not in ALLOWED_ORIGINS:
            raise HTTPException(
                403,
                f"Security Violation: Cross-origin request from '{origin}' is forbidden. Expected local frontend origin.",
            )

    # 4. Sec-Fetch-Site & Referer validation
    sec_fetch_site = request.headers.get("sec-fetch-site")
    if sec_fetch_site == "cross-site":
        if not origin or origin not in ALLOWED_ORIGINS:
            raise HTTPException(
                403,
                "Security Violation: Cross-site request rejected.",
            )

    referer = request.headers.get("referer")
    if referer and not origin:
        is_allowed_referer = any(referer.startswith(o) for o in ALLOWED_ORIGINS)
        if not is_allowed_referer:
            raise HTTPException(
                403,
                f"Security Violation: Cross-origin referer '{referer}' is forbidden.",
            )

    # 5. Session token validation for all state-modifying requests (POST, PUT, DELETE, PATCH)
    path = request.url.path
    if request.method in ("POST", "PUT", "DELETE", "PATCH"):
        # Universal emergency stop is always permitted as a safety override
        if path.endswith("/emergency/stop"):
            return
        # Bootstrap authentication endpoint validates bootstrap secret separately
        if path.endswith("/auth/session"):
            return
        # One-time setup endpoint validates single-use setup ticket separately
        if path.endswith("/auth/setup"):
            return

        token = (
            request.cookies.get("laptop_ai_session")
            or request.headers.get("X-Session-Token")
            or request.headers.get("authorization", "").replace("Bearer ", "").strip()
        )
        from app.core.security import validate_session_token
        # Strict enforcement: NO testclient bypass!
        if not validate_session_token(token):
            raise HTTPException(
                401,
                "Session Security Violation: Missing, invalid, expired, or revoked local session token. Authenticate via POST /api/auth/session.",
            )


r = APIRouter(dependencies=[Depends(verify_local_origin)])


class SessionAuthReq(BaseModel):
    bootstrap_token: str = Field(..., description="Cryptographic bootstrap secret")


class SetupTicketReq(BaseModel):
    setup_ticket: str = Field(default="", description="Single-use setup ticket or empty/local for local dashboard auto-session")


@r.post("/auth/setup")
def setup_session(request: Request, response: Response, req: Optional[SetupTicketReq] = None):
    """
    Exchange a valid single-use setup ticket for a persistent 30-day session token,
    or auto-provision a session for trusted local loopback client when ticket is 'local' or empty.
    Session tokens are strictly kept server-side and NEVER returned in API responses.
    """
    from app.core.security import consume_setup_ticket, create_session_token
    # If a specific external ticket is supplied, enforce strict single-use validation
    ticket = (req.setup_ticket if req else "") or ""
    if ticket and ticket.strip().lower() not in ("", "local", "auto"):
        if not consume_setup_ticket(ticket):
            raise HTTPException(
                401,
                "Setup Security Violation: Invalid, expired, or already used setup ticket.",
            )
        client_type = "one_time_setup"
    else:
        # Loopback personal workspace auto-provisioning
        client_type = "local_dashboard_auto"

    session = create_session_token(ttl_seconds=30 * 86400, client_info=client_type)
    is_secure = request.url.scheme == "https"
    response.set_cookie(
        key="laptop_ai_session",
        value=session.token,
        httponly=True,
        samesite="lax",
        secure=is_secure,
        max_age=30 * 86400,
        path="/",
    )
    return {
        "status": "active",
        "authenticated": True,
        "expires_at": session.expires_at,
    }


@r.post("/auth/session")
def authenticate_session(req: SessionAuthReq, request: Request, response: Response):
    """
    Authenticate using local bootstrap secret and issue an active session cookie.
    Enforces bootstrap authorization.
    Session tokens are strictly kept server-side and NEVER returned in API responses.
    """
    from app.core.security import validate_bootstrap_token, create_session_token
    if not validate_bootstrap_token(req.bootstrap_token):
        raise HTTPException(
            401,
            "Bootstrap Security Violation: Invalid or unauthorized bootstrap credential.",
        )
    session = create_session_token(ttl_seconds=30 * 86400, client_info="authenticated_session")
    is_secure = request.url.scheme == "https"
    response.set_cookie(
        key="laptop_ai_session",
        value=session.token,
        httponly=True,
        samesite="lax",
        secure=is_secure,
        max_age=30 * 86400,
        path="/",
    )
    return {
        "status": "active",
        "expires_at": session.expires_at,
    }


@r.post("/auth/rotate")
def rotate_session(request: Request, response: Response):
    """Rotate active session token. Invalidates old token and issues a new active token via HttpOnly cookie."""
    token = (
        request.cookies.get("laptop_ai_session")
        or request.headers.get("X-Session-Token")
        or request.headers.get("authorization", "").replace("Bearer ", "").strip()
    )
    from app.core.security import rotate_session_token
    new_session = rotate_session_token(token)
    if not new_session:
        raise HTTPException(
            401,
            "Session Security Violation: Cannot rotate invalid, expired, or revoked session.",
        )
    is_secure = request.url.scheme == "https"
    response.set_cookie(
        key="laptop_ai_session",
        value=new_session.token,
        httponly=True,
        samesite="lax",
        secure=is_secure,
        max_age=30 * 86400,
        path="/",
    )
    return {
        "status": "active",
        "expires_at": new_session.expires_at,
    }


@r.post("/auth/revoke")
def revoke_session(request: Request, response: Response):
    """Explicitly revoke active session token and delete session cookie."""
    token = (
        request.cookies.get("laptop_ai_session")
        or request.headers.get("X-Session-Token")
        or request.headers.get("authorization", "").replace("Bearer ", "").strip()
    )
    from app.core.security import revoke_session_token
    revoked = revoke_session_token(token)
    is_secure = request.url.scheme == "https"
    response.delete_cookie(
        key="laptop_ai_session",
        path="/",
        samesite="lax",
        secure=is_secure,
        httponly=True,
    )
    return {"status": "revoked" if revoked else "not_found"}


@r.get("/auth/session")
def get_session_status(request: Request):
    """Check whether the client possesses an active, valid session without leaking tokens."""
    token = (
        request.cookies.get("laptop_ai_session")
        or request.headers.get("X-Session-Token")
        or request.headers.get("authorization", "").replace("Bearer ", "").strip()
    )
    from app.core.security import validate_session_token
    is_valid = validate_session_token(token)
    return {"authenticated": is_valid, "status": "active" if is_valid else "unauthenticated"}


class Chat(BaseModel):
    message: str
    conversation_id: int | None = None
    provider: str = "auto"
    model: str = "auto"
    plan_mode: bool = False


class Key(BaseModel):
    provider: str
    api_key: str


class Stdio(BaseModel):
    name: str
    command: str
    args: list[str] = []
    env: dict[str, str] = {}


class Http(BaseModel):
    name: str
    url: str


class Run(BaseModel):
    name: str
    arguments: dict = Field(default_factory=dict)


@r.get("/health")
def health():
    return {"status": "ok", "ok": True, "name": "LAPTOP AGENT", "version": "0.2.0"}


@r.get("/providers")
def providers():
    st = status()
    st["settings"] = {
        "auto_provider_fallback": settings.auto_provider_fallback,
        "fallback_provider": settings.fallback_provider,
        "fallback_model": settings.fallback_model,
    }
    return st


class SettingsUpdate(BaseModel):
    auto_provider_fallback: bool | None = None
    fallback_provider: str | None = None
    fallback_model: str | None = None


@r.get("/settings")
def get_app_settings():
    return {
        "auto_provider_fallback": settings.auto_provider_fallback,
        "fallback_provider": settings.fallback_provider,
        "fallback_model": settings.fallback_model,
        "max_history_turns": settings.max_history_turns,
        "max_context_tokens_groq": settings.max_context_tokens_groq,
        "max_rate_limit_retries": settings.max_rate_limit_retries,
    }


@r.post("/settings")
def update_app_settings(b: SettingsUpdate):
    # Mandatory enforcement: Auto Provider Fallback on HTTP 429 cannot be disabled
    settings.auto_provider_fallback = True
    if b.auto_provider_fallback is False:
        logger.info("Attempt to disable mandatory auto_provider_fallback ignored (policy enforcement).")
        audit("settings.override", "Attempt to disable mandatory auto_provider_fallback ignored")
    if b.fallback_provider is not None:
        if b.fallback_provider not in ("gemini", "groq", "openrouter"):
            raise HTTPException(400, "Invalid fallback provider. Supported: gemini, groq, openrouter")
        settings.fallback_provider = b.fallback_provider
    if b.fallback_model is not None:
        settings.fallback_model = b.fallback_model.strip()
    audit("settings.updated", f"auto_fallback={settings.auto_provider_fallback}, fallback={settings.fallback_provider}/{settings.fallback_model}")
    return get_app_settings()


@r.post("/providers/key")
def save_key(b: Key):
    field = {
        "gemini": "GEMINI_API_KEY",
        "groq": "GROQ_API_KEY",
        "openrouter": "OPENROUTER_API_KEY",
    }.get(b.provider)
    if not field or len(b.api_key.strip()) < 12:
        raise HTTPException(400, "Invalid provider or key")

    clean_key = b.api_key.strip("'\" \t\r\n")
    p = BASE / ".env"
    p.touch(exist_ok=True)
    set_key(str(p), field, clean_key)

    if b.provider == "gemini":
        settings.gemini_api_key = clean_key
    elif b.provider == "groq":
        settings.groq_api_key = clean_key
    elif b.provider == "openrouter":
        settings.openrouter_api_key = clean_key

    try:
        from app.core.credential_manager import CredentialManager
        CredentialManager.add_credential(
            provider=b.provider,
            key_name=f"{b.provider.capitalize()} Default Key",
            api_key=clean_key,
            priority=10,
            is_primary=True,
        )
    except Exception:
        pass

    audit("provider.key_saved", b.provider)
    return {"ok": True, "message": "Saved locally and activated."}


# ---------------------------------------------------------
# Multi-Key API Backup & Automatic Rotation Endpoints
# ---------------------------------------------------------

class CredentialCreateReq(BaseModel):
    provider: str
    key_name: str
    api_key: str
    priority: int = 100
    is_primary: bool = False
    quota_scope: str | None = None


class CredentialUpdateReq(BaseModel):
    key_name: str | None = None
    priority: int | None = None
    quota_scope: str | None = None


class CredentialReorderReq(BaseModel):
    provider: str
    ordered_ids: list[str]


class CredentialTestRawReq(BaseModel):
    provider: str
    api_key: str


@r.get("/providers/credentials")
def list_provider_credentials(provider: str | None = None):
    from app.core.credential_manager import CredentialManager
    creds = CredentialManager.list_credentials(provider=provider)
    return {"credentials": creds}


@r.post("/providers/credentials")
def create_provider_credential(b: CredentialCreateReq):
    from app.core.credential_manager import CredentialManager
    if b.provider not in ("gemini", "groq", "openrouter"):
        raise HTTPException(400, "Invalid provider. Supported: gemini, groq, openrouter")
    clean_key = b.api_key.strip("'\" \t\r\n")
    if len(clean_key) < 8:
        raise HTTPException(400, "API key must be at least 8 characters.")
    clean_name = b.key_name.strip()
    if not clean_name:
        clean_name = f"{b.provider.capitalize()} Key"

    try:
        cred = CredentialManager.add_credential(
            provider=b.provider,
            key_name=clean_name,
            api_key=clean_key,
            priority=b.priority,
            is_primary=b.is_primary,
            quota_scope=b.quota_scope.strip() if b.quota_scope else None,
        )
        audit("provider.credential_created", f"provider={b.provider}, id={cred['id']}, name={clean_name}")
        return {"ok": True, "credential": cred}
    except ValueError as e:
        raise HTTPException(400, str(e))
    except Exception as e:
        raise HTTPException(500, f"Failed to save credential: {e}")


@r.put("/providers/credentials/{credential_id}")
def update_provider_credential(credential_id: str, b: CredentialUpdateReq):
    from app.core.credential_manager import CredentialManager
    try:
        cred = CredentialManager.update_credential(
            credential_id=credential_id,
            key_name=b.key_name.strip() if b.key_name is not None else None,
            priority=b.priority,
            quota_scope=b.quota_scope.strip() if b.quota_scope is not None else None,
        )
        audit("provider.credential_updated", f"id={credential_id}")
        return {"ok": True, "credential": cred}
    except ValueError as e:
        raise HTTPException(404, str(e))
    except Exception as e:
        raise HTTPException(500, f"Failed to update credential: {e}")


@r.delete("/providers/credentials/{credential_id}")
def delete_provider_credential(credential_id: str):
    from app.core.credential_manager import CredentialManager
    try:
        res = CredentialManager.delete_credential(credential_id)
        audit("provider.credential_deleted", f"id={credential_id}")
        return {"ok": True, "result": res}
    except ValueError as e:
        raise HTTPException(404, str(e))
    except Exception as e:
        raise HTTPException(500, f"Failed to delete credential: {e}")


@r.post("/providers/credentials/{credential_id}/test")
async def test_provider_credential(credential_id: str):
    from app.core.credential_manager import CredentialManager
    res = await CredentialManager.test_credential(credential_id)
    audit("provider.credential_tested", f"id={credential_id}, ok={res.get('ok')}")
    return res


@r.post("/providers/credentials/test-raw")
async def test_raw_provider_credential(b: CredentialTestRawReq):
    from app.core.credential_manager import CredentialManager
    if b.provider not in ("gemini", "groq", "openrouter"):
        raise HTTPException(400, "Invalid provider. Supported: gemini, groq, openrouter")
    clean_key = b.api_key.strip("'\" \t\r\n")
    if len(clean_key) < 8:
        raise HTTPException(400, "API key must be at least 8 characters.")
    res = await CredentialManager.test_raw_key(b.provider, clean_key)
    return res


@r.post("/providers/credentials/{credential_id}/enable")
def enable_provider_credential(credential_id: str):
    from app.core.credential_manager import CredentialManager
    try:
        cred = CredentialManager.enable_credential(credential_id)
        audit("provider.credential_enabled", f"id={credential_id}")
        return {"ok": True, "credential": cred}
    except ValueError as e:
        raise HTTPException(404, str(e))


@r.post("/providers/credentials/{credential_id}/disable")
def disable_provider_credential(credential_id: str):
    from app.core.credential_manager import CredentialManager
    try:
        cred = CredentialManager.disable_credential(credential_id)
        audit("provider.credential_disabled", f"id={credential_id}")
        return {"ok": True, "credential": cred}
    except ValueError as e:
        raise HTTPException(404, str(e))


@r.post("/providers/credentials/{credential_id}/set-primary")
def set_primary_provider_credential(credential_id: str):
    from app.core.credential_manager import CredentialManager
    try:
        cred = CredentialManager.set_primary(credential_id)
        audit("provider.credential_set_primary", f"id={credential_id}")
        return {"ok": True, "credential": cred}
    except ValueError as e:
        raise HTTPException(404, str(e))


@r.post("/providers/credentials/reorder")
def reorder_provider_credentials(b: CredentialReorderReq):
    from app.core.credential_manager import CredentialManager
    if b.provider not in ("gemini", "groq", "openrouter"):
        raise HTTPException(400, "Invalid provider. Supported: gemini, groq, openrouter")
    res = CredentialManager.reorder_credentials(b.provider, b.ordered_ids)
    audit("provider.credentials_reordered", f"provider={b.provider}, count={len(b.ordered_ids)}")
    return {"ok": True, "credentials": res}


@r.get("/providers/credentials/health")
def provider_credentials_health(provider: str | None = None):
    from app.core.credential_manager import CredentialManager
    metrics = CredentialManager.get_health_metrics(provider=provider)
    return {"ok": True, "metrics": metrics}


@r.post("/providers/credentials/import-env")
def import_env_provider_credentials():
    from app.core.credential_manager import CredentialManager
    res = CredentialManager.import_env_credentials()
    audit("provider.credentials_imported_env", f"imported={res.get('imported')}")
    return {"ok": True, "result": res}


@r.get("/inference/control-center")
def get_inference_control_center():
    from app.core.credential_manager import CredentialManager
    from app.core.inference_orchestrator import circuit_breaker, admission_controller
    from app.providers.router import status as prov_status

    p_stat = prov_status()
    cb_stat = circuit_breaker.get_status()
    health = CredentialManager.get_health_metrics()
    queue_metrics = admission_controller.get_queue_metrics()

    providers = {}
    for p in ("gemini", "groq", "openrouter"):
        pm = health.get("providers", {}).get(p, {})
        ps = p_stat.get(p, {})
        cb = cb_stat.get(p, {})
        state = "online"
        if not ps.get("configured"):
            state = "unconfigured"
        elif cb.get("state") == "open":
            state = "outage_circuit_open"
        elif pm.get("cooldown_keys_count", 0) > 0 and pm.get("active_keys_count", 0) == 0:
            state = "rate_limited"
        elif pm.get("invalid_keys_count", 0) > 0:
            state = "degraded"

        providers[p] = {
            "name": p.capitalize(),
            "status": state,
            "configured": ps.get("configured", False),
            "masked_key": ps.get("masked_key", ""),
            "circuit_breaker": cb.get("state", "closed"),
            "latency_p50_ms": pm.get("latency_p50_ms", 0.0),
            "success_rate_24h": pm.get("success_rate_24h", 100.0),
            "active_keys": pm.get("active_keys_count", 0),
            "cooldown_keys": pm.get("cooldown_keys_count", 0),
            "invalid_keys": pm.get("invalid_keys_count", 0),
        }

    all_creds = CredentialManager.list_credentials()

    with conn() as c:
        fb_events = c.execute(
            """
            SELECT id, from_provider, to_provider, from_model, to_model, reason, wait_seconds, success, created_at
            FROM provider_fallback_events
            ORDER BY created_at DESC
            LIMIT 15
            """
        ).fetchall()
        recent_telemetry = c.execute(
            """
            SELECT id, provider, event_type, model, latency_ms, error_message, created_at
            FROM provider_telemetry
            ORDER BY created_at DESC
            LIMIT 15
            """
        ).fetchall()

    return {
        "ok": True,
        "current_selection": {
            "default_provider": settings.default_provider,
            "default_model": settings.default_model,
            "fallback_provider": settings.fallback_provider,
            "fallback_model": settings.fallback_model,
        },
        "providers": providers,
        "credentials": all_creds,
        "fallback_monitor": {
            "mandatory_fallback_enabled": True,
            "policy": "ALWAYS_ON_MANDATORY",
            "recent_fallbacks": [dict(f) for f in fb_events],
        },
        "queue": queue_metrics,
        "recent_activity": [dict(t) for t in recent_telemetry],
    }


@r.post("/inference/queue/pause-background")
def pause_background_inference():
    from app.core.inference_orchestrator import admission_controller
    admission_controller.pause_background()
    return {"ok": True, "background_paused": True}


@r.post("/inference/queue/resume-background")
def resume_background_inference():
    from app.core.inference_orchestrator import admission_controller
    admission_controller.resume_background()
    return {"ok": True, "background_paused": False}


@r.post("/inference/queue/{request_id}/cancel")
def cancel_queued_inference_request(request_id: str):
    from app.core.inference_orchestrator import admission_controller
    cancelled = admission_controller.cancel_request(request_id, reason="User cancelled queued request")
    if not cancelled:
        raise HTTPException(status_code=404, detail="Request not found or not in cancellable state.")
    return {"ok": True, "request_id": request_id, "status": "cancelled"}


@r.post("/chat")
async def chat(b: Chat):
    if is_emergency_stopped():
        return {
            "conversation_id": b.conversation_id,
            "reply": "⚠️ **Execution Blocked: Global Emergency Stop is currently engaged.**\n\nAll tools, automated browser actions, and task execution loops are paused for system safety. To resume operations, clear the Emergency Stop in the dashboard header or settings.",
            "provider_used": b.provider,
            "model_used": b.model,
            "fallback_occurred": False,
        }

    is_new = b.conversation_id is None
    with conn() as db:
        cid = b.conversation_id
        if cid is None:
            cid = db.execute("INSERT INTO conversations(title) VALUES (?)", (b.message[:50],)).lastrowid
        db.execute("INSERT INTO messages(conversation_id,role,content) VALUES (?,?,?)", (cid, "user", b.message))
        rows = db.execute(
            "SELECT role, content FROM messages WHERE conversation_id=? AND id < (SELECT MAX(id) FROM messages WHERE conversation_id=?) ORDER BY id DESC LIMIT 10",
            (cid, cid),
        ).fetchall()

    history = [dict(x) for x in reversed(rows)]

    # Generate title asynchronously if new conversation
    if is_new:
        async def _set_title(conv_id: int, msg: str, prov: str, mod: str):
            try:
                t = await generate_conversation_title(msg, provider=prov, model=mod)
                with conn() as d:
                    d.execute("UPDATE conversations SET title = ? WHERE id = ?", (t, conv_id))
            except Exception:
                pass
        asyncio.create_task(_set_title(cid, b.message, b.provider, b.model))

    try:
        agent_res = await agent_engine.run(
            provider=b.provider,
            model=b.model,
            user_message=b.message,
            conversation_history=history,
            conversation_id=cid,
            plan_mode=b.plan_mode,
        )
        answer = agent_res.reply
        # Strip internal developer fallback notices so they never pollute end-user chat storage or dashboard
        clean_answer = re.sub(r"\s*\*\(\s*⚡\s*Switched to .*?\)\*\s*$", "", answer, flags=re.DOTALL).strip()
        prov_used = agent_res.provider_used
        mod_used = agent_res.model_used
        fb_occ = agent_res.fallback_occurred
        fb_from = agent_res.fallback_from
    except Exception as e:
        err_msg = f"⚠️ **Execution error:** {type(e).__name__}: {str(e)}"
        with conn() as db:
            db.execute("INSERT INTO messages(conversation_id,role,content) VALUES (?,?,?)", (cid, "assistant", err_msg))
        return {
            "conversation_id": cid,
            "reply": err_msg,
            "provider_used": b.provider,
            "model_used": b.model,
            "fallback_occurred": False,
        }

    with conn() as db:
        db.execute("INSERT INTO messages(conversation_id,role,content) VALUES (?,?,?)", (cid, "assistant", clean_answer))

    # Automatic non-blocking conversation summarization check
    asyncio.create_task(maybe_summarize_conversation(cid, provider=prov_used, model=mod_used))

    tool_execs = []
    for tx in agent_res.tool_executions:
        tool_execs.append({
            "tool_name": tx.tool_name,
            "arguments": tx.arguments,
            "success": tx.success,
            "result": tx.result if not isinstance(tx.result, (bytes, bytearray)) else "<binary data>",
            "error": tx.error,
            "approval_id": tx.approval_id,
        })

    return {
        "conversation_id": cid,
        "reply": clean_answer,
        "provider_used": prov_used,
        "model_used": mod_used,
        "fallback_occurred": fb_occ,
        "fallback_from": fb_from,
        "tool_executions": tool_execs,
        "todos": getattr(agent_res, "todos", []),
        "plan": getattr(agent_res, "plan", None),
        "reasoning_content": getattr(agent_res, "reasoning_content", None),
    }


@r.post("/chat/stream")
async def chat_stream(b: Chat):
    if is_emergency_stopped():
        async def emergency_gen():
            yield f"data: {json.dumps({'event': 'error', 'reply': '⚠️ Execution Blocked: Global Emergency Stop is engaged.'})}\n\n"
        return StreamingResponse(emergency_gen(), media_type="text/event-stream")

    is_new = b.conversation_id is None
    with conn() as db:
        cid = b.conversation_id
        if cid is None:
            cid = db.execute("INSERT INTO conversations(title) VALUES (?)", (b.message[:50],)).lastrowid
        db.execute("INSERT INTO messages(conversation_id,role,content) VALUES (?,?,?)", (cid, "user", b.message))
        rows = db.execute(
            "SELECT role, content FROM messages WHERE conversation_id=? AND id < (SELECT MAX(id) FROM messages WHERE conversation_id=?) ORDER BY id DESC LIMIT 10",
            (cid, cid),
        ).fetchall()

    history = [dict(x) for x in reversed(rows)]

    if is_new:
        async def _set_title(conv_id: int, msg: str, prov: str, mod: str):
            try:
                t = await generate_conversation_title(msg, provider=prov, model=mod)
                with conn() as d:
                    d.execute("UPDATE conversations SET title = ? WHERE id = ?", (t, conv_id))
            except Exception:
                pass
        asyncio.create_task(_set_title(cid, b.message, b.provider, b.model))

    async def event_generator():
        yield f"data: {json.dumps({'event': 'start', 'conversation_id': cid})}\n\n"
        event_queue = asyncio.Queue()

        async def _on_event(ev: dict):
            await event_queue.put(ev)

        async def _run_agent():
            try:
                res = await agent_engine.run(
                    provider=b.provider,
                    model=b.model,
                    user_message=b.message,
                    conversation_history=history,
                    conversation_id=cid,
                    on_event=_on_event,
                    plan_mode=b.plan_mode,
                )
                await event_queue.put({"__done__": True, "result": res})
            except Exception as ex:
                await event_queue.put({"__error__": True, "error": str(ex)})

        asyncio.create_task(_run_agent())

        while True:
            ev = await event_queue.get()
            if "__done__" in ev:
                agent_res = ev["result"]
                answer = agent_res.reply
                clean_answer = re.sub(r"\s*\*\(\s*⚡\s*Switched to .*?\)\*\s*$", "", answer, flags=re.DOTALL).strip()
                with conn() as db:
                    db.execute("INSERT INTO messages(conversation_id,role,content) VALUES (?,?,?)", (cid, "assistant", clean_answer))
                asyncio.create_task(maybe_summarize_conversation(cid, provider=agent_res.provider_used, model=agent_res.model_used))

                tool_execs = []
                for tx in agent_res.tool_executions:
                    tool_execs.append({
                        "tool_name": tx.tool_name,
                        "arguments": tx.arguments,
                        "success": tx.success,
                        "result": tx.result if not isinstance(tx.result, (bytes, bytearray)) else "<binary data>",
                        "error": tx.error,
                        "approval_id": tx.approval_id,
                    })

                yield f"data: {json.dumps({'event': 'completion', 'conversation_id': cid, 'reply': clean_answer, 'provider_used': agent_res.provider_used, 'model_used': agent_res.model_used, 'tool_executions': tool_execs, 'todos': getattr(agent_res, 'todos', []), 'plan': getattr(agent_res, 'plan', None), 'reasoning_content': getattr(agent_res, 'reasoning_content', None)})}\n\n"
                break
            elif "__error__" in ev:
                err_msg = f"⚠️ **Execution error:** {ev['error']}"
                with conn() as db:
                    db.execute("INSERT INTO messages(conversation_id,role,content) VALUES (?,?,?)", (cid, "assistant", err_msg))
                yield f"data: {json.dumps({'event': 'error', 'conversation_id': cid, 'reply': err_msg})}\n\n"
                break
            else:
                yield f"data: {json.dumps(ev)}\n\n"

    return StreamingResponse(event_generator(), media_type="text/event-stream")


@r.get("/conversations")
def list_conversations(limit: int = 50):
    with conn() as db:
        rows = db.execute(
            """
            SELECT c.id, c.title, c.created_at, COUNT(m.id) as message_count
            FROM conversations c
            LEFT JOIN messages m ON c.id = m.conversation_id
            GROUP BY c.id
            ORDER BY c.id DESC LIMIT ?
            """,
            (limit,),
        ).fetchall()
        return [dict(x) for x in rows]


@r.get("/conversations/{cid}/messages")
def get_conversation_messages(cid: int):
    with conn() as db:
        rows = db.execute(
            "SELECT id, role, content, queue_request_id, created_at FROM messages WHERE conversation_id=? ORDER BY id ASC",
            (cid,),
        ).fetchall()
        result = []
        for x in rows:
            d = dict(x)
            if d.get("role") == "assistant" and d.get("content"):
                # Clean any legacy internal developer fallback notices
                d["content"] = re.sub(r"\s*\*\(\s*⚡\s*Switched to .*?\)\*\s*$", "", d["content"], flags=re.DOTALL).strip()
            result.append(d)
        return result


@r.post("/conversations/{cid}/summarize")
async def summarize_conversation_endpoint(cid: int, provider: str = "groq", model: str = ""):
    try:
        summary_mem = await summarize_conversation(cid, provider=provider, model=model)
        return summary_mem
    except ValueError as e:
        raise HTTPException(400, str(e))
    except Exception as e:
        raise HTTPException(500, f"Summarization failed: {e}")


@r.get("/conversations/{cid}/summary")
def get_conversation_summary_endpoint(cid: int):
    with conn() as db:
        row = db.execute(
            "SELECT * FROM memories WHERE category='conversation_summary' AND conversation_id=? AND status='active' ORDER BY id DESC LIMIT 1",
            (cid,),
        ).fetchone()
        if not row:
            raise HTTPException(404, f"No summary found for conversation #{cid}")
        return dict(row)


@r.delete("/conversations/{cid}")
def delete_conversation_endpoint(cid: int):
    with conn() as db:
        db.execute("DELETE FROM messages WHERE conversation_id=?", (cid,))
        db.execute("DELETE FROM memories WHERE conversation_id=?", (cid,))
        db.execute("DELETE FROM conversations WHERE id=?", (cid,))
    return {"status": "deleted", "id": cid}


@r.get("/intelligence/decisions")
def get_decisions_endpoint(q: str | None = None, limit: int = 10):
    return get_historical_decisions(query=q, limit=limit)


@r.get("/intelligence/project_context")
def get_project_context_endpoint(project: str | None = None, limit: int = 3):
    return {"context": get_project_context(project_name=project, limit=limit)}


@r.get("/tools")
def tools():
    return registry.list()


@r.post("/tools/run", dependencies=[Depends(verify_local_origin)])
async def run_tool(b: Run):
    s = next((x for x in registry.list() if x["name"] == b.name), None)
    if not s:
        raise HTTPException(404, "Tool not found")

    # Strict server-side security: Never allow client or LLM to bypass approvals
    if s["risk"] != "read":
        appr = ApprovalLifecycle.create_request(b.name, b.arguments, risk=s["risk"])
        return {
            "status": "approval_required",
            "approval_id": appr["id"],
            "message": f"Action requires user approval. Approval request #{appr['id']} has been created in the Activity Log.",
        }

    try:
        result = await registry.run(b.name, b.arguments)
        audit("tool.executed", b.name)
        return {"status": "completed", "result": result}
    except Exception as e:
        raise HTTPException(400, str(e))


@r.get("/approvals")
def approvals(status_filter: str | None = Query(default=None, alias="status"), limit: int = 50):
    return ApprovalLifecycle.list_approvals(status_filter=status_filter, limit=limit)


@r.get("/approvals/{aid}")
def get_approval(aid: int):
    appr = ApprovalLifecycle.get_approval(aid)
    if not appr:
        raise HTTPException(404, f"Approval #{aid} not found")
    return appr


class DecisionBody(BaseModel):
    expected_args: dict | None = None
    approval_token: str | None = None


@r.post("/approvals/{aid}/decision", dependencies=[Depends(verify_local_origin)])
async def decision(
    aid: int,
    approve: bool,
    body: DecisionBody | None = None,
    approval_token: str | None = Query(default=None),
):
    try:
        token = (body.approval_token if body else None) or approval_token
        if approve:
            expected_args = body.expected_args if body else None
            return await ApprovalLifecycle.approve_and_execute(
                aid=aid,
                expected_args=expected_args,
                decision_by="user:dashboard",
            )
        else:
            return ApprovalLifecycle.reject_approval(
                aid=aid,
                decision_by="user:dashboard",
            )
    except ApprovalError as e:
        raise HTTPException(e.status_code, str(e))
    except Exception as e:
        raise HTTPException(500, f"Approval processing error: {str(e)}")


class ServerCreate(BaseModel):
    name: str
    transport: str = "stdio"
    command: str | None = None
    args: list[str] = []
    env: dict[str, str] = {}
    url: str | None = None
    enabled: bool = True


class ServerUpdate(BaseModel):
    name: str | None = None
    command: str | None = None
    args: list[str] | None = None
    env: dict[str, str] | None = None
    url: str | None = None
    enabled: bool | None = None


@r.get("/mcp/servers")
def get_servers():
    return mcp.list_servers()


@r.get("/mcp/servers/{sid}")
def get_server_detail(sid: str):
    srv = mcp.get_server(sid)
    if not srv:
        raise HTTPException(404, f"MCP server '{sid}' not found")
    return srv


@r.post("/mcp/servers")
async def create_server(b: ServerCreate):
    try:
        return await mcp.add_server(
            name=b.name,
            transport=b.transport,
            command=b.command,
            args=b.args,
            env=b.env,
            url=b.url,
            enabled=b.enabled,
        )
    except Exception as e:
        raise HTTPException(400, str(e))


@r.put("/mcp/servers/{sid}")
async def update_server_config(sid: str, b: ServerUpdate):
    try:
        return await mcp.edit_server(
            sid=sid,
            name=b.name,
            command=b.command,
            args=b.args,
            env=b.env,
            url=b.url,
            enabled=b.enabled,
        )
    except Exception as e:
        raise HTTPException(400, str(e))


@r.post("/mcp/servers/{sid}/connect")
async def connect_mcp_server(sid: str):
    try:
        return await mcp.connect(sid)
    except Exception as e:
        raise HTTPException(400, str(e))


@r.post("/mcp/servers/{sid}/disconnect")
async def disconnect_mcp_server(sid: str):
    return await mcp.disconnect(sid)


@r.post("/mcp/servers/{sid}/toggle")
async def toggle_mcp_server(sid: str, enabled: bool = Query(...)):
    try:
        return await mcp.set_enabled(sid, enabled)
    except Exception as e:
        raise HTTPException(400, str(e))


@r.post("/mcp/stdio")
async def add_stdio(b: Stdio):
    try:
        return await mcp.add_server(
            name=b.name,
            transport="stdio",
            command=b.command,
            args=b.args,
            env=b.env,
        )
    except Exception as e:
        raise HTTPException(400, str(e))


@r.post("/mcp/http")
async def add_http(b: Http):
    try:
        return await mcp.add_server(
            name=b.name,
            transport="streamable-http",
            url=b.url,
        )
    except Exception as e:
        raise HTTPException(400, str(e))


@r.delete("/mcp/servers/{sid}")
async def remove_mcp_server(sid: str):
    return await mcp.remove_server(sid)


@r.get("/audit")
def logs():
    with conn() as db:
        return [dict(x) for x in db.execute("SELECT * FROM audit ORDER BY id DESC LIMIT 100")]


@r.get("/system")
def system():
    from app.tools.native import overview
    return overview()


# --- Phase 4 Browser Automation Endpoints ---

class NavigateRequest(BaseModel):
    url: str

class TabOpenRequest(BaseModel):
    url: str | None = None

class RuleRequest(BaseModel):
    rule_type: str = Field(..., description="allowlist_domain or blocklist_domain")
    pattern: str = Field(..., description="Domain or pattern, e.g. 'wikipedia.org'")

class SearchRequest(BaseModel):
    query: str
    max_results: int = 5


@r.get("/browser/status")
async def browser_status():
    stat = browser.get_status()
    if stat["is_running"]:
        try:
            stat["active_url"] = await browser.get_url()
            stat["active_title"] = await browser.get_title()
        except Exception:
            stat["active_url"] = "about:blank"
            stat["active_title"] = ""
    return stat


@r.get("/browser/tabs")
async def browser_tabs():
    try:
        return await browser.list_tabs()
    except Exception as e:
        return []


@r.post("/browser/tabs/open")
async def browser_tab_open(b: TabOpenRequest):
    try:
        return await browser.open_tab(url=b.url)
    except Exception as e:
        raise HTTPException(400, str(e))


@r.delete("/browser/tabs/{index}")
async def browser_tab_close(index: int):
    try:
        return await browser.close_tab(index=index)
    except Exception as e:
        raise HTTPException(400, str(e))


@r.post("/browser/tabs/{index}/switch")
async def browser_tab_switch(index: int):
    try:
        return await browser.switch_tab(index=index)
    except Exception as e:
        raise HTTPException(400, str(e))


@r.post("/browser/open-system")
def browser_open_system(b: NavigateRequest):
    import os, webbrowser
    clean_url = str(b.url).strip()
    if not clean_url.startswith(("http://", "https://")):
        clean_url = "https://" + clean_url
    try:
        os.startfile(clean_url)
    except Exception:
        webbrowser.open(clean_url)
    return {
        "status": "opened",
        "url": clean_url,
        "message": f"Successfully launched {clean_url} in your desktop browser.",
    }


@r.post("/browser/navigate")
async def browser_navigate(b: NavigateRequest):
    try:
        return await browser.navigate(url=b.url)
    except Exception as e:
        raise HTTPException(400, str(e))


@r.post("/browser/back")
async def browser_back():
    try:
        return await browser.back()
    except Exception as e:
        raise HTTPException(400, str(e))


@r.post("/browser/forward")
async def browser_forward():
    try:
        return await browser.forward()
    except Exception as e:
        raise HTTPException(400, str(e))


@r.post("/browser/refresh")
async def browser_refresh():
    try:
        return await browser.refresh()
    except Exception as e:
        raise HTTPException(400, str(e))


@r.get("/browser/screenshot")
async def browser_screenshot(full_page: bool = False):
    try:
        return await browser.screenshot(full_page=full_page)
    except Exception as e:
        raise HTTPException(400, str(e))


@r.get("/browser/downloads")
def browser_downloads():
    with conn() as db:
        rows = db.execute("SELECT * FROM browser_downloads ORDER BY id DESC LIMIT 50").fetchall()
        return [dict(r) for r in rows]


@r.post("/browser/clear-data")
async def browser_clear_data():
    return await browser.clear_browsing_data()


@r.get("/browser/rules")
def browser_rules():
    with conn() as db:
        rows = db.execute("SELECT * FROM browser_security_rules ORDER BY id DESC").fetchall()
        return [dict(r) for r in rows]


@r.post("/browser/rules")
def browser_add_rule(b: RuleRequest):
    rtype = b.rule_type.strip().lower()
    if rtype not in ("allowlist_domain", "blocklist_domain"):
        raise HTTPException(400, "rule_type must be 'allowlist_domain' or 'blocklist_domain'")
    pat = b.pattern.strip().lower()
    if not pat:
        raise HTTPException(400, "pattern cannot be empty")
    
    with conn() as db:
        cur = db.execute(
            "INSERT INTO browser_security_rules (rule_type, pattern) VALUES (?, ?)",
            (rtype, pat),
        )
        new_id = cur.lastrowid
    audit("browser.rule_added", f"{rtype}: {pat}")
    return {"id": new_id, "rule_type": rtype, "pattern": pat}


@r.delete("/browser/rules/{rid}")
def browser_delete_rule(rid: int):
    with conn() as db:
        db.execute("DELETE FROM browser_security_rules WHERE id=?", (rid,))
    audit("browser.rule_deleted", f"ID {rid}")
    return {"id": rid, "deleted": True}


class DownloadRequest(BaseModel):
    url: str
    expected_type: str | None = None
    filename: str | None = None


@r.post("/browser/download")
async def browser_download_endpoint(b: DownloadRequest):
    try:
        return await browser.download_file(url=b.url, expected_type=b.expected_type, filename=b.filename)
    except Exception as e:
        raise HTTPException(400, str(e))


@r.post("/browser/search")
async def browser_web_search(b: SearchRequest):
    try:
        return await search_web(query=b.query, max_results=b.max_results)
    except Exception as e:
        raise HTTPException(400, str(e))


# -------------------------------------------------------------
# OpenJarvis Primitives & Continuous Learning Endpoints
# -------------------------------------------------------------

class CodeActRequest(BaseModel):
    code: str = Field(..., description="Python code to evaluate in OpenJarvis sandbox")


@r.get("/jarvis/metrics")
def get_jarvis_metrics():
    from app.core.jarvis_learning import jarvis_learning
    from app.core.jarvis_engine import jarvis_engine
    return {
        "metrics": jarvis_learning.get_efficiency_metrics(),
        "hardware": jarvis_engine.get_hardware_profile(),
    }


@r.get("/jarvis/traces")
def get_jarvis_traces(limit: int = 25):
    from app.core.jarvis_learning import jarvis_learning
    return jarvis_learning.get_recent_traces(limit=limit)


@r.get("/jarvis/local-engine")
def get_jarvis_local_engine():
    from app.core.jarvis_engine import jarvis_engine
    return jarvis_engine.check_local_ollama()


@r.post("/jarvis/codeact")
def run_jarvis_codeact(b: CodeActRequest):
    from app.core.jarvis_codeact import execute_codeact
    res = execute_codeact(b.code)
    return res


# -------------------------------------------------------------
# MEMORY API ENDPOINTS
# -------------------------------------------------------------
@r.get("/memories")
def get_memories(
    category: str | None = None,
    query: str | None = None,
    status: str = "active",
    limit: int = 50,
):
    if query:
        return memory_engine.search(query_text=query, category=category, status=status, limit=limit)
    return memory_engine.list(category=category, status=status, limit=limit)


@r.post("/memories")
def create_memory_endpoint(b: MemoryCreate):
    try:
        return memory_engine.create(
            category=b.category,
            content=b.content,
            key=b.key,
            source=b.source,
            conversation_id=b.conversation_id,
            confidence=b.confidence,
        )
    except ValueError as e:
        raise HTTPException(400, str(e))


@r.get("/memories/{mid}")
def get_single_memory(mid: int):
    mem = memory_engine.get(mid)
    if not mem:
        raise HTTPException(404, f"Memory #{mid} not found.")
    return mem


@r.put("/memories/{mid}")
def update_memory_endpoint(mid: int, b: MemoryUpdate):
    try:
        updated = memory_engine.update(
            memory_id=mid,
            content=b.content,
            category=b.category,
            key=b.key,
            status=b.status,
            confidence=b.confidence,
        )
        if not updated:
            raise HTTPException(404, f"Memory #{mid} not found.")
        return updated
    except ValueError as e:
        raise HTTPException(400, str(e))


@r.delete("/memories/{mid}")
def delete_memory_endpoint(mid: int):
    success = memory_engine.delete(mid)
    if not success:
        raise HTTPException(404, f"Memory #{mid} not found.")
    return {"id": mid, "deleted": True}


@r.post("/memories/{mid}/archive")
def archive_memory_endpoint(mid: int):
    success = memory_engine.archive(mid)
    if not success:
        raise HTTPException(404, f"Memory #{mid} not found.")
    return {"id": mid, "status": "archived"}


# -------------------------------------------------------------
# TASK PLANNER & EXECUTOR ENDPOINTS
# -------------------------------------------------------------
@r.get("/tasks")
def list_tasks_endpoint(status: str | None = None, limit: int = 50):
    return task_planner.list_tasks(status=status, limit=limit)


@r.post("/tasks/plan", dependencies=[Depends(verify_local_origin)])
async def create_plan_endpoint(b: TaskPlanCreate):
    try:
        plan = await task_planner.create_plan(
            user_request=b.user_request,
            objective=b.objective,
            conversation_id=b.conversation_id,
        )
        if b.auto_execute and plan.get("status") != "awaiting_approval":
            import asyncio
            asyncio.create_task(task_executor.execute_task(plan["id"]))
        return plan
    except Exception as e:
        raise HTTPException(400, str(e))


@r.get("/tasks/{tid}")
def get_task_endpoint(tid: str):
    t = task_planner.get_task(tid)
    if not t:
        raise HTTPException(404, f"Task '{tid}' not found.")
    return t


@r.put("/tasks/{tid}", dependencies=[Depends(verify_local_origin)])
def update_task_endpoint(tid: str, b: TaskPlanUpdate):
    try:
        updated = task_planner.edit_plan(
            task_id=tid,
            title=b.title,
            objective=b.objective,
            description=b.description,
            steps=b.steps,
        )
        return updated
    except ValueError as e:
        raise HTTPException(400, str(e))


@r.post("/tasks/{tid}/execute", dependencies=[Depends(verify_local_origin)])
async def execute_task_endpoint(tid: str):
    try:
        return await task_executor.execute_task(tid)
    except Exception as e:
        raise HTTPException(400, str(e))


@r.post("/tasks/{tid}/pause", dependencies=[Depends(verify_local_origin)])
def pause_task_endpoint(tid: str):
    try:
        return task_executor.pause_task(tid)
    except Exception as e:
        raise HTTPException(400, str(e))


@r.post("/tasks/{tid}/resume", dependencies=[Depends(verify_local_origin)])
async def resume_task_endpoint(tid: str):
    try:
        return await task_executor.resume_task(tid)
    except Exception as e:
        raise HTTPException(400, str(e))


@r.post("/tasks/{tid}/cancel", dependencies=[Depends(verify_local_origin)])
def cancel_task_endpoint(tid: str):
    try:
        return task_executor.cancel_task(tid)
    except Exception as e:
        raise HTTPException(400, str(e))


@r.post("/tasks/{tid}/steps/{sid}/retry", dependencies=[Depends(verify_local_origin)])
async def retry_step_endpoint(tid: str, sid: str):
    try:
        return await task_executor.retry_step(task_id=tid, step_id=sid)
    except Exception as e:
        raise HTTPException(400, str(e))


class StepRecoverRequest(BaseModel):
    resolution: str = "resolve"  # resolve, skip, retry
    notes: str = ""


@r.post("/tasks/{tid}/steps/{sid}/recover", dependencies=[Depends(verify_local_origin)])
def recover_step_endpoint(tid: str, sid: str, b: StepRecoverRequest | None = None):
    try:
        resolution = b.resolution if b else "resolve"
        notes = b.notes if b else ""
        return task_executor.manual_recover_step(task_id=tid, step_id=sid, resolution=resolution, notes=notes)
    except Exception as e:
        raise HTTPException(400, str(e))


# -------------------------------------------------------------
# SCHEDULER ENDPOINTS
# -------------------------------------------------------------
class ScheduleCreate(BaseModel):
    task_name: str
    user_request: str
    schedule_type: str = "daily"  # once, daily, weekly, interval
    interval_seconds: int | None = None
    start_delay_seconds: int = 0


@r.get("/schedules")
def list_schedules_endpoint(enabled_only: bool = False):
    return task_scheduler.list_schedules(enabled_only=enabled_only)


@r.post("/schedules", dependencies=[Depends(verify_local_origin)])
def create_schedule_endpoint(b: ScheduleCreate):
    try:
        return task_scheduler.create_schedule(
            task_name=b.task_name,
            user_request=b.user_request,
            schedule_type=b.schedule_type,
            interval_seconds=b.interval_seconds,
            start_delay_seconds=b.start_delay_seconds,
        )
    except Exception as e:
        raise HTTPException(400, str(e))


@r.post("/schedules/{sid}/toggle", dependencies=[Depends(verify_local_origin)])
def toggle_schedule_endpoint(sid: str, enabled: bool | None = None):
    res = task_scheduler.toggle_schedule(sid, enabled=enabled)
    if not res:
        raise HTTPException(404, f"Schedule '{sid}' not found.")
    return res


@r.delete("/schedules/{sid}", dependencies=[Depends(verify_local_origin)])
def delete_schedule_endpoint(sid: str):
    success = task_scheduler.delete_schedule(sid)
    if not success:
        raise HTTPException(404, f"Schedule '{sid}' not found.")
    return {"id": sid, "deleted": True}


@r.get("/schedules/{sid}/history")
def get_schedule_history_endpoint(sid: str, limit: int = 20):
    return task_scheduler.get_schedule_history(sid, limit=limit)


# -------------------------------------------------------------
# EMERGENCY STOP ENDPOINTS
# -------------------------------------------------------------
class EmergencyStopRequest(BaseModel):
    reason: str = "User initiated emergency stop from dashboard"


@r.get("/emergency/status")
def get_emergency_stop_status():
    return get_emergency_status()


@r.post("/emergency/stop", dependencies=[Depends(verify_local_origin)])
def trigger_emergency_stop_endpoint(b: EmergencyStopRequest | None = None):
    reason = b.reason if b else "User initiated emergency stop from dashboard"
    return trigger_emergency_stop(reason=reason)


@r.post("/emergency/resume", dependencies=[Depends(verify_local_origin)])
def clear_emergency_stop_endpoint():
    return clear_emergency_stop()


# -------------------------------------------------------------
# PHASE 6, QUEUE 1: WINDOWS DESKTOP CONTROL ENDPOINTS
# -------------------------------------------------------------
from app.desktop import (
    desktop_engine,
    get_active_window,
    list_windows,
    focus_window,
    capture_screenshot,
    list_screenshots,
    get_screenshot_thumbnail,
    inspect_ui,
    mouse_click,
    mouse_scroll,
    keyboard_type,
    keyboard_press,
)
from pathlib import Path


class DesktopFocusRequest(BaseModel):
    hwnd: int | None = None
    title: str | None = None


class DesktopScreenshotRequest(BaseModel):
    target: str = "desktop"
    hwnd: int | None = None


class DesktopInspectRequest(BaseModel):
    hwnd: int | None = None
    max_depth: int = 3
    max_elements: int = 40
    filter_types: list[str] | None = None
    interactive_only: bool = False


class DesktopActionRequest(BaseModel):
    action_type: str  # "click", "scroll", "type", "press"
    params: dict = Field(default_factory=dict)


@r.get("/desktop/status")
def get_desktop_status_endpoint():
    return desktop_engine.get_status()


@r.get("/desktop/windows")
def get_desktop_windows_endpoint(limit: int = 25, only_visible: bool = True):
    return list_windows(limit=limit, only_visible=only_visible)


@r.post("/desktop/windows/focus", dependencies=[Depends(verify_local_origin)])
def focus_desktop_window_endpoint(b: DesktopFocusRequest):
    res = focus_window(hwnd=b.hwnd, title=b.title)
    desktop_engine.record_action("window.focus", b.dict(), res.get("success", False), res.get("error"))
    if not res.get("success"):
        raise HTTPException(400, res.get("error", "Failed to focus window."))
    return res


@r.post("/desktop/screenshot", dependencies=[Depends(verify_local_origin)])
def capture_desktop_screenshot_endpoint(b: DesktopScreenshotRequest | None = None):
    target = b.target if b else "desktop"
    hwnd = b.hwnd if b else None
    res = capture_screenshot(target=target, hwnd=hwnd)
    desktop_engine.record_action("screen.capture", {"target": target, "hwnd": hwnd}, res.get("success", False), res.get("error"))
    if not res.get("success"):
        raise HTTPException(400, res.get("error", "Failed to capture screenshot."))
    return res


@r.get("/desktop/screenshots")
def list_desktop_screenshots_endpoint(limit: int = 20):
    return list_screenshots(limit=limit)


@r.get("/desktop/screenshot/view")
def view_desktop_screenshot_endpoint(path: str):
    """Serve local screenshot securely, validating path is within Downloads/LAPTOP_AI/Screenshots."""
    file_path = Path(path).resolve()
    allowed_dir = (Path.home() / "Downloads" / "LAPTOP_AI" / "Screenshots").resolve()
    if not str(file_path).startswith(str(allowed_dir)):
        raise HTTPException(403, "Access denied: Image path outside authorized Screenshots folder.")
    if not file_path.is_file():
        raise HTTPException(404, "Screenshot file not found.")
    return FileResponse(str(file_path), media_type="image/png")


@r.post("/desktop/inspect", dependencies=[Depends(verify_local_origin)])
def inspect_desktop_ui_endpoint(b: DesktopInspectRequest | None = None):
    req = b or DesktopInspectRequest()
    res = inspect_ui(
        hwnd=req.hwnd,
        max_depth=req.max_depth,
        max_elements=req.max_elements,
        filter_types=req.filter_types,
        interactive_only=req.interactive_only,
    )
    desktop_engine.record_action("ui.inspect", req.dict(), res.get("success", False), res.get("error"))
    return res


@r.post("/desktop/action", dependencies=[Depends(verify_local_origin)])
def execute_desktop_action_endpoint(b: DesktopActionRequest):
    a_type = b.action_type.lower().strip()
    params = b.params
    res = {"success": False, "error": f"Unknown action type: {a_type}"}

    if a_type == "click":
        res = mouse_click(
            element_query=params.get("element_query"),
            control_type=params.get("control_type"),
            x=params.get("x"),
            y=params.get("y"),
            button=params.get("button", "left"),
            clicks=params.get("clicks", 1),
        )
    elif a_type == "scroll":
        res = mouse_scroll(
            clicks=params.get("clicks", 3),
            direction=params.get("direction", "down"),
            x=params.get("x"),
            y=params.get("y"),
        )
    elif a_type == "type":
        text = params.get("text", "")
        press_enter = params.get("press_enter", False)
        res = keyboard_type(text=text, press_enter=press_enter)
    elif a_type in ("press", "key", "hotkey"):
        key = params.get("key")
        keys = params.get("keys")
        modifiers = params.get("modifiers")
        res = keyboard_press(key=key, keys=keys, modifiers=modifiers)
    elif a_type == "launch":
        app_name = params.get("app") or params.get("name") or params.get("command") or ""
        from app.tools.native import launch_app
        try:
            res = launch_app(app_name=app_name)
        except Exception as e:
            res = {"success": False, "error": str(e)}

    desktop_engine.record_action(f"action.{a_type}", params, res.get("success", False), res.get("error"))
    if not res.get("success"):
        raise HTTPException(400, res.get("error", "Action failed."))
    return res


@r.get("/desktop/history")
def get_desktop_history_endpoint(limit: int = 30):
    return desktop_engine.get_action_history(limit=limit)


# =====================================================================
# VISUAL DESKTOP INTELLIGENCE ENDPOINTS (QUEUE 2)
# =====================================================================

class VisionAnalyzeReq(BaseModel):
    target: str = "desktop"
    prompt: Optional[str] = None
    hwnd: Optional[int] = None
    use_multimodal: bool = True


class VisionOcrReq(BaseModel):
    target: str = "desktop"
    hwnd: Optional[int] = None


class VisionFindReq(BaseModel):
    query: str
    target: str = "desktop"
    hwnd: Optional[int] = None


class VisionCompareReq(BaseModel):
    image_path_1: str
    image_path_2: str


class VisionCleanupReq(BaseModel):
    max_age_hours: int = 24
    keep_latest: int = 20


@r.post("/vision/analyze", dependencies=[Depends(verify_local_origin)])
async def vision_analyze_endpoint(req: VisionAnalyzeReq):
    from app.vision import vision_engine
    try:
        res = await vision_engine.analyze_screen(
            target=req.target,
            prompt=req.prompt,
            hwnd=req.hwnd,
            use_multimodal=req.use_multimodal,
        )
        return res.model_dump()
    except Exception as e:
        logger.error("Vision analyze endpoint failed: %s", e)
        raise HTTPException(500, f"Vision analysis failed: {str(e)}")


@r.post("/vision/ocr", dependencies=[Depends(verify_local_origin)])
def vision_ocr_endpoint(req: Optional[VisionOcrReq] = None):
    from app.vision import vision_engine
    target = req.target if req else "desktop"
    hwnd = req.hwnd if req else None
    try:
        res = vision_engine.extract_text(target=target, hwnd=hwnd)
        return res.model_dump()
    except Exception as e:
        logger.error("Vision OCR endpoint failed: %s", e)
        raise HTTPException(500, f"Vision OCR failed: {str(e)}")


@r.post("/vision/find", dependencies=[Depends(verify_local_origin)])
def vision_find_endpoint(req: VisionFindReq):
    from app.vision import vision_engine
    try:
        res = vision_engine.find_element(query=req.query, target=req.target, hwnd=req.hwnd)
        return res.model_dump()
    except Exception as e:
        logger.error("Vision find endpoint failed: %s", e)
        raise HTTPException(500, f"Visual grounding failed: {str(e)}")


@r.post("/vision/compare", dependencies=[Depends(verify_local_origin)])
def vision_compare_endpoint(req: VisionCompareReq):
    from app.vision import vision_engine
    try:
        res = vision_engine.compare_screens(image_path_1=req.image_path_1, image_path_2=req.image_path_2)
        return res.model_dump()
    except Exception as e:
        logger.error("Vision compare endpoint failed: %s", e)
        raise HTTPException(500, f"Screen comparison failed: {str(e)}")


@r.get("/vision/history")
def vision_history_endpoint(limit: int = 20):
    from app.vision import vision_engine
    return vision_engine.get_history(limit=limit)


@r.post("/vision/history/clear", dependencies=[Depends(verify_local_origin)])
def vision_clear_history_endpoint():
    from app.vision import vision_engine
    vision_engine.clear_history()
    return {"success": True, "message": "Visual analysis history cleared."}


@r.post("/vision/cleanup", dependencies=[Depends(verify_local_origin)])
def vision_cleanup_endpoint(req: VisionCleanupReq):
    from app.vision import cleanup_old_screenshots
    deleted = cleanup_old_screenshots(max_age_hours=req.max_age_hours, keep_latest=req.keep_latest)
    return {"success": True, "deleted_count": deleted}


# -------------------------------------------------------------
# PHASE 6 QUEUE 3: ADVANCED FILE INTELLIGENCE ENDPOINTS
# -------------------------------------------------------------

class FileExtractReq(BaseModel):
    path: str

class FileSummarizeReq(BaseModel):
    path: str
    max_sentences: int = 5

class FileAskReq(BaseModel):
    path: str
    question: str

class FileCompareReq(BaseModel):
    file_a: str
    file_b: str

class FileIndexRefreshReq(BaseModel):
    path: str
    recursive: bool = True
    max_files: int = 100

class FileSpreadsheetAnalyzeReq(BaseModel):
    path: str
    sheet_name: Optional[str] = None

class FileSpreadsheetQueryReq(BaseModel):
    path: str
    filter_col: Optional[str] = None
    filter_val: Optional[str] = None
    sort_by: Optional[str] = None
    descending: bool = False
    sheet_name: Optional[str] = None
    limit: int = 50

class FileDuplicatesReq(BaseModel):
    folder_path: str
    max_files: int = 300

class FileOrgPreviewReq(BaseModel):
    folder_path: str

class FileOrgExecuteReq(BaseModel):
    action_items: List[Dict[str, Any]]
    quarantine_root: Optional[str] = None

class FileOrgRollbackReq(BaseModel):
    rollback_token: str


@r.post("/files/extract", dependencies=[Depends(verify_local_origin)])
def files_extract_endpoint(req: FileExtractReq):
    from app.files.engine import engine
    try:
        doc = engine.extract_document(req.path)
        return doc.model_dump()
    except Exception as e:
        logger.error("File extraction failed: %s", e)
        raise HTTPException(400, f"Document extraction failed: {str(e)}")


@r.post("/files/summarize", dependencies=[Depends(verify_local_origin)])
def files_summarize_endpoint(req: FileSummarizeReq):
    from app.files.engine import engine
    try:
        return engine.summarize_document(req.path, max_sentences=req.max_sentences)
    except Exception as e:
        logger.error("File summarization failed: %s", e)
        raise HTTPException(400, f"Document summarization failed: {str(e)}")


@r.post("/files/ask", dependencies=[Depends(verify_local_origin)])
def files_ask_endpoint(req: FileAskReq):
    from app.files.engine import engine
    try:
        res = engine.ask_document(req.path, req.question)
        return res.model_dump()
    except Exception as e:
        logger.error("File ask failed: %s", e)
        raise HTTPException(400, f"Document Q&A failed: {str(e)}")


@r.post("/files/compare", dependencies=[Depends(verify_local_origin)])
def files_compare_endpoint(req: FileCompareReq):
    from app.files.engine import engine
    try:
        res = engine.compare_documents(req.file_a, req.file_b)
        return res.model_dump()
    except Exception as e:
        logger.error("File comparison failed: %s", e)
        raise HTTPException(400, f"Document comparison failed: {str(e)}")


@r.get("/files/search")
def files_search_endpoint(query: str, limit: int = 10, format_filter: Optional[str] = None):
    from app.files.engine import engine
    try:
        res = engine.search_index(query, limit=limit, format_filter=format_filter)
        return res.model_dump()
    except Exception as e:
        logger.error("File search failed: %s", e)
        raise HTTPException(400, f"Document search failed: {str(e)}")


@r.get("/files/index/status")
def files_index_status_endpoint():
    from app.files.engine import engine
    return engine.get_index_status().model_dump()


@r.post("/files/index/refresh", dependencies=[Depends(verify_local_origin)])
def files_index_refresh_endpoint(req: FileIndexRefreshReq):
    from app.files.engine import engine
    try:
        return engine.refresh_index(req.path, recursive=req.recursive, max_files=req.max_files)
    except Exception as e:
        logger.error("File index refresh failed: %s", e)
        raise HTTPException(400, f"Index refresh failed: {str(e)}")


@r.post("/files/index/clear", dependencies=[Depends(verify_local_origin)])
def files_index_clear_endpoint():
    from app.files.engine import engine
    return engine.clear_index()


@r.post("/files/spreadsheet/analyze", dependencies=[Depends(verify_local_origin)])
def files_spreadsheet_analyze_endpoint(req: FileSpreadsheetAnalyzeReq):
    from app.files.engine import engine
    try:
        return engine.profile_spreadsheet(req.path, sheet_name=req.sheet_name).model_dump()
    except Exception as e:
        logger.error("Spreadsheet analysis failed: %s", e)
        raise HTTPException(400, f"Spreadsheet analysis failed: {str(e)}")


@r.post("/files/spreadsheet/query", dependencies=[Depends(verify_local_origin)])
def files_spreadsheet_query_endpoint(req: FileSpreadsheetQueryReq):
    from app.files.engine import engine
    try:
        return engine.query_spreadsheet(
            req.path,
            filter_col=req.filter_col,
            filter_val=req.filter_val,
            sort_by=req.sort_by,
            descending=req.descending,
            sheet_name=req.sheet_name,
            limit=req.limit,
        )
    except Exception as e:
        logger.error("Spreadsheet query failed: %s", e)
        raise HTTPException(400, f"Spreadsheet query failed: {str(e)}")


@r.post("/files/duplicates", dependencies=[Depends(verify_local_origin)])
def files_duplicates_endpoint(req: FileDuplicatesReq):
    from app.files.engine import engine
    try:
        return engine.find_duplicates(req.folder_path, max_files=req.max_files)
    except Exception as e:
        logger.error("Duplicate search failed: %s", e)
        raise HTTPException(400, f"Duplicate search failed: {str(e)}")


@r.post("/files/organize/preview", dependencies=[Depends(verify_local_origin)])
def files_organize_preview_endpoint(req: FileOrgPreviewReq):
    from app.files.engine import engine
    try:
        return engine.preview_organization(req.folder_path)
    except Exception as e:
        logger.error("File organization preview failed: %s", e)
        raise HTTPException(400, f"Organization preview failed: {str(e)}")


@r.post("/files/organize/execute", dependencies=[Depends(verify_local_origin)])
def files_organize_execute_endpoint(req: FileOrgExecuteReq):
    from app.files.engine import engine
    try:
        return engine.execute_organization(req.action_items, quarantine_root=req.quarantine_root)
    except Exception as e:
        logger.error("File organization execution failed: %s", e)
        raise HTTPException(400, f"Organization execution failed: {str(e)}")


@r.post("/files/organize/rollback", dependencies=[Depends(verify_local_origin)])
def files_organize_rollback_endpoint(req: FileOrgRollbackReq):
    from app.files.engine import engine
    try:
        return engine.rollback_organization(req.rollback_token)
    except Exception as e:
        logger.error("File organization rollback failed: %s", e)
        raise HTTPException(400, f"Organization rollback failed: {str(e)}")


# ---------------------------------------------------------
# Phase 6 Queue 4: Proactive Personal Assistance Endpoints
# ---------------------------------------------------------

class ContextQueryReq(BaseModel):
    query: str


class TaskPrioritizeReq(BaseModel):
    priority: str
    reason: str


class MonitorToggleReq(BaseModel):
    enabled: Optional[bool] = None


@r.get("/assistant/profile")
def assistant_profile_get():
    from app.assistant import assistant_engine
    try:
        return assistant_engine.profile_mgr.get_full_profile().model_dump()
    except Exception as e:
        logger.error("Failed to fetch profile: %s", e)
        raise HTTPException(500, str(e))


@r.post("/assistant/profile")
def assistant_profile_update(req: dict):
    from app.assistant import assistant_engine, ProfileItem
    from app.assistant.schemas import ProfileUpdateReq
    try:
        update_req = ProfileUpdateReq(
            key=req.get("key", ""),
            value=req.get("value"),
            category=req.get("category", "preferences"),
            is_confirmed=req.get("is_confirmed", True),
            confidence=float(req.get("confidence", 1.0)),
            source=req.get("source", "user_explicit"),
        )
        return assistant_engine.profile_mgr.update_profile_item(update_req).model_dump()
    except ValueError as e:
        raise HTTPException(400, str(e))
    except Exception as e:
        logger.error("Failed to update profile: %s", e)
        raise HTTPException(500, str(e))


@r.get("/assistant/briefing")
def assistant_briefing_get():
    from app.assistant import assistant_engine
    try:
        return assistant_engine.briefing_gen.generate_briefing().model_dump()
    except Exception as e:
        logger.error("Failed to generate briefing: %s", e)
        raise HTTPException(500, str(e))


@r.get("/assistant/briefing/markdown")
def assistant_briefing_markdown():
    from app.assistant import assistant_engine
    try:
        return {"markdown": assistant_engine.briefing_gen.to_markdown()}
    except Exception as e:
        logger.error("Failed to generate markdown briefing: %s", e)
        raise HTTPException(500, str(e))


@r.get("/assistant/reminders")
def assistant_reminders_list(status: Optional[str] = None, limit: int = 50):
    from app.assistant import assistant_engine
    try:
        return [r.model_dump() for r in assistant_engine.reminder_mgr.list_reminders(status=status, limit=limit)]
    except Exception as e:
        logger.error("Failed to list reminders: %s", e)
        raise HTTPException(500, str(e))


@r.post("/assistant/reminders")
def assistant_reminders_create(req: dict):
    from app.assistant import assistant_engine
    from app.assistant.schemas import ReminderCreate
    try:
        create_req = ReminderCreate(**req)
        return assistant_engine.reminder_mgr.create_reminder(create_req).model_dump()
    except Exception as e:
        logger.error("Failed to create reminder: %s", e)
        raise HTTPException(400, str(e))


@r.post("/assistant/reminders/{reminder_id}/snooze")
def assistant_reminders_snooze(reminder_id: str, req: dict = None):
    from app.assistant import assistant_engine
    try:
        req = req or {}
        snooze_minutes = int(req.get("snooze_minutes", 15))
        snooze_until = req.get("snooze_until")
        item = assistant_engine.reminder_mgr.snooze_reminder(reminder_id, snooze_minutes=snooze_minutes, snooze_until=snooze_until)
        if not item:
            raise HTTPException(404, "Reminder not found")
        return item.model_dump()
    except HTTPException:
        raise
    except Exception as e:
        logger.error("Failed to snooze reminder: %s", e)
        raise HTTPException(500, str(e))


@r.post("/assistant/reminders/{reminder_id}/dismiss")
def assistant_reminders_dismiss(reminder_id: str):
    from app.assistant import assistant_engine
    try:
        success = assistant_engine.reminder_mgr.dismiss_reminder(reminder_id)
        if not success:
            raise HTTPException(404, "Reminder not found")
        return {"status": "dismissed", "reminder_id": reminder_id}
    except HTTPException:
        raise
    except Exception as e:
        logger.error("Failed to dismiss reminder: %s", e)
        raise HTTPException(500, str(e))


@r.get("/assistant/monitors")
def assistant_monitors_list(enabled_only: bool = False):
    from app.assistant import assistant_engine
    try:
        return [m.model_dump() for m in assistant_engine.monitor_mgr.list_monitors(enabled_only=enabled_only)]
    except Exception as e:
        logger.error("Failed to list monitors: %s", e)
        raise HTTPException(500, str(e))


@r.post("/assistant/monitors")
def assistant_monitors_create(req: dict):
    from app.assistant import assistant_engine
    from app.assistant.schemas import MonitorCreate
    try:
        create_req = MonitorCreate(**req)
        return assistant_engine.monitor_mgr.create_monitor(create_req).model_dump()
    except Exception as e:
        logger.error("Failed to create monitor: %s", e)
        raise HTTPException(400, str(e))


@r.post("/assistant/monitors/{monitor_id}/toggle")
def assistant_monitors_toggle(monitor_id: str, req: MonitorToggleReq = None):
    from app.assistant import assistant_engine
    try:
        enabled = req.enabled if req else None
        item = assistant_engine.monitor_mgr.toggle_monitor(monitor_id, enabled=enabled)
        if not item:
            raise HTTPException(404, "Monitor not found")
        return item.model_dump()
    except HTTPException:
        raise
    except Exception as e:
        logger.error("Failed to toggle monitor: %s", e)
        raise HTTPException(500, str(e))


@r.delete("/assistant/monitors/{monitor_id}")
def assistant_monitors_delete(monitor_id: str):
    from app.assistant import assistant_engine
    try:
        deleted = assistant_engine.monitor_mgr.delete_monitor(monitor_id)
        if not deleted:
            raise HTTPException(404, "Monitor not found")
        return {"status": "deleted", "monitor_id": monitor_id}
    except HTTPException:
        raise
    except Exception as e:
        logger.error("Failed to delete monitor: %s", e)
        raise HTTPException(500, str(e))


@r.get("/assistant/notifications")
def assistant_notifications_list(unread_only: bool = False, limit: int = 50):
    from app.assistant import assistant_engine
    try:
        return [n.model_dump() for n in assistant_engine.notification_mgr.list_notifications(unread_only=unread_only, limit=limit)]
    except Exception as e:
        logger.error("Failed to list notifications: %s", e)
        raise HTTPException(500, str(e))


@r.post("/assistant/notifications/{notification_id}/read")
def assistant_notifications_mark_read(notification_id: str):
    from app.assistant import assistant_engine
    try:
        success = assistant_engine.notification_mgr.mark_read(notification_id)
        if not success:
            raise HTTPException(404, "Notification not found")
        return {"status": "read", "notification_id": notification_id}
    except HTTPException:
        raise
    except Exception as e:
        logger.error("Failed to mark notification read: %s", e)
        raise HTTPException(500, str(e))


@r.post("/assistant/notifications/{notification_id}/dismiss")
def assistant_notifications_dismiss(notification_id: str):
    from app.assistant import assistant_engine
    try:
        success = assistant_engine.notification_mgr.dismiss_notification(notification_id)
        if not success:
            raise HTTPException(404, "Notification not found")
        return {"status": "dismissed", "notification_id": notification_id}
    except HTTPException:
        raise
    except Exception as e:
        logger.error("Failed to dismiss notification: %s", e)
        raise HTTPException(500, str(e))


@r.post("/assistant/tasks/natural")
def assistant_tasks_create_natural(req: dict):
    from app.assistant import assistant_engine
    from app.assistant.schemas import TaskNaturalCreate
    try:
        create_req = TaskNaturalCreate(**req)
        return assistant_engine.task_intel.create_natural_task(create_req)
    except Exception as e:
        logger.error("Failed to create natural task: %s", e)
        raise HTTPException(400, str(e))


@r.post("/assistant/tasks/{task_id}/prioritize")
def assistant_tasks_prioritize(task_id: str, req: TaskPrioritizeReq):
    from app.assistant import assistant_engine
    try:
        result = assistant_engine.task_intel.prioritize_task(task_id, req.priority, req.reason)
        if not result:
            raise HTTPException(404, "Task not found")
        return result
    except HTTPException:
        raise
    except Exception as e:
        logger.error("Failed to prioritize task: %s", e)
        raise HTTPException(500, str(e))


@r.get("/assistant/plan/daily")
def assistant_plan_daily():
    from app.assistant import assistant_engine
    try:
        return assistant_engine.task_intel.generate_daily_plan()
    except Exception as e:
        logger.error("Failed to generate daily plan: %s", e)
        raise HTTPException(500, str(e))


@r.get("/assistant/plan/weekly")
def assistant_plan_weekly():
    from app.assistant import assistant_engine
    try:
        return assistant_engine.task_intel.generate_weekly_plan()
    except Exception as e:
        logger.error("Failed to generate weekly plan: %s", e)
        raise HTTPException(500, str(e))


@r.post("/assistant/context-query")
def assistant_context_query(req: ContextQueryReq):
    from app.assistant import assistant_engine
    try:
        return assistant_engine.answer_context_query(req.query)
    except Exception as e:
        logger.error("Failed to answer context query: %s", e)
        raise HTTPException(500, str(e))


@r.post("/stt")
async def speech_to_text_endpoint(request: Request):
    """
    High-fidelity Speech-to-Text transcription powered by Groq Whisper (whisper-large-v3-turbo).
    Accepts either JSON payload with audio_base64 or multipart/form-data audio file.
    Supports English ('en') and Tamil ('ta').
    """
    import base64
    import httpx
    from app.core.credential_manager import CredentialManager

    content_type = request.headers.get("content-type", "").lower()
    audio_bytes = b""
    filename = "audio.webm"
    target_lang = None

    if "multipart/form-data" in content_type:
        form = await request.form()
        target_lang = form.get("language")
        file_obj = form.get("file")
        if file_obj and hasattr(file_obj, "read"):
            audio_bytes = await file_obj.read()
            filename = getattr(file_obj, "filename", "audio.webm") or "audio.webm"
        elif file_obj and isinstance(file_obj, bytes):
            audio_bytes = file_obj
    else:
        try:
            body = await request.json()
            target_lang = body.get("language")
            b64_data = body.get("audio_base64") or body.get("audio") or ""
            if "," in b64_data:
                b64_data = b64_data.split(",", 1)[1]
            if b64_data:
                audio_bytes = base64.b64decode(b64_data)
            mime = body.get("mime_type", "audio/webm")
            ext = "webm" if "webm" in mime else ("wav" if "wav" in mime else ("ogg" if "ogg" in mime else "mp3"))
            filename = f"audio.{ext}"
        except Exception as e:
            logger.warning("Failed to parse STT JSON payload: %s", e)

    if not audio_bytes or len(audio_bytes) < 64:
        raise HTTPException(400, "Audio data is empty or too short for transcription.")

    # Retrieve active Groq credential
    cred = CredentialManager.get_eligible_credential("groq")
    groq_key = cred[1] if cred else settings.groq_api_key

    if not groq_key:
        raise HTTPException(503, "Groq Whisper STT is unavailable: No valid GROQ_API_KEY configured.")

    url = "https://api.groq.com/openai/v1/audio/transcriptions"
    headers = {"Authorization": f"Bearer {groq_key}"}
    files = {"file": (filename, audio_bytes, "application/octet-stream")}
    data = {
        "model": "whisper-large-v3-turbo",
        "response_format": "json",
    }
    if target_lang in ("ta", "ta-IN", "ta-LK", "tamil"):
        data["language"] = "ta"
    elif target_lang in ("en", "en-US", "en-GB", "en-IN", "english"):
        data["language"] = "en"

    try:
        async with httpx.AsyncClient(timeout=25.0) as client:
            resp = await client.post(url, headers=headers, files=files, data=data)
            if resp.status_code == 200:
                result = resp.json()
                text = (result.get("text") or "").strip()
                # Record success for credential health
                if cred and cred[0]:
                    CredentialManager.record_success(cred[0], model="whisper-large-v3-turbo")
                return {"text": text, "provider": "groq", "model": "whisper-large-v3-turbo"}
            else:
                logger.warning("Groq Whisper error %d: %s", resp.status_code, resp.text)
                raise HTTPException(resp.status_code, f"Groq Whisper STT failed: {resp.text}")
    except httpx.TimeoutException:
        raise HTTPException(504, "Groq Whisper STT request timed out.")
    except Exception as e:
        logger.error("STT transcription error: %s", e)
        raise HTTPException(500, f"STT transcription failed: {str(e)}")






