import json
from datetime import datetime
from io import BytesIO
from unittest.mock import MagicMock, patch

from django.test import SimpleTestCase
from openpyxl import Workbook, load_workbook
from openpyxl.utils import column_index_from_string

from services.amazon.amazon_import_service import (
    AD_OPEN_FEEDBACK_FIELDS,
    AD_OPEN_FEEDBACK_TIME_FIELDS,
    AD_OPEN_SWITCH_FIELDS,
    AUTH_VERIFY_CACHE,
    ImportValidationError,
    AI_LISTING_EXPORT_HEADERS,
    LISTING_BULLET_EMOJIS,
    LISTING_TEMPLATES,
    MARKETPLACE_COMPLIANCE_GUIDANCE_DEFAULT,
    MARKETPLACE_PROHIBITED_CONTENT_DEFAULT,
    PROMPT_SCHEMA_DEFAULT,
    apply_field_exclusions,
    apply_listing_length_prompt_rules,
    build_ai_listing_export_xlsx,
    build_amazon_product_query,
    build_prompt_context,
    build_product_edit_row,
    build_row,
    call_free_translate_text,
    complete_listing_title_lengths,
    clear_rpa_claim_rows,
    delete_product_summary,
    ensure_listing_job,
    ensure_listing_bullet_emojis,
    get_amazon_product_filter_facets,
    get_amazon_product_revision,
    get_amazon_import_dropdown_options,
    has_permission,
    inspect_listing_stage_reply,
    normalize_ad_open_campaign_type,
    normalize_ai_balance_payload,
    normalize_asin_value,
    migrate_prompt_schema,
    parse_ai_listing_candidates,
    parse_original_amazon_link,
    product_insert_values,
    repair_listing_bullet_lengths,
    repair_listing_keyword_lengths,
    repair_listing_title_lengths,
    repair_listing_validation_sections,
    render_prompt_stage,
    read_workbook_config,
    reset_product_ad_open_feedback,
    reset_product_restock_test,
    restock_test_can_reset,
    save_ai_listing_selection,
    save_product_upload_data,
    save_product_upload_video_data,
    save_product_summary_data,
    save_product_ad_open_keywords,
    save_product_ad_open_switch,
    sync_auto_upload_video_switches,
    sync_own_gallery_job,
    sync_product_scrape_jobs,
    amazon_product_list_columns,
    UPLOAD_ELIGIBLE_SQL,
    serialize_product,
    split_banned_entries,
    translation_cache_key,
    upload_video_condition,
    validate_listing_candidate_sections,
    validate_prompt_schema,
    validate_row,
    validate_online_view_permissions,
    verify_token,
)
from services.amazon import amazon_import_service
from services.amazon.ai_provider import (
    generate_listing_outputs as run_provider_listing_outputs,
)
from services.amazon.amazon_upload_file_builder import (
    FULFILLMENT_BY_CURRENCY,
    IMAGE_COUNT,
    eligibility_errors,
    product_from_db_row,
    write_cell_value,
)
from services.amazon.amazon_listing_scraper import (
    build_listing_url,
    parse_listing_html,
)
from services.amazon.amazon_listing_worker import process_own_gallery_job
from services.amazon.rpa_feedback_history import (
    RPA_TASK_DEFINITIONS,
    build_rpa_feedback_snapshot,
    build_rpa_task_feedback,
)


class RestockTestRuleTests(SimpleTestCase):
    def test_asin_placeholders_are_not_treated_as_restock_asins(self):
        self.assertEqual(normalize_asin_value("-"), "")
        self.assertEqual(normalize_asin_value("缺少的信息"), "")
        self.assertEqual(normalize_asin_value("b012345678"), "B012345678")

    def test_only_failed_or_retryable_tests_can_be_reset(self):
        can_reset, reason = restock_test_can_reset(
            {
                "restock_test_result": "failed",
                "restock_test_link_status": "success",
            }
        )
        self.assertTrue(can_reset)
        self.assertEqual(reason, "")

        can_reset, reason = restock_test_can_reset(
            {
                "restock_test_result": "success",
                "restock_test_link_status": "success",
            }
        )
        self.assertFalse(can_reset)
        self.assertIn("成功", reason)

    def test_blocked_link_status_cannot_be_retested(self):
        can_reset, reason = restock_test_can_reset(
            {
                "restock_test_result": "failed",
                "restock_test_link_status": "已禁止显示搜索结果",
            }
        )
        self.assertFalse(can_reset)
        self.assertIn("已禁止显示搜索结果", reason)


