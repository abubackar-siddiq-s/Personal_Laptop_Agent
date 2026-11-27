"""FastAPI Router for LAPTOP AI Text-to-Speech (TTS) with Tamil & English Neural Voices."""

import io
import logging
from typing import Optional
from fastapi import APIRouter, HTTPException, Query, Response
from fastapi.responses import StreamingResponse
from pydantic import BaseModel
from app.tts.engine import tts_engine

logger = logging.getLogger(__name__)

tts_router = APIRouter(prefix="/tts", tags=["TTS"])


class SpeakRequest(BaseModel):
    text: str
    voice: Optional[str] = None
    speed: Optional[float] = 1.0
    pitch: Optional[str] = "+0Hz"
    volume: Optional[str] = "+0%"
    auto_detect: Optional[bool] = True


class DesktopSpeakRequest(BaseModel):
    text: str
    voice: Optional[str] = None
    speed: Optional[float] = 1.0
    auto_detect: Optional[bool] = True
    background: Optional[bool] = True


def _format_rate(speed: Optional[float]) -> str:
    """Converts a speed multiplier like 1.25 into Edge TTS rate format '+25%'."""
    if speed is None or speed == 1.0:
        return "+0%"
    diff_percent = int(round((speed - 1.0) * 100))
    if diff_percent >= 0:
        return f"+{diff_percent}%"
    return f"{diff_percent}%"


@tts_router.get("/status")
async def get_tts_status():
    """Returns the operational status of the TTS engine and active defaults."""
    return {
        "status": "ready",
        "engine": "Microsoft Edge Neural TTS",
        "default_tamil_voice": tts_engine.default_tamil_voice,
        "default_english_voice": tts_engine.default_english_voice,
        "tamil_script_detection": True,
        "supported_locales": ["ta-IN", "ta-LK", "ta-MY", "ta-SG", "en-IN", "en-US", "en-GB"],
    }


@tts_router.get("/voices")
async def get_voices():
    """Returns all available voices, with Tamil and English voices categorized."""
    voices = await tts_engine.get_available_voices()
    tamil_voices = [v for v in voices if v.get("is_tamil")]
    english_voices = [v for v in voices if not v.get("is_tamil")]
    return {
        "total": len(voices),
        "tamil_count": len(tamil_voices),
        "english_count": len(english_voices),
        "tamil_voices": tamil_voices,
        "english_voices": english_voices,
        "default_tamil": tts_engine.default_tamil_voice,
        "default_english": tts_engine.default_english_voice,
    }


@tts_router.post("/speak")
async def speak_text(req: SpeakRequest):
    """Synthesizes text into high-fidelity MP3 audio stream (Tamil or English)."""
    if not req.text or not req.text.strip():
        raise HTTPException(status_code=400, detail="Text cannot be empty")

    rate_str = _format_rate(req.speed)
    pitch_str = req.pitch or "+0Hz"
    if "%" in pitch_str:
        pitch_str = "+0Hz"
    try:
        audio_bytes = await tts_engine.synthesize(
            text=req.text,
            voice=req.voice,
            rate=rate_str,
            pitch=pitch_str,
            volume=req.volume or "+0%",
            auto_detect=req.auto_detect if req.auto_detect is not None else True,
        )

        return StreamingResponse(
            io.BytesIO(audio_bytes),
            media_type="audio/mpeg",
            headers={
                "Content-Disposition": "inline; filename=tts_speech.mp3",
                "Content-Length": str(len(audio_bytes)),
                "Accept-Ranges": "bytes",
                "Cache-Control": "no-cache",
            },
        )
    except Exception as e:
        logger.error("TTS synthesis failed: %s", e)
        raise HTTPException(status_code=500, detail=f"TTS synthesis error: {str(e)}")


@tts_router.post("/play_desktop")
async def play_on_laptop_speakers(req: DesktopSpeakRequest):
    """Plays synthesized voice directly through the laptop hardware speakers."""
    if not req.text or not req.text.strip():
        raise HTTPException(status_code=400, detail="Text cannot be empty")

    rate_str = _format_rate(req.speed)
    try:
        audio_bytes = await tts_engine.synthesize(
            text=req.text,
            voice=req.voice,
            rate=rate_str,
            auto_detect=req.auto_detect if req.auto_detect is not None else True,
        )

        if req.background:
            tts_engine.play_on_desktop_background(audio_bytes)
            return {"status": "playing", "message": "Audio is playing on laptop speakers in the background"}
        else:
            success = tts_engine.play_on_desktop_sync(audio_bytes)
            return {"status": "finished" if success else "failed", "success": success}
    except Exception as e:
        logger.error("TTS desktop playback failed: %s", e)
        raise HTTPException(status_code=500, detail=f"TTS playback error: {str(e)}")
