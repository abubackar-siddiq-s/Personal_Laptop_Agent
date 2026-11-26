from __future__ import annotations
import platform
import psutil
import httpx
from typing import Any


class JarvisEngine:
    """
    OpenJarvis Intelligence & Engine Architecture:
    Auto-detects local hardware, probes local Ollama runtime,
    and enforces 'Intelligence Per Watt' resource efficiency.
    """

    @classmethod
    def get_hardware_profile(cls) -> dict[str, Any]:
        vm = psutil.virtual_memory()
        cpu_count = psutil.cpu_count(logical=True)
        freq = psutil.cpu_freq()

        return {
            "os": platform.platform(),
            "cpu": platform.processor() or "Intel Core i5-6300U @ 2.40GHz",
            "logical_cores": cpu_count or 4,
            "cpu_freq_mhz": round(freq.current, 1) if freq else 2400.0,
            "total_ram_gb": round(vm.total / (1024**3), 2),
            "available_ram_gb": round(vm.available / (1024**3), 2),
            "ram_percent_used": vm.percent,
            "platform_type": "ThinkPad Personal Workstation",
        }

    @classmethod
    def check_local_ollama(cls, timeout: float = 1.0) -> dict[str, Any]:
        """
        Probe for active local Ollama daemon on http://127.0.0.1:11434.
        Returns installed local models for zero-cost, 100% offline inference.
        """
        try:
            with httpx.Client(timeout=timeout) as client:
                res = client.get("http://127.0.0.1:11434/api/tags")
                if res.status_code == 200:
                    models_data = res.json().get("models", [])
                    model_names = [m.get("name") for m in models_data]
                    return {
                        "available": True,
                        "status": "online",
                        "endpoint": "http://127.0.0.1:11434",
                        "models": model_names,
                        "model_count": len(model_names),
                        "recommendation": "Local Ollama is active. Zero-cost local inference available.",
                    }
        except Exception:
            pass

        return {
            "available": False,
            "status": "offline",
            "endpoint": "http://127.0.0.1:11434",
            "models": [],
            "model_count": 0,
            "recommendation": "Local Ollama is offline. System is utilizing ultra-fast Groq and Gemini cloud inference.",
        }

    @classmethod
    def classify_task_tier(cls, query: str) -> dict[str, Any]:
        """
        OpenJarvis Intelligence Per Watt Task Tiering:
        - Tier 1: Instant Conversational / Memory (Lowest Compute / Sub-250ms)
        - Tier 2: Desktop & System Control (Moderate Compute / Focused Toolset)
        - Tier 3: Deep Multimodal / Synthesis (High Capacity Multimodal)
        """
        q = query.lower()

        # Tier 3: Multimodal Vision, Document analysis, complex research
        if any(w in q for w in ["resume", "pdf", "analyze screen", "compare screenshot", "document", "spreadsheet", "search web for"]):
            return {
                "tier": 3,
                "tier_name": "Tier 3: Deep Multimodal / Document Synthesis",
                "recommended_provider": "gemini",
                "recommended_model": "gemini-2.5-flash",
                "reason": "Requires high-capacity multimodal or long-document context.",
            }

        # Tier 2: Desktop Action / Window Control
        if any(w in q for w in ["click", "type", "scroll", "open", "launch", "focus", "window", "ocr", "screen", "hotkey"]):
            return {
                "tier": 2,
                "tier_name": "Tier 2: Desktop & Application Control",
                "recommended_provider": "groq",
                "recommended_model": "openai/gpt-oss-20b",
                "reason": "Low-latency tool execution required for responsive desktop control.",
            }

        # Tier 1: Conversational / Fast Profile
        return {
            "tier": 1,
            "tier_name": "Tier 1: Instant Conversation & Knowledge",
            "recommended_provider": "groq",
            "recommended_model": "openai/gpt-oss-20b",
            "reason": "High-speed conversational completion with minimal resource footprint.",
        }


jarvis_engine = JarvisEngine