class OnlineProductUpdateRuleTests(SimpleTestCase):
    def test_clear_rpa_claim_rows_deletes_registered_claim(self):
        cursor = MagicMock()
        cursor.fetchone.return_value = {"exists": 1}
        cursor.rowcount = 3

        deleted = clear_rpa_claim_rows(
            cursor,
            "erp_amazon_rpa_upload_claim",
            "product_id=%s",
            (42,),
        )

        self.assertEqual(deleted, 3)
        self.assertIn(
            "information_schema.TABLES",
            cursor.execute.call_args_list[0].args[0],
        )
        delete_call = cursor.execute.call_args_list[1]
        self.assertIn(
            "DELETE FROM erp_amazon_rpa_upload_claim",
            delete_call.args[0],
        )
        self.assertEqual(delete_call.args[1], (42,))

    def test_clear_rpa_claim_rows_skips_missing_claim_table(self):
        cursor = MagicMock()
        cursor.fetchone.return_value = None

        deleted = clear_rpa_claim_rows(
            cursor,
            "erp_amazon_rpa_ad_open_claim",
            "product_id=%s",
            (42,),
        )

        self.assertEqual(deleted, 0)
        self.assertEqual(cursor.execute.call_count, 1)

    def test_requeued_capture_job_clears_stale_claim(self):
        cursor = MagicMock()
        cursor.fetchone.side_effect = [
            {
                "id": 77,
                "status": "failed",
                "finished_at": None,
            },
            {"exists": 1},
        ]
        cursor.rowcount = 1

        created = ensure_listing_job(
            cursor,
            product_id=12,
            job_type="own_gallery",
            asin="B012345678",
            marketplace="sa",
            sample_listing_id=None,
            now=datetime(2026, 12, 24, 21, 0, 0),
        )

        self.assertEqual(created, 1)
        self.assertTrue(
            any(
                "DELETE FROM erp_amazon_rpa_capture_claim" in call.args[0]
                for call in cursor.execute.call_args_list
            )
        )

    @patch("services.amazon.amazon_import_service.connect_db")
    def test_upload_video_data_adjust_updates_only_keyword_and_brand(
        self,
        connect_db,
    ):
        cursor = MagicMock()
        cursor.fetchone.return_value = {"id": 42}
        connection = MagicMock()
        connection.cursor.return_value.__enter__.return_value = cursor
        connect_db.return_value = connection

        result = save_product_upload_video_data(
            42,
            {
                "english_keyword": "storage organizer",
                "brand": "Demo",
            },
        )

        update_sql = cursor.execute.call_args_list[1].args[0]
        self.assertIn("brand=%s", update_sql)
        self.assertIn("english_keyword=%s", update_sql)
        self.assertIn("updated_at=%s", update_sql)
        self.assertNotIn("upload_video_result", update_sql)
        self.assertNotIn("restock_test_result", update_sql)
        self.assertEqual(result["brand"], "Demo")
        self.assertEqual(result["english_keyword"], "storage organizer")
        connection.commit.assert_called_once()

    def test_upload_video_data_adjust_rejects_other_or_empty_fields(self):
        with self.assertRaisesRegex(
            ImportValidationError,
            "只允许修改英文核心关键词和品牌",
        ):
            save_product_upload_video_data(
                42,
                {
                    "english_keyword": "fan",
                    "brand": "Demo",
                    "price": 10,
                },
            )
        with self.assertRaisesRegex(ImportValidationError, "品牌不能为空"):
            save_product_upload_video_data(
                42,
                {"english_keyword": "fan", "brand": ""},
            )
        with self.assertRaisesRegex(
            ImportValidationError,
            "英文核心关键词不能为空",
        ):
            save_product_upload_video_data(
                42,
                {"english_keyword": "", "brand": "Demo"},
            )

    @patch(
        "services.amazon.amazon_import_service.sync_upload_video_switch"
    )
    @patch("services.amazon.amazon_import_service.connect_db")
    def test_manual_restock_reset_clears_successful_result(
        self,
        connect_db,
        sync_upload_video_switch,
    ):
        cursor = MagicMock()
        cursor.fetchone.return_value = {
            "id": 201,
            "store": "lontime",
            "msku": "MSKU-201",
            "restock_test_result": "success",
            "restock_test_link_status": "success",
        }
        connection = MagicMock()
        connection.cursor.return_value.__enter__.return_value = cursor
        connect_db.return_value = connection

        result = reset_product_restock_test(201)

        self.assertTrue(result["reset"])
        update_sql = cursor.execute.call_args_list[1].args[0]
        self.assertIn("restock_test_asin=''", update_sql)
        self.assertIn("restock_test_result=''", update_sql)
        self.assertTrue(
            any(
                "DELETE FROM erp_amazon_rpa_restock_test_claim" in call.args[0]
                for call in cursor.execute.call_args_list
            )
        )
        delete_call = next(
            call
            for call in cursor.execute.call_args_list
            if "DELETE FROM erp_amazon_rpa_restock_test_claim" in call.args[0]
        )
        self.assertEqual(delete_call.args[1], ("lontime", "MSKU-201"))
        connection.commit.assert_called_once()

    @patch("services.amazon.amazon_import_service.connect_db")
    def test_auto_enables_upload_video_after_failed_restock_with_asin(
        self,
        connect_db,
    ):
        cursor = MagicMock()
        cursor.fetchall.return_value = [
            {
                "id": 267,
                "product_type": "老品",
                "m3u8_url": "https://video.example.com/ready.m3u8",
                "original_asin": "B012345678",
                "original_country": "沙特",
                "image_scrape_status": "success",
                "restock_test_result": "failed",
                "restock_test_asin": "B012345678",
                "brand": "",
                "english_keyword": "",
            },
            {
                "id": 272,
                "product_type": "老品",
                "m3u8_url": "https://video.example.com/missing.m3u8",
                "original_asin": "B012345678",
                "original_country": "沙特",
                "image_scrape_status": "success",
                "restock_test_result": "failed",
                "restock_test_asin": "-",
                "brand": "Demo",
                "english_keyword": "fan",
            },
        ]
        cursor.rowcount = 1
        connection = MagicMock()
        connection.cursor.return_value.__enter__.return_value = cursor
        connect_db.return_value = connection

        updated = sync_auto_upload_video_switches()

        self.assertEqual(updated, 1)
        update_calls = [
            call for call in cursor.execute.call_args_list
            if "SET upload_video='开'" in call.args[0]
        ]
        self.assertEqual(len(update_calls), 1)
        self.assertEqual(update_calls[0].args[1][1], 267)
        connection.commit.assert_called_once()

    @patch("services.amazon.amazon_import_service.connect_db")
    def test_reset_ad_open_feedback_clears_all_created_campaigns(
        self,
        connect_db,
    ):
        cursor = MagicMock()
        cursor.fetchone.return_value = {
            "id": 42,
            "ad_open_feedback": "",
            "sp_auto_pick_feedback": "创建失败",
            "sb_video_feedback": "创建成功",
        }
        connection = MagicMock()
        connection.cursor.return_value.__enter__.return_value = cursor
        connect_db.return_value = connection

        result = reset_product_ad_open_feedback(42)

        self.assertEqual(result["campaign_type"], "全部")
        self.assertEqual(
            result["cleared_campaign_types"],
            ["SP-自动-捡", "SB-视频"],
        )
        update_sql = cursor.execute.call_args_list[1].args[0]
        self.assertIn("sp_auto_pick_feedback=''", update_sql)
        self.assertIn("sb_video_feedback=''", update_sql)
        self.assertNotIn("sd_audience_feedback=''", update_sql)
        self.assertTrue(
            any(
                "DELETE FROM erp_amazon_rpa_ad_open_claim" in call.args[0]
                for call in cursor.execute.call_args_list
            )
        )
        connection.commit.assert_called_once()

    @patch("services.amazon.amazon_import_service.connect_db")
    def test_reset_ad_open_feedback_can_clear_selected_campaigns_only(
        self,
        connect_db,
    ):
        cursor = MagicMock()
        cursor.fetchone.return_value = {
            "id": 42,
            "ad_open_feedback": "整体创建失败",
            "sp_auto_pick_feedback": "创建失败",
            "sb_video_feedback": "创建成功",
        }
        connection = MagicMock()
        connection.cursor.return_value.__enter__.return_value = cursor
        connect_db.return_value = connection

        result = reset_product_ad_open_feedback(
            42,
            ["SP-自动-捡"],
        )

        self.assertEqual(result["campaign_type"], ["SP-自动-捡"])
        self.assertEqual(
            result["cleared_campaign_types"],
            ["SP-自动-捡"],
        )
        update_sql = cursor.execute.call_args_list[1].args[0]
        self.assertIn("sp_auto_pick_feedback=''", update_sql)
        self.assertNotIn("sb_video_feedback=''", update_sql)
        self.assertNotIn("ad_open_feedback=''", update_sql)
        connection.commit.assert_called_once()

    @patch("services.amazon.amazon_import_service.connect_db")
    def test_reset_ad_open_feedback_can_clear_a_successful_campaign(
        self,
        connect_db,
    ):
        cursor = MagicMock()
        cursor.fetchone.return_value = {
            "id": 42,
            "ad_open_feedback": "",
            "sb_video_feedback": "创建成功",
        }
        connection = MagicMock()
        connection.cursor.return_value.__enter__.return_value = cursor
        connect_db.return_value = connection

        result = reset_product_ad_open_feedback(
            42,
            ["SB-视频"],
        )

        self.assertEqual(result["cleared_campaign_types"], ["SB-视频"])
        update_sql = cursor.execute.call_args_list[1].args[0]
        self.assertIn("sb_video_feedback=''", update_sql)
        connection.commit.assert_called_once()

    @patch("services.amazon.amazon_import_service.connect_db")
    def test_upload_data_update_persists_adjusted_selected_listing(
        self,
        connect_db,
    ):
        cursor = MagicMock()
        cursor.fetchone.return_value = {
            "id": 43,
            "product_type": "新品",
            "country": "沙特",
            "ai_listing_selected_json": json.dumps(
                {
                    "brand": "Bolivia's",
                    "title": "旧标题",
                    "bullets": ["旧五点"],
                    "keywords": ["old keyword"],
                },
                ensure_ascii=False,
            ),
        }
        connection = MagicMock()
        connection.cursor.return_value.__enter__.return_value = cursor
        connect_db.return_value = connection

        save_product_upload_data(
            43,
            {
                "brand": "Bolivia's",
                "category_node": "123",
                "price": "10",
                "length_cm": "1",
                "width_cm": "2",
                "height_cm": "3",
                "weight_g": "4",
                "image_links": ["https://example.com/1.jpg"],
                "listing": {
                    "title": "新标题",
                    "bullets": ["一", "二", "三", "四", "五"],
                    "keywords": ["keyword one", "keyword two"],
                },
            },
        )

        update_call = next(
            call
            for call in cursor.execute.call_args_list
            if "ai_listing_selected_json=%s" in call.args[0]
        )
        selected_json = update_call.args[1][-3]
        selected_listing = json.loads(selected_json)
        self.assertEqual(selected_listing["title"], "新标题")
        self.assertEqual(
            selected_listing["bullets"],
            ["一", "二", "三", "四", "五"],
        )
        self.assertEqual(
            selected_listing["keywords"],
            ["keyword one", "keyword two"],
        )
        self.assertEqual(selected_listing["brand"], "Bolivia's")
        connection.commit.assert_called_once()

    @patch("services.amazon.amazon_import_service.connect_db")
    def test_upload_data_update_can_create_listing_without_existing_data(
        self,
        connect_db,
    ):
        cursor = MagicMock()
        cursor.fetchone.return_value = {
            "id": 44,
            "product_type": "新品",
            "country": "沙特",
            "brand": "Bolivia's",
            "ai_listing_selected_json": None,
        }
        connection = MagicMock()
        connection.cursor.return_value.__enter__.return_value = cursor
        connect_db.return_value = connection

        save_product_upload_data(
            44,
            {
                "brand": "Bolivia's",
                "category_node": "123",
                "price": "10",
                "length_cm": "1",
                "width_cm": "2",
                "height_cm": "3",
                "weight_g": "4",
                "image_links": ["https://example.com/1.jpg"],
                "listing": {
                    "brand": "Bolivia's",
                    "title": "新建标题",
                    "bullets": ["一", "二", "三", "四", "五"],
                    "keywords": ["keyword one"],
                },
            },
        )

        update_call = next(
            call
            for call in cursor.execute.call_args_list
            if "ai_listing_selected_json=%s" in call.args[0]
        )
        selected_listing = json.loads(update_call.args[1][-3])
        self.assertEqual(selected_listing["title"], "新建标题")
        self.assertEqual(selected_listing["brand"], "Bolivia's")
        self.assertEqual(selected_listing["keywords"], ["keyword one"])
        connection.commit.assert_called_once()

    @patch("services.amazon.amazon_import_service.connect_db")
    def test_ad_open_keywords_are_stored_separately_from_listing_data(
        self,
        connect_db,
    ):
        cursor = MagicMock()
        cursor.fetchone.return_value = {
            "id": 45,
            "brand": "Bolivia's",
            "ai_listing_selected_json": json.dumps(
                {
                    "title": "原标题",
                    "bullets": ["一", "二", "三", "四", "五"],
                    "keywords": ["old keyword"],
                },
                ensure_ascii=False,
            ),
        }
        connection = MagicMock()
        connection.cursor.return_value.__enter__.return_value = cursor
        connect_db.return_value = connection

        save_product_ad_open_keywords(
            45,
            ["new keyword one", "new keyword two"],
        )

        update_call = next(
            call
            for call in cursor.execute.call_args_list
            if "ad_open_keywords_json=%s" in call.args[0]
        )
        self.assertEqual(
            json.loads(update_call.args[1][0]),
            ["new keyword one", "new keyword two"],
        )
        self.assertNotIn("ai_listing_selected_json", update_call.args[0])
        connection.commit.assert_called_once()

    @patch("services.amazon.amazon_import_service.connect_db")
    def test_listing_selection_persists_mixed_component_sources(
        self,
        connect_db,
    ):
        source_candidates = [
            {
                "index": 1,
                "title": "Original title one",
                "bullets": ["one A", "one B", "one C", "one D", "one E"],
                "keywords": ["one original"],
            },
            {
                "index": 2,
                "title": "Original title two",
                "bullets": ["two A", "two B", "two C", "two D", "two E"],
                "keywords": ["two original"],
            },
        ]
        cursor = MagicMock()
        cursor.fetchone.return_value = {
            "id": 47,
            "ai_listing_candidates_json": json.dumps(
                source_candidates,
                ensure_ascii=False,
            ),
        }
        connection = MagicMock()
        connection.cursor.return_value.__enter__.return_value = cursor
        connect_db.return_value = connection

        selected = save_ai_listing_selection(
            47,
            1,
            {
                "title": "Title from candidate one",
                "bullets": ["A", "B", "C", "D", "E"],
                "keywords": ["mixed keyword"],
                "component_sources": {
                    "title": 1,
                    "bullets": 2,
                    "keywords": 2,
                },
            },
        )

        self.assertEqual(
            selected["component_sources"],
            {"title": 1, "bullets": 2, "keywords": 2},
        )
        update_call = next(
            call
            for call in cursor.execute.call_args_list
            if "ai_listing_selected_json=%s" in call.args[0]
        )
        stored = json.loads(update_call.args[1][0])
        self.assertEqual(
            stored["component_sources"],
            {"title": 1, "bullets": 2, "keywords": 2},
        )
        self.assertEqual(stored["bullets"], ["A", "B", "C", "D", "E"])
        self.assertEqual(
            json.loads(update_call.args[1][2]),
            stored,
        )
        updated_candidates = json.loads(update_call.args[1][3])
        self.assertEqual(
            updated_candidates[0]["title"],
            "Title from candidate one",
        )
        self.assertEqual(
            updated_candidates[0]["bullets"],
            source_candidates[0]["bullets"],
        )
        self.assertEqual(
            updated_candidates[0]["keywords"],
            source_candidates[0]["keywords"],
        )
        self.assertEqual(
            updated_candidates[1]["title"],
            source_candidates[1]["title"],
        )
        self.assertEqual(
            updated_candidates[1]["bullets"],
            ["A", "B", "C", "D", "E"],
        )
        self.assertEqual(
            updated_candidates[1]["keywords"],
            ["mixed keyword"],
        )
        connection.commit.assert_called_once()

    def test_product_serialization_overlays_adjusted_candidates(self):
        serialized = serialize_product(
            {
                "id": 48,
                "ai_listing_candidates_json": json.dumps(
                    [
                        {
                            "index": 1,
                            "title": "Generated title",
                            "bullets": ["one"] * 5,
                            "keywords": ["old keyword"],
                        },
                        {
                            "index": 2,
                            "title": "Other title",
                            "bullets": ["two"] * 5,
                            "keywords": ["old keyword two"],
                        },
                    ],
                    ensure_ascii=False,
                ),
                "ai_listing_selected_json": json.dumps(
                    {
                        "index": 1,
                        "title": "Generated title",
                        "bullets": ["two"] * 5,
                        "keywords": ["adjusted keyword"],
                        "component_sources": {
                            "title": 1,
                            "bullets": 2,
                            "keywords": 2,
                        },
                    },
                    ensure_ascii=False,
                ),
            },
            include_prompt=False,
            include_sample=False,
            include_listing=True,
            include_listing_candidates=True,
            include_raw_data=False,
        )

        self.assertEqual(
            serialized["ai_listing_candidates"][0]["keywords"],
            ["old keyword"],
        )
        self.assertEqual(
            serialized["ai_listing_candidates"][1]["bullets"],
            ["two"] * 5,
        )
        self.assertEqual(
            serialized["ai_listing_candidates"][1]["keywords"],
            ["adjusted keyword"],
        )

    def test_product_serialization_can_omit_heavy_view_fields(self):
        serialized = serialize_product(
            {
                "id": 46,
                "ai_listing_candidates_json": "[]",
                "ai_listing_selected_json": '{"title":"Selected"}',
                "ai_listing_prompt_json": '{"title":"Prompt"}',
                "manual_listing_json": None,
                "sample_asins_json": "[]",
                "sample_data_json": "[]",
                "raw_data_json": '{"raw":true}',
                "upload_listing_json": '{"title":"Upload"}',
                "image_links_json": "[]",
                "manual_image_links_json": "[]",
                "ad_open_keywords_json": '["manual keyword"]',
            },
            include_prompt=False,
            include_sample=False,
            include_listing=True,
            include_listing_candidates=False,
            include_raw_data=False,
        )

        self.assertNotIn("ai_listing_candidates", serialized)
        self.assertNotIn("ai_listing_prompt", serialized)
        self.assertNotIn("sample_asins", serialized)
        self.assertNotIn("sample_data", serialized)
        self.assertNotIn("raw_data", serialized)
        self.assertEqual(
            serialized["upload_listing"],
            {"title": "Upload"},
        )
        self.assertEqual(
            serialized["ai_listing_selected"],
            {"title": "Selected"},
        )
        self.assertEqual(
            serialized["ad_open_keywords"],
            ["manual keyword"],
        )

    def test_upload_builder_prefers_unified_listing_and_processed_images(self):
        product = product_from_db_row(
            {
                "upload_listing_json": json.dumps(
                    {
                        "title": "统一标题",
                        "bullets": ["1", "2", "3", "4", "5"],
                        "keywords": ["cup"],
                    },
                    ensure_ascii=False,
                ),
                "manual_listing_json": json.dumps(
                    {"title": "旧手动标题"},
                    ensure_ascii=False,
                ),
                "ai_listing_selected_json": json.dumps(
                    {"title": "旧AI标题"},
                    ensure_ascii=False,
                ),
                "image_links_json": json.dumps(
                    ["https://example.com/processed.jpg"]
                ),
                "manual_image_links_json": json.dumps(
                    ["https://example.com/manual.jpg"]
                ),
                "country": "SA",
                "price": 10,
            }
        )

        self.assertEqual(product.title, "统一标题")
        self.assertEqual(
            product.images,
            ["https://example.com/processed.jpg"],
        )

    def test_product_view_projection_removes_heavy_columns(self):
        light_columns = amazon_product_list_columns("ad-open")
        temp_columns = amazon_product_list_columns("temp-sheet")

        self.assertNotIn("p.sample_data_json", light_columns)
        self.assertNotIn("p.ai_listing_candidates_json", light_columns)
        self.assertNotIn("p.ai_listing_prompt_json", light_columns)
        self.assertNotIn("p.raw_data_json", light_columns)
        self.assertIn("p.sample_data_json", temp_columns)
        self.assertIn("p.ai_listing_candidates_json", temp_columns)

    def test_upload_eligibility_accepts_one_to_nine_images(self):
        normalized_sql = " ".join(UPLOAD_ELIGIBLE_SQL.split())

        self.assertNotIn(") = 9", normalized_sql)
        self.assertIn(") >= 1", normalized_sql)
        self.assertIn(") <= 9", normalized_sql)
        self.assertNotIn(
            "NOT JSON_CONTAINS( COALESCE(p.image_links_json",
            normalized_sql,
        )
        self.assertNotIn("p.english_keyword", normalized_sql)
        self.assertNotIn("p.chinese_keyword", normalized_sql)

    def test_product_revision_changes_when_any_source_table_changes(self):
        def checksum_connection(values):
            connection = MagicMock()
            cursor = connection.cursor.return_value.__enter__.return_value
            cursor.fetchone.side_effect = [
                {"Table": table_name, "Checksum": value}
                for table_name, value in zip(
                    amazon_import_service.PRODUCT_REVISION_TABLES,
                    values,
                )
            ]
            return connection

        first = (101, 202, 303, 404)
        second = (101, 202, 999, 404)
        with patch(
            "services.amazon.amazon_import_service.connect_db",
            side_effect=[
                checksum_connection(first),
                checksum_connection(second),
            ],
        ) as connect:
            amazon_import_service._PRODUCT_REVISION_CACHE.update(
                revision="",
                expires_at=0.0,
            )
            first_revision = get_amazon_product_revision()["revision"]
            amazon_import_service._PRODUCT_REVISION_CACHE.update(
                revision="",
                expires_at=0.0,
            )
            second_revision = get_amazon_product_revision()["revision"]

        self.assertNotEqual(first_revision, second_revision)
        self.assertEqual(connect.call_count, 2)

    def test_delete_product_cleans_cache_by_asin_and_rpa_claims(self):
        cursor = MagicMock()
        cursor.__enter__.return_value = cursor
        cursor.fetchone.side_effect = [
            {
                "id": 281,
                "msku": "MSKU-281",
                "store": "memoday",
                "original_asin": "B012345678",
                "original_country": "阿联酋",
            },
            None,
        ]
        cursor.fetchall.side_effect = [
            [],
            [
                {"TABLE_NAME": "erp_amazon_rpa_upload_claim"},
                {"TABLE_NAME": "erp_amazon_rpa_restock_test_claim"},
            ],
            [],
        ]
        connection = MagicMock()
        connection.cursor.return_value = cursor

        with patch(
            "services.amazon.amazon_import_service.connect_db",
            return_value=connection,
        ):
            result = delete_product_summary(281)

        statements = [call.args[0] for call in cursor.execute.call_args_list]
        self.assertEqual(result["id"], 281)
        self.assertTrue(
            any(
                "DELETE FROM erp_amazon_rpa_upload_claim" in sql
                for sql in statements
            )
        )
        self.assertTrue(
            any(
                "DELETE FROM erp_amazon_rpa_restock_test_claim" in sql
                for sql in statements
            )
        )
        self.assertTrue(
            any(
                "DELETE FROM erp_amazon_listing_cache" in sql
                and "product_id" not in sql
                for sql in statements
            )
        )
        connection.commit.assert_called_once()


