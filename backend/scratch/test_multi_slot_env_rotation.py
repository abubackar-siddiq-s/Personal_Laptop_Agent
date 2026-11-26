"""
Comprehensive Unit Test Suite for Multi-Key Environment Slots & Zero-Downtime Provider Failover
Tests:
1. Parsing of multi-key slots including user typos (gemin_primary, gemini_dackup, gemini_extra, etc.)
2. Discovery and priority ranking in find_env_credentials()
3. Automatic database ingestion with Windows DPAPI encryption via CredentialManager.import_env_credentials()
4. In-flight multi-key rotation on HTTP 429 (rate limit)
5. In-flight multi-key rotation on HTTP 401 (auth failure)
6. In-flight multi-key rotation on network timeout / network error
7. Automatic cross-provider fallback when all keys for a provider are exhausted
"""
import asyncio
import os
import sys
import unittest
from unittest.mock import patch, AsyncMock

# Add backend to sys.path
sys.path.insert(0, os.path.abspath(os.path.join(os.path.dirname(__file__), "..")))
os.environ["LAPTOP_AI_TEST_MODE"] = "1"

from app.core.config import settings
from app.core.db import init_db, conn
from app.core.credential_manager import (
    CredentialManager,
    parse_env_key,
    find_env_credentials,
    compute_fingerprint,
)
from app.providers.router import (
    chat_turn,
    RateLimitError,
    AuthError,
    KeyRateLimitError,
    ProviderServerError,
    TurnResult,
    get_key,
)
from app.core.agent import AgentEngine, ToolExecutionRecord


