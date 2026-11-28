"""Text-to-Speech (TTS) Engine supporting Tamil (India/Sri Lanka/SG) and English Neural Voices.

Uses Microsoft Edge TTS Neural speech models:
- Zero API key required
- Free, high-fidelity neural voices
- Dedicated Tamil support (ta-IN-ValluvarNeural, ta-IN-PallaviNeural, etc.)
- Automatic script and language detection (Tamil Unicode block \\u0B80-\\u0BFF)
- Markdown sanitization for conversational speech output
- Native Windows laptop speaker playback via winmm MCI
"""

import asyncio
import io
import logging
import os
import re
import tempfile
import threading
from typing import Dict, List, Optional
import edge_tts

logger = logging.getLogger(__name__)

# Curated High-Fidelity Voice Presets
CURATED_VOICES = [
    {
        "id": "en-GB-RyanNeural",
        "name": "J.A.R.V.I.S. (Iron Man AI - British Male)",
        "locale": "en-GB",
        "gender": "Male",
        "language": "English",
        "is_tamil": False,
        "is_default_english": True,
    },
    {
        "id": "ta-IN-ValluvarNeural",
        "name": "Valluvar (Tamil - India, Male)",
        "locale": "ta-IN",
        "gender": "Male",
        "language": "Tamil",
        "is_tamil": True,
        "is_default_tamil": True,
    },
    {
        "id": "ta-IN-PallaviNeural",
        "name": "Pallavi (Tamil - India, Female)",
        "locale": "ta-IN",
        "gender": "Female",
        "language": "Tamil",
        "is_tamil": True,
        "is_default_tamil": False,
    },
    {
        "id": "en-GB-ThomasNeural",
        "name": "Thomas (British Male - Formal)",
        "locale": "en-GB",
        "gender": "Male",
        "language": "English",
        "is_tamil": False,
        "is_default_english": False,
    },
    {
        "id": "ta-LK-KumarNeural",
        "name": "Kumar (Tamil - Sri Lanka, Male)",
        "locale": "ta-LK",
        "gender": "Male",
        "language": "Tamil",
        "is_tamil": True,
        "is_default_tamil": False,
    },
    {
        "id": "ta-LK-SaranyaNeural",
        "name": "Saranya (Tamil - Sri Lanka, Female)",
        "locale": "ta-LK",
        "gender": "Female",
        "language": "Tamil",
        "is_tamil": True,
        "is_default_tamil": False,
    },
    {
        "id": "ta-SG-VenbaNeural",
        "name": "Venba (Tamil - Singapore, Female)",
        "locale": "ta-SG",
        "gender": "Female",
        "language": "Tamil",
        "is_tamil": True,
        "is_default_tamil": False,
    },
    {
        "id": "en-IN-NeerjaNeural",
        "name": "Neerja (English - India, Female)",
        "locale": "en-IN",
        "gender": "Female",
        "language": "English",
        "is_tamil": False,
        "is_default_english": False,
    },
    {
        "id": "en-IN-PrabhatNeural",
        "name": "Prabhat (English - India, Male)",
        "locale": "en-IN",
        "gender": "Male",
        "language": "English",
        "is_tamil": False,
        "is_default_english": False,
    },
    {
        "id": "en-US-JennyNeural",
        "name": "Jenny (English - US, Female)",
        "locale": "en-US",
        "gender": "Female",
        "language": "English",
        "is_tamil": False,
        "is_default_english": False,
    },
    {
        "id": "en-US-GuyNeural",
        "name": "Guy (English - US, Male)",
        "locale": "en-US",
        "gender": "Male",
        "language": "English",
        "is_tamil": False,
        "is_default_english": False,
    },
]

TAMIL_UNICODE_PATTERN = re.compile(r"[\u0B80-\u0BFF]")