class RpaFeedbackHistoryTests(SimpleTestCase):
    def test_ai_listing_feedback_matches_generation_stage(self):
        task = next(
            item
            for item in RPA_TASK_DEFINITIONS
            if item["key"] == "aiListing"
        )
        cases = (
            (
                {
                    "ai_listing": "开",
                    "sample_scrape_status": "failed",
                },
                "manual",
            ),
            (
                {
                    "ai_listing": "开",
                    "ai_listing_task_status": "failed",
                },
                "failed",
            ),
            (
                {
                    "ai_listing": "开",
                    "ai_listing_task_status": "success",
                },
                "manual",
            ),
            (
                {
                    "ai_listing": "开",
                    "ai_listing_candidates_json": '[{"title": "候选"}]',
                },
                "manual",
            ),
            (
                {
                    "ai_listing": "开",
                    "ai_listing_selected_json": '{"title": "已选"}',
                },
                "success",
            ),
        )

        for row, expected_state in cases:
            with self.subTest(expected_state=expected_state, row=row):
                feedback = build_rpa_task_feedback(row, task)
                self.assertEqual(feedback["state"], expected_state)

    def test_snapshot_contains_all_tasks_and_overall_states(self):
        row = {
            "ai_listing": "开",
            "ai_listing_task_status": "pending",
            "upload_store": "开",
            "upload_result": "未上传",
            "restock_test": "开",
            "restock_test_result": "idle",
            "sp_auto_pick": "关",
            "sp_manual_asin": "关",
            "sp_manual_keyword": "关",
            "sb_video": "关",
            "sd_asin": "关",
            "sd_audience": "关",
            "owner_name": "张三",
            "store": "kulsa",
            "country": "沙特",
            "chinese_keyword": "测试产品",
            "date_time": "2026-11-12",
            "restock_test_asin": "",
            "has_manual_sample": 0,
        }
        snapshot = build_rpa_feedback_snapshot(
            [row],
            datetime(2026, 11, 12, 10, 0, 0),
        )

        self.assertEqual(snapshot["product_count"], 1)
        self.assertEqual(snapshot["enabled_task_count"], 3)
        self.assertEqual(snapshot["status_counts"]["waiting"], 1)
        self.assertEqual(snapshot["task_counts"]["aiListing"]["waiting"], 1)
        self.assertEqual(len(snapshot["task_counts"]), 10)

    def test_missing_asin_waits_for_upstream_restock_test(self):
        task = next(
            item
            for item in RPA_TASK_DEFINITIONS
            if item["key"] == "spAutoPick"
        )
        feedback = build_rpa_task_feedback(
            {
                "ai_listing": "关",
                "upload_store": "关",
                "sp_auto_pick": "开",
                "restock_test": "开",
                "restock_test_result": "idle",
                "upload_result": "未上传",
                "date_time": "2026-11-12",
                "owner_name": "张三",
                "store": "kulsa",
                "country": "沙特",
                "chinese_keyword": "测试产品",
                "has_manual_sample": 1,
            },
            task,
            datetime(2026, 11, 12, 10, 0, 0),
        )

        self.assertEqual(feedback["state"], "blocked")

    def test_placeholder_asin_after_failed_restock_stays_blocked(self):
        task = next(
            item
            for item in RPA_TASK_DEFINITIONS
            if item["key"] == "spAutoPick"
        )
        feedback = build_rpa_task_feedback(
            {
                "ai_listing": "关",
                "upload_store": "关",
                "restock_test": "开",
                "sp_auto_pick": "开",
                "restock_test_result": "failed",
                "restock_test_asin": "-",
                "date_time": "2026-11-12",
                "owner_name": "张三",
                "store": "kulsa",
                "country": "沙特",
                "chinese_keyword": "测试产品",
            },
            task,
            datetime(2026, 11, 12, 10, 0, 0),
        )

        self.assertEqual(feedback["state"], "blocked")

    def test_restock_three_hour_wait_depends_on_upload_store(self):
        task = next(
            item
            for item in RPA_TASK_DEFINITIONS
            if item["key"] == "restockTest"
        )
        no_upload = build_rpa_task_feedback(
            {
                "restock_test": "开",
                "upload_store": "关",
                "restock_test_result": "idle",
                "import_status": "可导入",
            },
            task,
            datetime(2026, 11, 12, 12, 0, 0),
        )
        self.assertEqual(no_upload["state"], "waiting")

        uploading = build_rpa_task_feedback(
            {
                "restock_test": "开",
                "upload_store": "开",
                "restock_test_result": "idle",
                "upload_result": "success",
                "upload_time": datetime(2026, 11, 12, 11, 0, 0),
                "import_status": "可导入",
            },
            task,
            datetime(2026, 11, 12, 12, 0, 0),
        )
        self.assertEqual(uploading["state"], "blocked")

        ready = build_rpa_task_feedback(
            {
                "restock_test": "开",
                "upload_store": "开",
                "restock_test_result": "idle",
                "upload_result": "success",
                "upload_time": datetime(2026, 11, 12, 8, 0, 0),
                "import_status": "可导入",
            },
            task,
            datetime(2026, 11, 12, 12, 0, 0),
        )
        self.assertEqual(ready["state"], "waiting")

        legacy = build_rpa_task_feedback(
            {
                "restock_test": "开",
                "upload_store": "开",
                "restock_test_result": "idle",
                "upload_result": "已上传",
                "upload_time": datetime(2026, 11, 12, 8, 0, 0),
                "import_status": "可导入",
            },
            task,
            datetime(2026, 11, 12, 12, 0, 0),
        )
        self.assertEqual(legacy["state"], "waiting")

        imported_only = build_rpa_task_feedback(
            {
                "restock_test": "开",
                "upload_store": "开",
                "restock_test_result": "idle",
                "upload_result": "已导入",
                "upload_time": datetime(2026, 11, 12, 8, 0, 0),
                "import_status": "可导入",
            },
            task,
            datetime(2026, 11, 12, 12, 0, 0),
        )
        self.assertEqual(imported_only["state"], "blocked")

    def test_upload_video_requires_old_product_m3u8_and_successful_restock(self):
        task = next(
            item
            for item in RPA_TASK_DEFINITIONS
            if item["key"] == "uploadVideo"
        )
        feedback = build_rpa_task_feedback(
            {
                "product_type": "老品",
                "m3u8_url": "https://video.example.com/jobtemplate.hls.m3u8",
                "ai_listing": "关",
                "upload_store": "开",
                "restock_test": "关",
                "restock_test_result": "success",
                "restock_test_asin": "B012345678",
                "upload_video": "开",
                "brand": "Demo",
                "english_keyword": "fan",
            },
            task,
        )

        self.assertEqual(feedback["state"], "waiting")

    def test_assigned_restock_task_is_running_feedback(self):
        task = next(
            item
            for item in RPA_TASK_DEFINITIONS
            if item["key"] == "restockTest"
        )
        feedback = build_rpa_task_feedback(
            {
                "restock_test": "开",
                "restock_test_result": "assigned",
            },
            task,
        )

        self.assertEqual(feedback["state"], "running")

    def test_upload_video_feedback_requires_brand_and_english_keyword(self):
        task = next(
            item
            for item in RPA_TASK_DEFINITIONS
            if item["key"] == "uploadVideo"
        )
        ready = {
            "product_type": "老品",
            "m3u8_url": "https://video.example.com/a.m3u8",
            "ai_listing": "关",
            "upload_store": "开",
            "restock_test": "关",
            "restock_test_result": "failed",
            "restock_test_asin": "B012345678",
            "upload_video": "开",
            "brand": "Demo",
            "english_keyword": "fan",
            "upload_video_result": "已上传",
        }

        for field in ("brand", "english_keyword"):
            row = {**ready, field: ""}
            feedback = build_rpa_task_feedback(row, task)
            self.assertEqual(feedback["state"], "manual")

        self.assertEqual(
            build_rpa_task_feedback(ready, task)["state"],
            "success",
        )

    def test_upload_video_condition_requires_video_and_product_inputs(self):
        missing = upload_video_condition(
            {
                "product_type": "老品",
                "m3u8_url": "",
                "restock_test_result": "failed",
                "restock_test_asin": "",
            }
        )
        ready = upload_video_condition(
            {
                "product_type": "老品",
                "m3u8_url": "https://video.example.com/a.m3u8",
                "ai_listing": "关",
                "upload_store": "开",
                "restock_test": "关",
                "restock_test_result": "failed",
                "restock_test_asin": "B012345678",
                "brand": "Demo",
                "english_keyword": "fan",
            }
        )
        missing_asin = upload_video_condition(
            {
                "product_type": "老品",
                "m3u8_url": "https://video.example.com/a.m3u8",
                "ai_listing": "关",
                "upload_store": "开",
                "restock_test": "关",
                "restock_test_result": "failed",
                "restock_test_asin": "-",
                "brand": "Demo",
                "english_keyword": "fan",
            }
        )
        not_tested = upload_video_condition(
            {
                "product_type": "老品",
                "m3u8_url": "https://video.example.com/a.m3u8",
                "ai_listing": "关",
                "upload_store": "关",
                "restock_test": "开",
                "restock_test_result": "idle",
                "restock_test_asin": "B012345678",
                "brand": "Demo",
                "english_keyword": "fan",
            }
        )
        missing_video_fields = upload_video_condition(
            {
                "product_type": "老品",
                "m3u8_url": "https://video.example.com/a.m3u8",
                "ai_listing": "关",
                "upload_store": "开",
                "restock_test": "关",
                "restock_test_result": "failed",
                "restock_test_asin": "B012345678",
                "upload_video": "开",
                "brand": "",
                "english_keyword": "",
            }
        )
        closed_without_product_inputs = upload_video_condition(
            {
                "product_type": "老品",
                "m3u8_url": "https://video.example.com/a.m3u8",
                "ai_listing": "关",
                "upload_store": "关",
                "restock_test": "开",
                "restock_test_result": "success",
                "restock_test_asin": "B012345678",
                "upload_video": "关",
                "brand": "",
                "english_keyword": "",
            }
        )
        new_product = upload_video_condition(
            {
                "product_type": "新品",
            }
        )

        self.assertFalse(missing["allowed"])
        self.assertTrue(ready["allowed"])
        self.assertFalse(missing_asin["allowed"])
        self.assertIn("尚未生成 ASIN", missing_asin["reason"])
        self.assertTrue(not_tested["allowed"])
        self.assertFalse(missing_video_fields["allowed"])
        self.assertIn("品牌", missing_video_fields["reason"])
        self.assertIn("英文核心关键词", missing_video_fields["reason"])
        self.assertEqual(
            missing_video_fields["reason"],
            "缺少品牌、英文核心关键词",
        )
        self.assertTrue(closed_without_product_inputs["allowed"])
        self.assertIn("新品没有视频来源", new_product["reason"])

    def test_restock_success_keeps_ad_and_video_branches_independent(self):
        row = {
            "product_type": "老品",
            "ai_listing": "关",
            "upload_store": "关",
            "restock_test": "关",
            "restock_test_result": "success",
            "restock_test_asin": "B012345678",
            "sp_auto_pick": "开",
            "sp_auto_pick_feedback": "创建失败",
            "upload_video": "开",
            "upload_video_result": "",
            "m3u8_url": "https://video.example.com/a.m3u8",
            "image_scrape_status": "success",
            "brand": "Demo",
            "english_keyword": "fan",
        }
        snapshot = build_rpa_feedback_snapshot(
            [row],
            datetime(2026, 11, 13, 10, 0, 0),
        )

        self.assertEqual(snapshot["status_counts"]["failed"], 1)

    @patch(
        "services.amazon.amazon_import_service.AI_BALANCE_WARNING_THRESHOLD",
        100,
    )
    @patch(
        "services.amazon.amazon_import_service.AI_BALANCE_CRITICAL_THRESHOLD",
        20,
    )
    def test_ai_balance_payload_uses_warning_levels(self):
        def balance(value, available=True):
            return normalize_ai_balance_payload(
                {
                    "is_available": available,
                    "balance_infos": [
                        {
                            "currency": "CNY",
                            "total_balance": str(value),
                            "granted_balance": "0",
                            "topped_up_balance": str(value),
                        }
                    ],
                }
            )

        self.assertEqual(balance(150)["level"], "ok")
        self.assertEqual(balance(80)["level"], "warning")
        self.assertEqual(balance(10)["level"], "critical")
        self.assertEqual(balance(0)["level"], "unavailable")


class AdOpenRuleTests(SimpleTestCase):
    @patch("services.amazon.amazon_import_service.connect_db")
    def test_ad_switch_uses_the_active_business_flow(
        self,
        connect_db,
    ):
        cursor = MagicMock()
        connection = MagicMock()
        connection.cursor.return_value.__enter__.return_value = cursor
        connect_db.return_value = connection

        cursor.fetchone.return_value = {
            "id": 45,
            "ai_listing": "关",
            "upload_store": "关",
            "restock_test": "开",
            "restock_test_result": "idle",
            "restock_test_asin": "B012345678",
        }
        result = save_product_ad_open_switch(45, "SP-自动-捡", "开")
        self.assertEqual(result["sp_auto_pick"], "开")

        cursor.fetchone.return_value = {
            "id": 45,
            "ai_listing": "关",
            "upload_store": "关",
            "restock_test": "开",
            "restock_test_result": "failed",
            "restock_test_asin": "-",
        }
        with self.assertRaisesRegex(
            ImportValidationError,
            "ASIN",
        ):
            save_product_ad_open_switch(45, "SP-自动-捡", "开")

        cursor.fetchone.return_value = {
            "id": 45,
            "ai_listing": "关",
            "upload_store": "关",
            "restock_test": "开",
            "restock_test_result": "failed",
            "restock_test_asin": "B012345678",
        }
        result = save_product_ad_open_switch(45, "SP-自动-捡", "开")
        self.assertEqual(result["sp_auto_pick"], "开")

        cursor.fetchone.return_value = {
            "id": 45,
            "ai_listing": "关",
            "upload_store": "开",
            "restock_test": "关",
            "restock_test_result": "idle",
            "restock_test_asin": "B012345678",
        }
        result = save_product_ad_open_switch(45, "SP-自动-捡", "开")
        self.assertEqual(result["sp_auto_pick"], "开")

        cursor.fetchone.return_value = {
            "id": 45,
            "ai_listing": "关",
            "upload_store": "关",
            "restock_test": "关",
            "restock_test_result": "idle",
            "restock_test_asin": "B012345678",
        }
        result = save_product_ad_open_switch(45, "SP-自动-捡", "开")
        self.assertEqual(result["sp_auto_pick"], "开")

    def test_campaign_type_normalization_maps_switches_and_feedback(self):
        campaign_type = normalize_ad_open_campaign_type(
            "SP-自动-捡-广告组"
        )

        self.assertEqual(campaign_type, "SP-自动-捡")
        self.assertEqual(
            AD_OPEN_SWITCH_FIELDS[campaign_type],
            "sp_auto_pick",
        )
        self.assertEqual(
            AD_OPEN_FEEDBACK_FIELDS[campaign_type],
            "sp_auto_pick_feedback",
        )
        self.assertEqual(
            AD_OPEN_FEEDBACK_TIME_FIELDS[campaign_type],
            "sp_auto_pick_feedback_time",
        )
        self.assertEqual(
            AD_OPEN_FEEDBACK_FIELDS["整体"],
            "ad_open_feedback",
        )

    def test_disabled_sb_type_normalizes_without_suffix(self):
        self.assertEqual(
            normalize_ad_open_campaign_type("SB-视频\n\n(禁用)"),
            "SB-视频",
        )

    def test_brand_is_available_as_a_high_cardinality_search_field(self):
        query = build_amazon_product_query({
            "search_field": ["brand"],
            "search": ["Acme"],
        })

        self.assertIn("p.brand LIKE %s", query["where_sql"])
        self.assertEqual(query["params"], ["%Acme%"])


def valid_test_bullets(char: str = "B") -> list[str]:
    return [
        f"✨【FeatureOne】- {char * 190}"
        for _ in range(5)
    ]


def valid_test_keywords() -> list[str]:
    return [
        "alpha " + "x" * 80,
        "beta " + "y" * 80,
        "gamma " + "z" * 80,
    ]


def valid_bullet_reply(char: str, size: int) -> str:
    section = "\n\n".join(
        f"{LISTING_BULLET_EMOJIS[index]}【FeatureOne】- {char * size}"
        for index in range(5)
    )
    return (
        f"第1份五点描述：\n\n{section}\n\n"
        f"第2份五点描述：\n\n{section}"
    )


