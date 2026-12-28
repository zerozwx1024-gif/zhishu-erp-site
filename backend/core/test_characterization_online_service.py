"""Characterization tests for the current behavior of amazon_import_service.

These tests intentionally describe the implementation as it exists today.  They
are a safety net for later refactoring, not an assertion that every observed
edge case is desirable.
"""

from __future__ import annotations

import io
import json
from contextlib import redirect_stdout
from decimal import Decimal
from unittest.mock import patch
from urllib import error as urllib_error

from django.test import SimpleTestCase

from services.amazon import amazon_import_service as service


class OnlineServicePureRuleCharacterizationTests(SimpleTestCase):
    """Lock normalize_cell/to_int/to_decimal/ASIN and banned-entry parsing."""

    def test_normalize_cell_boundaries_and_idempotence(self):
        cases = [
            (None, ""),
            ("", ""),
            ("  -  ", "-"),
            ("  00123  ", "00123"),
            (Decimal("12.50"), "12.50"),
            (12.0, "12"),
            (0, "0"),
        ]
        for raw, expected in cases:
            with self.subTest(raw=raw):
                first = service.normalize_cell(raw)
                self.assertEqual(first, expected)
                self.assertEqual(service.normalize_cell(first), first)

        long_value = " x " * 10_000
        self.assertEqual(service.normalize_cell(long_value), long_value.strip())

    def test_numeric_conversion_keeps_current_leniency(self):
        self.assertIsNone(service.to_decimal(""))
        self.assertEqual(service.to_decimal("1,234.50"), Decimal("1234.50"))
        self.assertIsNone(service.to_decimal("not-a-number"))
        with self.assertRaises(AttributeError):
            service.to_decimal(None)

        self.assertIsNone(service.to_int(""))
        self.assertEqual(service.to_int("1.9"), 1)
        self.assertEqual(service.to_int("-2"), -2)
        self.assertIsNone(service.to_int("not-a-number"))
        with self.assertRaises(AttributeError):
            service.to_int(None)

    def test_asin_normalization_accepts_only_b_prefixed_ten_character_value(self):
        self.assertTrue(service.is_valid_asin("B012345678"))
        self.assertFalse(service.is_valid_asin("b012345678"))
        self.assertFalse(service.is_valid_asin("B01234567"))
        self.assertEqual(service.normalize_asin_value(" b012345678 "), "B012345678")
        self.assertEqual(service.normalize_asin_value("B012345678"), "B012345678")
        self.assertEqual(service.normalize_asin_value(None), "")
        self.assertEqual(service.normalize_asin_value("B0123456789"), "")

    def test_split_banned_entries_is_case_insensitive_and_idempotent(self):
        value = "Ban\nban\nBrand\nBRAND\n\nSecond entry"
        first = service.split_banned_entries(value)
        self.assertEqual(first, ["Ban", "Brand", "Second entry"])
        self.assertEqual(service.split_banned_entries("\n".join(first)), first)
        self.assertEqual(service.split_banned_entries(""), [])

    def test_query_int_clamps_both_boundaries_and_rejects_non_integers(self):
        self.assertEqual(service.query_int({}, "page", 20, 1, 1000), 20)
        self.assertEqual(service.query_int({"page": ["-999"]}, "page", 20, 1, 1000), 1)
        self.assertEqual(service.query_int({"page": ["999999"]}, "page", 20, 1, 1000), 1000)
        with self.assertRaises(service.ImportValidationError) as caught:
            service.query_int({"page": ["x"]}, "page", 20, 1, 1000)
        self.assertEqual(caught.exception.status, 400)


class AmazonLinkCharacterizationTests(SimpleTestCase):
    """Lock parse_original_amazon_link URL, ASIN and failure behavior."""

    def test_supported_links_and_bare_asin(self):
        cases = [
            (
                "https://www.amazon.sa/dp/B012345678?tag=x",
                "",
                ("B012345678", "沙特"),
            ),
            (
                "https://www.amazon.ae/gp/product/b012345678",
                "",
                ("B012345678", "阿联酋"),
            ),
            ("https://www.amazon.com/dp/B012345678", "", ("B012345678", "美国")),
            ("b012345678", "沙特", ("B012345678", "沙特")),
        ]
        for link, fallback, expected in cases:
            with self.subTest(link=link):
                self.assertEqual(
                    service.parse_original_amazon_link(link, fallback),
                    expected,
                )

    def test_empty_unsupported_and_asin_without_known_country_fail(self):
        for value, fallback in [
            ("", ""),
            ("https://example.com/dp/B012345678", ""),
            ("B012345678", ""),
            ("https://www.amazon.sa/no-asin-here", ""),
        ]:
            with self.subTest(value=value, fallback=fallback):
                with self.assertRaises(service.ImportValidationError):
                    service.parse_original_amazon_link(value, fallback)


