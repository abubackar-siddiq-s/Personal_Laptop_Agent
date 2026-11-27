"""Native Audio & TTS Tools for OpenJarvis Agent."""

import asyncio
from app.tools.registry import registry, Spec
from app.tts.engine import tts_engine


async def tool_speak_text(text: str, language: str = "auto", voice: str = "auto") -> dict:
    """Speaks text aloud through the laptop speakers in Tamil or English."""
    if not text or not text.strip():
        return {"success": False, "error": "Text cannot be empty"}

    # Resolve voice
    selected_voice = None
    if voice and voice != "auto":
        selected_voice = voice
    elif language.lower() in ["tamil", "ta"]:
        selected_voice = tts_engine.default_tamil_voice
    elif language.lower() in ["english", "en"]:
        selected_voice = tts_engine.default_english_voice

    try:
        audio_bytes = await tts_engine.synthesize(
            text=text,
            voice=selected_voice,
            auto_detect=(language == "auto"),
        )
        tts_engine.play_on_desktop_background(audio_bytes)
        is_tamil = tts_engine.detect_is_tamil(text) or (selected_voice and "ta-" in selected_voice)
        return {
            "success": True,
            "spoken": True,
            "language": "Tamil" if is_tamil else "English",
            "voice": selected_voice or (tts_engine.default_tamil_voice if is_tamil else tts_engine.default_english_voice),
            "text_length": len(text),
        }
    except Exception as e:
        return {"success": False, "error": f"Failed to synthesize or speak audio: {str(e)}"}


def register_tts_tools():
    """Register TTS speech tools in the central tool registry."""
    registry.add(Spec(
        "native.audio.speak",
        "Speak a message aloud on the laptop speakers using neural text-to-speech. Supports native Tamil (தமிழ்) and English with automatic script detection.",
        "native",
        "action",
        {
            "type": "object",
            "properties": {
                "text": {"type": "string", "description": "The text to speak aloud in Tamil or English."},
                "language": {
                    "type": "string",
                    "description": "Language choice: 'auto' (detects Tamil Unicode script automatically), 'tamil', or 'english'.",
                    "default": "auto",
                },
                "voice": {
                    "type": "string",
                    "description": "Specific voice ID (e.g. 'ta-IN-ValluvarNeural', 'ta-IN-PallaviNeural', 'en-IN-NeerjaNeural'). Defaults to 'auto'.",
                    "default": "auto",
                },
            },
            "required": ["text"],
        },
        tool_speak_text,
    ))