class PromptTemplateTests(SimpleTestCase):
    def test_server_prompt_templates_are_available(self):
        self.assertTrue(LISTING_TEMPLATES)
        self.assertGreaterEqual(len(LISTING_TEMPLATES), 5)

    def test_banned_entries_are_deduplicated_case_insensitively(self):
        self.assertEqual(
            split_banned_entries("Power Bank\n\npower bank\nApple\n"),
            ["Power Bank", "Apple"],
        )

    def test_marketplace_editable_sources_follow_learning_intro(self):
        learning_blocks = PROMPT_SCHEMA_DEFAULT["stages"]["learning"]
        self.assertEqual(
            [block["id"] for block in learning_blocks[:3]],
            [
                "learning.intro",
                "learning.marketplace_compliance_guidance",
                "learning.marketplace_prohibited_content",
            ],
        )
        self.assertIn(
            "中东站点（沙特、阿联酋）",
            MARKETPLACE_COMPLIANCE_GUIDANCE_DEFAULT,
        )
        self.assertIn("Free Shipping", MARKETPLACE_PROHIBITED_CONTENT_DEFAULT)
        self.assertIn("Customer Service", MARKETPLACE_PROHIBITED_CONTENT_DEFAULT)
        self.assertIn(
            "中东（沙特、阿联酋）特殊禁忌措辞用语",
            MARKETPLACE_PROHIBITED_CONTENT_DEFAULT,
        )

        context = build_prompt_context(
            {
                "id": 1,
                "msku": "TEST-MSKU",
                "store": "TEST-STORE",
                "country": "沙特",
                "product_type": "新品",
            },
            marketplace_compliance_guidance="中东合规引导测试",
            marketplace_prohibited_content="中东违禁内容测试",
        )
        rendered = render_prompt_stage(
            PROMPT_SCHEMA_DEFAULT,
            "learning",
            context,
        )
        segments = rendered["segments"]
        compliance_index = next(
            index
            for index, segment in enumerate(segments)
            if segment.get("source") == "marketplace.compliance_guidance"
        )
        prohibited_index = next(
            index
            for index, segment in enumerate(segments)
            if segment.get("source") == "marketplace.prohibited_content"
        )
        self.assertEqual(compliance_index, 1)
        self.assertEqual(prohibited_index, 2)
        self.assertEqual(
            segments[compliance_index]["text"].strip(),
            "中东合规引导测试",
        )
        self.assertEqual(
            segments[prohibited_index]["text"].strip(),
            "中东违禁内容测试",
        )
        self.assertTrue(segments[compliance_index]["editable_source"])
        self.assertTrue(segments[prohibited_index]["editable_source"])

    def test_prompt_schema_migration_inserts_marketplace_blocks_without_reset(self):
        legacy_blocks = [
            {
                "id": "learning.intro",
                "type": "rule",
                "content": "自定义学习引导",
            },
            *[
                block
                for block in PROMPT_SCHEMA_DEFAULT["stages"]["learning"]
                if block.get("id") != "learning.intro"
                and block.get("source")
                not in {
                    "marketplace.compliance_guidance",
                    "marketplace.prohibited_content",
                }
            ],
        ]
        legacy_schema = {
            "version": 5,
            "stages": {
                **PROMPT_SCHEMA_DEFAULT["stages"],
                "learning": legacy_blocks,
            },
        }
        learning_blocks = migrate_prompt_schema(legacy_schema)["stages"][
            "learning"
        ]
        self.assertEqual(learning_blocks[0]["content"], "自定义学习引导")
        self.assertEqual(
            [block["id"] for block in learning_blocks[:3]],
            [
                "learning.intro",
                "learning.marketplace_compliance_guidance",
                "learning.marketplace_prohibited_content",
            ],
        )
        validated = validate_prompt_schema(legacy_schema)
        self.assertIn(
            "marketplace.compliance_guidance",
            {
                block.get("source")
                for block in validated["stages"]["learning"]
                if block.get("type") == "data"
            },
        )

    def test_listing_length_prompt_rules_are_updated(self):
        schema = {
            "stages": {
                "title": [
                    {
                        "id": "title.rule.12",
                        "type": "rule",
                        "content": "12、字符限制：商品标题必须为180至195个字符",
                    },
                    {
                        "id": "title.rule.004",
                        "type": "rule",
                        "content": "步骤3：字符数验证\n必须运行 Python len()",
                    },
                    {
                        "id": "title.rule.005",
                        "type": "rule",
                        "content": "步骤4：检查字符数是否符合要求\n180到195",
                    },
                    {
                        "id": "title.rule.007",
                        "type": "rule",
                        "content": "【布局格式】仅包含英文字母和数字",
                    },
                ],
                "bullets": [
                    {
                        "id": "bullets.rule.9",
                        "type": "rule",
                        "content": "9、长度限制：五点描述",
                    }
                ],
                "keywords": [
                    {
                        "id": "keywords.rule.9",
                        "type": "rule",
                        "content": "9、长度限制：搜索关键词",
                    }
                ],
            }
        }

        updated = apply_listing_length_prompt_rules(schema)
        updated = apply_listing_length_prompt_rules(updated)
        title_rules = {
            block["id"]: block["content"]
            for block in updated["stages"]["title"]
        }
        bullet_rules = {
            block["id"]: block["content"]
            for block in updated["stages"]["bullets"]
        }

        self.assertIn("170 至 200", title_rules["title.rule.12"])
        self.assertNotIn("Python len()", title_rules["title.rule.004"])
        self.assertIn("185-198", title_rules["title.rule.004"])
        self.assertIn("170-200", title_rules["title.rule.005"])
        self.assertIn(
            "英文逗号",
            title_rules["title.rule.007"],
        )
        self.assertNotIn("至少3个英文逗号", title_rules["title.rule.base_rules"])
        self.assertIn(
            "Emoji开头",
            bullet_rules["bullets.rule.base_rules"],
        )
        self.assertIn(
            "1000至2000",
            bullet_rules["bullets.rule.9"],
        )
        self.assertNotIn(
            "至少4个英文逗号",
            bullet_rules["bullets.rule.base_rules"],
        )
        self.assertIn("200至500", updated["stages"]["keywords"][0]["content"])
        self.assertEqual(
            [
                block.get("id")
                for block in updated["stages"]["title"]
            ].count("title.rule.base_rules"),
            1,
        )
        self.assertEqual(
            [
                block.get("id")
                for block in updated["stages"]["bullets"]
            ].count("bullets.rule.base_rules"),
            1,
        )

    def test_saved_prompt_schema_drops_obsolete_count_constraints(self):
        saved = {
            "version": 5,
            "stages": {
                "title": [
                    {
                        "id": "title.rule",
                        "type": "rule",
                        "content": (
                            "每份“标题”必须包含至少 3 个英文逗号。"
                            "禁止使用没有英文逗号的标题。"
                        ),
                    }
                ],
                "bullets": [
                    {
                        "id": "bullets.rule",
                        "type": "rule",
                        "content": "每条至少包含4个英文逗号和5个短句。",
                    }
                ],
                "keywords": [
                    {
                        "id": "keywords.rule",
                        "type": "rule",
                        "content": "整列“搜索关键词”总数量必须包含10-13个。",
                    }
                ],
            },
        }

        cleaned = json.dumps(
            migrate_prompt_schema(saved),
            ensure_ascii=False,
        )

        self.assertNotIn("至少 3 个英文逗号", cleaned)
        self.assertNotIn("至少4个英文逗号", cleaned)
        self.assertNotIn("10-13", cleaned)

    def test_ai_listing_export_keeps_empty_result_rows(self):
        rows = [
            {
                "msku": "MSKU-001",
                "owner_name": "",
                "store": "Store A",
                "ai_listing_candidates_json": json.dumps(
                    [
                        {
                            "index": 1,
                            "title": "A" * 180,
                            "bullets": valid_test_bullets(),
                            "keywords": valid_test_keywords(),
                        },
                        {
                            "index": 2,
                            "title": "B" * 180,
                            "bullets": [
                                "second bullet " + str(index)
                                for index in range(1, 6)
                            ],
                            "keywords": ["second keyword"],
                        },
                    ],
                    ensure_ascii=False,
                ),
                "ai_listing_review_json": json.dumps(
                    {
                        "candidates": [
                            {"index": 1, "text": "审核一"},
                            {"index": 2, "text": "审核二"},
                        ]
                    },
                    ensure_ascii=False,
                ),
            },
            {
                "msku": "MSKU-002",
                "owner_name": "",
                "store": "",
                "ai_listing_candidates_json": "[]",
            },
        ]

        workbook = load_workbook(
            BytesIO(build_ai_listing_export_xlsx(rows)),
        )
        worksheet = workbook["AI Listing"]

        self.assertEqual(
            [cell.value for cell in worksheet[1]],
            list(AI_LISTING_EXPORT_HEADERS),
        )
        self.assertEqual(worksheet.max_row, 3)
        self.assertEqual(worksheet.max_column, 16)
        self.assertEqual(worksheet["A2"].value, "审核一")
        self.assertEqual(worksheet["B2"].value, "A" * 180)
        self.assertEqual(
            [worksheet.cell(2, column).value for column in range(3, 8)],
            valid_test_bullets(),
        )
        self.assertEqual(
            worksheet["H2"].value,
            "\n".join(valid_test_keywords()),
        )
        self.assertEqual(worksheet["I2"].value, "审核二")
        self.assertEqual(worksheet["J2"].value, "B" * 180)
        self.assertEqual(
            [worksheet.cell(2, column).value for column in range(11, 16)],
            [f"second bullet {index}" for index in range(1, 6)],
        )
        self.assertEqual(worksheet["P2"].value, "second keyword")
        self.assertTrue(
            all(worksheet.cell(3, column).value is None for column in range(1, 17))
        )

    def test_ai_listing_export_uses_adjusted_selected_components(self):
        rows = [
            {
                "ai_listing_candidates_json": json.dumps(
                    [
                        {
                            "index": 1,
                            "title": "Generated title one",
                            "bullets": ["one"] * 5,
                            "keywords": ["generated keyword one"],
                        },
                        {
                            "index": 2,
                            "title": "Generated title two",
                            "bullets": ["two"] * 5,
                            "keywords": ["old keyword one", "old keyword two"],
                        },
                    ],
                    ensure_ascii=False,
                ),
                "ai_listing_selected_json": json.dumps(
                    {
                        "index": 1,
                        "title": "Generated title one",
                        "bullets": ["two", "two edited", "two", "two", "two"],
                        "keywords": ["adjusted keyword"],
                        "component_sources": {
                            "title": 1,
                            "bullets": 2,
                            "keywords": 2,
                        },
                    },
                    ensure_ascii=False,
                ),
            },
        ]

        worksheet = load_workbook(
            BytesIO(build_ai_listing_export_xlsx(rows)),
        )["AI Listing"]

        self.assertEqual(
            [worksheet.cell(2, column).value for column in range(11, 16)],
            ["two", "two edited", "two", "two", "two"],
        )
        self.assertEqual(worksheet["P2"].value, "adjusted keyword")

    def test_amazon_export_query_reuses_list_filters(self):
        query = {
            "owner_name": ["Alice"],
            "store": ["Store A"],
            "search_field": ["msku"],
            "search": ["ABC"],
        }

        built = build_amazon_product_query(query)

        self.assertIn("p.owner_name=%s", built["where_sql"])
        self.assertIn("p.store=%s", built["where_sql"])
        self.assertIn("p.msku LIKE %s", built["where_sql"])
        self.assertEqual(
            built["params"],
            ["Alice", "Store A", "%ABC%"],
        )

    def test_exact_search_uses_equality_for_search_and_batch(self):
        built = build_amazon_product_query(
            {
                "search_field": ["msku"],
                "search": ["MSKU-001"],
                "batch_search": ["MSKU-002\nMSKU-003"],
                "search_mode": ["exact"],
            }
        )

        self.assertIn("p.msku = %s", built["where_sql"])
        self.assertIn("p.msku = %s OR p.msku = %s", built["where_sql"])
        self.assertEqual(
            built["params"],
            ["MSKU-001", "MSKU-002", "MSKU-003"],
        )

    def test_exact_search_uses_equality_for_store_id_lookup(self):
        built = build_amazon_product_query(
            {
                "search_field": ["store_id"],
                "search": ["3205703656445860"],
                "search_mode": ["exact"],
            }
        )

        self.assertIn("adc.store_id = %s", built["where_sql"])
        self.assertEqual(built["params"], ["3205703656445860"])

    def test_ad_open_query_supports_store_id_asin_and_country(self):
        built = build_amazon_product_query(
            {
                "store_id": ["3205703656445860"],
                "asin": ["B0FFSJ8LRD"],
                "country": ["沙特"],
                "search_field": ["store_id"],
                "search": ["3205"],
            }
        )

        self.assertIn("adc.store_id=%s", built["where_sql"])
        self.assertIn("p.restock_test_asin=%s", built["where_sql"])
        self.assertIn("p.country=%s", built["where_sql"])
        self.assertIn("adc.store_id LIKE %s", built["where_sql"])
        self.assertEqual(
            built["params"],
            ["沙特", "B0FFSJ8LRD", "3205703656445860", "%3205%"],
        )

    def test_ad_open_query_filters_campaign_creation_results(self):
        built = build_amazon_product_query(
            {
                "ad_result_sp_auto_pick": ["失败"],
                "ad_result_sb_video": ["禁用"],
            }
        )

        self.assertIn("p.sp_auto_pick_feedback LIKE %s", built["where_sql"])
        self.assertEqual(built["params"], ["%失败%", "%错误%"])

    def test_ad_open_query_filters_uncreated_campaign_results(self):
        built = build_amazon_product_query(
            {"ad_result_sp_auto_pick": ["未创建"]}
        )

        self.assertIn(
            "TRIM(COALESCE(p.sp_auto_pick_feedback, '')) = ''",
            built["where_sql"],
        )
        self.assertEqual(built["params"], [])

    def test_summary_feedback_filter_maps_waiting_restock_rows(self):
        built = build_amazon_product_query(
            {"feedback:restockTest": ["等待运行"]}
        )

        self.assertIn("p.restock_test_result", built["where_sql"])
        self.assertIn("p.upload_result", built["where_sql"])
        self.assertIn("p.upload_time", built["where_sql"])
        self.assertIn("'assigned'", built["where_sql"])
        self.assertNotIn("p.restock_test_asin", built["where_sql"])
        formatted = built["where_sql"] % tuple(built["params"])
        self.assertIn("LIKE 'success %'", formatted)

    def test_summary_overall_and_ad_feedback_filters_are_applied(self):
        overall = build_amazon_product_query(
            {"overall_feedback": ["运行失败"]}
        )
        ad_disabled = build_amazon_product_query(
            {"ad_feedback": ["未开启"]}
        )
        ad_counted = build_amazon_product_query(
            {"ad_feedback": ["运行失败(2/5)"]}
        )

        self.assertTrue(overall["where_sql"].strip())
        self.assertIn("p.ai_listing", overall["where_sql"])
        self.assertIn("p.upload_video", overall["where_sql"])
        self.assertIn("NOT (COALESCE(TRIM(p.sp_auto_pick)", ad_disabled["where_sql"])
        self.assertNotIn("CASE WHEN", ad_disabled["where_sql"])
        self.assertIn("CASE WHEN", ad_counted["where_sql"])
        self.assertIn("=1", ad_counted["where_sql"])
        self.assertIn("=5", ad_counted["where_sql"])

    def test_feedback_filters_align_each_summary_column(self):
        for key, value in (
            ("feedback:aiListing", "人工介入"),
            ("feedback:uploadStore", "等待运行"),
            ("feedback:restockTest", "运行成功"),
            ("feedback:uploadVideo", "运行失败"),
        ):
            with self.subTest(key=key):
                built = build_amazon_product_query({key: [value]})
                self.assertTrue(built["where_sql"].strip())
                self.assertIn("COALESCE(TRIM(", built["where_sql"])

    def test_invalid_feedback_filters_fail_with_400(self):
        for query in (
            {"feedback:uploadStore": ["未知状态"]},
            {"overall_feedback": ["未开启"]},
            {"ad_feedback": ["运行失败(6/5)"]},
            {"feedback:unknownTask": ["运行成功"]},
        ):
            with self.subTest(query=query):
                with self.assertRaises(ImportValidationError) as caught:
                    build_amazon_product_query(query)
                self.assertEqual(caught.exception.status, 400)

    def test_online_condition_filters_generate_matching_clauses(self):
        cases = [
            ({"restock_condition": ["缺少上传时间"]}, "p.upload_time"),
            ({"condition": ["已满足"]}, "p.m3u8_url"),
            (
                {"upload_condition": ["不可以上传：缺少品牌"]},
                "p.english_keyword",
            ),
            (
                {"condition:spAutoPick": ["等待创建"]},
                "erp_lingxing_ad_config",
            ),
            (
                {"condition:spAutoPick": ["创建失败"]},
                "p.sp_auto_pick_feedback",
            ),
            ({"switch:spAutoPick": ["开"]}, "p.sp_auto_pick"),
            ({"ad_switch": ["开 5/6"]}, "CASE WHEN"),
            ({"attribute:color": ["红色"]}, "p.color=%s"),
        ]
        for query, needle in cases:
            with self.subTest(query=query):
                built = build_amazon_product_query(query)
                self.assertTrue(built["where_sql"].strip())
                self.assertIn(needle, built["where_sql"])

        switched = build_amazon_product_query({"switch:spAutoPick": ["开"]})
        self.assertEqual(switched["params"], ["开"])
        video_result = build_amazon_product_query(
            {"upload_result": ["上传成功"], "view": ["upload-video"]}
        )
        self.assertIn("p.upload_video_result", video_result["where_sql"])
        image_scrape = build_amazon_product_query(
            {"image_scrape": ["待抓取"]}
        )
        self.assertEqual(image_scrape["params"], ["pending"])
        image_partial = build_amazon_product_query(
            {"image_scrape": ["部分成功"]}
        )
        self.assertEqual(image_partial["params"], ["partial"])
        restock_success = build_amazon_product_query(
            {"restock_test_result": ["success"]}
        )
        self.assertIn("p.restock_test_result", restock_success["where_sql"])
        self.assertIn("测试成功", restock_success["where_sql"])
        restock_unstarted = build_amazon_product_query(
            {"restock_test_result": ["未测试"]}
        )
        self.assertIn("p.restock_test_result", restock_unstarted["where_sql"])

    def test_invalid_online_condition_filters_fail_with_400(self):
        for query in (
            {"restock_condition": ["未知条件"]},
            {"condition": ["未知条件"]},
            {"upload_condition": ["未知条件"]},
            {"condition:spAutoPick": ["未知条件"]},
            {"condition:missingCampaign": ["等待创建"]},
            {"ad_switch": ["开 7/6"]},
        ):
            with self.subTest(query=query):
                with self.assertRaises(ImportValidationError) as caught:
                    build_amazon_product_query(query)
                self.assertEqual(caught.exception.status, 400)

    def test_batch_search_caps_keywords_at_one_thousand(self):
        built = build_amazon_product_query(
            {
                "search_field": ["msku"],
                "batch_search": [
                    "\n".join(f"MSKU-{index}" for index in range(1001))
                ],
            }
        )

        self.assertEqual(len(built["params"]), 1000)
        self.assertEqual(built["params"][0], "%MSKU-0%")
        self.assertEqual(built["params"][-1], "%MSKU-999%")

    def test_upload_result_filter_accepts_translated_labels(self):
        uploaded = build_amazon_product_query(
            {"upload_result": ["已上传"]}
        )
        failed = build_amazon_product_query(
            {"upload_result": ["上传失败"]}
        )

        self.assertIn(
            "p.upload_result IN ('已上传', '上传成功', 'success')",
            uploaded["where_sql"],
        )
        self.assertIn("upload_result LIKE %s", failed["where_sql"])
        self.assertEqual(failed["params"], ["%失败%"])

    @patch("services.amazon.amazon_import_service.urllib_request.urlopen")
    def test_verified_token_is_cached_by_token_hash(self, urlopen):
        AUTH_VERIFY_CACHE.clear()
        response = MagicMock()
        response.__enter__.return_value.read.return_value = json.dumps(
            {
                "id": 1,
                "username": "alice",
                "permission_codes": ["online.view"],
            }
        ).encode("utf-8")
        urlopen.return_value = response
        handler = MagicMock()
        handler.headers.get.return_value = "Bearer cached-test-token"

        first = verify_token(handler)
        second = verify_token(handler)

        self.assertEqual(first, second)
        self.assertEqual(urlopen.call_count, 1)
        AUTH_VERIFY_CACHE.clear()

    @patch("services.amazon.amazon_import_service.connect_db")
    def test_filter_facets_are_built_from_all_rows(self, connect_db):
        cursor = MagicMock()
        cursor.fetchall.return_value = [
            {
                "id": 11,
                "date_time": "2026-10-26 10:00:00",
                "owner_name": "夏永康",
                "group_name": "3.2",
                "store": "lontime",
                "product_type": "新品",
                "brand": "Joyzzz",
                "import_status": "可导入",
                "ai_listing": "开",
                "sample_scrape_status": "success",
                "upload_store": "关",
                "image_scrape_status": "idle",
                "upload_result": "",
                "ai_listing_task_status": "success",
                "ai_listing_selected_json": None,
                "has_manual_sample": 0,
                "upload_eligibility": "不可上传",
            },
            {
                "id": 12,
                "date_time": "2026-09-28 10:00:00",
                "owner_name": "米欣",
                "group_name": "1.1",
                "store": "kulsa",
                "product_type": "老品",
                "brand": "X spring",
                "import_status": "可导入",
                "ai_listing": "关",
                "sample_scrape_status": "failed",
                "upload_store": "开",
                "image_scrape_status": "failed",
                "upload_result": "未上传",
                "ai_listing_task_status": "failed",
                "ai_listing_selected_json": '{"title":"A"}',
                "has_manual_sample": 0,
                "upload_eligibility": "可上传",
            },
        ]
        connection = MagicMock()
        connection.cursor.return_value.__enter__.return_value = cursor
        connect_db.return_value = connection

        facet_rows = get_amazon_product_filter_facets()

        self.assertEqual(len(facet_rows), 2)
        self.assertEqual(
            [row["ownerName"] for row in facet_rows],
            ["夏永康", "米欣"],
        )
        self.assertEqual(
            [row["store"] for row in facet_rows],
            ["lontime", "kulsa"],
        )
        self.assertEqual(
            [row["importDate"] for row in facet_rows],
            ["2026-10-26", "2026-09-28"],
        )
        self.assertEqual(
            [row["uploadResult"] for row in facet_rows],
            ["未上传", "未上传"],
        )
        self.assertEqual([row["id"] for row in facet_rows], [11, 12])
        self.assertEqual(
            [row["product_type"] for row in facet_rows],
            ["新品", "老品"],
        )
        self.assertEqual(
            [row["has_listing_data"] for row in facet_rows],
            [False, False],
        )

    def test_bullet_emojis_are_restored_without_duplication(self):
        candidates = [
            {
                "bullets": [
                    "【Powerful Suction】- Cleans dust, hair, and debris, "
                    "works on seats, mats, and floors, saves time, and is easy to use.",
                    "💡【Compact Design】- Stores easily, reaches tight spaces, "
                    "and stays ready for daily cleaning.",
                ]
            }
        ]

        ensure_listing_bullet_emojis(candidates)
        ensure_listing_bullet_emojis(candidates)

        self.assertTrue(
            candidates[0]["bullets"][0].startswith(LISTING_BULLET_EMOJIS[0])
        )
        self.assertTrue(candidates[0]["bullets"][1].startswith("💡"))
        self.assertFalse(candidates[0]["bullets"][1].startswith("💡💡"))

    def test_title_bullets_and_st_are_validated_independently(self):
        candidate = {
            "title": "A" * 180,
            "bullets": valid_test_bullets(),
            "keywords": valid_test_keywords(),
        }

        self.assertTrue(
            validate_listing_candidate_sections(candidate)["valid"]
        )

        candidate["title"] = "A" * 169
        validation = validate_listing_candidate_sections(candidate)
        self.assertFalse(validation["title"]["valid"])
        self.assertTrue(validation["bullets"]["valid"])
        self.assertTrue(validation["keywords"]["valid"])

        candidate["title"] = "A" * 180
        candidate["bullets"] = [
            "✨【FeatureOne】- " + "B" * 50
            for _ in range(5)
        ]
        validation = validate_listing_candidate_sections(candidate)
        self.assertTrue(validation["title"]["valid"])
        self.assertFalse(validation["bullets"]["valid"])
        self.assertTrue(validation["keywords"]["valid"])

        candidate["bullets"] = valid_test_bullets()
        candidate["keywords"] = ["alpha " + "x" * 50]
        validation = validate_listing_candidate_sections(candidate)
        self.assertTrue(validation["title"]["valid"])
        self.assertTrue(validation["bullets"]["valid"])
        self.assertFalse(validation["keywords"]["valid"])

    def test_obsolete_comma_and_keyword_count_rules_are_not_enforced(self):
        candidate = {
            "title": "A" * 180,
            "bullets": [
                "✨【FeatureOne】- " + "B" * 190
                for _ in range(5)
            ],
            "keywords": [
                "alpha " + "x" * 80,
                "beta " + "y" * 80,
                "gamma " + "z" * 80,
            ],
        }

        validation = validate_listing_candidate_sections(candidate)

        self.assertTrue(validation["title"]["valid"])
        self.assertTrue(validation["bullets"]["valid"])
        self.assertTrue(validation["keywords"]["valid"])
        self.assertEqual(
            inspect_listing_stage_reply(
                "keywords",
                "整列搜索关键词：\n\nalpha " + "x" * 80
                + "\n\nbeta " + "y" * 80
                + "\n\ngamma " + "z" * 80,
            )["valid"],
            True,
        )

    @patch("services.amazon.ai_provider.call_ai_chat")
    def test_provider_returns_closest_candidates_after_stage_validation_failure(
        self,
        call_ai_chat,
    ):
        call_ai_chat.side_effect = [
            "title ok",
            "bullets ok",
            "keywords far",
            "keywords close",
        ]

        def validate(stage, answer):
            if stage != "keywords":
                return {"valid": True, "issues": [], "details": {}}
            if answer == "keywords far":
                return {
                    "valid": False,
                    "issues": ["问题一", "问题二"],
                    "details": {
                        "keyword_count": 1,
                        "total_chars": 40,
                    },
                }
            return {
                "valid": False,
                "issues": ["仅需微调"],
                "details": {
                    "keyword_count": 10,
                    "total_chars": 360,
                },
            }

        result = run_provider_listing_outputs(
            {"title": "title", "bullets": "bullets", "keywords": "keywords"},
            prompt_order=("title", "bullets", "keywords"),
            api_base="https://example.com/v1",
            api_key="test-key",
            model="test-model",
            proxy_url="",
            timeout=10,
            stage_validator=validate,
            max_stage_attempts=2,
        )

        self.assertEqual(result["keywords"], "keywords close")
        self.assertEqual(
            result["__validation_fallback__"]["keywords"]["issues"],
            ["仅需微调"],
        )

    def test_invalid_stage_fallback_builds_two_editable_candidates(self):
        candidates = parse_ai_listing_candidates(
            {
                "title": "商品标题1：Title One\n商品标题2：Title Two",
                "bullets": (
                    "第1份五点描述：\nA\n\nB\n\nC\n\nD\n\nE\n\n"
                    "第2份五点描述：\nF\n\nG\n\nH\n\nI\n\nJ"
                ),
                "keywords": "整列搜索关键词：\npen holder\npen holder",
                "__validation_fallback__": {
                    "keywords": {
                        "attempt": 2,
                        "issues": ["关键词重复：pen holder"],
                        "details": {},
                    }
                },
            }
        )

        self.assertEqual(len(candidates), 2)
        self.assertTrue(candidates[0]["needs_manual_adjustment"])
        self.assertEqual(
            candidates[0]["keywords"],
            ["pen holder", "pen holder"],
        )
        self.assertIn(
            "关键词重复",
            candidates[0]["generation_issues"][0]["message"],
        )

    @patch(
        "services.amazon.amazon_import_service.call_ai_chat",
        side_effect=[
            "整列搜索关键词：\n\npen " + "K" * 116,
            "整列搜索关键词：\n\npen " + "K" * 156,
            "整列搜索关键词：\n\npen " + "K" * 236,
        ],
    )
    def test_st_repair_changes_only_st_keywords(self, call_ai_chat):
        candidate = {
            "index": 1,
            "title": "A" * 180,
            "bullets": valid_test_bullets(),
            "keywords": ["pen " + "K" * 80],
        }
        original_title = candidate["title"]
        original_bullets = list(candidate["bullets"])

        repaired = repair_listing_keyword_lengths(
            {"id": 1, "brand": "Joyzzz", "english_keyword": "pen"},
            [candidate],
            "ST rule",
            [],
            {},
        )

        self.assertEqual(call_ai_chat.call_count, 3)
        self.assertEqual(repaired[0]["keywords"], ["pen " + "K" * 236])
        self.assertEqual(repaired[0]["title"], original_title)
        self.assertEqual(repaired[0]["bullets"], original_bullets)

    @patch("services.amazon.amazon_import_service.call_ai_chat")
    def test_bullet_repair_allows_three_validation_attempts(
        self,
        call_ai_chat,
    ):
        call_ai_chat.side_effect = [
            valid_bullet_reply("A", 120),
            valid_bullet_reply("B", 160),
            valid_bullet_reply("C", 240),
        ]
        candidates = [
            {
                "index": 1,
                "title": "A" * 180,
                "bullets": ["Short"] * 5,
                "keywords": valid_test_keywords(),
            }
        ]

        repaired = repair_listing_bullet_lengths(
            {"id": 1, "brand": "Joyzzz", "english_keyword": "pen"},
            candidates,
            "Bullet rule",
            [],
            {},
        )

        self.assertEqual(call_ai_chat.call_count, 3)
        self.assertGreaterEqual(
            sum(len(item) for item in repaired[0]["bullets"]),
            1000,
        )

    @patch(
        "services.amazon.amazon_import_service.call_ai_chat",
        return_value=f"商品标题 2：\n{'C' * 180}",
    )
    def test_only_failed_section_is_retried_and_other_results_are_kept(
        self,
        call_ai_chat,
    ):
        valid_title = "A" * 180
        valid_bullets = valid_test_bullets()
        valid_keywords = valid_test_keywords()
        candidates = [
            {
                "index": 1,
                "title": valid_title,
                "bullets": list(valid_bullets),
                "keywords": list(valid_keywords),
            },
            {
                "index": 2,
                "title": "Short title",
                "bullets": list(valid_bullets),
                "keywords": list(valid_keywords),
            },
        ]

        repaired = repair_listing_validation_sections(
            {"id": 1, "brand": "Joyzzz", "english_keyword": "pen"},
            candidates,
            {
                "title": "Title rule",
                "bullets": "Bullet rule",
                "keywords": "ST rule",
            },
            [],
            {},
        )

        self.assertEqual(call_ai_chat.call_count, 1)
        self.assertEqual(repaired[0]["title"], valid_title)
        self.assertEqual(repaired[0]["bullets"], valid_bullets)
        self.assertEqual(repaired[0]["keywords"], valid_keywords)
        self.assertEqual(repaired[1]["title"], "C" * 180)
        self.assertEqual(repaired[1]["bullets"], valid_bullets)
        self.assertEqual(repaired[1]["keywords"], valid_keywords)

    @patch(
        "services.amazon.amazon_import_service.call_ai_chat",
        return_value=(
            "商品标题 1：\n"
            + "A" * 185
            + "\n商品标题 2：\n"
            + "B" * 190
        ),
    )
    def test_short_titles_get_one_targeted_length_repair(self, _call_ai_chat):
        candidates = [
            {"index": 1, "title": "Short title one"},
            {"index": 2, "title": "Short title two"},
        ]
        usage = []

        repaired = repair_listing_title_lengths(
            {"brand": "Joyzzz", "english_keyword": "mat"},
            candidates,
            "Title rule",
            usage,
        )

        self.assertEqual(len(repaired[0]["title"]), 185)
        self.assertEqual(len(repaired[1]["title"]), 190)

    @patch("services.amazon.amazon_import_service.call_ai_chat")
    def test_title_repair_uses_exact_feedback_for_second_attempt(
        self,
        call_ai_chat,
    ):
        call_ai_chat.side_effect = [
            "商品标题 1：\nStill too short\n商品标题 2：\nStill short",
            (
                "商品标题 1：\n"
                + "C" * 186
                + "\n商品标题 2：\n"
                + "D" * 187
            ),
        ]
        candidates = [
            {"index": 1, "title": "Short title one"},
            {"index": 2, "title": "Short title two"},
        ]

        repaired = repair_listing_title_lengths(
            {"id": 1, "brand": "Joyzzz", "english_keyword": "mat"},
            candidates,
            "Title rule",
            [],
        )

        self.assertEqual(call_ai_chat.call_count, 2)
        second_prompt = call_ai_chat.call_args_list[1].args[0][0]["content"]
        self.assertIn("当前精确长度", second_prompt)
        self.assertIn("至少需要增加", second_prompt)
        self.assertEqual(len(repaired[0]["title"]), 186)
        self.assertEqual(len(repaired[1]["title"]), 187)

    def test_short_title_is_completed_from_real_candidate_phrases(self):
        candidates = [
            {
                "index": 1,
                "title": "Joyzzz Magnetic Pen, Fidget Tool",
                "bullets": [
                    "✨【Smooth Writing Refills & Touch Tips】- "
                    "Smooth ink flow, soft touch tips, refillable core.",
                    "💡【Drop-Resistant Alloy Build】- "
                    "Solid metal body, durable plating, secure joints.",
                    "✅【Complete Gift Box Set】- "
                    "Ready to give, simple storage, travel friendly.",
                    "🛡️【Portable Desk Fidget Design】- "
                    "Quiet focus, compact size, daily desk use.",
                    "📦【Creative Shape Building Set】- "
                    "Endless shapes, tactile play, adult stress relief.",
                ],
                "keywords": ["magnetic fidget pen adults"],
            }
        ]

        complete_listing_title_lengths({"id": 1}, candidates)

        title = candidates[0]["title"]
        self.assertGreaterEqual(len(title), 170)
        self.assertLessEqual(len(title), 200)
        self.assertGreaterEqual(title.count(","), 3)
        self.assertNotIn("&", title)

    @patch("services.amazon.amazon_import_service.call_ai_chat")
    def test_title_repair_continues_from_closer_invalid_result(
        self,
        call_ai_chat,
    ):
        first_invalid = "A" * 160
        call_ai_chat.side_effect = [
            f"商品标题 1：\n{first_invalid}",
            (
                "商品标题 1：\n"
                + "B" * 186
            ),
        ]
        candidates = [
            {
                "index": 1,
                "title": "Short title",
                "bullets": [],
                "keywords": [],
            }
        ]

        repaired = repair_listing_title_lengths(
            {"id": 1, "brand": "Joyzzz", "english_keyword": "pen"},
            candidates,
            "Title rule",
            [],
        )

        second_prompt = call_ai_chat.call_args_list[1].args[0][0]["content"]
        self.assertIn("当前精确长度：160字符", second_prompt)
        self.assertEqual(len(repaired[0]["title"]), 186)

    @patch("services.amazon.amazon_import_service.call_ai_chat")
    def test_title_repair_allows_three_validation_attempts(
        self,
        call_ai_chat,
    ):
        call_ai_chat.side_effect = [
            f"商品标题 1：\n{'A' * 100}",
            f"商品标题 1：\n{'B' * 160}",
            f"商品标题 1：\n{'C' * 186}",
        ]
        candidates = [
            {
                "index": 1,
                "title": "Short title",
                "bullets": [],
                "keywords": [],
            }
        ]

        repaired = repair_listing_title_lengths(
            {"id": 1, "brand": "Joyzzz", "english_keyword": "pen"},
            candidates,
            "Title rule",
            [],
        )

        self.assertEqual(call_ai_chat.call_count, 3)
        third_prompt = call_ai_chat.call_args_list[2].args[0][0]["content"]
        self.assertIn("当前精确长度：160字符", third_prompt)
        self.assertEqual(len(repaired[0]["title"]), 186)

    @patch(
        "services.amazon.amazon_import_service.call_ai_chat",
        return_value=valid_bullet_reply("E", 240),
    )
    def test_bullet_total_gets_targeted_length_repair(self, _call_ai_chat):
        candidates = [
            {"index": 1, "bullets": ["Short"] * 5},
            {"index": 2, "bullets": ["Small"] * 5},
        ]

        repaired = repair_listing_bullet_lengths(
            {"id": 1, "brand": "Joyzzz", "english_keyword": "fan"},
            candidates,
            "Five bullet rule",
            [],
        )

        self.assertEqual(len(repaired[0]["bullets"]), 5)
        self.assertGreaterEqual(
            sum(len(item) for item in repaired[0]["bullets"]),
            1000,
        )
        self.assertGreaterEqual(
            sum(len(item) for item in repaired[1]["bullets"]),
            1000,
        )
        self.assertTrue(
            all(
                item.startswith(LISTING_BULLET_EMOJIS[index])
                for index, item in enumerate(repaired[0]["bullets"])
            )
        )

    def test_permission_helper_supports_super_admin_and_explicit_codes(self):
        self.assertTrue(has_permission({"is_super_admin": True}, "any.permission"))
        self.assertTrue(
            has_permission(
                {
                    "is_super_admin": False,
                    "permission_codes": ["online.view"],
                },
                "online.view",
            )
        )
        self.assertFalse(
            has_permission(
                {
                    "is_super_admin": False,
                    "permission_codes": ["online.view"],
                },
                "online.manage",
            )
        )

    def test_sample_detail_paths_require_sample_field_permission(self):
        view_only = {
            "is_super_admin": False,
            "permission_codes": ["online.view"],
        }
        with self.assertRaises(ImportValidationError) as raised:
            validate_online_view_permissions(
                "/api/amazon-sample-listings/",
                view_only,
            )
        self.assertEqual(raised.exception.status, 403)

        validate_online_view_permissions(
            "/api/amazon-sample-listings/",
            {
                "is_super_admin": False,
                "permission_codes": [
                    "online.view",
                    "online.field.sample",
                ],
            },
        )

    def test_component_view_permission_is_checked_independently(self):
        account = {
            "is_super_admin": False,
            "permission_codes": [
                "online.view",
                "online.ai_listing.view",
            ],
        }
        validate_online_view_permissions(
            "/api/amazon-products/",
            account,
            "temp-sheet",
        )
        with self.assertRaises(ImportValidationError) as raised:
            validate_online_view_permissions(
                "/api/amazon-products/",
                account,
                "rpa-summary",
            )
        self.assertEqual(raised.exception.status, 403)

    def test_hidden_samples_are_removed_from_raw_product_data(self):
        row = {
            "id": 1,
            "sample_data_json": "[]",
            "raw_data_json": json.dumps(
                {
                    "品牌": "Aputue",
                    "样本来源": "样本ASIN处抓取",
                    "样本ASIN1": "B012345678",
                    "样本五点1": "Sensitive competitor copy",
                },
                ensure_ascii=False,
            ),
        }
        serialized = serialize_product(
            row,
            include_prompt=False,
            include_sample=False,
            include_listing=False,
        )

        self.assertEqual(serialized["raw_data"], {"品牌": "Aputue"})
        self.assertNotIn("sample_data", serialized)

    def test_original_product_link_extracts_asin_and_country(self):
        self.assertEqual(
            parse_original_amazon_link(
                "https://www.amazon.sa/example/dp/B012345678?th=1"
            ),
            ("B012345678", "沙特"),
        )
        self.assertEqual(
            parse_original_amazon_link(
                "www.amazon.ae/gp/product/B0ABCDEFGH"
            ),
            ("B0ABCDEFGH", "阿联酋"),
        )

    def test_original_product_link_rejects_unsupported_host(self):
        with self.assertRaisesMessage(Exception, "仅支持"):
            parse_original_amazon_link("https://example.com/dp/B012345678")

    def test_upload_disabled_clears_original_link_and_image_links(self):
        row = {
            "date_time": "2026-10-31",
            "msku": "TEST-SKU",
            "owner_name": "Tester",
            "group_name": "1.1",
            "store": "peakupo",
            "country": "沙特",
            "product_type": "新品",
            "chinese_keyword": "风扇",
            "english_keyword": "fan",
            "brand": "Aputue",
            "category_node": "",
            "price": "",
            "length_cm": "",
            "width_cm": "",
            "height_cm": "",
            "weight_g": "",
            "quantity": "",
            "color": "",
            "capacity": "",
            "size": "",
            "product_weight": "",
            "power": "",
            "other": "",
            "original_asin": "B012345678",
            "original_country": "沙特",
            "image_links": [],
            "sample_source": "直接提供样本数据",
            "sample_brand": "",
            "sample_title": "",
            "sample_points": [],
            "sample_asins": [],
            "sample_asin_slots": [],
            "ai_listing": "关",
            "upload_store": "关",
            "restock_test": "关",
            "sp_auto_pick": "关",
            "sp_manual_asin": "关",
            "sp_manual_keyword": "关",
            "sb_video": "",
            "sd_asin": "关",
            "sd_audience": "关",
        }
        raw_data = {
            "原链接的ASIN": "B012345678",
            "原链接ASIN的国家": "沙特",
            "图片链接1": "https://example.com/1.jpg",
        }

        apply_field_exclusions(row, raw_data)

        self.assertEqual(row["original_asin"], "")
        self.assertEqual(row["original_country"], "")
        self.assertEqual(row["image_links"], [])
        self.assertEqual(raw_data["原链接的ASIN"], "")
        self.assertEqual(raw_data["图片链接1"], "")

    def test_exclusive_fields_are_ignored_after_selector_changes(self):
        raw_data = {
            "原链接的ASIN": "B012345678",
            "原链接ASIN的国家": "沙特",
            "图片链接1": "https://example.com/1.jpg",
            "样本ASIN1": "B012345678",
            "样本品牌": "Brand",
            "样本标题": "Title",
            "样本五点1": "Bullet",
        }
        new_product = {
            "ai_listing": "开",
            "upload_store": "开",
            "product_type": "新品",
            "original_asin": "B012345678",
            "original_country": "沙特",
            "image_links": ["https://example.com/1.jpg"],
            "sample_source": "直接提供样本数据",
            "sample_asins": [{"asin": "B012345678"}],
            "sample_asin_slots": [{"asin": "B012345678"}],
            "sample_brand": "Brand",
            "sample_title": "Title",
            "sample_points": ["Bullet"],
        }
        apply_field_exclusions(new_product, raw_data)

        self.assertEqual(new_product["original_asin"], "")
        self.assertEqual(new_product["original_country"], "")
        self.assertEqual(new_product["sample_asins"], [])
        self.assertEqual(new_product["sample_brand"], "Brand")
        self.assertEqual(raw_data["原链接的ASIN"], "")
        self.assertEqual(raw_data["原链接ASIN的国家"], "")
        self.assertEqual(raw_data["样本ASIN1"], "")

        old_product = {
            "ai_listing": "开",
            "upload_store": "开",
            "product_type": "老品",
            "original_asin": "B012345678",
            "image_links": ["https://example.com/1.jpg"],
            "sample_source": "样本ASIN处抓取",
            "sample_brand": "Brand",
            "sample_title": "Title",
            "sample_points": ["Bullet"],
        }
        old_raw = {
            "图片链接1": "https://example.com/1.jpg",
            "样本品牌": "Brand",
            "样本标题": "Title",
            "样本五点1": "Bullet",
        }
        apply_field_exclusions(old_product, old_raw)

        self.assertEqual(old_product["image_links"], [])
        self.assertEqual(old_product["sample_brand"], "")
        self.assertEqual(old_product["sample_title"], "")
        self.assertEqual(old_product["sample_points"], [])
        self.assertEqual(old_raw["图片链接1"], "")
        self.assertEqual(old_raw["样本五点1"], "")


