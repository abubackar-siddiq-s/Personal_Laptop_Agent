"""LAPTOP AI Text-to-Speech (TTS) Engine with Native Tamil & Multilingual Support."""
from app.tts.engine import tts_engine
from app.tts.router import tts_router
from app.tts.tools import register_tts_tools

__all__ = ["tts_engine", "tts_router", "register_tts_tools"]