class TTSEngine:
    """Central Text-to-Speech Engine with Tamil script detection and dual-language routing."""

    def __init__(self):
        self.default_tamil_voice = "ta-IN-ValluvarNeural"
        self.default_english_voice = "en-GB-RyanNeural"
        self._cached_voices: Optional[List[Dict]] = None
        self._play_lock = threading.Lock()

    def detect_is_tamil(self, text: str) -> bool:
        """Returns True if text contains Tamil Unicode script characters."""
        if not text:
            return False
        return bool(TAMIL_UNICODE_PATTERN.search(text))

    def resolve_voice(self, text: str, requested_voice: Optional[str] = None, auto_detect: bool = True) -> str:
        """Determines the most appropriate voice based on script detection or user choice."""
        if requested_voice and requested_voice != "auto":
            return requested_voice

        if auto_detect and self.detect_is_tamil(text):
            return self.default_tamil_voice

        return self.default_english_voice

    def clean_text_for_speech(self, text: str) -> str:
        """Strips markdown syntax, URLs, and code blocks to produce natural speech."""
        if not text:
            return ""

        # Remove code blocks ```...```
        cleaned = re.sub(r"```[\s\S]*?```", " [code omitted] ", text)

        # Remove inline code `...`
        cleaned = re.sub(r"`([^`]+)`", r"\1", cleaned)

        # Remove images ![alt](url) and links [text](url) -> text
        cleaned = re.sub(r"!\[.*?\]\(.*?\)", "", cleaned)
        cleaned = re.sub(r"\[(.*?)\]\(.*?\)", r"\1", cleaned)

        # Remove URLs
        cleaned = re.sub(r"https?://\S+|www\.\S+", "", cleaned)

        # Remove Markdown headings (#, ##, ###)
        cleaned = re.sub(r"^[#\s]+", "", cleaned, flags=re.MULTILINE)

        # Remove Markdown bullet points (*, -, +)
        cleaned = re.sub(r"^\s*[-*+]\s+", "", cleaned, flags=re.MULTILINE)

        # Remove Markdown blockquotes (> )
        cleaned = re.sub(r"^\s*>\s*", "", cleaned, flags=re.MULTILINE)

        # Remove bold/italic markers (**, *, __)
        cleaned = re.sub(r"\*\*([^*]+)\*\*", r"\1", cleaned)
        cleaned = re.sub(r"\*([^*]+)\*", r"\1", cleaned)
        cleaned = re.sub(r"__([^_]+)__", r"\1", cleaned)
        cleaned = re.sub(r"(?<=\s)_([^_]+)_(?=\s)", r"\1", cleaned)

        # Remove horizontal rules
        cleaned = re.sub(r"^[-*_]{3,}\s*$", "", cleaned, flags=re.MULTILINE)

        # Remove table lines
        cleaned = re.sub(r"\|.*\|", "", cleaned)

        # Collapse excess whitespace
        cleaned = re.sub(r"\s+", " ", cleaned).strip()

        return cleaned

    async def synthesize(
        self,
        text: str,
        voice: Optional[str] = None,
        rate: str = "+0%",
        pitch: str = "+0Hz",
        volume: str = "+0%",
        auto_detect: bool = True,
    ) -> bytes:
        """Synthesizes text into MP3 audio bytes using Edge TTS neural models."""
        cleaned_text = self.clean_text_for_speech(text)
        if not cleaned_text:
            raise ValueError("Text is empty after sanitization")

        selected_voice = self.resolve_voice(cleaned_text, requested_voice=voice, auto_detect=auto_detect)
        logger.info("TTS Synthesizing with voice '%s' (text length: %d)", selected_voice, len(cleaned_text))

        # Refined Iron Man J.A.R.V.I.S. pitch adjustment
        actual_pitch = pitch
        if ("RyanNeural" in selected_voice or "en-GB" in selected_voice) and (pitch == "+0Hz" or not pitch):
            actual_pitch = "-3Hz"

        communicate = edge_tts.Communicate(
            text=cleaned_text,
            voice=selected_voice,
            rate=rate,
            pitch=actual_pitch,
            volume=volume,
        )

        audio_buffer = io.BytesIO()
        async for chunk in communicate.stream():
            if chunk["type"] == "audio":
                audio_buffer.write(chunk["data"])

        return audio_buffer.getvalue()

    async def get_available_voices(self) -> List[Dict]:
        """Returns the curated list of voices plus any cached edge-tts voices."""
        if self._cached_voices:
            return self._cached_voices

        try:
            raw_voices = await edge_tts.list_voices()
            voices_list = []
            for v in raw_voices:
                locale = v.get("Locale", "")
                is_tamil = locale.startswith("ta-")
                is_english = locale.startswith("en-")
                # Include all Tamil voices and select popular English voices
                if is_tamil or locale in ["en-IN", "en-US", "en-GB"]:
                    voices_list.append({
                        "id": v.get("ShortName"),
                        "name": f"{v.get('FriendlyName', v.get('ShortName'))}",
                        "locale": locale,
                        "gender": v.get("Gender"),
                        "language": "Tamil" if is_tamil else "English",
                        "is_tamil": is_tamil,
                        "is_default_tamil": (v.get("ShortName") == self.default_tamil_voice),
                        "is_default_english": (v.get("ShortName") == self.default_english_voice),
                    })
            # Prioritize curated voices at top
            curated_ids = {c["id"] for c in CURATED_VOICES}
            combined = CURATED_VOICES + [v for v in voices_list if v["id"] not in curated_ids]
            self._cached_voices = combined
            return combined
        except Exception as e:
            logger.warning("Could not fetch full edge-tts voices, using curated list: %s", e)
            return CURATED_VOICES

    def play_on_desktop_sync(self, audio_bytes: bytes) -> bool:
        """Plays MP3 audio directly through the laptop speakers using Windows native MCI."""
        with self._play_lock:
            temp_path = None
            try:
                # Write to temporary file
                fd, temp_path = tempfile.mkstemp(suffix=".mp3")
                os.write(fd, audio_bytes)
                os.close(fd)

                import ctypes
                winmm = ctypes.windll.winmm
                alias = f"laptop_tts_{threading.get_ident()}"

                # Open audio stream in MCI
                open_cmd = f'open "{temp_path}" type mpegvideo alias {alias}'
                res = winmm.mciSendStringW(open_cmd, None, 0, None)
                if res != 0:
                    logger.warning("MCI open failed with code %d, trying fallback player", res)
                    return self._play_powershell_fallback(temp_path)

                # Play wait
                winmm.mciSendStringW(f"play {alias} wait", None, 0, None)
                winmm.mciSendStringW(f"close {alias}", None, 0, None)
                return True
            except Exception as ex:
                logger.error("Failed to play audio on desktop: %s", ex)
                if temp_path and os.path.exists(temp_path):
                    return self._play_powershell_fallback(temp_path)
                return False
            finally:
                if temp_path and os.path.exists(temp_path):
                    try:
                        os.remove(temp_path)
                    except Exception:
                        pass

    def _play_powershell_fallback(self, file_path: str) -> bool:
        """Fallback playback using PowerShell System.Windows.Media.MediaPlayer."""
        try:
            import subprocess
            cmd = [
                "powershell",
                "-NoProfile",
                "-Command",
                f"Add-Type -AssemblyName presentationCore; "
                f"$m = New-Object System.Windows.Media.MediaPlayer; "
                f"$m.Open('{file_path}'); "
                f"$m.Play(); "
                f"Start-Sleep -Milliseconds 500; "
                f"while($m.NaturalDuration.HasTimeSpan -and $m.Position -lt $m.NaturalDuration.TimeSpan){{ Start-Sleep -Milliseconds 250 }}"
            ]
            subprocess.run(cmd, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, check=False)
            return True
        except Exception as e:
            logger.error("PowerShell audio player fallback failed: %s", e)
            return False

    def play_on_desktop_background(self, audio_bytes: bytes):
        """Asynchronously plays audio on laptop speakers in a separate background thread."""
        t = threading.Thread(target=self.play_on_desktop_sync, args=(audio_bytes,), daemon=True)
        t.start()


tts_engine = TTSEngine()