class AmazonImportManualWorkflowTests(SimpleTestCase):
    def build_row(self, **overrides):
        row = {
            "date_time": "2026-11-14",
            "msku": "FLOW-001",
            "owner_name": "刘琛",
            "department": "运营一部",
            "group_name": "1.1",
            "store": "lumix",
            "country": "沙特",
            "product_type": "新品",
            "chinese_keyword": "",
            "english_keyword": "",
            "brand": "",
            "category_node": "",
            "price": "",
            "length_cm": "",
            "width_cm": "",
            "height_cm": "",
            "weight_g": "",
            "quantity": "",
            "color": "",
            "capacity": "",
            "size": "",
            "product_weight": "",
            "power": "",
            "other": "",
            "ai_listing": "关",
            "upload_store": "关",
            "restock_test": "关",
            "sp_auto_pick": "关",
            "sp_manual_asin": "关",
            "sp_manual_keyword": "关",
            "sb_video": "",
            "sd_asin": "关",
            "sd_audience": "关",
            "sample_source": "",
            "sample_brand": "",
            "sample_title": "",
            "sample_points": [],
            "sample_asins": [],
            "sample_asin_slots": [],
            "manual_listing_title": "",
            "manual_listing_point_1": "",
            "manual_listing_point_2": "",
            "manual_listing_point_3": "",
            "manual_listing_point_4": "",
            "manual_listing_point_5": "",
            "manual_listing_keywords": "",
            "original_asin": "",
            "original_country": "",
            "image_links": [],
            "restock_test_asin": "",
            "restock_test_fnsku": "",
            "restock_test_storage_type": "",
            "owner_config_found": True,
            "store_config_found": True,
        }
        row.update(overrides)
        return row

    def test_ad_only_flow_accepts_asin_and_optional_restock_fields(self):
        row = self.build_row(sp_auto_pick="开")
        errors = validate_row(row)
        self.assertIn(
            "中文核心关键词",
            [field for field, _message in errors],
        )
        row["restock_test_asin"] = "B012345678"
        row["chinese_keyword"] = "风扇"

        self.assertEqual(validate_row(row), [])

        row["restock_test_fnsku"] = "X001234567"
        row["restock_test_storage_type"] = "标准仓储"
        self.assertEqual(validate_row(row), [])

    def test_ai_asin_source_requires_at_least_one_sample_asin(self):
        row = self.build_row(
            ai_listing="开",
            sample_source="样本ASIN处抓取",
            chinese_keyword="风扇",
            english_keyword="fan",
            brand="Aputue",
        )
        messages = dict(validate_row(row))
        self.assertIn("样本ASIN", messages)

        row["sample_asin_slots"] = [
            {
                "sample_index": 1,
                "asin": "B012345678",
                "marketplace": "com",
            }
        ]
        self.assertEqual(validate_row(row), [])

    def test_ai_direct_sample_requires_all_manual_sample_fields(self):
        row = self.build_row(
            ai_listing="开",
            sample_source="直接提供样本数据",
            chinese_keyword="风扇",
            english_keyword="fan",
            brand="Aputue",
        )
        messages = dict(validate_row(row))
        self.assertIn("样本品牌", messages)
        self.assertIn("样本五点5", messages)

    def test_enabled_ai_and_upload_switches_keep_required_data(self):
        row = self.build_row(
            ai_listing="开",
            sample_source="直接提供样本数据",
            chinese_keyword="风扇",
            english_keyword="fan",
            brand="Aputue",
            sp_auto_pick="开",
            restock_test_asin="B0HY6V8T12",
        )

        messages = dict(
            validate_row(
                row,
                allow_external_restock_data=True,
                summary_mode=True,
            )
        )
        self.assertIn("样本五点1", messages)

        row["sample_brand"] = "Sample"
        row["sample_title"] = "Sample title"
        row["sample_points"] = ["1", "2", "3", "4", "5"]
        for index, point in enumerate(row["sample_points"], start=1):
            row[f"sample_point_{index}"] = point
        self.assertEqual(
            validate_row(
                row,
                allow_external_restock_data=True,
                summary_mode=True,
            ),
            [],
        )

        row["upload_store"] = "开"
        messages = dict(
            validate_row(
                row,
                allow_external_restock_data=True,
                summary_mode=True,
            )
        )
        self.assertIn("类目节点", messages)
        self.assertIn("售价", messages)
        self.assertIn("图片链接1", messages)

        row.update(
            {
                "category_node": "家居",
                "price": "10",
                "length_cm": "10",
                "width_cm": "10",
                "height_cm": "10",
                "weight_g": "200",
                "image_links": ["https://example.com/main.jpg"],
            }
        )
        self.assertEqual(
            validate_row(
                row,
                allow_external_restock_data=True,
                summary_mode=True,
            ),
            [],
        )

    def test_switch_matrix_only_requires_data_for_enabled_flows(self):
        ad_fields = (
            "sp_auto_pick",
            "sp_manual_asin",
            "sp_manual_keyword",
            "sd_asin",
            "sd_audience",
        )
        sample_fields = {
            "sample_brand": "Sample brand",
            "sample_title": "Sample title",
            "sample_point_1": "1",
            "sample_point_2": "2",
            "sample_point_3": "3",
            "sample_point_4": "4",
            "sample_point_5": "5",
        }
        upload_fields = {
            "category_node": "家居",
            "price": "10",
            "length_cm": "10",
            "width_cm": "10",
            "height_cm": "10",
            "weight_g": "200",
        }
        manual_fields = {
            "manual_listing_title": "Listing title",
            "manual_listing_point_1": "1",
            "manual_listing_point_2": "2",
            "manual_listing_point_3": "3",
            "manual_listing_point_4": "4",
            "manual_listing_point_5": "5",
            "manual_listing_keywords": "keyword",
        }

        for ai_listing in ("关", "开"):
            for upload_store in ("关", "开"):
                for restock_test in ("关", "开"):
                    for upload_video in ("关", "开"):
                        for ad_field in (None, *ad_fields):
                            row = self.build_row(
                                ai_listing=ai_listing,
                                upload_store=upload_store,
                                restock_test=restock_test,
                                upload_video=upload_video,
                                sample_source="直接提供样本数据",
                            )
                            if ad_field:
                                row[ad_field] = "开"
                            expected = set()
                            if ai_listing == "开":
                                expected.update(
                                    (
                                        "样本品牌",
                                        "样本标题",
                                        "样本五点1",
                                        "样本五点2",
                                        "样本五点3",
                                        "样本五点4",
                                        "样本五点5",
                                    )
                                )
                            if upload_store == "开":
                                expected.update(
                                    (
                                        "类目节点",
                                        "售价",
                                        "长(cm)",
                                        "宽(cm)",
                                        "高(cm)",
                                        "重量(g)",
                                        "图片链接1",
                                    )
                                )
                                if ai_listing == "关":
                                    expected.update(
                                        (
                                            "Listing数据标题",
                                            "Listing数据五点1",
                                            "Listing数据五点2",
                                            "Listing数据五点3",
                                            "Listing数据五点4",
                                            "Listing数据五点5",
                                            "Listing数据ST词",
                                        )
                                    )
                            if (
                                ai_listing == "开"
                                or upload_store == "开"
                                or upload_video == "开"
                            ):
                                expected.add("品牌")
                            if (
                                ai_listing == "开"
                                or upload_store == "开"
                                or upload_video == "开"
                            ):
                                expected.add("英文核心关键词")
                            if ad_field:
                                expected.add("中文核心关键词")
                                if restock_test == "关":
                                    expected.add("ASIN")

                            actual = {
                                field
                                for field, _message in validate_row(
                                    row,
                                    allow_external_restock_data=True,
                                    summary_mode=True,
                                )
                            }
                            context = (
                                ai_listing,
                                upload_store,
                                restock_test,
                                upload_video,
                                ad_field,
                            )
                            self.assertEqual(actual, expected, context)

                            complete = {**row}
                            if ai_listing == "开":
                                complete.update(sample_fields)
                                complete["sample_points"] = [
                                    "1",
                                    "2",
                                    "3",
                                    "4",
                                    "5",
                                ]
                            if upload_store == "开":
                                complete.update(upload_fields)
                                complete["image_links"] = [
                                    "https://example.com/main.jpg"
                                ]
                                if ai_listing == "关":
                                    complete.update(manual_fields)
                            if "品牌" in expected:
                                complete["brand"] = "Aputue"
                            if "英文核心关键词" in expected:
                                complete["english_keyword"] = "fan"
                            if "中文核心关键词" in expected:
                                complete["chinese_keyword"] = "风扇"
                            if "ASIN" in expected:
                                complete["restock_test_asin"] = "B0HY6V8T12"

                            self.assertEqual(
                                validate_row(
                                    complete,
                                    allow_external_restock_data=True,
                                    summary_mode=True,
                                ),
                                [],
                                context,
                            )

    def test_upload_store_new_and_old_product_rules(self):
        row = self.build_row(
            upload_store="开",
            chinese_keyword="风扇",
            english_keyword="fan",
            brand="Aputue",
            category_node="1:2",
            price="99",
            length_cm="10",
            width_cm="10",
            height_cm="10",
            weight_g="100",
            manual_listing_title="Manual listing",
            manual_listing_point_1="Point 1",
            manual_listing_point_2="Point 2",
            manual_listing_point_3="Point 3",
            manual_listing_point_4="Point 4",
            manual_listing_point_5="Point 5",
            manual_listing_keywords="fan\ncooling",
        )
        messages = dict(validate_row(row))
        self.assertIn("图片链接1", messages)

        row["image_links"] = ["https://example.com/main.jpg"]
        self.assertEqual(validate_row(row), [])

        row["product_type"] = "老品"
        row["image_links"] = []
        row["original_asin"] = "B012345678"
        row["original_country"] = "沙特"
        self.assertEqual(validate_row(row), [])

    def test_manual_listing_is_required_when_ai_off_and_upload_on(self):
        row = self.build_row(
            upload_store="开",
            chinese_keyword="风扇",
            english_keyword="fan",
            brand="Aputue",
            category_node="1:2",
            price="99",
            length_cm="10",
            width_cm="10",
            height_cm="10",
            weight_g="100",
        )
        row["image_links"] = ["https://example.com/main.jpg"]
        messages = dict(validate_row(row))
        self.assertIn("Listing数据标题", messages)

        row.update(
            {
                "manual_listing_title": "Manual listing",
                "manual_listing_point_1": "Point 1",
                "manual_listing_point_2": "Point 2",
                "manual_listing_point_3": "Point 3",
                "manual_listing_point_4": "Point 4",
                "manual_listing_point_5": "Point 5",
                "manual_listing_keywords": "fan\ncooling",
            }
        )
        self.assertEqual(validate_row(row), [])

    def test_field_exclusions_clear_disabled_source_branch_and_derive_flags(self):
        raw_data = {
            "样本来源": "样本ASIN处抓取",
            "样本品牌": "Brand",
            "样本标题": "Title",
            "样本五点1": "Bullet",
        }
        row = self.build_row(
            ai_listing="开",
            sample_source="样本ASIN处抓取",
            sample_brand="Brand",
            sample_title="Title",
            sample_points=["Bullet"],
        )

        apply_field_exclusions(row, raw_data)

        self.assertEqual(row["sample_brand"], "")
        self.assertEqual(row["sample_title"], "")
        self.assertEqual(row["sample_points"], [])
        self.assertEqual(row["sb_video"], "")

    def test_edit_row_keeps_upload_images_for_enabled_branch(self):
        product = {
            **self.build_row(
                ai_listing="开",
                sample_source="直接提供样本数据",
                chinese_keyword="风扇",
                english_keyword="fan",
                brand="Aputue",
            ),
            "id": 88,
            "excel_row": 5,
            "sample_asins_json": "[]",
            "sample_data_json": "[]",
            "manual_listing_json": None,
            "image_links_json": "[]",
            "manual_image_links_json": "[]",
            "raw_data_json": "{}",
        }
        payload = {
            "sample_source": "直接提供样本数据",
            "sample_asins": [],
            "sample_brand": "Sample Brand",
            "sample_title": "Sample Title",
            "sample_points": ["1", "2", "3", "4", "5"],
        }

        row = build_product_edit_row(product, payload)

        self.assertEqual(row["sample_asins"], [])
        self.assertEqual(row["sample_brand"], "Sample Brand")
        self.assertEqual(row["sample_points"], ["1", "2", "3", "4", "5"])
        self.assertEqual(row["image_links"], [""] * 9)

    def test_edit_preserves_sample_content_when_ad_ready_payload_is_blank(self):
        sample_points = ["1", "2", "3", "4", "5"]
        product = {
            **self.build_row(
                ai_listing="开",
                sample_source="直接提供样本数据",
                chinese_keyword="风扇",
                english_keyword="fan",
                brand="Aputue",
                sp_auto_pick="开",
            ),
            "id": 881,
            "excel_row": 9,
            "sample_asins_json": "[]",
            "sample_data_json": json.dumps(
                [
                    {
                        "source_type": "manual",
                        "brand": "Existing brand",
                        "title": "Existing title",
                        "points": sample_points,
                    }
                ],
                ensure_ascii=False,
            ),
            "manual_listing_json": None,
            "image_links_json": "[]",
            "manual_image_links_json": "[]",
            "raw_data_json": "{}",
        }
        payload = {
            "ai_listing": "开",
            "sample_source": "直接提供样本数据",
            "sample_asins": [],
            "sample_brand": "",
            "sample_title": "",
            "sample_points": [],
            "sp_auto_pick": "开",
            "restock_test_asin": "B0HY6V8T12",
        }

        row = build_product_edit_row(product, payload)

        self.assertEqual(row["sample_brand"], "Existing brand")
        self.assertEqual(row["sample_title"], "Existing title")
        self.assertEqual(row["sample_points"], sample_points)
        self.assertEqual(
            validate_row(
                row,
                allow_external_restock_data=True,
                summary_mode=True,
            ),
            [],
        )

    def test_edit_preserves_worker_images_and_restock_shared_fields(self):
        product = {
            **self.build_row(
                ai_listing="关",
                upload_store="关",
                restock_test="关",
                product_type="老品",
            ),
            "id": 89,
            "excel_row": 6,
            "sample_asins_json": "[]",
            "sample_data_json": "[]",
            "manual_listing_json": None,
            "image_links_json": '["https://example.com/worker.jpg"]',
            "manual_image_links_json": "[]",
            "raw_data_json": "{}",
            "restock_test_asin": "B012345678",
            "restock_test_fnsku": "X001234567",
            "restock_test_storage_type": "标准仓储",
        }

        row = build_product_edit_row(product, {})

        self.assertEqual(
            row["image_links"],
            ["https://example.com/worker.jpg"] + [""] * 8,
        )
        self.assertEqual(row["restock_test_asin"], "B012345678")
        self.assertEqual(row["restock_test_fnsku"], "X001234567")
        self.assertEqual(row["restock_test_storage_type"], "标准仓储")

    def test_edit_preserves_data_that_the_current_flow_does_not_use(self):
        product = {
            **self.build_row(
                ai_listing="关",
                upload_store="关",
                restock_test="关",
                product_type="老品",
            ),
            "id": 90,
            "excel_row": 7,
            "sample_asins_json": "[]",
            "sample_data_json": "[]",
            "manual_listing_json": json.dumps(
                {
                    "title": "历史标题",
                    "bullets": ["1", "2", "3", "4", "5"],
                    "keywords": ["old"],
                },
                ensure_ascii=False,
            ),
            "image_links_json": '["https://example.com/worker.jpg"]',
            "manual_image_links_json": "[]",
            "raw_data_json": "{}",
            "restock_test_asin": "worker-note",
            "restock_test_fnsku": "X001234567",
            "restock_test_storage_type": "标准仓储",
            "sb_video": "开",
        }

        row = build_product_edit_row(product, {})

        self.assertEqual(row["manual_listing_title"], "历史标题")
        self.assertEqual(row["manual_listing_point_1"], "1")
        self.assertEqual(row["image_links"][0], "https://example.com/worker.jpg")
        self.assertEqual(row["restock_test_asin"], "worker-note")
        self.assertEqual(row["restock_test_fnsku"], "X001234567")
        self.assertEqual(row["restock_test_storage_type"], "标准仓储")
        self.assertEqual(row["sb_video"], "开")

    def test_edit_ignores_readonly_asin_sample_display_values(self):
        product = {
            **self.build_row(
                ai_listing="开",
                upload_store="关",
                sample_source="样本ASIN处抓取",
                chinese_keyword="风扇",
                english_keyword="fan",
                brand="Aputue",
            ),
            "id": 91,
            "excel_row": 8,
            "sample_asins_json": json.dumps(
                [
                    {
                        "sample_index": 1,
                        "asin": "B012345678",
                        "marketplace": "com",
                    }
                ],
                ensure_ascii=False,
            ),
            "sample_data_json": json.dumps(
                [
                    {
                        "sample_index": 1,
                        "source_type": "asin",
                        "asin": "B012345678",
                        "marketplace": "com",
                        "brand": "ASIN Brand",
                        "title": "ASIN Title",
                        "points": ["1", "2", "3", "4", "5"],
                        "status": "success",
                    }
                ],
                ensure_ascii=False,
            ),
            "manual_listing_json": None,
            "image_links_json": "[]",
            "manual_image_links_json": "[]",
            "raw_data_json": "{}",
        }

        row = build_product_edit_row(
            product,
            {
                "sample_source": "样本ASIN处抓取",
                "sample_brand": "ASIN Brand",
                "sample_title": "ASIN Title",
                "sample_points": ["1", "2", "3", "4", "5"],
            },
        )

        self.assertEqual(row["sample_brand"], "")
        self.assertEqual(row["sample_title"], "")
        self.assertEqual(row["sample_points"], [])

    def test_edit_switch_off_keeps_sample_asins_when_payload_is_empty(self):
        product = {
            **self.build_row(
                ai_listing="开",
                upload_store="关",
                sample_source="样本ASIN处抓取",
                chinese_keyword="风扇",
                english_keyword="fan",
                brand="Aputue",
            ),
            "id": 95,
            "excel_row": 10,
            "sample_asins_json": json.dumps(
                [
                    {
                        "sample_index": 1,
                        "asin": "B012345678",
                        "marketplace": "com",
                    }
                ],
                ensure_ascii=False,
            ),
            "sample_data_json": "[]",
            "manual_listing_json": None,
            "image_links_json": "[]",
            "manual_image_links_json": "[]",
            "raw_data_json": "{}",
        }

        row = build_product_edit_row(
            product,
            {
                "ai_listing": "关",
                "upload_store": "关",
                "sample_source": "样本ASIN处抓取",
                "sample_asins": [],
            },
        )

        self.assertEqual(
            row["sample_asins"],
            [
                {
                    "sample_index": 1,
                    "asin": "B012345678",
                    "marketplace": "com",
                }
            ],
        )

    @patch(
        "services.amazon.amazon_import_service.sync_upload_video_switch"
    )
    @patch("services.amazon.amazon_import_service.sync_product_scrape_jobs")
    @patch("services.amazon.amazon_import_service.validate_row")
    @patch("services.amazon.amazon_import_service.connect_db")
    def test_summary_edit_switch_off_preserves_generated_data(
        self,
        connect_db,
        validate_row,
        sync_product_scrape_jobs,
        sync_upload_video_switch,
    ):
        ai_listing = {
            "title": "AI 标题",
            "bullets": ["1", "2", "3", "4", "5"],
            "keywords": ["fan"],
        }
        sample = {
            "sample_index": 1,
            "source_type": "asin",
            "asin": "B012345678",
            "marketplace": "com",
            "brand": "ASIN Brand",
            "title": "ASIN Title",
            "points": ["A", "B", "C", "D", "E"],
            "status": "success",
            "capture_source": "rpa",
        }
        product = {
            **self.build_row(
                ai_listing="开",
                upload_store="关",
                sample_source="样本ASIN处抓取",
                chinese_keyword="风扇",
                english_keyword="fan",
                brand="Aputue",
            ),
            "id": 92,
            "excel_row": 9,
            "sample_asins_json": json.dumps(
                [
                    {
                        "sample_index": 1,
                        "asin": "B012345678",
                        "marketplace": "com",
                    }
                ],
                ensure_ascii=False,
            ),
            "sample_data_json": json.dumps([sample], ensure_ascii=False),
            "manual_listing_json": None,
            "upload_listing_json": json.dumps(ai_listing, ensure_ascii=False),
            "ai_listing_candidates_json": json.dumps(
                [ai_listing],
                ensure_ascii=False,
            ),
            "ai_listing_selected_json": json.dumps(
                ai_listing,
                ensure_ascii=False,
            ),
            "ai_listing_selected_variant": 1,
            "image_links_json": "[]",
            "manual_image_links_json": "[]",
            "raw_data_json": "{}",
            "upload_result": "已上传",
            "upload_file_name": "upload.xlsx",
            "upload_time": datetime(2026, 12, 15, 9, 0, 0),
        }
        payload = {
            "ai_listing": "关",
            "upload_store": "关",
            "sample_source": "样本ASIN处抓取",
            "sample_asins": [
                {
                    "sample_index": 1,
                    "asin": "B012345678",
                    "marketplace": "com",
                }
            ],
            "sample_brand": sample["brand"],
            "sample_title": sample["title"],
            "sample_points": sample["points"],
            "manual_listing_title": ai_listing["title"],
            "manual_listing_point_1": "1",
            "manual_listing_point_2": "2",
            "manual_listing_point_3": "3",
            "manual_listing_point_4": "4",
            "manual_listing_point_5": "5",
            "manual_listing_keywords": "fan",
        }
        cursor = MagicMock()
        cursor.fetchone.return_value = product
        connection = MagicMock()
        connection.cursor.return_value.__enter__.return_value = cursor
        connect_db.return_value = connection
        validate_row.return_value = []
        sync_product_scrape_jobs.return_value = {"jobs_created": 0}

        result = save_product_summary_data(92, payload)

        update_sql = next(
            call.args[0]
            for call in cursor.execute.call_args_list
            if "UPDATE erp_amazon_product" in call.args[0]
        )
        self.assertNotIn("sample_data_json", update_sql)
        self.assertNotIn("manual_listing_json", update_sql)
        self.assertNotIn("upload_listing_json", update_sql)
        self.assertNotIn("ai_listing_candidates_json", update_sql)
        self.assertNotIn("ai_listing_selected_json", update_sql)
        self.assertNotIn("upload_result=%s", update_sql)
        self.assertFalse(result["upload_result_reset"])

    @patch("services.amazon.amazon_import_service.refresh_product_sample_stats")
    @patch("services.amazon.amazon_import_service.sync_own_gallery_job")
    def test_summary_sync_keeps_inactive_sample_rows(
        self,
        sync_own_gallery_job_mock,
        refresh_sample_stats,
    ):
        cursor = MagicMock()
        row = self.build_row(
            ai_listing="关",
            upload_store="关",
            sample_source="样本ASIN处抓取",
        )

        sync_product_scrape_jobs(
            cursor,
            93,
            row,
            {},
            datetime(2026, 12, 15, 9, 0, 0),
            preserve_inactive_data=True,
        )

        executed_sql = [
            call.args[0] for call in cursor.execute.call_args_list
        ]
        self.assertFalse(
            any(
                "erp_amazon_sample_listing SET is_active=0" in sql
                for sql in executed_sql
            )
        )
        sync_own_gallery_job_mock.assert_called_once()
        refresh_sample_stats.assert_called_once_with(
            cursor,
            93,
            datetime(2026, 12, 15, 9, 0, 0),
            preserve_inactive_data=True,
        )

    def test_inactive_gallery_sync_keeps_existing_media_data(self):
        cursor = MagicMock()

        sync_own_gallery_job(
            cursor,
            94,
            {
                "product_type": "老品",
                "original_asin": "B012345678",
                "original_country": "美国",
                "upload_store": "关",
            },
            {},
            datetime(2026, 12, 15, 9, 0, 0),
            preserve_inactive_data=True,
        )

        executed_sql = [
            call.args[0] for call in cursor.execute.call_args_list
        ]
        self.assertFalse(
            any("UPDATE erp_amazon_product" in sql for sql in executed_sql)
        )

    def test_import_dropdown_options_come_from_template(self):
        options = get_amazon_import_dropdown_options()

        self.assertIn("刘琛", options["owners"])
        self.assertIn("高墅", options["owners"])
        self.assertIn("lumix", options["stores"])
        self.assertIn("FASTBUY-Turkey", options["stores"])
        self.assertEqual(
            options["owner_departments"]["刘琛"],
            "运营一部",
        )
        self.assertEqual(options["owner_groups"]["全思思"], "1.2")
        self.assertEqual(
            options["store_countries"]["sunshineseller"],
            "阿联酋",
        )
        self.assertEqual(
            options["product_types"],
            ["新品", "老品"],
        )
        self.assertEqual(options["switch_options"], ["开", "关"])
        self.assertIn("土耳其", options["source_countries"])
        self.assertIn("样本ASIN处抓取", options["sample_sources"])
        self.assertIn("Aputue", options["brands"])

    def test_config_mapping_fills_department_group_and_country(self):
        workbook = Workbook()
        sheet = workbook.active
        sheet.title = "配置表"
        sheet.append(["姓名", "部门", "小组名", "店铺", "国家"])
        sheet.append(["刘琛", "运营一部", "1.1组", "lumix", "沙特"])
        config = read_workbook_config(workbook)
        values = [""] * 67
        values[column_index_from_string("D") - 1] = "刘琛"
        values[column_index_from_string("G") - 1] = "lumix"

        row = build_row(5, values, config)

        self.assertEqual(row["department"], "运营一部")
        self.assertEqual(row["group_name"], "1.1")
        self.assertEqual(row["country"], "沙特")
        self.assertNotIn("site", row)

    def test_manual_listing_is_serialized_without_manual_image_columns(self):
        row = self.build_row(
            upload_store="开",
            chinese_keyword="风扇",
            english_keyword="fan",
            brand="Aputue",
            category_node="1:2",
            price="99",
            length_cm="10",
            width_cm="10",
            height_cm="10",
            weight_g="100",
            manual_listing_title="Manual listing",
            manual_listing_point_1="Point 1",
            manual_listing_point_2="Point 2",
            manual_listing_point_3="Point 3",
            manual_listing_point_4="Point 4",
            manual_listing_point_5="Point 5",
            manual_listing_keywords="fan\ncooling",
        )
        row["image_links"] = ["https://example.com/main.jpg"]
        apply_field_exclusions(row, {})
        row["row_number"] = 5
        row["raw_data"] = {}
        fields, values = product_insert_values(
            row,
            batch_id=1,
            now=datetime(2026, 11, 14, 12, 0, 0),
        )
        payload = dict(zip(fields, values))

        manual_listing = json.loads(payload["manual_listing_json"])
        upload_listing = json.loads(payload["upload_listing_json"])
        manual_images = json.loads(payload["manual_image_links_json"])
        self.assertNotIn("manual_listing", payload)
        self.assertNotIn("manual_upload_store", payload)
        self.assertNotIn("restock_tested", payload)
        self.assertEqual(manual_listing["title"], "Manual listing")
        self.assertEqual(manual_listing["keywords"], ["fan", "cooling"])
        self.assertEqual(upload_listing, manual_listing)
        self.assertEqual(manual_images, [])

    @patch(
        "services.amazon.amazon_import_service.sync_upload_video_switch"
    )
    @patch("services.amazon.amazon_import_service.sync_product_scrape_jobs")
    @patch("services.amazon.amazon_import_service.validate_row")
    @patch("services.amazon.amazon_import_service.build_product_edit_row")
    @patch("services.amazon.amazon_import_service.connect_db")
    def test_summary_edit_resets_generated_data_and_requeues_worker_images(
        self,
        connect_db,
        build_product_edit_row,
        validate_row,
        sync_product_scrape_jobs,
        sync_upload_video_switch,
    ):
        row = self.build_row(
            ai_listing="关",
            upload_store="开",
            restock_test="关",
            product_type="老品",
            original_asin="B012345678",
            original_country="沙特",
        )
        row.update(
            {
                "manual_image_links": [],
                "manual_listing_data": None,
                "raw_data": {},
            }
        )
        product = {
            **row,
            "id": 101,
            "sample_data_json": "[]",
            "sample_asins_json": "[]",
            "manual_listing_json": None,
            "manual_image_links_json": "[]",
            "image_links_json": "[]",
            "raw_data_json": "{}",
            "upload_result": "已上传",
            "upload_file_name": "upload.xlsx",
            "upload_time": datetime(2026, 12, 15, 9, 0, 0),
            "upload_video_result": "已上传",
            "upload_video_file_name": "video.xlsx",
            "upload_video_time": datetime(2026, 12, 15, 9, 0, 0),
        }
        cursor = MagicMock()
        cursor.fetchone.return_value = product
        connection = MagicMock()
        connection.cursor.return_value.__enter__.return_value = cursor
        connect_db.return_value = connection
        build_product_edit_row.return_value = row
        validate_row.return_value = []
        sync_product_scrape_jobs.return_value = {"jobs_created": 1}

        result = save_product_summary_data(
            101,
            {
                "reset_worker_listing": True,
                "regenerate_worker_images": True,
                "reset_rpa_upload": True,
                "reset_rpa_upload_video": True,
            },
        )

        self.assertTrue(result["worker_images_requeued"])
        self.assertTrue(result["worker_listing_reset"])
        self.assertTrue(result["rpa_upload_reset"])
        self.assertTrue(result["rpa_upload_video_reset"])
        self.assertTrue(result["upload_result_reset"])
        self.assertTrue(
            sync_product_scrape_jobs.call_args.kwargs[
                "force_image_refresh"
            ]
        )
        update_sql = next(
            call.args[0]
            for call in cursor.execute.call_args_list
            if "UPDATE erp_amazon_product" in call.args[0]
        )
        self.assertIn("upload_result=%s", update_sql)
        self.assertIn("upload_video_result=%s", update_sql)
        self.assertIn("upload_video_file_name=%s", update_sql)


