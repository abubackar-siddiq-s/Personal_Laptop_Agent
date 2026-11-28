"""
LAPTOP AI — MULTI-KEY PROVIDER CREDENTIAL MANAGER
Provides Windows DPAPI-encrypted credential persistence, intelligent automatic rotation,
health telemetry, and provider rate-limit / error classification for Google Gemini, Groq, and OpenRouter.
"""
from __future__ import annotations
import asyncio
import base64
import ctypes
from ctypes import wintypes
from datetime import datetime, timezone, timedelta
import hashlib
import json
import logging
import os
import re
import sys
import time
import uuid
from typing import Optional, List, Dict, Any, Tuple

import httpx

from app.core.db import conn
from app.core.config import settings, BASE
from app.core.security import audit, sanitize_sensitive_strings

logger = logging.getLogger("laptop_ai.credential_manager")

SUPPORTED_PROVIDERS = ("gemini", "groq", "openrouter", "deepseek")
APPLICATION_ENTROPY = b"LAPTOP_AI_DPAPI_ENTROPY_V1"


class DPAPIError(RuntimeError):
    """Raised when Windows DPAPI encryption or decryption fails."""
    pass


# -------------------------------------------------------------
# WINDOWS DPAPI BINDINGS (CryptProtectData / CryptUnprotectData)
# -------------------------------------------------------------
class DATA_BLOB(ctypes.Structure):
    _fields_ = [
        ("cbData", wintypes.DWORD),
        ("pbData", ctypes.POINTER(ctypes.c_char)),
    ]


_CRYPT_PROTECT = None
_CRYPT_UNPROTECT = None
_LOCAL_FREE = None

if sys.platform == "win32":
    try:
        _crypt32 = ctypes.windll.crypt32
        _kernel32 = ctypes.windll.kernel32

        _CRYPT_PROTECT = _crypt32.CryptProtectData
        _CRYPT_PROTECT.argtypes = [
            ctypes.POINTER(DATA_BLOB),          # pDataIn
            wintypes.LPCWSTR,                   # szDataDescr
            ctypes.POINTER(DATA_BLOB),          # pOptionalEntropy
            ctypes.c_void_p,                    # pvReserved
            ctypes.c_void_p,                    # pPromptStruct
            wintypes.DWORD,                     # dwFlags
            ctypes.POINTER(DATA_BLOB),          # pDataOut
        ]
        _CRYPT_PROTECT.restype = wintypes.BOOL

        _CRYPT_UNPROTECT = _crypt32.CryptUnprotectData
        _CRYPT_UNPROTECT.argtypes = [
            ctypes.POINTER(DATA_BLOB),          # pDataIn
            ctypes.POINTER(wintypes.LPWSTR),    # ppszDataDescr
            ctypes.POINTER(DATA_BLOB),          # pOptionalEntropy
            ctypes.c_void_p,                    # pvReserved
            ctypes.c_void_p,                    # pPromptStruct
            wintypes.DWORD,                     # dwFlags
            ctypes.POINTER(DATA_BLOB),          # pDataOut
        ]
        _CRYPT_UNPROTECT.restype = wintypes.BOOL

        _LOCAL_FREE = _kernel32.LocalFree
        _LOCAL_FREE.argtypes = [wintypes.HLOCAL]
    except Exception as e:
        logger.error("Failed to initialize Windows DPAPI functions: %s", e)


def encrypt_secret(plaintext: str, entropy: bytes = APPLICATION_ENTROPY) -> str:
    """
    Encrypt plaintext using Windows DPAPI under the CurrentUser security scope.
    Returns base64-encoded ciphertext.
    Never stores encryption keys alongside the ciphertext.
    """
    if sys.platform != "win32" or not _CRYPT_PROTECT or not _LOCAL_FREE:
        raise DPAPIError("Windows DPAPI is not available on this platform. Plaintext fallback is strictly prohibited.")

    if not plaintext:
        raise ValueError("Cannot encrypt empty secret.")

    b_data = plaintext.encode("utf-8")
    in_blob = DATA_BLOB(len(b_data), ctypes.cast(ctypes.c_char_p(b_data), ctypes.POINTER(ctypes.c_char)))
    ent_blob = DATA_BLOB(len(entropy), ctypes.cast(ctypes.c_char_p(entropy), ctypes.POINTER(ctypes.c_char)))
    out_blob = DATA_BLOB()

    # dwFlags = 0x01 (CRYPTPROTECT_UI_FORBIDDEN)
    success = _CRYPT_PROTECT(
        ctypes.byref(in_blob),
        "LAPTOP_AI_CREDENTIAL",
        ctypes.byref(ent_blob),
        None,
        None,
        0x01,
        ctypes.byref(out_blob),
    )
    if not success:
        err_code = ctypes.GetLastError()
        raise DPAPIError(f"Windows DPAPI encryption failed (WinError {err_code}).")

    try:
        ciphertext_bytes = ctypes.string_at(out_blob.pbData, out_blob.cbData)
        return base64.b64encode(ciphertext_bytes).decode("ascii")
    finally:
        _LOCAL_FREE(out_blob.pbData)


def decrypt_secret(ciphertext_b64: str, entropy: bytes = APPLICATION_ENTROPY) -> str:
    """
    Decrypt base64-encoded ciphertext using Windows DPAPI under CurrentUser security scope.
    """
    if sys.platform != "win32" or not _CRYPT_UNPROTECT or not _LOCAL_FREE:
        raise DPAPIError("Windows DPAPI is not available on this platform.")

    if not ciphertext_b64:
        raise ValueError("Cannot decrypt empty ciphertext.")

    try:
        cipher_bytes = base64.b64decode(ciphertext_b64.encode("ascii"))
    except Exception as e:
        raise DPAPIError(f"Malformed ciphertext encoding: {e}")

    in_blob = DATA_BLOB(len(cipher_bytes), ctypes.cast(ctypes.c_char_p(cipher_bytes), ctypes.POINTER(ctypes.c_char)))
    ent_blob = DATA_BLOB(len(entropy), ctypes.cast(ctypes.c_char_p(entropy), ctypes.POINTER(ctypes.c_char)))
    out_blob = DATA_BLOB()

    success = _CRYPT_UNPROTECT(
        ctypes.byref(in_blob),
        None,
        ctypes.byref(ent_blob),
        None,
        None,
        0x01,
        ctypes.byref(out_blob),
    )
    if not success:
        err_code = ctypes.GetLastError()
        raise DPAPIError(f"Windows DPAPI decryption failed (WinError {err_code}). Check user context or data integrity.")

    try:
        plaintext_bytes = ctypes.string_at(out_blob.pbData, out_blob.cbData)
        return plaintext_bytes.decode("utf-8")
    finally:
        _LOCAL_FREE(out_blob.pbData)