class ProductQueryCharacterizationTests(SimpleTestCase):
    """Lock build_amazon_product_query clauses, parameter order and limits."""

    def test_empty_query_has_only_base_join_and_no_where_clause(self):
        result = service.build_amazon_product_query({})
        self.assertEqual(result["where_sql"], "")
        self.assertEqual(result["params"], [])
        self.assertIn("FROM erp_amazon_product p", result["from_sql"])
        self.assertIn("erp_amazon_listing_generation", result["from_sql"])
        self.assertEqual(result, service.build_amazon_product_query({}))

    def test_exact_filters_keep_declared_order_and_parameter_order(self):
        result = service.build_amazon_product_query(
            {
                "country": ["阿联酋"],
                "owner_name": ["owner"],
                "restock_test": ["开"],
            }
        )
        self.assertEqual(
            result["where_sql"],
            " WHERE p.owner_name=%s AND p.country=%s AND p.restock_test=%s",
        )
        self.assertEqual(result["params"], ["owner", "阿联酋", "开"])

    def test_batch_search_is_capped_at_one_thousand_keywords(self):
        keywords = "\n".join(f"sku-{index}" for index in range(1001))
        result = service.build_amazon_product_query(
            {"search_field": ["msku"], "batch_search": [keywords]}
        )
        self.assertEqual(len(result["params"]), 1000)
        self.assertEqual(result["params"][0], "%sku-0%")
        self.assertEqual(result["params"][-1], "%sku-999%")
        self.assertNotIn("sku-1000", result["where_sql"])

    def test_invalid_declared_filter_values_fail_with_400(self):
        queries = [
            {"import_date": ["2026/12/28"]},
            {"can_upload": ["unexpected"]},
            {"m3u8_status": ["unexpected"]},
        ]
        for query in queries:
            with self.subTest(query=query):
                with self.assertRaises(service.ImportValidationError) as caught:
                    service.build_amazon_product_query(query)
                self.assertEqual(caught.exception.status, 400)


class PermissionAndBusinessRuleCharacterizationTests(SimpleTestCase):
    """Lock validate_online_view_permissions, upload_video_condition and reset rules."""

    def test_component_permission_is_independent_and_super_admin_bypasses(self):
        account = {"permission_codes": ["online.ad_open.view"]}
        service.validate_online_view_permissions("", account, "ad-open")
        with self.assertRaises(service.ImportValidationError) as caught:
            service.validate_online_view_permissions("", account, "upload-store")
        self.assertEqual(caught.exception.status, 403)
        service.validate_online_view_permissions(
            "",
            {"is_super_admin": True, "permission_codes": []},
            "upload-store",
        )

    def test_upload_video_condition_keeps_current_early_exit_reasons(self):
        new_product = service.upload_video_condition({"product_type": "新品"})
        self.assertFalse(new_product["allowed"])
        self.assertTrue(new_product["permanent"])

        old_without_source = service.upload_video_condition(
            {"product_type": "老品"}
        )
        self.assertFalse(old_without_source["allowed"])
        self.assertTrue(old_without_source["permanent"])

        old_without_video = service.upload_video_condition(
            {
                "product_type": "老品",
                "original_asin": "B012345678",
                "original_country": "沙特",
                "image_scrape_status": "success",
            }
        )
        self.assertFalse(old_without_video["allowed"])
        self.assertTrue(old_without_video["permanent"])

    def test_restock_reset_rules_cover_empty_idle_success_and_failure(self):
        self.assertEqual(
            service.restock_test_can_reset({})[0],
            False,
        )
        self.assertEqual(
            service.restock_test_can_reset({"restock_test_result": "idle"})[0],
            False,
        )
        self.assertEqual(
            service.restock_test_can_reset(
                {"restock_test_result": "success"}
            )[0],
            False,
        )
        self.assertEqual(
            service.restock_test_can_reset(
                {"restock_test_result": "failed"}
            ),
            (True, ""),
        )


