import json
from unittest.mock import patch

from django.test import SimpleTestCase

from services.amazon import amazon_import_service as service
from services.amazon.ai_review_listing import (
    REVIEW_JUDGMENT_RULES_DEFAULT,
    REVIEW_PROHIBITED_CONTENT_DEFAULT,
    REVIEW_PROMPT_SCHEMA_DEFAULT,
)


class AiListingReviewWorkerTests(SimpleTestCase):
    def test_review_worker_sends_one_weather_free_prompt_per_candidate(self):
        task = {
            "id": 9,
            "product_id": 3,
            "candidates_json": json.dumps(
                [
                    {
                        "index": 1,
                        "title": "First title",
                        "bullets": ["First A", "First B"],
                        "keywords": ["first keyword"],
                    },
                    {
                        "index": 2,
                        "title": "Second title",
                        "bullets": ["Second A", "Second B"],
                        "keywords": ["second keyword"],
                    },
                ],
                ensure_ascii=False,
            ),
        }
        snapshot = {
            "listing_prompt_schema": {
                "value": REVIEW_PROMPT_SCHEMA_DEFAULT,
            },
            "review_prohibited_content": {
                "value": REVIEW_PROHIBITED_CONTENT_DEFAULT,
            },
            "review_judgment_rules": {
                "value": REVIEW_JUDGMENT_RULES_DEFAULT,
            },
        }
        runtime = {
            "provider": "chatgpt",
            "model": "gpt-6.3-astra",
            "api_base": "https://relay.example.com/v1",
            "reasoning_effort": "high",
            "extra_body": {},
            "api_keys": ["relay-key"],
        }
        with patch.object(
            service,
            "get_ai_review_config_snapshot",
            return_value=snapshot,
        ), patch.object(
            service,
            "get_ai_runtime_config",
            return_value=runtime,
        ), patch.object(
            service,
            "next_ai_api_key",
            return_value="relay-key",
        ), patch.object(
            service,
            "provider_call_ai_chat",
            side_effect=["[高风险] 第一份", "[无明显] 第二份"],
        ) as provider_call, patch.object(
            service,
            "finish_ai_listing_review_task",
        ) as finish_review:
            service.process_ai_listing_review_task(task)

        self.assertEqual(provider_call.call_count, 2)
        for call, expected_title, forbidden_title in zip(
            provider_call.call_args_list,
            ("First title", "Second title"),
            ("Second title", "First title"),
        ):
            messages = call.args[0]
            self.assertEqual(len(messages), 1)
            self.assertEqual(messages[0]["role"], "user")
            self.assertIn(expected_title, messages[0]["content"])
            self.assertNotIn(forbidden_title, messages[0]["content"])
            self.assertEqual(call.kwargs["model"], "gpt-6.3-astra")
            self.assertEqual(call.kwargs["provider"], "chatgpt")
            self.assertEqual(
                call.kwargs["api_base"],
                "https://relay.example.com/v1",
            )

        finish_review.assert_called_once()
        task_id, result = finish_review.call_args.args
        self.assertEqual(task_id, 9)
        self.assertEqual(
            [(item["index"], item["text"]) for item in result["candidates"]],
            [(1, "[高风险] 第一份"), (2, "[无明显] 第二份")],
        )
        self.assertEqual(result["model"], "gpt-6.3-astra")