# -------------------------------------------------------------
# CREDENTIAL MASKING & FINGERPRINTING
# -------------------------------------------------------------
def compute_fingerprint(api_key: str) -> str:
    """Compute deterministic SHA-256 fingerprint for duplicate detection without storing plaintext."""
    clean = api_key.strip()
    return hashlib.sha256(clean.encode("utf-8")).hexdigest()


def mask_api_key(api_key: str) -> str:
    """
    Format a safe masked identifier such as 'gsk_••••abcd' or 'AIza••••1234'.
    Never reveals the complete secret.
    """
    key = api_key.strip()
    if not key:
        return ""
    if len(key) <= 8:
        return "••••" + key[-2:]

    prefix = ""
    for p in ("gsk_", "sk-or-v1-", "sk-or-", "sk-", "AIza"):
        if key.startswith(p):
            prefix = p
            break

    suffix = key[-4:]
    return f"{prefix}••••{suffix}"


def utc_now_iso() -> str:
    return datetime.now(timezone.utc).isoformat()


# -------------------------------------------------------------
# MULTI-KEY ENVIRONMENT VARIABLE PARSER & DETECTOR
# -------------------------------------------------------------
def parse_env_key(key_name: str, value: str) -> dict | None:
    """
    Parse an environment variable key and value into a structured provider credential candidate.
    Supports multi-key slot naming conventions and user typo tolerance:
    - Gemini: gemini_primary, gemin_primary, gemini_backup, gemini_dackup, gemini_extra, gemini_extra_2, GEMINI_API_KEY
    - Groq: groq_primary, groq_backup, groq_extra, groq_extra_2, GROQ_API_KEY
    - OpenRouter: openrouter_primary, openrouter_backup, openrouter_extra, OPENROUTER_API_KEY
    """
    k = key_name.lower().strip()
    val = value.strip("'\" \t\r\n")
    if not val or len(val) < 8:
        return None

    # Exclude non-key configuration variables
    if any(k.endswith(suffix) for suffix in ("_quota_scope", "_model", "_provider", "_url", "_path", "_host", "_port")):
        return None

    provider = None
    if k.startswith(("gemin", "google")):
        provider = "gemini"
    elif k.startswith("groq"):
        provider = "groq"
    elif k.startswith(("openrouter", "open_router")):
        provider = "openrouter"
    elif k.startswith("deepseek"):
        provider = "deepseek"
    else:
        return None

    num_match = re.search(r"\d+", k)
    num = int(num_match.group(0)) if num_match else None

    # Priority ranking: lower number = higher priority
    # Primary: 1
    # Standard (.env base API key): 2
    # Backup: 10 + num (e.g. backup = 10, backup_2 = 12)
    # Extra / Spare: 20 + num (e.g. extra = 21, extra_2 = 22)
    if "primary" in k:
        role = "Primary"
        priority = 1
        is_primary = True
    elif "backup" in k or "dackup" in k or "secondary" in k:
        role = f"Backup {num}" if num else "Backup"
        priority = 10 + (num if num else 0)
        is_primary = False
    elif "extra" in k or "spare" in k or "tertiary" in k:
        role = f"Extra {num}" if num else "Extra"
        priority = 20 + (num if num else 1)
        is_primary = False
    elif num is not None:
        if num == 1:
            role = "Primary"
            priority = 1
            is_primary = True
        else:
            role = f"Slot {num}"
            priority = 10 + num
            is_primary = False
    elif k.endswith("_api_key") or k.endswith("_key") or k == provider:
        role = "Standard Primary"
        priority = 1
        is_primary = True
    else:
        role = "Extra"
        priority = 30
        is_primary = False

    display_name = f"{provider.capitalize()} {role} (Env: {key_name})"
    return {
        "provider": provider,
        "raw_key_name": key_name,
        "display_name": display_name,
        "priority": priority,
        "is_primary": is_primary,
        "api_key": val,
        "fingerprint": compute_fingerprint(val),
    }


def find_env_credentials(provider: str | None = None) -> list[dict]:
    """
    Scan .env file, os.environ, and settings attributes for all multi-key credential slots.
    Deduplicates identical keys (by provider & fingerprint) while retaining highest priority.
    Returns sorted by is_primary DESC, priority ASC.
    """
    raw_env_items: dict[str, str] = {}

    # 1. Read from backend/.env directly via python-dotenv if available
    try:
        import dotenv
        env_file_path = BASE / ".env"
        if env_file_path.exists():
            dotenv_dict = dotenv.dotenv_values(env_file_path)
            for k, v in dotenv_dict.items():
                if k and v:
                    raw_env_items[k.strip().lower()] = str(v)
    except Exception as e:
        logger.debug("Failed reading .env file via dotenv: %s", e)

    # 2. Read from system / process environment
    for k, v in os.environ.items():
        if k and v:
            raw_env_items[k.strip().lower()] = str(v)

    # 3. Read from Settings fields (runtime settings / patches take highest precedence)
    settings_dict = settings.model_dump() if hasattr(settings, "model_dump") else settings.__dict__
    for k, v in settings_dict.items():
        k_lower = k.strip().lower()
        if isinstance(v, str):
            clean_v = v.strip("'\" \t\r\n")
            if clean_v:
                raw_env_items[k_lower] = clean_v

    # Parse and filter
    candidates: list[dict] = []
    target_prov = provider.lower().strip() if provider else None
    for k, v in raw_env_items.items():
        parsed = parse_env_key(k, v)
        if parsed:
            if target_prov is None or parsed["provider"] == target_prov:
                candidates.append(parsed)

    # Deduplicate by (provider, fingerprint), keeping the highest priority (lowest priority number)
    best_by_fp: dict[tuple[str, str], dict] = {}
    for c in candidates:
        key = (c["provider"], c["fingerprint"])
        if key not in best_by_fp or c["priority"] < best_by_fp[key]["priority"]:
            best_by_fp[key] = c

    sorted_creds = sorted(
        best_by_fp.values(),
        key=lambda x: (
            not x["is_primary"],
            x["priority"],
            0 if x["raw_key_name"].lower().endswith(("_api_key", "_key")) else 1,
        ),
    )
    return sorted_creds