class ExternalFailureCharacterizationTests(SimpleTestCase):
    """Lock call_free_translate_text and call_ai_chat failure/output behavior."""

    def test_translate_success_concatenates_segments_and_unescapes(self):
        class Response:
            def __enter__(self):
                return self

            def __exit__(self, *_args):
                return False

            def read(self):
                return json.dumps(
                    [[["A & B", "x"], [" C", "y"]], None, "en"],
                    ensure_ascii=False,
                ).encode("utf-8")

        with patch.object(
            service.urllib_request,
            "urlopen",
            return_value=Response(),
        ) as urlopen:
            translated = service.call_free_translate_text("A & B C")
        self.assertEqual(translated, "A & B C")
        urlopen.assert_called_once()

    def test_translate_http_and_connection_errors_map_to_502(self):
        failures = [
            urllib_error.HTTPError(
                "https://translate.invalid",
                503,
                "unavailable",
                {},
                None,
            ),
            urllib_error.URLError("timed out"),
            TimeoutError("timed out"),
        ]
        for failure in failures:
            with self.subTest(failure=type(failure).__name__):
                with patch.object(
                    service.urllib_request,
                    "urlopen",
                    side_effect=failure,
                ):
                    with self.assertRaises(
                        service.ImportValidationError
                    ) as caught:
                        service.call_free_translate_text("text")
                self.assertEqual(caught.exception.status, 502)

    def test_call_ai_chat_success_preserves_log_event_and_return_value(self):
        runtime_config = {
            "api_base": "https://ai.invalid/v1",
            "model": "test-model",
            "reasoning_effort": "high",
            "extra_body": {},
            "api_keys": ["test-key"],
        }

        def provider_answer(
            _messages,
            *,
            usage_sink,
            **_kwargs,
        ):
            usage_sink.append({"total_tokens": 7})
            return "answer"

        output = io.StringIO()
        usage = []
        with patch.object(
            service,
            "get_ai_runtime_config",
            return_value=runtime_config,
        ), patch.object(
            service,
            "next_ai_api_key",
            return_value="test-key",
        ), patch.object(
            service,
            "provider_call_ai_chat",
            side_effect=provider_answer,
        ), redirect_stdout(output):
            answer = service.call_ai_chat(
                [{"role": "user", "content": "hello"}],
                usage_sink=usage,
                purpose="characterization",
            )

        self.assertEqual(answer, "answer")
        self.assertEqual(usage, [{"total_tokens": 7}])
        event = json.loads(output.getvalue())
        self.assertEqual(event["event"], "aux_ai_request")
        self.assertEqual(event["purpose"], "characterization")
        self.assertEqual(event["roles"], ["user"])
        self.assertEqual(event["answer_preview"], "answer")
        self.assertEqual(event["usage"], {"total_tokens": 7})

    def test_call_ai_chat_logs_and_reraises_provider_failure(self):
        runtime_config = {
            "api_base": "https://ai.invalid/v1",
            "model": "test-model",
            "reasoning_effort": "high",
            "extra_body": {},
            "api_keys": ["test-key"],
        }
        failure = service.AIProviderError("provider down")
        output = io.StringIO()
        with patch.object(
            service,
            "get_ai_runtime_config",
            return_value=runtime_config,
        ), patch.object(
            service,
            "next_ai_api_key",
            return_value="test-key",
        ), patch.object(
            service,
            "provider_call_ai_chat",
            side_effect=failure,
        ), redirect_stdout(output):
            with self.assertRaises(service.AIProviderError) as caught:
                service.call_ai_chat(
                    [{"role": "user", "content": "hello"}],
                    purpose="characterization",
                )

        self.assertIs(caught.exception, failure)
        event = json.loads(output.getvalue())
        self.assertEqual(event["event"], "aux_ai_request_failed")
        self.assertEqual(event["purpose"], "characterization")
        self.assertEqual(event["roles"], ["user"])
        self.assertIn("AIProviderError: provider down", event["error"])