class AmazonScraperParserTests(SimpleTestCase):
    def test_listing_url_is_limited_to_supported_marketplaces(self):
        self.assertEqual(
            build_listing_url("B012345678", "sa"),
            "https://www.amazon.sa/gp/aw/d/B012345678?language=en_SA",
        )
        with self.assertRaisesMessage(Exception, "不支持的站点"):
            build_listing_url("B012345678", "unsupported")

    def test_parser_extracts_core_listing_fields(self):
        source = """
        <html>
          <span id="productTitle">Portable USB Fan</span>
          <a id="bylineInfo">Visit the Aputue Store</a>
          <div id="feature-bullets">
            <span class="a-list-item">Quiet cooling airflow</span>
            <span class="a-list-item">USB powered</span>
          </div>
          <ul class="a-unordered-list desktop-media-mainView">
            <li data-csa-c-media-type="IMAGE" data-csa-c-item-id=" 01RmK+J4pJL "></li>
            <li data-csa-c-media-type="IMAGE" data-csa-c-item-id=" 71Example01 "></li>
            <li data-csa-c-media-type="IMAGE" data-csa-c-item-id="71Example02"></li>
          </ul>
        </html>
        """
        parsed = parse_listing_html(source)

        self.assertEqual(parsed["title"], "Portable USB Fan")
        self.assertEqual(parsed["brand"], "Aputue")
        self.assertEqual(
            parsed["bullets"],
            ["Quiet cooling airflow", "USB powered"],
        )
        self.assertEqual(
            parsed["images"],
            [
                "https://m.media-amazon.com/images/I/71Example01.jpg",
                "https://m.media-amazon.com/images/I/71Example02.jpg",
            ],
        )
        self.assertFalse(parsed["language_mismatch"])

    def test_gallery_images_are_limited_to_nine_after_exclusion(self):
        items = "".join(
            (
                '<li data-csa-c-media-type="IMAGE" '
                f'data-csa-c-item-id=" item-{index:02d} "></li>'
            )
            for index in range(11)
        )
        source = (
            '<html><ul class="desktop-media-mainView custom-class">'
            '<li data-csa-c-media-type="IMAGE" '
            'data-csa-c-item-id="01RmK+J4pJL"></li>'
            '<li data-csa-c-media-type="VIDEO" '
            'data-csa-c-item-id="video-item"></li>'
            f"{items}</ul></html>"
        )

        images = parse_listing_html(source)["images"]

        self.assertEqual(len(images), 9)
        self.assertEqual(
            images[0],
            "https://m.media-amazon.com/images/I/item-00.jpg",
        )
        self.assertNotIn(
            "https://m.media-amazon.com/images/I/01RmK+J4pJL.jpg",
            images,
        )
        self.assertNotIn(
            "https://m.media-amazon.com/images/I/video-item.jpg",
            images,
        )

    def test_gallery_without_image_items_returns_empty_list(self):
        source = '<html><ul class="desktop-media-mainView"></ul></html>'

        self.assertEqual(parse_listing_html(source)["images"], [])

    def test_parser_extracts_images_from_color_images_payload(self):
        source = r"""
        <html>
          <script>
            colorImages': { 'initial': A.$.parseJSON('[{
              \"hiRes\":\"https://m.media-amazon.com/images/I/71Example01._AC_SL1500_.jpg\",
              \"physicalIdForMedia\":\"71Example01\",
              \"variant\":\"MAIN\",\"extension\":\"\"
            },{
              \"physicalIdForMedia\":\"71Example02\",
              \"variant\":\"PT01\",\"extension\":\"\"
            },{
              \"physicalIdForMedia\":\"video-id\",
              \"variant\":\"VIDEO\",\"extension\":\"mp4\"
            }]') }
          </script>
        </html>
        """

        self.assertEqual(
            parse_listing_html(source)["images"],
            [
                "https://m.media-amazon.com/images/I/71Example01.jpg",
                "https://m.media-amazon.com/images/I/71Example02.jpg",
            ],
        )

    def test_parser_extracts_m3u8_from_critical_features_script(self):
        source = """
        <html>
          <div id="ATFCriticalFeaturesDataContainer">
            <script>
              window.videoTemplate =
                "https://video.example.com/01.jobtemplate.hls.m3u8";
            </script>
          </div>
        </html>
        """

        self.assertEqual(
            parse_listing_html(source)["m3u8_url"],
            "https://video.example.com/01.jobtemplate.hls.m3u8",
        )

    @patch("services.amazon.amazon_listing_worker.log")
    @patch("services.amazon.amazon_listing_worker.finish_job")
    @patch("services.amazon.amazon_listing_worker.update_own_image_status")
    @patch("services.amazon.amazon_listing_worker.save_listing_cache")
    @patch("services.amazon.amazon_listing_worker.scrape_listing")
    @patch("services.amazon.amazon_listing_worker.load_listing_cache")
    @patch("services.amazon.amazon_listing_worker.connect_db")
    def test_own_gallery_without_images_fails_with_clear_reason(
        self,
        connect_db,
        load_listing_cache,
        scrape_listing,
        save_listing_cache,
        update_own_image_status,
        finish_job,
        _log,
    ):
        cursor = MagicMock()
        cursor.fetchone.return_value = {
            "id": 7,
            "product_type": "老品",
            "original_asin": "B012345678",
            "original_country": "沙特",
        }
        connection = MagicMock()
        connection.cursor.return_value.__enter__.return_value = cursor
        connect_db.return_value = connection
        load_listing_cache.return_value = None
        scrape_listing.return_value = {
            "brand": "Brand",
            "title": "Title",
            "bullets": ["Bullet"],
            "images": [],
        }

        job = {
            "id": 11,
            "product_id": 7,
            "asin": "B012345678",
            "marketplace": "sa",
        }
        process_own_gallery_job(job)

        error = "原链接没有图片，且没有可复用的历史图片链接"
        update_own_image_status.assert_called_with(7, "failed", error)
        finish_job.assert_called_with(job, "failed", error=error)
        save_listing_cache.assert_called_once()


