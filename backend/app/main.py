from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from app.core.db import init_db
from app.core.security import get_or_create_bootstrap_secret
from app.core.approval import ApprovalLifecycle
from app.planner import task_executor, task_scheduler
from app.tools.native import register
from app.tools.mcp_manager import mcp
from app.browser import browser, register_browser_tools
from app.desktop import register_desktop_tools
from app.vision import register_vision_tools
from app.files import register_file_tools
from app.assistant import register_assistant_tools, assistant_engine
from app.core.jarvis_learning import jarvis_learning
from app.core.jarvis_codeact import register_codeact_tools
from app.automation import init_automation_tables, seed_templates, automation_scheduler, api_v1_router
from app.tts import tts_router, register_tts_tools
from app.api.routes import r

app = FastAPI(title="LAPTOP AGENT API", version="0.5.0")
app.add_middleware(
    CORSMiddleware,
    allow_origins=[
        "http://127.0.0.1:5173",
        "http://localhost:5173",
        "http://127.0.0.1:8000",
        "http://localhost:8000",
    ],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
    expose_headers=["*"],
)
app.include_router(r, prefix="/api")
app.include_router(api_v1_router, prefix="/api")
app.include_router(tts_router, prefix="/api")


@app.on_event("startup")
async def start():
    from app.core.config import settings
    settings.auto_provider_fallback = True
    init_db()
    try:
        from app.core.credential_manager import CredentialManager
        CredentialManager.import_env_credentials()
    except Exception as e:
        logger.warning("Could not auto-import env credentials on startup: %s", e)
    get_or_create_bootstrap_secret()
    ApprovalLifecycle.recover_interrupted_executions()
    task_executor.recover_interrupted_tasks()
    task_scheduler.recover_interrupted_schedules()
    register()
    register_browser_tools()
    register_desktop_tools()
    register_vision_tools()
    register_file_tools()
    register_assistant_tools()
    jarvis_learning.init_db()
    register_codeact_tools()
    register_tts_tools()
    init_automation_tables()
    seed_templates()
    automation_scheduler.start()
    assistant_engine.recover_on_startup()
    from app.core.inference_orchestrator import inference_dispatcher
    inference_dispatcher.recover_stale_claims()
    await mcp.load_all_enabled()
    task_scheduler.start()
    inference_dispatcher.start()


@app.on_event("shutdown")
async def stop():
    from app.core.inference_orchestrator import inference_dispatcher
    automation_scheduler.shutdown()
    inference_dispatcher.stop()
    task_scheduler.stop()
    await browser.close()