class TestMultiSlotEnvRotation(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        init_db()

    def setUp(self):
        # Clear database provider credentials before each test
        with conn() as c:
            c.execute("DELETE FROM provider_credentials")
            c.execute("DELETE FROM provider_telemetry")

    def test_01_parse_env_key_typo_tolerance_and_roles(self):
        """Test parsing of user-specified slots with typo tolerance and numbered roles."""
        # 1. Gemini primary with typo 'gemin_primary'
        p1 = parse_env_key("gemin_primary", "AIzaSyPrimary11111111111111")
        self.assertIsNotNone(p1)
        self.assertEqual(p1["provider"], "gemini")
        self.assertEqual(p1["priority"], 1)
        self.assertTrue(p1["is_primary"])
        self.assertIn("Primary", p1["display_name"])

        # 2. Gemini backup with typo 'gemini_dackup'
        p2 = parse_env_key("gemini_dackup", "AIzaSyBackup22222222222222")
        self.assertIsNotNone(p2)
        self.assertEqual(p2["provider"], "gemini")
        self.assertEqual(p2["priority"], 10)
        self.assertFalse(p2["is_primary"])
        self.assertIn("Backup", p2["display_name"])

        # 3. Gemini extra
        p3 = parse_env_key("gemini_extra", "AIzaSyExtra333333333333333")
        self.assertIsNotNone(p3)
        self.assertEqual(p3["provider"], "gemini")
        self.assertEqual(p3["priority"], 21)
        self.assertFalse(p3["is_primary"])

        # 4. Numbered slot: GEMINI_EXTRA_2
        p4 = parse_env_key("GEMINI_EXTRA_2", "AIzaSyExtra444444444444444")
        self.assertIsNotNone(p4)
        self.assertEqual(p4["provider"], "gemini")
        self.assertEqual(p4["priority"], 22)
        self.assertFalse(p4["is_primary"])

        # 5. Groq primary and backup
        g1 = parse_env_key("groq_primary", "gsk_groq_pri_1111111111111")
        self.assertEqual(g1["provider"], "groq")
        self.assertEqual(g1["priority"], 1)
        self.assertTrue(g1["is_primary"])

        g2 = parse_env_key("groq_backup", "gsk_groq_bkp_2222222222222")
        self.assertEqual(g2["provider"], "groq")
        self.assertEqual(g2["priority"], 10)
        self.assertFalse(g2["is_primary"])

        # 6. Non-credential variables ignored
        self.assertIsNone(parse_env_key("GEMINI_QUOTA_SCOPE", "project-123"))
        self.assertIsNone(parse_env_key("DEFAULT_MODEL", "gemini-2.5-flash"))
        self.assertIsNone(parse_env_key("DATABASE_PATH", "data/laptop_ai.db"))

    def test_02_find_env_credentials_discovery_and_deduplication(self):
        """Test discovery across env vars and deduplication of identical keys."""
        mock_env = {
            "gemin_primary": "AIzaSyUniqueKey111111111111",
            "gemini_dackup": "AIzaSyUniqueKey222222222222",
            "gemini_extra": "AIzaSyUniqueKey333333333333",
            "GEMINI_API_KEY": "AIzaSyUniqueKey111111111111", # Duplicate of primary!
        }
        with patch("dotenv.dotenv_values", return_value={}), \
             patch("app.core.config.settings.gemini_api_key", ""), \
             patch("app.core.config.settings.gemini_primary", ""), \
             patch("app.core.config.settings.gemini_backup", ""), \
             patch("app.core.config.settings.gemini_extra", ""), \
             patch("app.core.config.settings.gemini_extra_2", ""), \
             patch.dict(os.environ, mock_env, clear=False):
            creds = find_env_credentials("gemini")
            # Should have 3 unique credentials (duplicate AIzaSyUniqueKey111111111111 deduplicated)
            self.assertEqual(len(creds), 3)
            # Primary must be first
            self.assertTrue(creds[0]["is_primary"])
            self.assertEqual(creds[0]["priority"], 1)
            self.assertEqual(creds[0]["api_key"], "AIzaSyUniqueKey111111111111")

            # Backup should be second
            self.assertEqual(creds[1]["priority"], 10)
            self.assertEqual(creds[1]["api_key"], "AIzaSyUniqueKey222222222222")

            # Extra should be third
            self.assertEqual(creds[2]["priority"], 21)
            self.assertEqual(creds[2]["api_key"], "AIzaSyUniqueKey333333333333")

    def test_03_import_env_credentials_database_ingestion(self):
        """Test automatic ingestion of multi-key slots into DPAPI database store."""
        mock_env = {
            "groq_primary": "gsk_live_mock_groq_key_111111",
            "groq_backup": "gsk_live_mock_groq_key_222222",
            "groq_extra": "gsk_live_mock_groq_key_333333",
        }
        with patch("dotenv.dotenv_values", return_value={}), \
             patch("app.core.config.settings.groq_api_key", ""), \
             patch.dict(os.environ, mock_env, clear=False):
            res = CredentialManager.import_env_credentials()
            self.assertGreaterEqual(res["count"], 3)

            # Verify in DB
            with conn() as c:
                rows = c.execute(
                    "SELECT id, key_name, priority, is_primary, enabled, status FROM provider_credentials WHERE provider='groq' ORDER BY is_primary DESC, priority ASC"
                ).fetchall()
                self.assertEqual(len(rows), 3)
                # Primary key verified
                self.assertTrue(rows[0]["is_primary"])
                self.assertEqual(rows[0]["priority"], 1)
                self.assertIn("Primary", rows[0]["key_name"])

                # Backup key verified
                self.assertFalse(rows[1]["is_primary"])
                self.assertEqual(rows[1]["priority"], 10)
                self.assertIn("Backup", rows[1]["key_name"])

                # Extra key verified
                self.assertFalse(rows[2]["is_primary"])
                self.assertEqual(rows[2]["priority"], 21)
                self.assertIn("Extra", rows[2]["key_name"])

    def test_04_inflight_rotation_across_three_keys_on_429(self):
        """Test in-flight rotation: Primary 429 -> Backup 429 -> Extra 200 (Success)."""
        # Add 3 keys for Groq: primary, backup, extra
        c1 = CredentialManager.add_credential("groq", "TEST_Groq_Pri", "gsk_rot_key_111111", priority=1, is_primary=True)
        c2 = CredentialManager.add_credential("groq", "TEST_Groq_Bkp", "gsk_rot_key_222222", priority=10, is_primary=False)
        c3 = CredentialManager.add_credential("groq", "TEST_Groq_Ext", "gsk_rot_key_333333", priority=20, is_primary=False)

        call_log = []

        async def mock_openai_turn(client, provider, model, key, messages, tools, system_instruction, cred_id=""):
            call_log.append(key)
            if key == "gsk_rot_key_111111":
                raise KeyRateLimitError(provider="groq", model=model, wait_seconds=30.0, is_shared_quota=False, message="HTTP 429: Key 1 Rate Limit")
            elif key == "gsk_rot_key_222222":
                raise KeyRateLimitError(provider="groq", model=model, wait_seconds=30.0, is_shared_quota=False, message="HTTP 429: Key 2 Rate Limit")
            elif key == "gsk_rot_key_333333":
                return TurnResult(content="SUCCESS_FROM_EXTRA_KEY_3")
            raise RuntimeError("Unexpected key")

        with patch("app.providers.router._openai_compatible_turn", side_effect=mock_openai_turn):
            res = asyncio.run(chat_turn("groq", "openai/gpt-oss-20b", [{"role": "user", "content": "hello"}]))

        self.assertEqual(res.content, "SUCCESS_FROM_EXTRA_KEY_3")
        self.assertEqual(len(call_log), 3)
        self.assertEqual(call_log[0], "gsk_rot_key_111111")
        self.assertEqual(call_log[1], "gsk_rot_key_222222")
        self.assertEqual(call_log[2], "gsk_rot_key_333333")

    def test_05_inflight_rotation_on_401_auth_error(self):
        """Test in-flight rotation: Primary 401 (marked invalid) -> Backup 200 (Success)."""
        c1 = CredentialManager.add_credential("gemini", "TEST_Gem_Pri_401", "AIza_bad_auth_key_111", priority=1, is_primary=True)
        c2 = CredentialManager.add_credential("gemini", "TEST_Gem_Bkp_200", "AIza_good_auth_key_222", priority=10, is_primary=False)

        call_log = []

        async def mock_gemini_turn(client, model, key, messages, tools, system_instruction, cred_id=""):
            call_log.append(key)
            if key == "AIza_bad_auth_key_111":
                raise AuthError(provider="gemini", message="HTTP 401: API_KEY_INVALID")
            return TurnResult(content="SUCCESS_FROM_GEMINI_BACKUP")

        with patch("app.providers.router._gemini_turn", side_effect=mock_gemini_turn):
            res = asyncio.run(chat_turn("gemini", "gemini-2.5-flash", [{"role": "user", "content": "hi"}]))

        self.assertEqual(res.content, "SUCCESS_FROM_GEMINI_BACKUP")
        self.assertEqual(len(call_log), 2)
        self.assertEqual(call_log[0], "AIza_bad_auth_key_111")
        self.assertEqual(call_log[1], "AIza_good_auth_key_222")

        # Confirm c1 was marked invalid
        m1 = CredentialManager.get_credential_metadata(c1["id"])
        self.assertEqual(m1["status"], "invalid")

    def test_06_cross_provider_fallback_when_all_provider_keys_fail(self):
        """Test agent engine falls back from Groq to Gemini when all Groq keys fail."""
        c1 = CredentialManager.add_credential("groq", "TEST_Groq_1", "gsk_fail_1111111", priority=1, is_primary=True)
        c2 = CredentialManager.add_credential("groq", "TEST_Groq_2", "gsk_fail_2222222", priority=10, is_primary=False)
        c_gem = CredentialManager.add_credential("gemini", "TEST_Gem_Pri", "AIza_fallback_success_key", priority=1, is_primary=True)

        engine = AgentEngine()

        async def mock_chat_turn(provider, model, messages, tools=None, system_instruction=""):
            if provider == "groq":
                raise RateLimitError(provider="groq", model=model, wait_seconds=30.0, message="All Groq keys exhausted")
            elif provider == "gemini":
                return TurnResult(content="Response generated successfully via Gemini fallback.")
            raise RuntimeError(f"Unexpected provider {provider}")

        with patch("app.core.agent.chat_turn", side_effect=mock_chat_turn):
            res = asyncio.run(engine.run(
                user_message="Explain quantum computing briefly",
                provider="groq",
                model="openai/gpt-oss-20b"
            ))

        self.assertTrue(res.fallback_occurred)
        self.assertEqual(res.fallback_from, "groq")
        self.assertEqual(res.provider_used, "gemini")
        self.assertIn("Response generated successfully via Gemini fallback", res.reply)
        self.assertIn("Switched to **Gemini**", res.reply)

    def test_07_inflight_rotation_on_network_timeout(self):
        """Test in-flight rotation on network timeout / connection error."""
        import httpx
        c1 = CredentialManager.add_credential("groq", "TEST_Groq_Timeout_1", "gsk_timeout_key_111", priority=1, is_primary=True)
        c2 = CredentialManager.add_credential("groq", "TEST_Groq_Timeout_2", "gsk_timeout_key_222", priority=10, is_primary=False)

        call_log = []

        async def mock_turn(client, provider, model, key, messages, tools, system_instruction, cred_id=""):
            call_log.append(key)
            if key == "gsk_timeout_key_111":
                raise httpx.ConnectTimeout("Connection timed out to api.groq.com")
            return TurnResult(content="SUCCESS_AFTER_NETWORK_TIMEOUT_ROTATION")

        with patch("app.providers.router._openai_compatible_turn", side_effect=mock_turn):
            res = asyncio.run(chat_turn("groq", "openai/gpt-oss-20b", [{"role": "user", "content": "ping"}]))

        self.assertEqual(res.content, "SUCCESS_AFTER_NETWORK_TIMEOUT_ROTATION")
        self.assertEqual(len(call_log), 2)
        self.assertEqual(call_log[0], "gsk_timeout_key_111")
        self.assertEqual(call_log[1], "gsk_timeout_key_222")

    def test_08_pure_env_multi_slot_rotation_without_db(self):
        """Test in-flight rotation across pure .env multi-key slots when DB has no keys configured."""
        with conn() as c:
            c.execute("DELETE FROM provider_credentials WHERE provider='gemini'")

        mock_env = {
            "gemini_primary": "AIzaSyPureEnvKey111111111",
            "gemini_backup": "AIzaSyPureEnvKey222222222",
        }
        call_log = []

        async def mock_gemini_turn(client, model, key, messages, tools, system_instruction, cred_id=""):
            call_log.append(key)
            if key == "AIzaSyPureEnvKey111111111":
                raise KeyRateLimitError(provider="gemini", model=model, wait_seconds=30.0, is_shared_quota=False, message="HTTP 429: Key 1 Rate Limit")
            return TurnResult(content="SUCCESS_FROM_ENV_BACKUP_SLOT")

        with patch("dotenv.dotenv_values", return_value={}), \
             patch("app.core.config.settings.gemini_api_key", ""), \
             patch("app.core.config.settings.gemini_primary", ""), \
             patch("app.core.config.settings.gemini_backup", ""), \
             patch("app.core.config.settings.gemini_extra", ""), \
             patch("app.core.config.settings.gemini_extra_2", ""), \
             patch.dict(os.environ, mock_env, clear=False), \
             patch("app.providers.router._gemini_turn", side_effect=mock_gemini_turn):
            res = asyncio.run(chat_turn("gemini", "gemini-2.5-flash", [{"role": "user", "content": "hello"}]))

        self.assertEqual(res.content, "SUCCESS_FROM_ENV_BACKUP_SLOT")
        self.assertEqual(len(call_log), 2)
        self.assertEqual(call_log[0], "AIzaSyPureEnvKey111111111")
        self.assertEqual(call_log[1], "AIzaSyPureEnvKey222222222")

    def test_09_auto_provider_selection_when_no_default_provider_specified(self):
        """Test auto provider selection dynamically picks the provider with healthy keys."""
        from app.core.inference_orchestrator import ProviderSelector
        with conn() as c:
            c.execute("DELETE FROM provider_credentials")

        # Configure only Gemini key in DB
        CredentialManager.add_credential("gemini", "TEST_Gem_Pri", "AIza_gemini_only_key_111", priority=1, is_primary=True)

        with patch("dotenv.dotenv_values", return_value={}), \
             patch("app.core.config.settings.gemini_api_key", ""), \
             patch("app.core.config.settings.groq_api_key", ""), \
             patch("app.core.config.settings.openrouter_api_key", ""):
            prov, mod = asyncio.run(ProviderSelector.select_provider_for_task(preferred_provider="auto"))
            self.assertEqual(prov, "gemini")
            self.assertEqual(mod, "gemini-2.5-flash")

    def test_10_dynamic_provider_switch_when_active_provider_quota_exhausted(self):
        """When active provider quota is exhausted, auto provider selection automatically shifts to the other provider."""
        from app.core.inference_orchestrator import ProviderSelector
        with conn() as c:
            c.execute("DELETE FROM provider_credentials")

        c_groq = CredentialManager.add_credential("groq", "TEST_Groq", "gsk_groq_healthy_111", priority=1, is_primary=True)
        c_gem = CredentialManager.add_credential("gemini", "TEST_Gem", "AIza_gem_healthy_222", priority=1, is_primary=True)

        with patch("dotenv.dotenv_values", return_value={}), \
             patch("app.core.config.settings.gemini_api_key", ""), \
             patch("app.core.config.settings.groq_api_key", ""), \
             patch("app.core.config.settings.openrouter_api_key", ""):
            # 1. Before exhaustion: both eligible, groq is first candidate in general preferences
            prov1, _ = asyncio.run(ProviderSelector.select_provider_for_task(preferred_provider="auto"))
            self.assertEqual(prov1, "groq")

            # 2. Put Groq into cooldown (simulating HTTP 429 exhaustion)
            CredentialManager.record_failure(c_groq["id"], error_code="429", error_message="Rate limit reached", cooldown_seconds=60)

            # 3. Next auto selection automatically switches to Gemini without manual intervention
            prov2, mod2 = asyncio.run(ProviderSelector.select_provider_for_task(preferred_provider="auto"))
            self.assertEqual(prov2, "gemini")
            self.assertEqual(mod2, "gemini-2.5-flash")

    def test_11_unconfigured_requested_provider_seamlessly_redirects(self):
        """If user/client requests an unconfigured provider, agent automatically redirects to available provider."""
        with conn() as c:
            c.execute("DELETE FROM provider_credentials")

        # Only Gemini configured
        CredentialManager.add_credential("gemini", "TEST_Gem_Pri", "AIza_gem_active_key_111", priority=1, is_primary=True)

        engine = AgentEngine()

        async def mock_gemini_loop(model, user_message, history, executions, conversation_id, system_prompt):
            from app.core.agent import AgentResult
            return AgentResult(
                reply="Response from dynamically resolved Gemini engine",
                tool_executions=[],
                iterations=1,
                provider_used="gemini",
                model_used=model,
            )

        with patch("dotenv.dotenv_values", return_value={}), \
             patch("app.core.config.settings.gemini_api_key", ""), \
             patch("app.core.config.settings.groq_api_key", ""), \
             patch("app.core.config.settings.openrouter_api_key", ""), \
             patch.object(engine, "_run_gemini_loop", side_effect=mock_gemini_loop):
            # Client requested "groq", but only Gemini has keys
            res = asyncio.run(engine.run(
                provider="groq",
                model="auto",
                user_message="Hello"
            ))

            self.assertEqual(res.provider_used, "gemini")
            self.assertIn("Response from dynamically resolved Gemini engine", res.reply)


if __name__ == "__main__":
    unittest.main()