class UploadFileBuilderRuleTests(SimpleTestCase):
    def test_all_supported_countries_use_the_same_fulfillment_value(self):
        self.assertEqual(
            FULFILLMENT_BY_CURRENCY,
            {
                "SAR": "Fulfilment by Amazon (EU)",
                "AED": "Fulfilment by Amazon (EU)",
            },
        )

    def test_product_requires_between_one_and_nine_images(self):
        def product_with_images(images):
            return product_from_db_row(
                {
                    "date_time": "2026-12-24",
                    "msku": "MSKU-1",
                    "owner_name": "Owner",
                    "store": "store",
                    "country": "沙特",
                    "category_node": "100",
                    "price": "10",
                    "brand": "Brand",
                    "length_cm": "1",
                    "width_cm": "1",
                    "height_cm": "1",
                    "weight_g": "100",
                    "upload_listing_json": json.dumps(
                        {
                            "title": "Title",
                            "bullets": ["1", "2", "3", "4", "5"],
                            "keywords": ["keyword"],
                        }
                    ),
                    "image_links_json": json.dumps(images),
                }
            )

        self.assertFalse(
            any(
                "图片" in reason
                for reason in eligibility_errors(
                    product_with_images(["https://example.com/1.jpg"])
                )
            )
        )
        self.assertFalse(
            any(
                "图片" in reason
                for reason in eligibility_errors(
                    product_with_images(
                        [
                            f"https://example.com/{index}.jpg"
                            for index in range(IMAGE_COUNT)
                        ]
                    )
                )
            )
        )
        self.assertIn(
            "没有图片链接",
            eligibility_errors(product_with_images([])),
        )
        self.assertTrue(
            any(
                "图片链接超过 9 张" in reason
                for reason in eligibility_errors(
                    product_with_images(
                        [
                            f"https://example.com/{index}.jpg"
                            for index in range(IMAGE_COUNT + 1)
                        ]
                    )
                )
            )
        )