# -------------------------------------------------------------
# CREDENTIAL MANAGER ENGINE
# -------------------------------------------------------------
class CredentialManager:
    """
    Manages multi-key credential lifecycle, automatic rotation, DPAPI encryption,
    and provider error classification for Google Gemini, Groq, and OpenRouter.
    """

    @classmethod
    def add_credential(
        cls,
        provider: str,
        key_name: str,
        api_key: str,
        priority: int = 1,
        is_primary: bool = False,
        quota_scope: str = "",
    ) -> dict:
        """Add a new encrypted credential for a provider."""
        p = provider.lower().strip()
        if p not in SUPPORTED_PROVIDERS:
            raise ValueError(f"Unsupported provider '{provider}'. Must be one of: {SUPPORTED_PROVIDERS}")

        clean_key = api_key.strip()
        if not clean_key or len(clean_key) < 8:
            raise ValueError("API key is too short or empty.")

        name = key_name.strip() or f"{p.capitalize()} Key"
        fingerprint = compute_fingerprint(clean_key)
        masked = mask_api_key(clean_key)
        encrypted = encrypt_secret(clean_key)
        cred_id = f"cred_{p}_{uuid.uuid4().hex[:10]}"
        now = utc_now_iso()

        with conn() as c:
            # Check for duplicate key under the same provider
            existing = c.execute(
                "SELECT id, key_name FROM provider_credentials WHERE provider=? AND key_fingerprint=?",
                (p, fingerprint),
            ).fetchone()
            if existing:
                raise ValueError(f"This API key is already configured under {p.capitalize()} as '{existing['key_name']}'.")

            # Check if this is the first enabled key for the provider
            enabled_count = c.execute(
                "SELECT COUNT(*) FROM provider_credentials WHERE provider=? AND enabled=1",
                (p,),
            ).fetchone()[0]

            should_be_primary = is_primary or (enabled_count == 0)

            if should_be_primary:
                c.execute(
                    "UPDATE provider_credentials SET is_primary=0, updated_at=? WHERE provider=?",
                    (now, p),
                )

            c.execute(
                """
                INSERT INTO provider_credentials (
                    id, provider, key_name, encrypted_key, key_fingerprint, masked_key,
                    priority, is_primary, enabled, status, quota_scope, created_at, updated_at
                ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, 1, 'active', ?, ?, ?)
                """,
                (
                    cred_id,
                    p,
                    name,
                    encrypted,
                    fingerprint,
                    masked,
                    max(1, int(priority)),
                    1 if should_be_primary else 0,
                    quota_scope.strip() or None,
                    now,
                    now,
                ),
            )

        audit("credential.added", f"Added {p} credential '{name}' ({masked}), primary={should_be_primary}")
        logger.info("Added new %s credential '%s' (%s)", p, name, masked)
        return cls.get_credential_metadata(cred_id)

    @classmethod
    def get_credential_metadata(cls, credential_id: str) -> dict | None:
        """Retrieve credential public metadata (never exposes encrypted or decrypted keys)."""
        with conn() as c:
            row = c.execute(
                """
                SELECT id, provider, key_name, key_fingerprint, masked_key, priority,
                       is_primary, enabled, status, last_used_at, last_success_at,
                       last_error_at, consecutive_failures, cooldown_until, last_error_code,
                       quota_scope, requests_remaining, requests_limit, tokens_remaining,
                       tokens_limit, cooldown_start, last_quota_update, daily_requests_used,
                       daily_tokens_used, quota_reset_at, created_at, updated_at
                FROM provider_credentials
                WHERE id=?
                """,
                (credential_id,),
            ).fetchone()
            if not row:
                return None
            return dict(row)

    @classmethod
    def list_credentials(cls, provider: str | None = None) -> list[dict]:
        """List public metadata for all credentials or filtered by provider."""
        with conn() as c:
            query = """
                SELECT id, provider, key_name, key_fingerprint, masked_key, priority,
                       is_primary, enabled, status, last_used_at, last_success_at,
                       last_error_at, consecutive_failures, cooldown_until, last_error_code,
                       quota_scope, requests_remaining, requests_limit, tokens_remaining,
                       tokens_limit, cooldown_start, last_quota_update, daily_requests_used,
                       daily_tokens_used, quota_reset_at, created_at, updated_at
                FROM provider_credentials
            """
            params = []
            if provider:
                query += " WHERE provider=?"
                params.append(provider.lower().strip())

            query += " ORDER BY provider ASC, is_primary DESC, priority ASC, created_at ASC"
            rows = c.execute(query, params).fetchall()
            return [dict(r) for r in rows]

    @classmethod
    def update_credential(
        cls,
        credential_id: str,
        key_name: str | None = None,
        priority: int | None = None,
        quota_scope: str | None = None,
    ) -> dict:
        """Update metadata for an existing credential."""
        meta = cls.get_credential_metadata(credential_id)
        if not meta:
            raise ValueError(f"Credential '{credential_id}' not found.")

        now = utc_now_iso()
        updates = ["updated_at = ?"]
        params = [now]

        if key_name is not None and key_name.strip():
            updates.append("key_name = ?")
            params.append(key_name.strip())

        if priority is not None:
            updates.append("priority = ?")
            params.append(max(1, int(priority)))

        if quota_scope is not None:
            updates.append("quota_scope = ?")
            params.append(quota_scope.strip() or None)

        params.append(credential_id)
        with conn() as c:
            c.execute(f"UPDATE provider_credentials SET {', '.join(updates)} WHERE id = ?", params)

        audit("credential.updated", f"Updated credential {credential_id}")
        return cls.get_credential_metadata(credential_id)

    @classmethod
    def set_primary(cls, credential_id: str) -> dict:
        """Designate a credential as the primary key for its provider."""
        meta = cls.get_credential_metadata(credential_id)
        if not meta:
            raise ValueError(f"Credential '{credential_id}' not found.")

        p = meta["provider"]
        now = utc_now_iso()

        with conn() as c:
            # Demote existing primary keys for this provider
            c.execute("UPDATE provider_credentials SET is_primary = 0, updated_at = ? WHERE provider = ?", (now, p))
            # Promote this key and ensure it is enabled
            c.execute(
                "UPDATE provider_credentials SET is_primary = 1, enabled = 1, updated_at = ? WHERE id = ?",
                (now, credential_id),
            )

        audit("credential.set_primary", f"Set {credential_id} as primary for {p}")
        return cls.get_credential_metadata(credential_id)

    @classmethod
    def enable_credential(cls, credential_id: str) -> dict:
        """Enable a credential. If no primary exists for the provider, make this primary."""
        meta = cls.get_credential_metadata(credential_id)
        if not meta:
            raise ValueError(f"Credential '{credential_id}' not found.")

        p = meta["provider"]
        now = utc_now_iso()

        with conn() as c:
            primary_exists = c.execute(
                "SELECT COUNT(*) FROM provider_credentials WHERE provider=? AND is_primary=1 AND enabled=1",
                (p,),
            ).fetchone()[0]

            should_be_primary = primary_exists == 0

            c.execute(
                """
                UPDATE provider_credentials
                SET enabled = 1, status = 'active', is_primary = ?, updated_at = ?
                WHERE id = ?
                """,
                (1 if should_be_primary else meta["is_primary"], now, credential_id),
            )

        audit("credential.enabled", f"Enabled {credential_id} (primary={should_be_primary})")
        return cls.get_credential_metadata(credential_id)

    @classmethod
    def disable_credential(cls, credential_id: str) -> dict:
        """Disable a credential. If it was primary, promote next highest-priority enabled key."""
        meta = cls.get_credential_metadata(credential_id)
        if not meta:
            raise ValueError(f"Credential '{credential_id}' not found.")

        p = meta["provider"]
        was_primary = bool(meta["is_primary"])
        now = utc_now_iso()

        with conn() as c:
            c.execute(
                "UPDATE provider_credentials SET enabled = 0, is_primary = 0, updated_at = ? WHERE id = ?",
                (now, credential_id),
            )

            # If it was primary, find the next eligible enabled key to promote
            if was_primary:
                next_key = c.execute(
                    """
                    SELECT id FROM provider_credentials
                    WHERE provider=? AND enabled=1 AND id != ?
                    ORDER BY priority ASC, created_at ASC
                    LIMIT 1
                    """,
                    (p, credential_id),
                ).fetchone()
                if next_key:
                    c.execute(
                        "UPDATE provider_credentials SET is_primary = 1, updated_at = ? WHERE id = ?",
                        (now, next_key["id"]),
                    )

        audit("credential.disabled", f"Disabled {credential_id} (was_primary={was_primary})")
        return cls.get_credential_metadata(credential_id)

    @classmethod
    def delete_credential(cls, credential_id: str) -> dict:
        """Securely remove a credential from SQLite. Promotes new primary if needed."""
        meta = cls.get_credential_metadata(credential_id)
        if not meta:
            raise ValueError(f"Credential '{credential_id}' not found.")

        p = meta["provider"]
        was_primary = bool(meta["is_primary"])
        now = utc_now_iso()

        with conn() as c:
            c.execute("DELETE FROM provider_credentials WHERE id = ?", (credential_id,))

            # Promote next key if primary was deleted
            if was_primary:
                next_key = c.execute(
                    """
                    SELECT id FROM provider_credentials
                    WHERE provider=? AND enabled=1
                    ORDER BY priority ASC, created_at ASC
                    LIMIT 1
                    """,
                    (p,),
                ).fetchone()
                if next_key:
                    c.execute(
                        "UPDATE provider_credentials SET is_primary = 1, updated_at = ? WHERE id = ?",
                        (now, next_key["id"]),
                    )

        audit("credential.deleted", f"Deleted {credential_id} from {p} (was_primary={was_primary})")
        return {"id": credential_id, "deleted": True, "provider": p}

    @classmethod
    def reorder_credentials(cls, provider: str, ordered_ids: list[str]) -> list[dict]:
        """Update priorities based on an ordered list of credential IDs."""
        p = provider.lower().strip()
        now = utc_now_iso()
        with conn() as c:
            for idx, cid in enumerate(ordered_ids):
                c.execute(
                    "UPDATE provider_credentials SET priority = ?, updated_at = ? WHERE id = ? AND provider = ?",
                    (idx + 1, now, cid, p),
                )
        audit("credential.reordered", f"Reordered credentials for {p}")
        return cls.list_credentials(p)

    # -------------------------------------------------------------
    # AUTOMATIC ELIGIBLE KEY SELECTION
    # -------------------------------------------------------------
    @classmethod
    def get_eligible_credential(
        cls,
        provider: str,
        exclude_ids: list[str] | None = None,
    ) -> Tuple[str, str] | None:
        """
        Select an eligible credential for making an inference request.
        Returns (credential_id, decrypted_key) or None if no keys eligible.
        
        Selection order:
        1. User-selected primary key (if not excluded, enabled, valid, and not in cooldown)
        2. Other enabled keys ordered by priority ASC, consecutive_failures ASC, last_used_at ASC
        3. Excludes keys in active cooldown or marked 'invalid'
        4. Excludes keys matching rate-limited quota scopes
        5. Falls back to environment variable ONLY if:
           - No database credentials are configured for this provider (Case A), OR
           - Environment fallback has an explicitly established, independent quota scope that is not in cooldown (Case D),
             AND does NOT match a disabled or invalid credential (Case E).
        """
        p = provider.lower().strip()
        now = datetime.now(timezone.utc)
        now_iso = now.isoformat()
        exclude = set(exclude_ids or [])

        with conn() as c:
            # 1. Check all configured credentials for this provider
            all_rows = c.execute(
                """
                SELECT id, key_fingerprint, encrypted_key, is_primary, priority, enabled,
                       status, consecutive_failures, cooldown_until, quota_scope,
                       requests_remaining, tokens_remaining, quota_reset_at
                FROM provider_credentials
                WHERE provider=?
                ORDER BY is_primary DESC, priority ASC, consecutive_failures ASC, last_used_at ASC
                """,
                (p,),
            ).fetchall()

            total_configured = len(all_rows)

            # 2. Check active quota scope cooldowns
            cooldown_scopes = set()
            for r in all_rows:
                q_scope = r["quota_scope"]
                cd = r["cooldown_until"]
                if q_scope and cd and cd > now_iso:
                    cooldown_scopes.add(q_scope)

            # 3. Filter eligible database candidates
            for row in all_rows:
                cid = row["id"]
                # Must be enabled
                if not row["enabled"]:
                    continue
                # Must not be invalid
                if row["status"] == "invalid":
                    continue
                # Must not be excluded
                if cid in exclude:
                    continue
                # Check key-level cooldown
                cd = row["cooldown_until"]
                if cd and cd > now_iso:
                    continue
                # Check shared quota scope cooldown
                q_scope = row["quota_scope"]
                if q_scope and q_scope in cooldown_scopes:
                    continue

                # Check known quota limit exhaustion
                req_rem = row["requests_remaining"]
                tok_rem = row["tokens_remaining"]
                q_reset = row["quota_reset_at"]
                if q_reset and q_reset > now_iso:
                    if req_rem is not None and req_rem <= 0:
                        continue
                    if tok_rem is not None and tok_rem < 50:
                        continue

                # Candidate found: decrypt via DPAPI internally
                try:
                    decrypted = decrypt_secret(row["encrypted_key"])
                    return (cid, decrypted)
                except Exception as e:
                    logger.error("Failed to decrypt credential %s: %s", cid, e)
                    # Mark corrupted key as invalid
                    c.execute(
                        "UPDATE provider_credentials SET status='invalid', last_error_code='DPAPI_DECRYPT_FAIL' WHERE id=?",
                        (cid,),
                    )
                    continue

            # 4. Environment variable multi-slot evaluation
            env_candidates = find_env_credentials(p)
            for idx, env_item in enumerate(env_candidates):
                clean_env = env_item["api_key"]
                env_fp = env_item["fingerprint"]
                raw_slot = env_item["raw_key_name"]
                env_slot_id = f"env_{raw_slot}"

                # The first candidate maps to "env_fallback" for backward compatibility with existing test expectations
                is_first_candidate = (idx == 0)
                if is_first_candidate and "env_fallback" in exclude:
                    continue

                assigned_cred_id = "env_fallback" if is_first_candidate else env_slot_id

                # Candidate exclusion check
                if assigned_cred_id in exclude or env_slot_id in exclude or raw_slot in exclude or env_fp in exclude:
                    continue

                # Check if the .env key is registered in the database vault
                matching_db_cred = next((r for r in all_rows if r["key_fingerprint"] == env_fp), None)

                if matching_db_cred:
                    # Case E: Preserves intentional user configuration.
                    # If the credential was disabled or marked invalid in DB, NEVER use it as env_fallback.
                    if not matching_db_cred["enabled"]:
                        logger.info("Env key %s matches disabled credential '%s'; suppressing.", raw_slot, matching_db_cred["id"])
                        continue
                    if matching_db_cred["status"] == "invalid":
                        logger.info("Env key %s matches invalid credential '%s'; suppressing.", raw_slot, matching_db_cred["id"])
                        continue

                    # Case C: Check if it is in key-level cooldown or shared quota scope cooldown
                    cd = matching_db_cred["cooldown_until"]
                    if cd and cd > now_iso:
                        continue
                    q_scope = matching_db_cred["quota_scope"]
                    if q_scope and q_scope in cooldown_scopes:
                        continue

                    # If matching_db_cred was excluded (already attempted in this turn)
                    if matching_db_cred["id"] in exclude:
                        continue

                    # If it is enabled, valid, not in cooldown, and not excluded, it can be returned
                    try:
                        decrypted = decrypt_secret(matching_db_cred["encrypted_key"])
                        return (matching_db_cred["id"], decrypted)
                    except Exception:
                        continue

                # If .env key is NOT registered in database:
                if total_configured == 0:
                    # Case A: No database credentials configured at all -> safe to use .env
                    return (assigned_cred_id, clean_env)

                # Case D & Case C: Database credentials ARE configured, but .env key is not in DB.
                # Do NOT assume different key means independent quota!
                # Check if an explicit independent quota scope was configured in environment:
                env_scope_var = f"{p.upper()}_QUOTA_SCOPE"
                env_scope = os.environ.get(env_scope_var, "").strip()

                # Check if all database credentials are intentionally disabled (Case E)
                all_disabled = total_configured > 0 and all(not r["enabled"] for r in all_rows)
                if all_disabled:
                    logger.info("All database credentials for %s are disabled; suppressing env fallback.", p)
                    continue

                # Check if all database credentials are invalid (Case E)
                all_invalid = total_configured > 0 and all(r["status"] == "invalid" for r in all_rows)
                if all_invalid:
                    logger.info("All database credentials for %s are invalid; suppressing env fallback.", p)
                    continue

                # Check if any enabled database credentials are in cooldown or shared scope in cooldown (Case C)
                all_enabled_in_cooldown = all(
                    (r["cooldown_until"] and r["cooldown_until"] > now_iso) or
                    (r["quota_scope"] and r["quota_scope"] in cooldown_scopes)
                    for r in all_rows if r["enabled"] and r["status"] != "invalid"
                ) if any(r["enabled"] and r["status"] != "invalid" for r in all_rows) else False

                # If all DB credentials share an exhausted scope or are in cooldown:
                if len(cooldown_scopes) > 0 or all_enabled_in_cooldown:
                    if not env_scope or env_scope in cooldown_scopes:
                        logger.info(
                            "All database credentials for %s are exhausted/cooldown and env key %s has no independent verified scope; suppressing.",
                            p, raw_slot
                        )
                        continue
                    else:
                        # Explicitly established independent scope that is NOT in cooldown_scopes (Case D)
                        return (assigned_cred_id, clean_env)

                # If no cooldowns exist on DB keys, but all DB keys were excluded or none eligible:
                if not env_scope and total_configured > 0:
                    # Database is the primary vault; unmanaged .env key without explicit scope is suppressed
                    continue

                return (assigned_cred_id, clean_env)

        return None

    # -------------------------------------------------------------
    # HEALTH, SUCCESS & FAILURE CLASSIFICATION
    # -------------------------------------------------------------
    @classmethod
    def record_success(cls, credential_id: str, model: str = "", latency_ms: float = 0.0):
        """Record successful inference response."""
        if not credential_id or credential_id == "env_fallback" or credential_id.startswith("env_"):
            return

        now = utc_now_iso()
        with conn() as c:
            meta = c.execute("SELECT provider FROM provider_credentials WHERE id=?", (credential_id,)).fetchone()
            prov = meta["provider"] if meta else "unknown"

            c.execute(
                """
                UPDATE provider_credentials
                SET last_used_at = ?,
                    last_success_at = ?,
                    consecutive_failures = 0,
                    status = 'active',
                    cooldown_until = NULL,
                    updated_at = ?
                WHERE id = ?
                """,
                (now, now, now, credential_id),
            )

            c.execute(
                """
                INSERT INTO provider_telemetry (provider, credential_id, event_type, model, latency_ms)
                VALUES (?, ?, 'request_success', ?, ?)
                """,
                (prov, credential_id, model, latency_ms),
            )

    @classmethod
    def record_quota_headers(cls, credential_id: str, headers: Any, tokens_used: int = 0):
        """
        Extract provider response headers to track remaining quota and reset windows.
        Supports standard and provider-specific rate limit headers:
        - x-ratelimit-remaining-requests, x-ratelimit-limit-requests
        - x-ratelimit-remaining-tokens, x-ratelimit-limit-tokens
        - x-ratelimit-reset-requests, x-ratelimit-reset-tokens
        - retry-after
        """
        if not credential_id or credential_id == "env_fallback" or not headers:
            return

        import re

        def get_h(key: str) -> str | None:
            if hasattr(headers, "get"):
                return headers.get(key) or headers.get(key.lower()) or headers.get(key.title())
            if isinstance(headers, dict):
                return headers.get(key) or headers.get(key.lower())
            return None

        req_rem = None
        req_lim = None
        tok_rem = None
        tok_lim = None
        reset_sec = None

        h_req_rem = get_h("x-ratelimit-remaining-requests")
        if h_req_rem is not None:
            try: req_rem = int(h_req_rem)
            except ValueError: pass

        h_req_lim = get_h("x-ratelimit-limit-requests")
        if h_req_lim is not None:
            try: req_lim = int(h_req_lim)
            except ValueError: pass

        h_tok_rem = get_h("x-ratelimit-remaining-tokens")
        if h_tok_rem is not None:
            try: tok_rem = int(h_tok_rem)
            except ValueError: pass

        h_tok_lim = get_h("x-ratelimit-limit-tokens")
        if h_tok_lim is not None:
            try: tok_lim = int(h_tok_lim)
            except ValueError: pass

        # Check reset header
        h_reset = get_h("x-ratelimit-reset-tokens") or get_h("x-ratelimit-reset-requests") or get_h("retry-after")
        if h_reset:
            m = re.search(r"(\d+(?:\.\d+)?)\s*(s|ms|m|h)?", str(h_reset))
            if m:
                val = float(m.group(1))
                unit = (m.group(2) or "s").lower()
                if unit == "ms": reset_sec = val / 1000.0
                elif unit == "m": reset_sec = val * 60.0
                elif unit == "h": reset_sec = val * 3600.0
                else: reset_sec = val

        now = datetime.now(timezone.utc)
        now_iso = now.isoformat()
        reset_at_iso = (now + timedelta(seconds=reset_sec)).isoformat() if reset_sec else None

        with conn() as c:
            c.execute(
                """
                UPDATE provider_credentials
                SET requests_remaining = COALESCE(?, requests_remaining),
                    requests_limit = COALESCE(?, requests_limit),
                    tokens_remaining = COALESCE(?, tokens_remaining),
                    tokens_limit = COALESCE(?, tokens_limit),
                    quota_reset_at = COALESCE(?, quota_reset_at),
                    last_quota_update = ?,
                    daily_requests_used = COALESCE(daily_requests_used, 0) + 1,
                    daily_tokens_used = COALESCE(daily_tokens_used, 0) + ?
                WHERE id = ?
                """,
                (req_rem, req_lim, tok_rem, tok_lim, reset_at_iso, now_iso, max(0, tokens_used), credential_id),
            )

    @classmethod
    def record_failure(
        cls,
        credential_id: str,
        error_code: str | int = "0",
        wait_seconds: float = 0.0,
        is_auth_failure: bool = False,
        quota_scope_cooldown: bool = False,
        model: str = "",
        error_message: str = "",
        cooldown_seconds: float | None = None,
        quota_scope: str | None = None,
    ):
        """
        Record provider failure with intelligent error classification.
        - HTTP 401: mark invalid; requires user intervention
        - HTTP 429: set cooldown; propagate to quota scope if shared
        - HTTP 5xx / timeout: bounded retry, cooldown after consecutive failures
        """
        if not credential_id or credential_id == "env_fallback" or credential_id.startswith("env_"):
            return

        if cooldown_seconds is not None:
            wait_seconds = cooldown_seconds
        error_code = str(error_code)

        now = datetime.now(timezone.utc)
        now_iso = now.isoformat()
        redacted_msg = sanitize_sensitive_strings(error_message)[:500]

        with conn() as c:
            row = c.execute(
                "SELECT provider, quota_scope, consecutive_failures FROM provider_credentials WHERE id=?",
                (credential_id,),
            ).fetchone()
            if not row:
                return

            prov = row["provider"]
            q_scope = quota_scope or row["quota_scope"]
            curr_fail = (row["consecutive_failures"] or 0) + 1

            new_status = "active"
            cd_until = None

            if is_auth_failure or error_code == "401":
                new_status = "invalid"
                event_type = "auth_failure_401"
            elif error_code == "429":
                new_status = "cooldown"
                event_type = "rate_limit_429"

                # Parse exact wait time if present in message (e.g. "try again in 1m35.9s" or "try again in 15s")
                m_wait = re.search(r"try again in (?:(\d+(?:\.\d+)?)m)?\s*(\d+(?:\.\d+)?)?s?", error_message, re.IGNORECASE)
                if m_wait and (m_wait.group(1) or m_wait.group(2)):
                    mins = float(m_wait.group(1) or 0)
                    secs = float(m_wait.group(2) or 0)
                    safe_wait = max(wait_seconds, mins * 60.0 + secs + 2.0)
                elif prov == "groq":
                    # Groq rolling token windows recover continuously; cap wait to max 90s
                    safe_wait = min(max(wait_seconds, 30.0), 90.0)
                else:
                    is_daily = any(term in error_message.lower() for term in ("daily", "day limit", "quota exceeded for day"))
                    safe_wait = max(wait_seconds, 3600.0 if is_daily else 2.0)

                cd_until = (now + timedelta(seconds=safe_wait)).isoformat()

                # If quota is shared across organization or project, put entire scope into cooldown
                if (quota_scope_cooldown or quota_scope is not None or (is_daily and prov != "groq")) and q_scope:
                    c.execute(
                        """
                        UPDATE provider_credentials
                        SET cooldown_until = ?, cooldown_start = ?, status = 'cooldown', updated_at = ?
                        WHERE provider = ? AND quota_scope = ? AND status != 'invalid'
                        """,
                        (cd_until, now_iso, now_iso, prov, q_scope),
                    )
            elif error_code.startswith("5") or "timeout" in error_code.lower():
                event_type = "error_5xx" if error_code.startswith("5") else "network_timeout"
                if curr_fail >= 3:
                    new_status = "cooldown"
                    cd_until = (now + timedelta(seconds=15.0)).isoformat()
            else:
                event_type = f"error_{error_code}"

            c.execute(
                """
                UPDATE provider_credentials
                SET last_used_at = ?,
                    last_error_at = ?,
                    last_error_code = ?,
                    consecutive_failures = ?,
                    status = ?,
                    cooldown_until = COALESCE(?, cooldown_until),
                    cooldown_start = CASE WHEN ? IS NOT NULL THEN ? ELSE cooldown_start END,
                    updated_at = ?
                WHERE id = ?
                """,
                (now_iso, now_iso, error_code, curr_fail, new_status, cd_until, cd_until, now_iso, now_iso, credential_id),
            )

            c.execute(
                """
                INSERT INTO provider_telemetry (provider, credential_id, event_type, model, error_message)
                VALUES (?, ?, ?, ?, ?)
                """,
                (prov, credential_id, event_type, model, redacted_msg),
            )

    # -------------------------------------------------------------
    # LIGHTWEIGHT CONNECTION TESTING
    # -------------------------------------------------------------
    @classmethod
    async def test_credential(cls, credential_id: str) -> dict:
        """
        Perform lightweight non-inference connection test.
        Distinguishes valid, invalid (401), rate-limited (429), and provider offline states.
        Does not consume generative tokens.
        """
        with conn() as c:
            row = c.execute("SELECT provider, encrypted_key FROM provider_credentials WHERE id=?", (credential_id,)).fetchone()
            if not row:
                raise ValueError(f"Credential '{credential_id}' not found.")
            prov = row["provider"]
            enc_key = row["encrypted_key"]

        try:
            api_key = decrypt_secret(enc_key)
        except Exception as e:
            return {
                "success": False,
                "status": "invalid",
                "error": f"Decryption failed: {e}",
                "latency_ms": 0.0,
            }

        return await cls.test_raw_key(prov, api_key, credential_id=credential_id)

    @classmethod
    async def test_raw_key(cls, provider: str, api_key: str, credential_id: str | None = None) -> dict:
        """Test a raw unpersisted or persisted API key using lightweight metadata endpoints."""
        p = provider.lower().strip()
        t0 = time.perf_counter()

        try:
            async with httpx.AsyncClient(timeout=10.0) as client:
                if p == "groq":
                    url = "https://api.groq.com/openai/v1/models"
                    headers = {"Authorization": f"Bearer {api_key}"}
                    r = await client.get(url, headers=headers)
                elif p == "openrouter":
                    url = "https://openrouter.ai/api/v1/auth/key"
                    headers = {"Authorization": f"Bearer {api_key}"}
                    r = await client.get(url, headers=headers)
                elif p == "deepseek":
                    url = "https://api.deepseek.com/models"
                    headers = {"Authorization": f"Bearer {api_key}"}
                    r = await client.get(url, headers=headers)
                elif p == "gemini":
                    url = f"https://generativelanguage.googleapis.com/v1beta/models?key={api_key}"
                    r = await client.get(url)
                else:
                    return {"success": False, "status": "invalid", "error": f"Unsupported provider: {provider}"}

            latency_ms = round((time.perf_counter() - t0) * 1000, 2)

            if r.status_code == 200:
                models_found = []
                data = {}
                try:
                    data = r.json()
                    if "data" in data and isinstance(data["data"], list):
                        models_found = [m.get("id", "") for m in data["data"][:5]]
                    elif "models" in data and isinstance(data["models"], list):
                        models_found = [m.get("name", "").replace("models/", "") for m in data["models"][:5]]
                except Exception:
                    pass

                if credential_id:
                    cls.record_success(credential_id, latency_ms=latency_ms)

                return {
                    "ok": True,
                    "success": True,
                    "status": "valid",
                    "latency_ms": latency_ms,
                    "provider": p,
                    "models_sample": models_found,
                    "tested_at": utc_now_iso(),
                }

            elif r.status_code == 401 or (p == "gemini" and r.status_code in (400, 403)):
                err_text = sanitize_sensitive_strings(r.text)
                if credential_id:
                    cls.record_failure(credential_id, "401", is_auth_failure=True, error_message=err_text)
                return {
                    "ok": False,
                    "success": False,
                    "status": "invalid",
                    "latency_ms": latency_ms,
                    "error": "Authentication failed: API key was rejected by provider (HTTP 401/403).",
                    "tested_at": utc_now_iso(),
                }

            elif r.status_code == 429:
                if credential_id:
                    cls.record_failure(credential_id, "429", wait_seconds=5.0, error_message=r.text)
                return {
                    "ok": False,
                    "success": False,
                    "status": "quota_exhausted",
                    "latency_ms": latency_ms,
                    "error": "Rate limit / quota exhausted on provider (HTTP 429).",
                    "tested_at": utc_now_iso(),
                }

            else:
                if credential_id:
                    cls.record_failure(credential_id, str(r.status_code), error_message=r.text)
                return {
                    "ok": False,
                    "success": False,
                    "status": "provider_unavailable",
                    "latency_ms": latency_ms,
                    "error": f"Provider responded with error HTTP {r.status_code}.",
                    "tested_at": utc_now_iso(),
                }

        except httpx.TimeoutException:
            latency_ms = round((time.perf_counter() - t0) * 1000, 2)
            if credential_id:
                cls.record_failure(credential_id, "TIMEOUT", error_message="Network request timed out.")
            return {
                "ok": False,
                "success": False,
                "status": "network_error",
                "latency_ms": latency_ms,
                "error": "Network timeout: could not reach provider endpoint.",
                "tested_at": utc_now_iso(),
            }
        except Exception as e:
            latency_ms = round((time.perf_counter() - t0) * 1000, 2)
            if credential_id:
                cls.record_failure(credential_id, "CONN_ERROR", error_message=str(e))
            return {
                "ok": False,
                "success": False,
                "status": "network_error",
                "latency_ms": latency_ms,
                "error": f"Connection error: {sanitize_sensitive_strings(str(e))}",
                "tested_at": utc_now_iso(),
            }

    # -------------------------------------------------------------
    # ENVIRONMENT VARIABLE IMPORT / MIGRATION
    # -------------------------------------------------------------
    @classmethod
    def import_env_credentials(cls) -> dict:
        """
        Detect all environment variable credentials across multi-key slots
        (Primary, Backup, Extra, etc. for Gemini, Groq, OpenRouter)
        and migrate them into the DPAPI-encrypted database store if not already present.
        """
        all_env = find_env_credentials()
        imported = []
        skipped = []

        # Sort so non-primary keys are added first, and is_primary=True key is added last
        # ensuring the primary key retains is_primary=True in DB
        import_order = sorted(all_env, key=lambda x: (x["is_primary"], x["priority"]))

        for item in import_order:
            prov = item["provider"]
            clean = item["api_key"]
            fp = item["fingerprint"]

            with conn() as c:
                exists = c.execute(
                    "SELECT id, key_name FROM provider_credentials WHERE provider=? AND key_fingerprint=?",
                    (prov, fp),
                ).fetchone()

            if exists:
                skipped.append({"provider": prov, "reason": "already_exists", "id": exists["id"], "name": exists["key_name"]})
                continue

            try:
                rec = cls.add_credential(
                    provider=prov,
                    key_name=item["display_name"],
                    api_key=clean,
                    priority=item["priority"],
                    is_primary=item["is_primary"],
                )
                imported.append(rec)
                logger.info(
                    "Imported env credential '%s' for %s (id=%s, prio=%d, primary=%s)",
                    item["display_name"], prov, rec["id"], item["priority"], item["is_primary"]
                )
            except Exception as e:
                logger.warning("Could not import env credential %s for %s: %s", item["raw_key_name"], prov, e)

        return {"imported": imported, "skipped": skipped, "count": len(imported)}

    # -------------------------------------------------------------
    # AGGREGATED HEALTH & USAGE DASHBOARD METRICS
    # -------------------------------------------------------------
    @classmethod
    def get_health_metrics(cls, provider: str | None = None) -> dict:
        """Return comprehensive health metrics for providers and credentials."""
        now_iso = utc_now_iso()
        metrics: dict[str, Any] = {
            "providers": {},
            "total_keys": 0,
            "active_keys": 0,
            "cooldown_keys": 0,
            "invalid_keys": 0,
            "telemetry": {},
            "note": "Locally measured request telemetry. Does not reflect external provider quota exhaustion unless reported via HTTP 429.",
        }

        with conn() as c:
            for p in SUPPORTED_PROVIDERS:
                creds = c.execute(
                    """
                    SELECT id, key_name, masked_key, priority, is_primary, enabled,
                           status, consecutive_failures, cooldown_until, last_used_at,
                           last_success_at, last_error_at, last_error_code, quota_scope
                    FROM provider_credentials
                    WHERE provider=?
                    ORDER BY is_primary DESC, priority ASC, created_at ASC
                    """,
                    (p,),
                ).fetchall()

                p_creds = [dict(r) for r in creds]
                p_active = sum(1 for r in p_creds if r["enabled"] and r["status"] == "active")
                p_cooldown = sum(1 for r in p_creds if r["enabled"] and r["status"] == "cooldown")
                p_invalid = sum(1 for r in p_creds if r["status"] == "invalid")
                primary_key = next((r for r in p_creds if r["is_primary"]), None)

                # Check if environment fallback is available
                env_creds_list = find_env_credentials(p)
                env_key = env_creds_list[0]["api_key"].strip("'\" \t\r\n") if env_creds_list else ""

                # Telemetry stats for last 24h
                telem_rows = c.execute(
                    """
                    SELECT event_type, COUNT(*) as cnt
                    FROM provider_telemetry
                    WHERE provider=?
                    GROUP BY event_type
                    """,
                    (p,),
                ).fetchall()
                event_counts = {r["event_type"]: r["cnt"] for r in telem_rows}
                total_reqs = sum(event_counts.values())

                metrics["providers"][p] = {
                    "configured_keys_count": len(p_creds),
                    "active_keys_count": p_active,
                    "cooldown_keys_count": p_cooldown,
                    "invalid_keys_count": p_invalid,
                    "primary_key": primary_key,
                    "credentials": p_creds,
                    "env_fallback_available": bool(env_key),
                    "requests_total": total_reqs,
                    "requests_success": event_counts.get("request_success", 0),
                    "rate_limits_429": event_counts.get("rate_limit_429", 0),
                    "auth_failures_401": event_counts.get("auth_failure_401", 0),
                    "server_errors_5xx": event_counts.get("error_5xx", 0),
                }

                metrics["total_keys"] += len(p_creds)
                metrics["active_keys"] += p_active
                metrics["cooldown_keys"] += p_cooldown
                metrics["invalid_keys"] += p_invalid

        total_requests = sum(p["requests_total"] for p in metrics["providers"].values())
        total_successes = sum(p["requests_success"] for p in metrics["providers"].values())
        total_429s = sum(p["rate_limits_429"] for p in metrics["providers"].values())
        total_401s = sum(p["auth_failures_401"] for p in metrics["providers"].values())
        total_5xxs = sum(p["server_errors_5xx"] for p in metrics["providers"].values())

        metrics["summary"] = {
            "total_credentials": metrics["total_keys"],
            "active_credentials": metrics["active_keys"],
            "cooldown_credentials": metrics["cooldown_keys"],
            "invalid_credentials": metrics["invalid_keys"],
            "total_requests": total_requests,
            "total_successes": total_successes,
            "total_rate_limits": total_429s,
            "total_auth_failures": total_401s,
            "total_server_errors": total_5xxs,
            "success_rate_percent": round((total_successes / total_requests * 100), 1) if total_requests else 100.0,
        }

        if provider and provider in metrics["providers"]:
            metrics["provider"] = metrics["providers"][provider]

        return metrics
