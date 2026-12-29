from unittest.mock import patch

from django.test import SimpleTestCase

from services.amazon import amazon_import_service as service
from services.amazon.ai_review_listing import (
    REVIEW_DATA_BLOCK_CATALOG,
    REVIEW_JUDGMENT_RULES_DEFAULT,
    REVIEW_PROHIBITED_CONTENT_DEFAULT,
    REVIEW_PROMPT_SCHEMA_DEFAULT,
    REVIEW_ROLE_RULE_DEFAULT,
    render_review_prompt,
    render_review_prompt_for_candidate,
    validate_review_prompt_schema,
)


class AiReviewPromptDefaultsTests(SimpleTestCase):
    def test_review_defaults_have_one_prompt_and_three_fixed_blocks(self):
        schema = REVIEW_PROMPT_SCHEMA_DEFAULT
        stages = schema["stages"]
        blocks = stages["review"]

        self.assertEqual(list(stages), ["review"])
        self.assertEqual(
            [block["id"] for block in blocks],
            [
                "review.role_guardrails",
                "review.prohibited_content",
                "review.judgment_rules",
            ],
        )
        self.assertEqual([block["type"] for block in blocks], [
            "rule",
            "data",
            "data",
        ])
        self.assertEqual(blocks[0]["content"], REVIEW_ROLE_RULE_DEFAULT)
        self.assertIn("8 年经验", blocks[0]["content"])
        self.assertIn("不要给出任何建议", blocks[0]["content"])

    def test_two_review_data_sources_are_editable_and_complete(self):
        self.assertEqual(
            set(REVIEW_DATA_BLOCK_CATALOG),
            {"review.prohibited_content", "review.judgment_rules"},
        )
        self.assertTrue(
            all(
                item["editable_source"]
                for item in REVIEW_DATA_BLOCK_CATALOG.values()
            )
        )
        self.assertTrue(
            REVIEW_PROHIBITED_CONTENT_DEFAULT.startswith(
                "一、违禁内容筛查范围——违禁词"
            )
        )
        self.assertIn("13.8、特殊产品类", REVIEW_PROHIBITED_CONTENT_DEFAULT)
        self.assertTrue(REVIEW_JUDGMENT_RULES_DEFAULT.startswith("二、判定原则"))
        self.assertIn("[高风险]", REVIEW_JUDGMENT_RULES_DEFAULT)
        self.assertIn("四、产品信息", REVIEW_JUDGMENT_RULES_DEFAULT)

    def test_rule_content_is_editable_but_prompt_keeps_fixed_order(self):
        schema = {
            "version": 1,
            "stages": {
                "review": [
                    {
                        "id": "review.role_guardrails",
                        "type": "rule",
                        "content": "  自定义审核角色与边界。  ",
                    }
                ]
            },
        }

        normalized = validate_review_prompt_schema(schema)
        blocks = normalized["stages"]["review"]
        self.assertEqual(blocks[0]["content"], "自定义审核角色与边界。")
        self.assertEqual(
            [block["source"] for block in blocks[1:]],
            ["review.prohibited_content", "review.judgment_rules"],
        )
        rendered = render_review_prompt(
            schema,
            "违禁内容测试",
            "判定规则测试",
        )
        self.assertEqual(
            rendered["text"],
            "自定义审核角色与边界。\n\n违禁内容测试\n\n判定规则测试",
        )

    def test_review_prompt_rejects_multiple_stages(self):
        with self.assertRaisesMessage(
            ValueError,
            "审核 Prompt 只能包含一个审核阶段",
        ):
            validate_review_prompt_schema(
                {
                    "stages": {
                        "review": [],
                        "title": [],
                    }
                }
            )

    def test_review_prompt_injects_candidate_listing_into_product_section(self):
        rendered = render_review_prompt_for_candidate(
            REVIEW_PROMPT_SCHEMA_DEFAULT,
            "违禁内容测试",
            REVIEW_JUDGMENT_RULES_DEFAULT,
            {
                "index": 2,
                "title": "Candidate title two",
                "bullets": ["Bullet A", "Bullet B"],
                "keywords": ["search one", "search two"],
            },
        )

        self.assertEqual(rendered["candidate_index"], 2)
        self.assertTrue(rendered["text"].startswith(REVIEW_ROLE_RULE_DEFAULT))
        self.assertIn("标题：\nCandidate title two", rendered["text"])
        self.assertIn("1. Bullet A\n2. Bullet B", rendered["text"])
        self.assertIn("search one\nsearch two", rendered["text"])
        self.assertNotIn("标题：\n***", rendered["text"])


class AiReviewConfigStorageTests(SimpleTestCase):
    class FakeCursor:
        def __init__(self, calls):
            self.calls = calls

        def __enter__(self):
            return self

        def __exit__(self, *_args):
            return False

        def execute(self, sql, params=None):
            self.calls.append((sql, params))

        def fetchall(self):
            return []

    class FakeConnection:
        def __init__(self):
            self.calls = []

        def cursor(self):
            return AiReviewConfigStorageTests.FakeCursor(self.calls)

        def commit(self):
            return None

        def rollback(self):
            return None

        def close(self):
            return None

    def test_review_payload_uses_review_schema_and_sources(self):
        connection = self.FakeConnection()
        with patch.object(
            service,
            "connect_db",
            return_value=connection,
        ):
            payload = service.get_ai_review_config_payload()

        self.assertEqual(payload["config_scope"], "review")
        self.assertEqual(
            payload["stage_meta"],
            [
                {
                    "key": "review",
                    "label": "Listing 风险审核",
                    "role": "user",
                }
            ],
        )
        self.assertEqual(
            payload["listing_prompt_schema"]["value"],
            REVIEW_PROMPT_SCHEMA_DEFAULT,
        )
        self.assertEqual(
            payload["review_prohibited_content"]["value"],
            REVIEW_PROHIBITED_CONTENT_DEFAULT,
        )
        self.assertEqual(
            payload["review_judgment_rules"]["value"],
            REVIEW_JUDGMENT_RULES_DEFAULT,
        )
        self.assertNotIn("banned_words", payload)

    def test_review_save_uses_dedicated_storage_keys(self):
        connection = self.FakeConnection()
        edited_schema = {
            "version": 1,
            "stages": {
                "review": [
                    {
                        "id": "review.role_guardrails",
                        "type": "rule",
                        "content": "审核角色自定义内容",
                    }
                ]
            },
        }
        payload = {
            "ai_model_config": {
                "provider": "chatgpt",
                "model": "gpt-6.3-astra",
                "base_url": "https://relay.example.com/v1",
                "reasoning_effort": "high",
                "extra_body": {},
                "api_keys": ["relay-key"],
            },
            "listing_prompt_schema": edited_schema,
            "review_prohibited_content": "违禁内容自定义",
            "review_judgment_rules": "判定规则自定义",
        }
        with patch.object(
            service,
            "connect_db",
            return_value=connection,
        ):
            service.save_ai_review_config_values(
                payload,
                {"id": 1, "user_name": "tester"},
            )

        inserts = [
            params
            for sql, params in connection.calls
            if "INSERT INTO erp_ai_prompt_config" in sql
        ]
        keys = {params[0] for params in inserts}
        self.assertEqual(
            keys,
            {
                "ai_review_model_config",
                "ai_review_prompt_schema",
                "ai_review_prohibited_content",
                "ai_review_judgment_rules",
            },
        )