class TranslationAndExportTests(SimpleTestCase):
    def test_translation_cache_key_is_deterministic(self):
        first = translation_cache_key("Portable USB fan")
        second = translation_cache_key("Portable USB fan")
        self.assertEqual(first, second)
        self.assertEqual(len(first), 64)

    @patch("services.amazon.amazon_import_service.SyncTranslator")
    def test_free_translation_uses_freetrans_client(self, translator_class):
        translator = MagicMock()
        translator.__enter__.return_value = translator
        translator.translate.return_value = [
            MagicMock(text="便携 USB 风扇 & 支架。")
        ]
        translator_class.return_value = translator

        result = call_free_translate_text("Portable USB fan & stand")

        self.assertEqual(result, "便携 USB 风扇 & 支架。")
        translator_class.assert_called_once()
        translator.translate.assert_called_once_with(
            ["Portable USB fan & stand"],
            dest="zh-cn",
            src="auto",
        )

    def test_export_writer_forces_strings_to_safe_cell_type(self):
        workbook = Workbook()
        worksheet = workbook.active
        write_cell_value(worksheet, 1, 1, "=HYPERLINK(\"https://example.com\")")
        output = BytesIO()
        workbook.save(output)

        output.seek(0)
        reloaded = load_workbook(output, data_only=False)
        cell = reloaded.active.cell(1, 1)
        self.assertEqual(cell.data_type, "s")
        self.assertTrue(cell.value.startswith("=HYPERLINK"))
