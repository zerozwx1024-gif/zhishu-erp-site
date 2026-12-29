from unittest.mock import patch

from django.test import SimpleTestCase

from services.amazon import amazon_import_service as service
from services.amazon.ai_provider import (
    provider_reasoning_effort,
    token_limit_field,
)
from services.amazon.ai_model_config import (
    AI_PROVIDER_CATALOG,
    AI_REVIEW_MODEL_CONFIG_KEY,
    get_ai_model_config_storage_key,
    get_default_ai_model_config,
    normalize_ai_model_config,
    normalize_ai_model_config_scope,
)


class AiModelConfigTests(SimpleTestCase):
    def test_chatgpt_uses_max_completion_tokens_parameter(self):
        self.assertEqual(
            token_limit_field("chatgpt"),
            "max_completion_tokens",
        )
        self.assertEqual(token_limit_field("deepseek"), "max_tokens")
        self.assertEqual(
            provider_reasoning_effort("chatgpt", "max"),
            "xhigh",
        )
        self.assertEqual(
            provider_reasoning_effort("deepseek", "max"),
            "max",
        )

    def test_catalog_exposes_chatgpt_and_astra_model(self):
        providers = {item["value"]: item for item in AI_PROVIDER_CATALOG}

        self.assertEqual(providers["chatgpt"]["label"], "ChatGPT")
        self.assertEqual(
            providers["chatgpt"]["api_base"],
            "https://api.openai.com/v1",
        )
        self.assertIn(
            "gpt-6.3-astra",
            [item["value"] for item in providers["chatgpt"]["models"]],
        )

    def test_legacy_deepseek_config_inherits_provider_base_url(self):
        config = normalize_ai_model_config(
            {
                "provider": "deepseek",
                "model": "deepseek-v4-pro",
                "api_keys": ["deepseek-key"],
            }
        )

        self.assertEqual(config["base_url"], "https://api.deepseek.com")
        self.assertEqual(config["model"], "deepseek-v4-pro")
        self.assertEqual(
            config["extra_body"],
            {"thinking": {"type": "enabled"}},
        )

    def test_chatgpt_accepts_relay_base_url_and_deduplicates_keys(self):
        config = normalize_ai_model_config(
            {
                "provider": "chatgpt",
                "model": "gpt-6.3-astra",
                "base_url": "https://relay.example.com/v1/",
                "reasoning_effort": "high",
                "extra_body": {},
                "api_keys": [" relay-key ", "relay-key"],
            }
        )

        self.assertEqual(config["provider"], "chatgpt")
        self.assertEqual(config["model"], "gpt-6.3-astra")
        self.assertEqual(
            config["base_url"],
            "https://relay.example.com/v1",
        )
        self.assertEqual(config["api_keys"], ["relay-key"])
        self.assertEqual(config["extra_body"], {})

    def test_invalid_base_url_is_rejected_on_save(self):
        with self.assertRaisesMessage(
            ValueError,
            "Base URL 必须是有效的 HTTP 或 HTTPS 地址",
        ):
            normalize_ai_model_config(
                {
                    "provider": "chatgpt",
                    "model": "gpt-6.3-astra",
                    "base_url": "relay.example.com/v1",
                    "extra_body": {},
                    "api_keys": ["relay-key"],
                },
                "review",
                strict_base_url=True,
            )

    def test_review_model_has_separate_storage_and_defaults(self):
        self.assertEqual(normalize_ai_model_config_scope("review"), "review")
        self.assertEqual(normalize_ai_model_config_scope("unknown"), "generate")
        self.assertEqual(
            get_ai_model_config_storage_key("generate"),
            "ai_model_config",
        )
        self.assertEqual(
            get_ai_model_config_storage_key("review"),
            AI_REVIEW_MODEL_CONFIG_KEY,
        )
        self.assertEqual(
            get_default_ai_model_config("review"),
            {
                "provider": "chatgpt",
                "model": "gpt-6.3-astra",
                "base_url": "https://api.openai.com/v1",
                "reasoning_effort": "high",
                "extra_body": {},
                "api_keys": [],
            },
        )


class AiRuntimeConfigScopeTests(SimpleTestCase):
    def test_review_uses_custom_base_without_legacy_global_key_fallback(self):
        values = {
            "ai_model_config": {
                "provider": "chatgpt",
                "model": "gpt-6.3-astra",
                "base_url": "https://relay.example.com/v1",
                "reasoning_effort": "high",
                "extra_body": {},
                "api_keys": [],
            }
        }
        with patch.object(service, "get_prompt_config_values", return_value=values), patch.object(
            service,
            "AI_API_KEY",
            "legacy-deepseek-key",
        ):
            config = service.get_ai_runtime_config("review")

        self.assertEqual(config["api_base"], "https://relay.example.com/v1")
        self.assertEqual(config["model"], "gpt-6.3-astra")
        self.assertEqual(config["api_keys"], [])

    def test_review_save_writes_to_review_model_storage_key(self):
        executed = []

        class FakeCursor:
            def __enter__(self):
                return self

            def __exit__(self, *_args):
                return False

            def execute(self, sql, params=None):
                executed.append((sql, params))

            def fetchall(self):
                return []

        class FakeConnection:
            def cursor(self):
                return FakeCursor()

            def commit(self):
                return None

            def rollback(self):
                return None

            def close(self):
                return None

        payload = {key: "" for key in service.PROMPT_CONFIG_LABELS}
        payload["ai_model_config"] = {
            "provider": "chatgpt",
            "model": "gpt-6.3-astra",
            "base_url": "https://relay.example.com/v1",
            "reasoning_effort": "high",
            "extra_body": {},
            "api_keys": ["relay-key"],
        }
        with patch.object(
            service,
            "connect_db",
            return_value=FakeConnection(),
        ):
            service.save_prompt_config_values(
                payload,
                {"id": 1, "user_name": "tester"},
                scope="review",
            )

        inserts = [
            params
            for sql, params in executed
            if "INSERT INTO erp_ai_prompt_config" in sql
        ]
        review_inserts = [
            params
            for params in inserts
            if params and params[0] == AI_REVIEW_MODEL_CONFIG_KEY
        ]
        self.assertEqual(len(review_inserts), 1)
        self.assertIn(
            "https://relay.example.com/v1",
            review_inserts[0][1],
        )
