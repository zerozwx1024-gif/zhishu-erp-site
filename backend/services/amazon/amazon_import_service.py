from __future__ import annotations

import hashlib
import io
import ipaddress
import json
import os
import queue
import re
import sys
import time
import traceback
import unicodedata
import uuid
import zipfile
from datetime import date, datetime, timedelta
from decimal import Decimal, InvalidOperation
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from threading import Thread
from threading import Lock
from pathlib import Path
from urllib import error as urllib_error
from urllib import request as urllib_request

BACKEND_DIR = Path(__file__).resolve().parents[2]
ROOT_DIR = BACKEND_DIR.parent if (BACKEND_DIR.parent / "frontend").exists() else BACKEND_DIR
VENV_SITE_PACKAGES = BACKEND_DIR / ".venv" / "Lib" / "site-packages"
if VENV_SITE_PACKAGES.exists():
    sys.path.insert(0, str(VENV_SITE_PACKAGES))

import pymysql
from freetrans import SyncTranslator
from pymysql.cursors import DictCursor

if __package__:
    from .amazon_value_normalization import (
        is_valid_asin_value,
        normalize_asin_value_impl,
        normalize_cell_value,
        to_decimal_value,
        to_int_value,
    )
else:
    from amazon_value_normalization import (
        is_valid_asin_value,
        normalize_asin_value_impl,
        normalize_cell_value,
        to_decimal_value,
        to_int_value,
    )

try:
    from .amazon_rate_limiter import (
        RateLimiterUnavailable,
        get_rate_limiter,
    )
except ImportError:
    from amazon_rate_limiter import (
        RateLimiterUnavailable,
        get_rate_limiter,
    )

try:
    from .ai_provider import AIProviderError
    from .ai_provider import call_ai_chat as provider_call_ai_chat
    from .ai_provider import generate_listing_outputs as provider_generate_listing_outputs
    from .ai_review_listing import (
        REVIEW_DATA_BLOCK_CATALOG,
        REVIEW_JUDGMENT_RULES_DEFAULT,
        REVIEW_JUDGMENT_RULES_KEY,
        REVIEW_JUDGMENT_RULES_STORAGE_KEY,
        REVIEW_PROHIBITED_CONTENT_DEFAULT,
        REVIEW_PROHIBITED_CONTENT_KEY,
        REVIEW_PROHIBITED_CONTENT_STORAGE_KEY,
        REVIEW_PROMPT_SCHEMA_DEFAULT,
        REVIEW_PROMPT_SCHEMA_STORAGE_KEY,
        REVIEW_STAGE_META,
        compact_review_text,
        normalize_review_prompt_schema,
        render_review_prompt,
        render_review_prompt_for_candidate,
        validate_review_prompt_schema,
    )
    from .mihomo_proxy import (
        apply_mihomo_subscription,
        build_mihomo_config,
        fetch_subscription,
        get_mihomo_proxy_state,
        reload_mihomo_config,
        subscription_url_hint,
        validate_subscription_url,
        write_mihomo_config,
    )
    from .ai_model_config import (
        AI_API_KEY_ROTATION_RULE,
        AI_MODEL_CONFIG_KEY,
        AI_PROVIDER_CATALOG,
        AI_REASONING_EFFORT_OPTIONS,
        DEFAULT_AI_MODEL_CONFIG,
        get_ai_model_config_storage_key,
        get_default_ai_model_config,
        get_ai_provider,
        next_ai_api_key,
        normalize_ai_model_config_scope,
        normalize_ai_model_config,
    )
    from .rpa_feedback_history import (
        build_grouped_rpa_feedback_snapshot,
        rpa_summary_task_catalog,
    )
    from .amazon_ai_coordinator import get_ai_task_coordinator
    from . import amazon_ai_task_store
except ImportError:
    from ai_provider import AIProviderError
    from ai_provider import call_ai_chat as provider_call_ai_chat
    from ai_provider import generate_listing_outputs as provider_generate_listing_outputs
    from ai_review_listing import (
        REVIEW_DATA_BLOCK_CATALOG,
        REVIEW_JUDGMENT_RULES_DEFAULT,
        REVIEW_JUDGMENT_RULES_KEY,
        REVIEW_JUDGMENT_RULES_STORAGE_KEY,
        REVIEW_PROHIBITED_CONTENT_DEFAULT,
        REVIEW_PROHIBITED_CONTENT_KEY,
        REVIEW_PROHIBITED_CONTENT_STORAGE_KEY,
        REVIEW_PROMPT_SCHEMA_DEFAULT,
        REVIEW_PROMPT_SCHEMA_STORAGE_KEY,
        REVIEW_STAGE_META,
        compact_review_text,
        normalize_review_prompt_schema,
        render_review_prompt,
        render_review_prompt_for_candidate,
        validate_review_prompt_schema,
    )
    from mihomo_proxy import (
        apply_mihomo_subscription,
        build_mihomo_config,
        fetch_subscription,
        get_mihomo_proxy_state,
        reload_mihomo_config,
        subscription_url_hint,
        validate_subscription_url,
        write_mihomo_config,
    )
    from ai_model_config import (
        AI_API_KEY_ROTATION_RULE,
        AI_MODEL_CONFIG_KEY,
        AI_PROVIDER_CATALOG,
        AI_REASONING_EFFORT_OPTIONS,
        DEFAULT_AI_MODEL_CONFIG,
        get_ai_model_config_storage_key,
        get_default_ai_model_config,
        get_ai_provider,
        next_ai_api_key,
        normalize_ai_model_config_scope,
        normalize_ai_model_config,
    )
    from rpa_feedback_history import (
        build_grouped_rpa_feedback_snapshot,
        rpa_summary_task_catalog,
    )
    from amazon_ai_coordinator import get_ai_task_coordinator
    import amazon_ai_task_store


SHEET_NAME = "填写数据"
CONFIG_SHEET_NAME = "配置表"
DATA_START_ROW = 5
MAX_FILE_SIZE = 20 * 1024 * 1024
MAX_UNCOMPRESSED_FILE_SIZE = 200 * 1024 * 1024
MAX_IMPORT_ROWS = 20000
MAX_ERRORS_IN_RESPONSE = 500
MAX_JSON_BODY_SIZE = 1 * 1024 * 1024
DEFAULT_PAGE_SIZE = 200
MAX_PAGE_SIZE = 1000
MAX_BATCH_SEARCH_KEYWORDS = 1000
AMAZON_IMPORT_TEMPLATE_PATH = (
    Path(__file__).with_name("private")
    / "zhishu_erp_amazon_full_automation_import_template.xlsm"
)
AMAZON_IMPORT_TEMPLATE_FILE_NAME = "指数ERP_亚马逊全自动化商品批量导入模板.xlsm"
SAMPLE_DETAIL_API_PATHS = {
    "/api/amazon-listing-jobs/",
    "/api/amazon-sample-listings/",
}
PRODUCT_REVISION_TABLES = (
    "erp_amazon_product",
    "erp_lingxing_ad_config",
    "erp_amazon_listing_generation",
    "erp_amazon_sample_listing",
)
PRODUCT_REVISION_CACHE_SECONDS = 0.5
PRODUCT_REVISION_STREAM_SECONDS = 45
RPA_CLAIM_TABLE_NAMES = frozenset(
    {
        "erp_amazon_rpa_ad_open_claim",
        "erp_amazon_rpa_capture_claim",
        "erp_amazon_rpa_upload_claim",
        "erp_amazon_rpa_upload_video_claim",
        "erp_amazon_rpa_restock_test_claim",
    }
)
_PRODUCT_REVISION_LOCK = Lock()
_PRODUCT_REVISION_CACHE = {"revision": "", "expires_at": 0.0}
ONLINE_COMPONENT_VIEW_PERMISSIONS = {
    "product-data": "online.import_records.view",
    "rpa-charts": "online.dashboard.view",
    "rpa-summary": "online.summary.view",
    "temp-sheet": "online.ai_listing.view",
    "upload-store": "online.upload_store.view",
    "restock-test": "online.restock_test.view",
    "ad-open": "online.ad_open.view",
    "upload-video": "online.upload_video.view",
}
ONLINE_COMPONENT_VIEW_PERMISSION_CODES = tuple(
    ONLINE_COMPONENT_VIEW_PERMISSIONS.values()
)
UPLOAD_ELIGIBLE_SQL = """
    (
        p.upload_listing_json IS NOT NULL
        AND p.upload_listing_json NOT IN ('', 'null', '{}')
        AND COALESCE(
            JSON_UNQUOTE(
                JSON_EXTRACT(p.upload_listing_json, '$.title')
            ),
            ''
        ) <> ''
        AND JSON_LENGTH(
            p.upload_listing_json, '$.bullets'
        ) = 5
        AND NOT JSON_CONTAINS(
            p.upload_listing_json, '""', '$.bullets'
        )
        AND JSON_LENGTH(
            p.upload_listing_json, '$.keywords'
        ) >= 1
        AND NOT JSON_CONTAINS(
            p.upload_listing_json, '""', '$.keywords'
        )
        AND JSON_LENGTH(COALESCE(p.image_links_json, '[]')) >= 1
        AND JSON_LENGTH(COALESCE(p.image_links_json, '[]')) <= 9
        AND TRIM(COALESCE(p.date_time, '')) <> ''
        AND TRIM(COALESCE(p.msku, '')) <> ''
        AND TRIM(COALESCE(p.owner_name, '')) <> ''
        AND TRIM(COALESCE(p.department, '')) <> ''
        AND TRIM(COALESCE(p.group_name, '')) <> ''
        AND TRIM(COALESCE(p.store, '')) <> ''
        AND p.product_type IN ('新品', '老品')
        AND (
            p.product_type <> '老品'
            OR (
                TRIM(COALESCE(p.original_asin, '')) <> ''
                AND TRIM(COALESCE(p.original_country, '')) <> ''
            )
        )
        AND TRIM(COALESCE(p.category_node, '')) <> ''
        AND TRIM(COALESCE(p.country, '')) <> ''
        AND TRIM(COALESCE(p.brand, '')) <> ''
        AND p.price IS NOT NULL
        AND p.length_cm IS NOT NULL
        AND p.width_cm IS NOT NULL
        AND p.height_cm IS NOT NULL
        AND p.weight_g IS NOT NULL
    )
"""

AMAZON_PRODUCT_LIST_COLUMNS = """
    p.id, p.batch_id, p.excel_row, p.date_time, p.msku, p.owner_name,
    p.department, p.group_name, p.store, p.country,
    p.product_type, p.chinese_keyword,
    p.english_keyword, p.brand, p.category_node, p.price, p.length_cm,
    p.width_cm, p.height_cm, p.weight_g, p.quantity, p.color,
    p.capacity, p.size, p.product_weight, p.power, p.other,
    p.original_asin, p.original_country, p.image_links_json,
    p.manual_image_links_json, p.manual_listing_json,
    p.upload_listing_json, p.m3u8_url,
    p.sample_source, p.sample_asins_json, p.sample_data_json,
    p.ai_listing, p.ai_listing_requested_by_id,
    p.ai_listing_requested_by_name, p.upload_store, p.upload_result,
    p.upload_file_name, p.upload_time, p.restock_test, p.sp_auto_pick,
    p.sp_manual_asin, p.sp_manual_keyword, p.sb_video, p.sd_asin,
    p.sd_audience, p.import_status, p.created_at, p.updated_at,
    p.image_scrape_status, p.image_scraped_at, p.image_scrape_error,
    p.sample_scrape_status, p.sample_scraped_at, p.sample_scrape_error,
    p.sample_total_count, p.sample_success_count,
    p.ai_listing_candidates_json, p.ai_listing_selected_json,
    p.ai_listing_selected_variant, p.ai_listing_generated_at,
    p.ai_listing_review_status, p.ai_listing_review_json,
    p.ai_listing_review_updated_at,
    p.ad_open_keywords_json, p.ad_open_feedback, p.ad_open_feedback_time,
    p.sp_auto_pick_feedback,
    p.sp_manual_asin_feedback, p.sp_manual_keyword_feedback,
    p.sb_video_feedback, p.sd_asin_feedback, p.sd_audience_feedback,
    p.sp_auto_pick_feedback_time,
    p.sp_manual_asin_feedback_time, p.sp_manual_keyword_feedback_time,
    p.sb_video_feedback_time, p.sd_asin_feedback_time,
    p.sd_audience_feedback_time,
    p.restock_test_asin, p.restock_test_fnsku,
    p.restock_test_storage_type, p.restock_test_link_status,
    p.restock_test_result,
    p.restock_test_error, p.restock_test_time, p.restock_test_updated_at,
    p.upload_video, p.upload_video_result, p.upload_video_file_name,
    p.upload_video_time
"""

VIEW_OPTIONAL_PRODUCT_COLUMNS = {
    "sample": (
        "p.sample_asins_json,",
        "p.sample_data_json,",
    ),
    "listing_candidates": (
        "p.ai_listing_candidates_json,",
    ),
}


def amazon_product_list_columns(view: str = "") -> str:
    columns = AMAZON_PRODUCT_LIST_COLUMNS.replace(
        "p.ai_listing_prompt_json,",
        "",
    ).replace("p.raw_data_json,", "")
    if view and view not in {"temp-sheet", "rpa-summary"}:
        for token in (
            *VIEW_OPTIONAL_PRODUCT_COLUMNS["sample"],
            *VIEW_OPTIONAL_PRODUCT_COLUMNS["listing_candidates"],
        ):
            columns = columns.replace(token, "")
    return columns

DATA_COLUMNS = [
    ("C", "msku", "MSKU"),
    ("D", "owner_name", "归属人"),
    ("E", "department", "部门"),
    ("F", "group_name", "组名"),
    ("G", "store", "店铺"),
    ("H", "country", "国家"),
    ("I", "product_type", "新/老品"),
    ("J", "ai_listing", "AI写listing"),
    ("K", "upload_store", "上传店铺"),
    ("L", "restock_test", "发补货测试"),
    ("N", "sp_auto_pick", "SP-自动-捡"),
    ("O", "sp_manual_asin", "SP-手动-捡-asin品类"),
    ("P", "sp_manual_keyword", "SP-手动-捡-词-广泛+词组+精准"),
    ("Q", "sd_asin", "SD-转化量-内容-asin品类"),
    ("R", "sd_audience", "SD-转化量-受众"),
    ("S", "sb_video", "SB-视频"),
    ("T", "sample_source", "样本来源"),
    ("U", "chinese_keyword", "中文核心关键词"),
    ("V", "english_keyword", "英文核心关键词"),
    ("W", "brand", "品牌"),
    ("X", "category_node", "类目节点"),
    ("Y", "price", "售价"),
    ("Z", "length_cm", "长cm"),
    ("AA", "width_cm", "宽cm"),
    ("AB", "height_cm", "高cm"),
    ("AC", "weight_g", "重量g"),
    ("AD", "quantity", "数量"),
    ("AE", "color", "颜色"),
    ("AF", "capacity", "容量"),
    ("AG", "size", "尺寸"),
    ("AH", "product_weight", "产品重量"),
    ("AI", "power", "功率"),
    ("AJ", "other", "其他"),
    ("AK", "manual_listing_title", "Listing数据标题"),
    ("AL", "manual_listing_point_1", "Listing数据五点1"),
    ("AM", "manual_listing_point_2", "Listing数据五点2"),
    ("AN", "manual_listing_point_3", "Listing数据五点3"),
    ("AO", "manual_listing_point_4", "Listing数据五点4"),
    ("AP", "manual_listing_point_5", "Listing数据五点5"),
    ("AQ", "manual_listing_keywords", "Listing数据ST词（换行分隔）"),
    ("AR", "sample_asin_1", "美国站第1个样本ASIN"),
    ("AS", "sample_asin_2", "美国站第2个样本ASIN"),
    ("AT", "sample_asin_3", "美国站第3个样本ASIN"),
    ("AU", "sample_asin_4", "沙特第1个竞品ASIN"),
    ("AV", "sample_asin_5", "沙特第2个竞品ASIN"),
    ("AW", "sample_asin_6", "阿联酋第1个竞品ASIN"),
    ("AX", "sample_asin_7", "阿联酋第2个竞品ASIN"),
    ("AY", "sample_brand", "样本品牌"),
    ("AZ", "sample_title", "样本标题"),
    ("BA", "sample_point_1", "样本五点1"),
    ("BB", "sample_point_2", "样本五点2"),
    ("BC", "sample_point_3", "样本五点3"),
    ("BD", "sample_point_4", "样本五点4"),
    ("BE", "sample_point_5", "样本五点5"),
    ("BF", "original_asin", "原链接的ASIN(老品)"),
    ("BG", "original_country", "原链接ASIN的国家(老品)"),
    ("BH", "image_1", "图片链接1(新品)"),
    ("BI", "image_2", "图片链接2(新品)"),
    ("BJ", "image_3", "图片链接3(新品)"),
    ("BK", "image_4", "图片链接4(新品)"),
    ("BL", "image_5", "图片链接5(新品)"),
    ("BM", "image_6", "图片链接6(新品)"),
    ("BN", "image_7", "图片链接7(新品)"),
    ("BO", "image_8", "图片链接8(新品)"),
    ("BP", "image_9", "图片链接9(新品)"),
    ("BQ", "restock_test_asin", "ASIN"),
]

IMAGE_COLUMNS = ["BH", "BI", "BJ", "BK", "BL", "BM", "BN", "BO", "BP"]
MANUAL_IMAGE_COLUMNS = []
SAMPLE_ASIN_COLUMNS = ["AR", "AS", "AT", "AU", "AV", "AW", "AX"]
SAMPLE_ASIN_SLOTS = [
    (1, "AR", "com"),
    (2, "AS", "com"),
    (3, "AT", "com"),
    (4, "AU", "sa"),
    (5, "AV", "sa"),
    (6, "AW", "ae"),
    (7, "AX", "ae"),
]
SAMPLE_DATA_COLUMNS = ["AY", "AZ", "BA", "BB", "BC", "BD", "BE"]
SAMPLE_DATA_POINT_COLUMNS = ["BA", "BB", "BC", "BD", "BE"]
REQUIRED_FIELDS = [
    ("ai_listing", "AI写listing"),
    ("upload_store", "上传店铺"),
    ("restock_test", "发补货测试"),
    ("sp_auto_pick", "SP-自动-捡"),
    ("sp_manual_asin", "SP-手动-捡-asin品类"),
    ("sp_manual_keyword", "SP-手动-捡-词-广泛+词组+精准"),
    ("sd_asin", "SD-转化量-内容-asin品类"),
    ("sd_audience", "SD-转化量-受众"),
    ("msku", "MSKU"),
    ("owner_name", "归属人"),
    ("department", "部门"),
    ("group_name", "组名"),
    ("store", "店铺"),
    ("country", "国家"),
    ("product_type", "新/老品"),
]

UPLOAD_STORE_REQUIRED_FIELDS = [
    ("category_node", "类目节点"),
    ("price", "售价"),
    ("length_cm", "长(cm)"),
    ("width_cm", "宽(cm)"),
    ("height_cm", "高(cm)"),
    ("weight_g", "重量(g)"),
]

LISTING_REQUIRED_FIELDS = [
    ("chinese_keyword", "中文核心关键词"),
    ("english_keyword", "英文核心关键词"),
    ("brand", "品牌"),
]
MANUAL_LISTING_REQUIRED_FIELDS = [
    ("manual_listing_title", "Listing数据标题"),
    ("manual_listing_point_1", "Listing数据五点1"),
    ("manual_listing_point_2", "Listing数据五点2"),
    ("manual_listing_point_3", "Listing数据五点3"),
    ("manual_listing_point_4", "Listing数据五点4"),
    ("manual_listing_point_5", "Listing数据五点5"),
    ("manual_listing_keywords", "Listing数据ST词"),
]
SAMPLE_CONTENT_REQUIRED_FIELDS = [
    ("sample_brand", "样本品牌"),
    ("sample_title", "样本标题"),
    ("sample_point_1", "样本五点1"),
    ("sample_point_2", "样本五点2"),
    ("sample_point_3", "样本五点3"),
    ("sample_point_4", "样本五点4"),
    ("sample_point_5", "样本五点5"),
]
AD_SWITCH_FIELDS = [
    "sp_auto_pick",
    "sp_manual_asin",
    "sp_manual_keyword",
    "sd_asin",
    "sd_audience",
]
DERIVED_DATABASE_FIELDS = []

SWITCH_COLUMNS = [
    ("J", "ai_listing", "AI写listing"),
    ("K", "upload_store", "上传店铺"),
    ("L", "restock_test", "发补货测试"),
    ("N", "sp_auto_pick", "SP-自动-捡"),
    ("O", "sp_manual_asin", "SP-手动-捡-asin品类"),
    ("P", "sp_manual_keyword", "SP-手动-捡-词-广泛+词组+精准"),
    ("Q", "sd_asin", "SD-转化量-内容-asin品类"),
    ("R", "sd_audience", "SD-转化量-受众"),
    ("S", "sb_video", "SB-视频"),
]

SWITCH_VALUES = {"开", "关"}
YES_NO_VALUES = {"是", "否"}

AD_OPEN_SWITCH_FIELDS = {
    "SP-自动-捡": "sp_auto_pick",
    "SP-手动-捡-asin品类": "sp_manual_asin",
    "SP-手动-捡-词-广泛+词组+精准": "sp_manual_keyword",
    "SB-视频": "sb_video",
    "SD-转化量-内容-asin品类": "sd_asin",
    "SD-转化量-受众": "sd_audience",
}
AD_OPEN_FEEDBACK_FIELDS = {
    **{
        campaign_type: f"{field}_feedback"
        for campaign_type, field in AD_OPEN_SWITCH_FIELDS.items()
    },
    "整体": "ad_open_feedback",
}
AD_OPEN_FEEDBACK_TIME_FIELDS = {
    campaign_type: f"{field}_time"
    for campaign_type, field in AD_OPEN_FEEDBACK_FIELDS.items()
    if campaign_type != "整体"
}
AD_OPEN_RESULT_FILTER_FIELDS = {
    f"ad_result_{field}": f"p.{field}_feedback"
    for field in AD_OPEN_SWITCH_FIELDS.values()
}

ALLOWED_GROUPS = {"1.1", "1.2", "2.1", "2.2", "3.1", "3.2"}
ALLOWED_STORES = {
    "Department_ksa", "FASTBUY-Turkey", "MagicDragon_ksa", "Trastore",
    "banbole", "bluejazz", "gezelligheid-shop", "givemeurheart", "kulsa",
    "lontime", "lumix", "memoday", "peakupo", "sharpe", "speciallly",
    "sunshineseller", "toybest", "uae-style", "user-Lucky", "worthsky",
    "yadidi",
}
ALLOWED_COUNTRIES = {"沙特", "阿联酋", "土耳其"}
ALLOWED_BRANDS = {"Bolivia's", "X spring", "Arabest", "Joyzzz", "Aputue"}
ALLOWED_SAMPLE_SOURCES = {"样本ASIN处抓取", "直接提供样本数据"}
COUNTRY_MARKETPLACE = {"沙特": "sa", "阿联酋": "ae", "美国": "com"}

VIRTUAL_DATA_FIELDS = {
    "sample_brand",
    "sample_title",
    "sample_asin_1",
    "sample_asin_2",
    "sample_asin_3",
    "sample_asin_4",
    "sample_asin_5",
    "sample_asin_6",
    "sample_asin_7",
    "sample_point_1",
    "sample_point_2",
    "sample_point_3",
    "sample_point_4",
    "sample_point_5",
    "image_1",
    "image_2",
    "image_3",
    "image_4",
    "image_5",
    "image_6",
    "image_7",
    "image_8",
    "image_9",
    "manual_listing_title",
    "manual_listing_point_1",
    "manual_listing_point_2",
    "manual_listing_point_3",
    "manual_listing_point_4",
    "manual_listing_point_5",
    "manual_listing_keywords",
}

PRODUCT_FIELDS = ["date_time"] + [
    item[1] for item in DATA_COLUMNS
    if item[1] not in VIRTUAL_DATA_FIELDS
] + DERIVED_DATABASE_FIELDS + [
    "image_links_json", "manual_image_links_json",
    "sample_asins_json", "manual_listing_json", "upload_listing_json",
    "sample_data_json",
    "batch_id", "excel_row", "import_status", "raw_data_json",
    "created_at", "updated_at",
]
NUMERIC_FIELDS = {
    "price": "售价",
    "length_cm": "长cm",
    "width_cm": "宽cm",
    "height_cm": "高cm",
    "weight_g": "重量g",
}
INTEGER_FIELDS = {"quantity": "数量"}
TEXT_LIMITS = {
    "msku": 200, "owner_name": 100, "department": 100,
    "group_name": 20, "store": 100, "country": 50,
    "product_type": 20, "chinese_keyword": 500,
    "english_keyword": 500, "brand": 100, "category_node": 500,
    "color": 100, "capacity": 100, "size": 100, "product_weight": 100,
    "power": 100, "other": 500, "original_asin": 20,
    "original_country": 50,
    "manual_listing_title": 500,
    "manual_listing_point_1": 1000, "manual_listing_point_2": 1000,
    "manual_listing_point_3": 1000, "manual_listing_point_4": 1000,
    "manual_listing_point_5": 1000, "manual_listing_keywords": 10000,
    "restock_test_asin": 20, "restock_test_fnsku": 20,
    "restock_test_storage_type": 100,
    "sample_source": 50, "sample_brand": 100,
    "sample_title": 500, "sample_point_1": 1000,
    "sample_point_2": 1000, "sample_point_3": 1000,
    "sample_point_4": 1000, "sample_point_5": 1000,
    "ai_listing": 20, "upload_store": 100,
    "restock_test": 20,
}

RESTOCK_TEST_SUCCESS_RESULTS = {"success", "成功", "测试成功"}
RESTOCK_TEST_BLOCKED_LINK_STATUSES = {
    "已禁止显示搜索结果",
    # 预留：后续确认的其他禁止重新测试状态可继续加入此集合。
}


def load_env_file(path: Path) -> dict[str, str]:
    values: dict[str, str] = {}
    if not path.exists():
        return values
    for line in path.read_text(encoding="utf-8").splitlines():
        line = line.strip()
        if not line or line.startswith("#") or "=" not in line:
            continue
        key, value = line.split("=", 1)
        values[key.strip()] = value.strip()
    return values


ENV = load_env_file(BACKEND_DIR / ".env")
HOST = os.getenv("ERP_IMPORT_HOST", ENV.get("ERP_IMPORT_HOST", "127.0.0.1"))
PORT = int(
    os.getenv("ERP_IMPORT_PORT", ENV.get("ERP_IMPORT_PORT", "8003"))
)
DJANGO_API_BASE = os.getenv(
    "ERP_DJANGO_API_BASE",
    ENV.get("ERP_DJANGO_API_BASE", "http://127.0.0.1:8000/api"),
)
ALLOWED_ORIGINS = {
    origin.strip()
    for origin in os.getenv(
        "ERP_IMPORT_ALLOWED_ORIGINS",
        ENV.get(
            "ERP_IMPORT_ALLOWED_ORIGINS",
            "http://127.0.0.1:5173,http://localhost:5173",
        ),
    ).split(",")
    if origin.strip()
}
AI_API_BASE = (
    os.getenv("AI_API_BASE")
    or ENV.get("AI_API_BASE")
    or "https://api.openai.com/v1"
).rstrip("/")
AI_API_KEY = os.getenv("AI_API_KEY") or os.getenv("OPENAI_API_KEY") or ENV.get("AI_API_KEY", "")
AI_MODEL = os.getenv("AI_MODEL") or ENV.get("AI_MODEL") or "gpt-4.1-mini"
AI_ALLOWED_MODELS_VALUE = (
    os.getenv("AI_ALLOWED_MODELS")
    or ENV.get("AI_ALLOWED_MODELS", "")
)
AI_ALLOWED_MODELS = {
    item.strip()
    for item in AI_ALLOWED_MODELS_VALUE.split(",")
    if item.strip()
} or {AI_MODEL}
AI_PROXY_URL = (
    os.getenv("AI_PROXY_URL")
    or ENV.get("AI_PROXY_URL")
    or os.getenv("AMAZON_PROXY_URL")
    or ENV.get("AMAZON_PROXY_URL")
    or ""
).strip()
AI_REQUEST_TIMEOUT = int(
    os.getenv("AI_REQUEST_TIMEOUT") or ENV.get("AI_REQUEST_TIMEOUT") or "120"
)
AI_MONTHLY_LIMIT_PER_ACCOUNT = max(
    0,
    int(
        os.getenv("AI_MONTHLY_LIMIT_PER_ACCOUNT")
        or ENV.get("AI_MONTHLY_LIMIT_PER_ACCOUNT", "0")
    ),
)
AI_BALANCE_API_URL = (
    os.getenv("AI_BALANCE_API_URL")
    or ENV.get("AI_BALANCE_API_URL", "")
).strip()
AI_BALANCE_WARNING_THRESHOLD = max(
    0.0,
    float(
        os.getenv("AI_BALANCE_WARNING_THRESHOLD")
        or ENV.get("AI_BALANCE_WARNING_THRESHOLD", "100")
    ),
)
AI_BALANCE_CRITICAL_THRESHOLD = max(
    0.0,
    min(
        float(
            os.getenv("AI_BALANCE_CRITICAL_THRESHOLD")
            or ENV.get("AI_BALANCE_CRITICAL_THRESHOLD", "20")
        ),
        AI_BALANCE_WARNING_THRESHOLD,
    ),
)
AI_BALANCE_CACHE_SECONDS = max(
    60,
    int(
        os.getenv("AI_BALANCE_CACHE_SECONDS")
        or ENV.get("AI_BALANCE_CACHE_SECONDS", "900")
    ),
)
AI_BALANCE_CACHE_LOCK = Lock()
AI_BALANCE_CACHE = {
    "expires_at": 0.0,
    "value": None,
}
AI_LISTING_WORKERS_ENABLED = (
    os.getenv("AI_LISTING_WORKERS_ENABLED")
    or ENV.get("AI_LISTING_WORKERS_ENABLED", "0")
).strip().lower() in {"1", "true", "yes", "on"}
FREE_TRANSLATE_PROXY_URL = (
    os.getenv("FREE_TRANSLATE_PROXY_URL")
    or ENV.get("FREE_TRANSLATE_PROXY_URL")
    or AI_PROXY_URL
    or ""
).strip()
FREE_TRANSLATE_TRANSPORT = (
    os.getenv("FREE_TRANSLATE_TRANSPORT")
    or ENV.get("FREE_TRANSLATE_TRANSPORT", "auto")
).strip().lower()
FREE_TRANSLATE_TARGET = (
    os.getenv("FREE_TRANSLATE_TARGET")
    or ENV.get("FREE_TRANSLATE_TARGET", "zh-CN")
).strip()
FREE_TRANSLATE_TIMEOUT = max(
    1,
    int(
        os.getenv("FREE_TRANSLATE_TIMEOUT")
        or ENV.get("FREE_TRANSLATE_TIMEOUT", "12")
    ),
)
TRANSLATE_MAX_ITEMS = max(
    1,
    int(os.getenv("TRANSLATE_MAX_ITEMS") or ENV.get("TRANSLATE_MAX_ITEMS", "100")),
)
TRANSLATE_MAX_CHARS = max(
    1,
    int(
        os.getenv("TRANSLATE_MAX_CHARS")
        or ENV.get("TRANSLATE_MAX_CHARS", "20000")
    ),
)
LISTING_PROMPT_ORDER = ("learning", "title", "bullets", "keywords")
AI_LISTING_STAGE_ATTEMPTS = max(
    1,
    int(
        os.getenv("AI_LISTING_STAGE_ATTEMPTS")
        or ENV.get("AI_LISTING_STAGE_ATTEMPTS", "2")
    ),
)
PRODUCT_ATTRIBUTE_FIELDS = (
    "quantity", "color", "capacity", "size", "product_weight", "power", "other",
)

LISTING_DIFFERENTIATION_ANGLES = (
    {
        "focus": "安装与固定便利性",
        "structure": "标题第二部分先写安装或固定方式，再补充关键参数；五点描述按“安装—使用—兼容—维护—保障”的顺序展开",
        "tone": "动作导向，短句为主，优先使用 install、mount、set up 等动作表达",
    },
    {
        "focus": "核心性能与运行效率",
        "structure": "标题第二部分先写最关键的性能参数，再写效率或稳定性；五点描述按“性能—效率—稳定—兼容—保障”的顺序展开",
        "tone": "参数前置、短句密集，尽量避免形容词堆叠",
    },
    {
        "focus": "兼容范围与适配性",
        "structure": "标题第二部分先写适配对象或兼容范围，再写关键参数；五点描述按“适配—安装—性能—维护—保障”的顺序展开",
        "tone": "技术说明式表达，强调 compatible with、fits、works with 等适配关系",
    },
    {
        "focus": "材质做工与耐用性",
        "structure": "标题第二部分先写材质或结构，再写性能；五点描述按“材质—耐用—性能—兼容—保障”的顺序展开",
        "tone": "稳重、可信，优先使用 durable、heavy duty、reinforced 等表达",
    },
    {
        "focus": "使用场景与目标人群",
        "structure": "标题第二部分先写最精准的使用场景，再写性能；五点描述按“场景—痛点—性能—安装—保障”的顺序展开",
        "tone": "利益点前置、场景化表达，先讲用户收益再讲参数",
    },
    {
        "focus": "静音表现与使用体验",
        "structure": "标题第二部分先写噪音或体验优势，再写性能；五点描述按“体验—性能—场景—安装—保障”的顺序展开",
        "tone": "体验导向，优先使用 quiet、smooth、comfortable 等感受型表达",
    },
    {
        "focus": "尺寸重量与空间适配",
        "structure": "标题第二部分先写尺寸、重量或便携性，再写性能；五点描述按“尺寸—安装—性能—场景—保障”的顺序展开",
        "tone": "简洁、克制，优先使用 compact、slim、lightweight 等空间表达",
    },
    {
        "focus": "安全防护与稳定运行",
        "structure": "标题第二部分先写安全或稳定特性，再写性能；五点描述按“安全—材质—性能—兼容—保障”的顺序展开",
        "tone": "专业、审慎，优先使用 safe、stable、protected 等表达",
    },
)

LISTING_TONE_STYLES = (
    "参数前置、短句密集，尽量避免形容词堆叠",
    "利益点前置、场景化表达，先讲用户收益再讲参数",
    "技术说明式表达，强调规格、兼容与稳定",
    "对比式表达，突出与普通方案的差异，但不得贬低或点名具体竞品品牌",
)
LISTING_TEMPLATES_FILE = Path(__file__).with_name("amazon-listing-prompt-templates.json")
try:
    LISTING_TEMPLATES = json.loads(
        LISTING_TEMPLATES_FILE.read_text(encoding="utf-8")
    )
except Exception:
    LISTING_TEMPLATES = {}
MARKETPLACE_COMPLIANCE_GUIDANCE_KEY = "marketplace_compliance_guidance"
MARKETPLACE_PROHIBITED_CONTENT_KEY = "marketplace_prohibited_content"
MARKETPLACE_COMPLIANCE_GUIDANCE_DEFAULT = (
    "你在撰写中东站点（沙特、阿联酋）listing 的 Title（标题）、5 Bullet Points（五点描述）、"
    "Search Terms（搜索词）时，务必全程避免出现或暗示以下任何违禁内容及其周边内容所涉及或相关的单词和用语：\n"
    "1. 禁止使用下面列出的任何违禁类别相关词汇。\n"
    "2. 禁止使用下面列出的任何可能产生违规联想的近义词、变体词、缩写、单复数形式或隐晦表达形式。\n"
    "3. 禁止通过拆词、谐音、拼写变体、加符号等方式规避亚马逊平台的审核。\n"
    "4. 禁止使用容易触发沙特、阿联酋文化及宗教敏感审查的表达。\n"
    "5. 禁止为了增加搜索流量而添加无关违禁词或敏感词。"
)
MARKETPLACE_PROHIBITED_CONTENT_DEFAULT = (
    "违禁内容：\n"
    "违禁类别包括但不限于：色情、情趣用品、成人用品、淫秽用语、粗俗用语、性感用语、性暗示用语、纹身及工具；"
    "赌博、博彩（含玩具）；毒品、药品及吸毒辅助用具；医疗器械、保健品、防疫物资；烟草、电子烟；"
    "酒类及酿酒工具；武器、枪支弹药、利刃、暴力及军警（含玩具）；恐怖血腥及骷髅；"
    "宗教、政治、中东禁忌的文化及特殊图案（如任何宗教用品、符号、猪及其制品、同性恋文化、彩虹旗、国旗国徽、地图等）；"
    "液体、膏体、粉末、乳剂、凝胶、指甲油、化妆品；侵权仿牌及未授权品牌IP、全球著名品牌名；"
    "电器插头、充电宝及巴克球等强磁、强力胶水等危险品；易燃易爆、腐蚀性化学品、农药、杀虫剂；"
    "食品、药品、保健品、儿童及婴幼儿生命安全产品；监控、GPS定位、窃听、通讯、激光及无人机；"
    "植物种子、动物皮毛、动物骨头、羽毛、牙齿等动物制品；汽车安全部件；货币、金融及虚拟产品；"
    "二手、过期、翻新及一次性塑料；以及中东（沙特、阿联酋）特殊禁忌措辞用语。\n"
    "禁止使用任何夸大营销、绝对化承诺、促销诱导、保证承诺、认证及权威暗示类、品质夸大类或客服联系类用语，"
    "例如 Free Shipping、Best Price、Best Sale、Cheap Discount、Special Offer、Time-Sensitive、"
    "Best Seller、Top Rated、Satisfaction Guaranteed、Money-back、Lifetime Warranty、FDA Approved、"
    "Perfect Gift、Baby Shower Gift、Elegant Fashion、Special Gift、Cost Effective、Can Trust、"
    "Professional grade、Contact us、Customer Service 等，也不得使用这些词的近义词、变体词或类似诱导性表达，"
    "一律改为客观、中性的产品功能描述。"
)
PROMPT_CONFIG_DEFAULTS = {
    "banned_words": LISTING_TEMPLATES.get("bannedWords", ""),
    "banned_brands": LISTING_TEMPLATES.get("bannedBrands", ""),
    MARKETPLACE_COMPLIANCE_GUIDANCE_KEY: MARKETPLACE_COMPLIANCE_GUIDANCE_DEFAULT,
    MARKETPLACE_PROHIBITED_CONTENT_KEY: MARKETPLACE_PROHIBITED_CONTENT_DEFAULT,
    AI_MODEL_CONFIG_KEY: json.dumps(
        DEFAULT_AI_MODEL_CONFIG,
        ensure_ascii=False,
    ),
}
PROMPT_CONFIG_LABELS = {
    "banned_words": "违禁词",
    "banned_brands": "违禁品牌",
    MARKETPLACE_COMPLIANCE_GUIDANCE_KEY: "中东合规引导",
    MARKETPLACE_PROHIBITED_CONTENT_KEY: "中东违禁内容",
}
PROMPT_CONFIG_KEYS = tuple(PROMPT_CONFIG_LABELS)
PROMPT_CONFIG_MAX_LENGTH = 200000
PROMPT_SCHEMA_MAX_LENGTH = 1000000
PROMPT_RULE_MAX_LENGTH = 100000
MIHOMO_SUBSCRIPTION_CONFIG_KEY = "mihomo_subscription_url"
PROXY_CONFIG_API_ENABLED = (
    os.getenv("ENABLE_PROXY_CONFIG_API")
    or ENV.get("ENABLE_PROXY_CONFIG_API", "0")
).strip().lower() in {"1", "true", "yes", "on"}
LISTING_TITLE_LENGTH_RULE = (
    "12、字符限制：每份亚马逊“商品标题”必须包含 170 至 200 个字符"
    "（所有字母、数字、空格和任何标点符号均计为字符）。"
    "目标长度为 185 至 198 字符，为最终调整保留余量。"
    "通常应包含25至32个英文单词。"
    "长度预算：品牌+英文核心关键词约40-55字符；产品参数+重要关键词约"
    "55-75字符；重要关键词+功能卖点/目标受众约70-90字符。"
    "少于 170 字符时必须补充真实产品参数、功能和精准使用场景，"
    "不得输出短标题；超过 200 字符时必须删减重复或低价值表达。"
)
LISTING_TITLE_STEP3_RULE = (
    "步骤3：字符预算复核\n\n"
    "你不需要运行任何代码，也不能声称运行了 Python。请按以下可执行方法复核：\n"
    "1. 品牌+核心关键词控制在约40-55字符。\n"
    "2. 产品参数+重要关键词控制在约55-75字符。\n"
    "3. 卖点+目标受众控制在约70-90字符。\n"
    "4. 每份标题以185-198字符为目标，绝不输出少于170字符的标题。\n"
    "5. 若估算仍不确定，优先保留在185-198字符区间，而不是输出短标题。"
)
LISTING_TITLE_STEP4_RULE = (
    "步骤4：长度修正\n\n"
    "如果任一标题少于170字符，必须补充真实产品参数、功能和精准使用场景。"
    "如果任一标题超过200字符，必须删减重复词、泛化场景和低价值形容词。"
    "只有两份标题都落在170-200字符范围后才输出。"
    "不要展示字符计算、Python代码或分析过程。"
)
LISTING_TITLE_LAYOUT_RULE = (
    "【布局格式】\n\n"
    "商品标题 1：\n\n"
    "***\n\n"
    "商品标题 2：\n\n"
    "***\n\n"
    "请严格按照上述【布局格式】输出书面内容。标题只允许英文字母、数字、"
    "空格、英文逗号、连字符、小数点和百分号，不得包含其他语言或特殊符号。"
)
LISTING_BULLET_LENGTH_RULE = (
    "9、长度限制：每条“五点描述”必须包含至少5个短句。每条描述通常应包含"
    "230至340个字符，每份五点描述的5条内容合计字符数必须为"
    "1000至2000个字符（空格和标点均计入），优先目标为1200至1600。"
    "少于1000个字符时必须继续补充具体参数、使用场景和收益说明，"
    "超过2000个字符时必须压缩重复表达。"
)
LISTING_BULLET_STEP3_RULE = (
    "步骤3：字符与结构复核\n\n"
    "你不需要运行任何代码。请逐条检查每份五点描述：\n"
    "1. 每条必须先写一个Emoji，再写【英文核心卖点关键词】，"
    "然后用“-”连接完整描述。\n"
    "2. 每条描述目标长度为230-340字符，不得只写一两句短语。\n"
    "3. 每条使用清晰短句表达，至少包含5个短句。\n"
    "4. 每份必须恰好有5条描述，5条合计目标为1200-1600字符，"
    "最低不得少于1000字符，最高不得超过2000字符。\n"
    "5. 如果某条明显较短，补充真实产品参数、使用场景、目标人群和用户收益。"
)
LISTING_BULLET_STEP4_RULE = (
    "步骤4：长度修正\n\n"
    "如果任一五点描述合计少于1000字符，要为较短条目补充真实产品参数、"
    "具体使用场景和可验证收益，禁止重复同一卖点凑字数。"
    "如果合计超过2000字符，删除重复表达、泛化场景和低价值形容词。"
    "只有两份五点描述都满足5条结构、每条至少5个短句和合计1000-2000字符后才输出。"
    "不要展示字符计算、代码、分析或检查过程。"
)
LISTING_BULLET_LAYOUT_RULE = (
    "【布局格式】\n\n"
    "第1份五点描述：\n\n"
    "描述 1\n\n"
    "描述 2\n\n"
    "描述 3\n\n"
    "描述 4\n\n"
    "描述 5\n\n"
    "第2份五点描述：\n\n"
    "描述 1\n\n"
    "描述 2\n\n"
    "描述 3\n\n"
    "描述 4\n\n"
    "描述 5\n\n"
    "请严格按照上述【布局格式】输出书面内容。每条允许一个Emoji、"
    "英文字母、数字、空格、英文逗号、句点、连字符、百分号和方括号，"
    "不得包含中文或其他语言。"
)
LISTING_TITLE_BASE_RULES = (
    "标题基础规则：\n"
    "1. 分析英文核心关键词、重要关键词、产品参数和竞品标题/五点后创作。\n"
    "2. 标题按“品牌+核心关键词，产品参数+重要关键词，"
    "功能卖点+目标受众”的顺序组成，可使用英文逗号提升可读性。\n"
    "3. 两份标题都必须覆盖主要卖点，彼此结构不能只做少量换词。\n"
    "4. 只能写1-2个最精准的落地场景，不得堆砌泛化场景。\n"
    "5. 不得出现禁用词、禁用品牌、竞品品牌或未经提供的产品参数。\n"
    "6. 固定英文核心关键词必须原样保留，标题主体使用英文。\n"
)
LISTING_BULLET_BASE_RULES = (
    "五点基础格式规则：\n"
    "1. 每条描述必须以一个明亮、相关的Emoji开头。\n"
    "2. Emoji后立即写【英文核心卖点关键词】，关键词必须放在方括号内。\n"
    "3. 方括号后必须使用英文连字符“-”连接完整英文描述。\n"
    "4. 每条必须同时包含Emoji、【核心卖点关键词】和描述正文。\n"
    "5. 描述正文使用英文，合理嵌入重要关键词、产品参数、使用场景和目标受众。\n"
    "6. 不得出现禁用词、禁用品牌、竞品品牌或未经提供的产品参数。\n"
    "7. 每条使用清晰短句表达，至少包含5个短句。\n"
    "示例格式：✨【Super Strong Suction Power】- The upgraded motor ..., "
    "making cleanup faster, quieter, and easier for daily use.\n"
)
LISTING_BULLET_EMOJIS = ("✨", "💡", "✅", "🛡️", "📦")
LISTING_KEYWORD_LENGTH_RULE = (
    "9、长度限制：整列“搜索关键词”中的任何一个亚马逊“搜索关键词”"
    "必须由2-5个英文单词组成；一个阿拉伯语词组也可以被视为一个"
    "“搜索关键词”。整列“搜索关键词”合计字符数必须为200至500个字符"
    "（空格和分隔符均计入）。"
)

PROMPT_STAGE_META = (
    {"key": "learning", "label": "竞品学习", "role": "user"},
    {"key": "title", "label": "标题生成", "role": "user"},
    {"key": "bullets", "label": "五点生成", "role": "user"},
    {"key": "keywords", "label": "关键词生成", "role": "user"},
)
PROMPT_STAGE_KEYS = tuple(item["key"] for item in PROMPT_STAGE_META)
PROMPT_SCHEMA_VERSION = 6

DATA_BLOCK_CATALOG = {
    "samples.titles": {"label": "竞品标题", "group": "竞品样本", "editable_source": False},
    "samples.bullets": {"label": "竞品五点", "group": "竞品样本", "editable_source": False},
    "samples.brands": {"label": "竞品品牌", "group": "竞品样本", "editable_source": False},
    "product.brand": {"label": "我们的品牌", "group": "商品数据", "editable_source": False},
    "product.core_keyword": {"label": "英文核心关键词", "group": "商品数据", "editable_source": False},
    "product.important_keyword": {"label": "重要关键词", "group": "商品数据", "editable_source": False},
    "product.attributes": {"label": "产品属性参数", "group": "商品数据", "editable_source": False},
    "banned.words": {"label": "违禁词", "group": "违禁数据", "editable_source": True},
    "banned.brands": {"label": "违禁品牌", "group": "违禁数据", "editable_source": True},
    "marketplace.compliance_guidance": {
        "label": "中东合规引导",
        "group": "中东合规数据",
        "editable_source": True,
    },
    "marketplace.prohibited_content": {
        "label": "中东违禁内容",
        "group": "中东合规数据",
        "editable_source": True,
    },
}

PROMPT_TOKEN_CATALOG = {
    "differentiation.focus": {"label": "差异化方向", "group": "差异化档案"},
    "differentiation.structure": {"label": "差异化结构", "group": "差异化档案"},
    "differentiation.tone": {"label": "表达风格", "group": "差异化档案"},
}

PROMPT_TOKEN_PATTERN = re.compile(r"\{\{\s*([A-Za-z0-9_.]+)\s*\}\}")


def compact_prompt_text(value) -> str:
    text = str(value or "").replace("\r\n", "\n").replace("\r", "\n")
    text = re.sub(r"[ \t]+\n", "\n", text)
    text = re.sub(r"\n{3,}", "\n\n", text)
    return text.strip("\n")


_OBSOLETE_LISTING_RULE_PATTERNS = (
    (
        re.compile(
            r"每份[“\"]标题[”\"]必须包含至少\s*3\s*个英文逗号。"
            r"禁止使用没有英文逗号的标题。"
        ),
        "",
    ),
    (
        re.compile(r"必须包含至少\s*3\s*个英文逗号。"),
        "",
    ),
    (
        re.compile(r"禁止使用没有英文逗号的标题。"),
        "",
    ),
    (
        re.compile(
            r"必须至少包含\s*4\s*个英文逗号。"
            r"禁止使用没有英文逗号的[“\"]五点描述[”\"]。"
        ),
        "",
    ),
    (
        re.compile(
            r"每条至少包含\s*4\s*个英文逗号和\s*5\s*个短句。"
        ),
        "每条至少包含5个短句。",
    ),
    (
        re.compile(
            r"每条用英文逗号拆分短句，至少包含\s*4\s*个英文逗号和"
            r"\s*5\s*个短句。"
        ),
        "每条使用清晰短句表达，至少包含5个短句。",
    ),
    (
        re.compile(
            r"示例验证\s*1[：:]\s*至少包含\s*4\s*个英文逗号[^\n]*\n?"
        ),
        "",
    ),
    (
        re.compile(r"必须至少包含\s*4\s*个英文逗号。"),
        "",
    ),
    (
        re.compile(
            r"示例验证\s*2[：:]\s*整列[“\"]搜索关键词[”\"]总数量"
            r"必须至少包含\s*10\s*[-–]\s*13\s*个[“\"]搜索关键词[”\"]"
            r"[^\n]*\n?"
        ),
        "",
    ),
    (
        re.compile(
            r"同时，整个列表的[“\"]搜索关键词[”\"]总数量"
            r"必须至少包含\s*10\s*[-–]\s*13\s*个[“\"]搜索关键词[”\"]。"
        ),
        "",
    ),
    (
        re.compile(
            r"整列[“\"]搜索关键词[”\"]总数量必须(?:至少)?包含"
            r"\s*10\s*[-–]\s*13\s*个"
            r"(?:[“\"]搜索关键词[”\"])?。?"
        ),
        "",
    ),
)


def sanitize_listing_prompt_rule_text(value) -> str:
    text = str(value or "")
    for pattern, replacement in _OBSOLETE_LISTING_RULE_PATTERNS:
        text = pattern.sub(replacement, text)
    return re.sub(r"[ \t]{2,}", " ", text)


def sanitize_prompt_schema_rule_constraints(schema: dict) -> dict:
    if not isinstance(schema, dict):
        return schema
    try:
        cleaned = json.loads(json.dumps(schema, ensure_ascii=False))
    except (TypeError, ValueError):
        return schema
    stages = cleaned.get("stages")
    if not isinstance(stages, dict):
        return cleaned
    for blocks in stages.values():
        if not isinstance(blocks, list):
            continue
        for block in blocks:
            if (
                isinstance(block, dict)
                and block.get("type") == "rule"
            ):
                block["content"] = sanitize_listing_prompt_rule_text(
                    block.get("content")
                )
    return cleaned


def is_prompt_section_start(paragraph: str) -> bool:
    first_line = next(
        (line.strip() for line in paragraph.splitlines() if line.strip()),
        "",
    )
    if re.match(r"^步骤\s*\d", first_line):
        return True
    return bool(re.fullmatch(r"【[^】]+】", first_line))


def split_rule_blocks(text: str, prefix: str) -> list[dict]:
    compacted = compact_prompt_text(text)
    if not compacted:
        return []
    paragraphs = [part.strip() for part in compacted.split("\n\n") if part.strip()]
    groups = []
    current = []
    for paragraph in paragraphs:
        if current and is_prompt_section_start(paragraph):
            groups.append("\n\n".join(current))
            current = []
        current.append(paragraph)
    if current:
        groups.append("\n\n".join(current))
    return [
        {
            "id": f"{prefix}.{index:03d}",
            "type": "rule",
            "content": content,
        }
        for index, content in enumerate(groups, start=1)
    ]


def build_default_prompt_schema() -> dict:
    learning_blocks = [
        {
            "id": "learning.intro",
            "type": "rule",
            "content": compact_prompt_text(LISTING_TEMPLATES.get("learningIntro", "")),
        },
        {
            "id": "learning.marketplace_compliance_guidance",
            "type": "data",
            "source": "marketplace.compliance_guidance",
        },
        {
            "id": "learning.marketplace_prohibited_content",
            "type": "data",
            "source": "marketplace.prohibited_content",
        },
        {"id": "learning.competitor_titles", "type": "data", "source": "samples.titles"},
        {"id": "learning.competitor_bullets", "type": "data", "source": "samples.bullets"},
        {"id": "learning.brand", "type": "data", "source": "product.brand"},
        {"id": "learning.core_keyword", "type": "data", "source": "product.core_keyword"},
        {"id": "learning.important_keyword", "type": "data", "source": "product.important_keyword"},
        {"id": "learning.attributes", "type": "data", "source": "product.attributes"},
        {"id": "learning.competitor_brands", "type": "data", "source": "samples.brands"},
        {"id": "learning.banned_words", "type": "data", "source": "banned.words"},
        {"id": "learning.banned_brands", "type": "data", "source": "banned.brands"},
        {
            "id": "learning.rule",
            "type": "rule",
            "content": compact_prompt_text(LISTING_TEMPLATES.get("learningRule", "")),
        },
    ]

    def stage_blocks(prompt_key: str, prefix: str) -> list[dict]:
        return [
            {
                "id": f"{prefix}.rule",
                "type": "rule",
                "content": compact_prompt_text(
                    sanitize_listing_prompt_rule_text(
                        LISTING_TEMPLATES.get(prompt_key, "")
                    )
                ),
            },
        ]

    return {
        "version": PROMPT_SCHEMA_VERSION,
        "stages": {
            "learning": learning_blocks,
            "title": stage_blocks("titlePrompt", "title"),
            "bullets": stage_blocks("bulletsPrompt", "bullets"),
            "keywords": stage_blocks("keywordsPrompt", "keywords"),
        },
    }


PROMPT_SCHEMA_DEFAULT = build_default_prompt_schema()

PREVIEW_PRODUCT = {
    "id": 0,
    "msku": "PREVIEW-MSku",
    "store": "Preview Store",
    "country": "US",
    "product_type": "新品",
    "brand": "PreviewBrand",
    "chinese_keyword": "收纳盒",
    "english_keyword": "storage organizer",
    "sample_source": "Preview samples",
    "quantity": "1",
    "color": "White",
    "capacity": "10L",
    "size": "Medium",
    "product_weight": "500g",
    "power": "",
    "other": "Foldable design",
    "sample_data": [
        {
            "brand": "SampleBrandA",
            "title": "SampleBrandA Storage Organizer with Lid",
            "points": [
                "STURDY BUILD - Durable material supports daily use.",
                "FOLDABLE DESIGN - Folds flat when not in use.",
                "CLEAR LABEL - Easy to identify stored items.",
                "VERSATILE FIT - Works in closets and cabinets.",
                "EASY CLEAN - Wipe with a damp cloth.",
            ],
            "asin": "B0PREVIEW1",
            "marketplace": "com",
            "source_type": "competitor",
            "sample_index": 1,
        },
        {
            "brand": "SampleBrandB",
            "title": "SampleBrandB Stackable Storage Bin",
            "points": [
                "STACKABLE BODY - Saves vertical space.",
                "REINFORCED HANDLES - Comfortable to carry.",
                "MODULAR SET - Mix and match sizes.",
                "CLEAR WINDOW - See contents at a glance.",
                "QUICK ASSEMBLY - No tools required.",
            ],
            "asin": "B0PREVIEW2",
            "marketplace": "com",
            "source_type": "competitor",
            "sample_index": 2,
        },
        {
            "brand": "SampleBrandC",
            "title": "SampleBrandC Collapsible Storage Box",
            "points": [
                "COLLAPSIBLE FRAME - Pops up in seconds.",
                "STRONG CAPACITY - Holds bulky household items.",
                "SOFT LINING - Protects delicate contents.",
                "CARRY HANDLE - Easy to move between rooms.",
                "SPACE SAVING - Fits under beds and shelves.",
            ],
            "asin": "B0PREVIEW3",
            "marketplace": "sa",
            "source_type": "competitor",
            "sample_index": 3,
        },
    ],
}
AI_LISTING_WORKER_COUNT = max(
    1, int(os.getenv("AI_LISTING_WORKER_COUNT", ENV.get("AI_LISTING_WORKER_COUNT", "1")))
)
AI_LISTING_RUNNING_STALE_MINUTES = max(
    15,
    int(
        os.getenv("AI_LISTING_RUNNING_STALE_MINUTES")
        or ENV.get("AI_LISTING_RUNNING_STALE_MINUTES", "120")
    ),
)
AI_LISTING_POLL_SECONDS = max(
    1, int(os.getenv("AI_LISTING_POLL_SECONDS", ENV.get("AI_LISTING_POLL_SECONDS", "5")))
)
RESTOCK_RETEST_SCHEDULE_HOUR = min(
    23, max(0, int(os.getenv("RESTOCK_RETEST_SCHEDULE_HOUR", "0")))
)
RESTOCK_RETEST_SCHEDULE_MINUTE = min(
    59, max(0, int(os.getenv("RESTOCK_RETEST_SCHEDULE_MINUTE", "5")))
)
RESTOCK_RETEST_POLL_SECONDS = max(
    10, int(os.getenv("RESTOCK_RETEST_POLL_SECONDS", "60"))
)
UPLOAD_VIDEO_SYNC_POLL_SECONDS = max(
    10, int(os.getenv("UPLOAD_VIDEO_SYNC_POLL_SECONDS", "60"))
)
LISTING_TITLE_MIN_CHARS = 170
LISTING_TITLE_MAX_CHARS = 200
LISTING_TITLE_TARGET_MIN_CHARS = 185
LISTING_TITLE_TARGET_MAX_CHARS = 198
LISTING_BULLET_TOTAL_MIN_CHARS = 1000
LISTING_BULLET_TOTAL_MAX_CHARS = 2000
LISTING_ST_TOTAL_MIN_CHARS = 200
LISTING_ST_TOTAL_MAX_CHARS = 500
MAX_TITLE_LENGTH_REPAIR_ATTEMPTS = 3
MAX_BULLET_LENGTH_REPAIR_ATTEMPTS = 3
MAX_KEYWORD_LENGTH_REPAIR_ATTEMPTS = 3
AUTH_VERIFY_CACHE_SECONDS = max(
    1,
    int(os.getenv("AUTH_VERIFY_CACHE_SECONDS", "15")),
)
AUTH_VERIFY_CACHE: dict[str, tuple[float, dict]] = {}
AUTH_VERIFY_CACHE_LOCK = Lock()
FILTER_FACETS_CACHE_SECONDS = 10
FILTER_FACETS_CACHE_LOCK = Lock()
FILTER_FACETS_CACHE: tuple[float, list[dict]] | None = None
IMPORT_DROPDOWN_OPTIONS_CACHE: tuple[float, dict] | None = None
IMPORT_DROPDOWN_OPTIONS_CACHE_LOCK = Lock()
DB_CONNECTION_POOL_SIZE = max(
    1,
    int(os.getenv("DB_CONNECTION_POOL_SIZE", "6")),
)
DB_CONNECTION_POOLS: dict[str, queue.LifoQueue] = {}
DB_CONNECTION_POOLS_LOCK = Lock()


class PooledDatabaseConnection:
    def __init__(self, connection, pool):
        self._connection = connection
        self._pool = pool
        self._closed = False

    def __getattr__(self, name):
        return getattr(self._connection, name)

    def cursor(self, *args, **kwargs):
        return self._connection.cursor(*args, **kwargs)

    def commit(self):
        return self._connection.commit()

    def rollback(self):
        return self._connection.rollback()

    def close(self):
        if self._closed:
            return
        self._closed = True
        try:
            self._connection.rollback()
            self._pool.put_nowait(self._connection)
        except Exception:
            try:
                self._connection.close()
            except Exception:
                pass


def _database_pool(database_name: str) -> queue.LifoQueue:
    with DB_CONNECTION_POOLS_LOCK:
        pool = DB_CONNECTION_POOLS.get(database_name)
        if pool is None:
            pool = queue.LifoQueue(maxsize=DB_CONNECTION_POOL_SIZE)
            DB_CONNECTION_POOLS[database_name] = pool
        return pool


def db_config() -> dict:
    return {
        "host": os.getenv("DB_HOST", ENV.get("DB_HOST", "127.0.0.1")),
        "port": int(os.getenv("DB_PORT", ENV.get("DB_PORT", "3306"))),
        "user": os.getenv("DB_USER", ENV.get("DB_USER", "root")),
        "password": os.getenv("DB_PASSWORD", ENV.get("DB_PASSWORD", "")),
        "database": os.getenv("DB_NAME", ENV.get("DB_NAME", "zhishu_erp")),
        "charset": "utf8mb4",
        "cursorclass": DictCursor,
        "autocommit": False,
        "connect_timeout": 8,
    }


def connect_db(database_name: str | None = None):
    config = db_config()
    if database_name:
        config["database"] = database_name
    pool = _database_pool(config["database"])
    try:
        connection = pool.get_nowait()
    except queue.Empty:
        connection = pymysql.connect(**config)
    else:
        try:
            connection.ping(reconnect=True)
        except Exception:
            try:
                connection.close()
            except Exception:
                pass
            connection = pymysql.connect(**config)
    return PooledDatabaseConnection(connection, pool)


RPA_FEEDBACK_SNAPSHOT_TABLE_DDL = """
CREATE TABLE IF NOT EXISTS erp_rpa_feedback_snapshot_v3 (
    id BIGINT AUTO_INCREMENT PRIMARY KEY,
    snapshot_hour DATETIME NOT NULL,
    captured_at DATETIME(6) NOT NULL,
    import_date DATE NOT NULL,
    owner_name VARCHAR(100) NOT NULL,
    department VARCHAR(100) NOT NULL DEFAULT '',
    group_name VARCHAR(20) NOT NULL DEFAULT '',
    product_count INT NOT NULL DEFAULT 0,
    enabled_task_count INT NOT NULL DEFAULT 0,
    success_count INT NOT NULL DEFAULT 0,
    failed_count INT NOT NULL DEFAULT 0,
    manual_count INT NOT NULL DEFAULT 0,
    waiting_count INT NOT NULL DEFAULT 0,
    ai_listing_waiting_count INT NOT NULL DEFAULT 0,
    upload_store_waiting_count INT NOT NULL DEFAULT 0,
    restock_test_waiting_count INT NOT NULL DEFAULT 0,
    ad_waiting_count INT NOT NULL DEFAULT 0,
    upload_video_waiting_count INT NOT NULL DEFAULT 0,
    no_feedback_count INT NOT NULL DEFAULT 0,
    waiting_over_5d_count INT NOT NULL DEFAULT 0,
    manual_over_3d_count INT NOT NULL DEFAULT 0,
    created_at DATETIME(6) NOT NULL,
    updated_at DATETIME(6) NOT NULL,
    UNIQUE KEY uq_rpa_feedback_snapshot_v3_scope (
        snapshot_hour, import_date, owner_name
    ),
    KEY idx_rpa_feedback_snapshot_v3_captured (captured_at),
    KEY idx_rpa_feedback_snapshot_v3_date (import_date),
    KEY idx_rpa_feedback_snapshot_v3_department (department),
    KEY idx_rpa_feedback_snapshot_v3_group (group_name),
    KEY idx_rpa_feedback_snapshot_v3_owner (owner_name)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci
"""


def ensure_rpa_feedback_snapshot_table(cursor) -> None:
    cursor.execute(RPA_FEEDBACK_SNAPSHOT_TABLE_DDL)


def init_db(database_name: str | None = None) -> None:
    ddl_statements = [
        """
        CREATE TABLE IF NOT EXISTS erp_amazon_import_batch (
            id BIGINT AUTO_INCREMENT PRIMARY KEY,
            batch_no VARCHAR(40) NOT NULL UNIQUE,
            file_name VARCHAR(255) NOT NULL,
            total_rows INT NOT NULL DEFAULT 0,
            success_rows INT NOT NULL DEFAULT 0,
            failed_rows INT NOT NULL DEFAULT 0,
            created_rows INT NOT NULL DEFAULT 0,
            updated_rows INT NOT NULL DEFAULT 0,
            operator_id BIGINT NULL,
            operator_name VARCHAR(100) NOT NULL DEFAULT '',
            created_at DATETIME(6) NOT NULL,
            KEY idx_amazon_import_batch_created (created_at)
        ) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci
        """,
        """
        CREATE TABLE IF NOT EXISTS erp_amazon_import_error (
            id BIGINT AUTO_INCREMENT PRIMARY KEY,
            batch_id BIGINT NOT NULL,
            excel_row INT NOT NULL,
            msku VARCHAR(200) NOT NULL DEFAULT '',
            store VARCHAR(100) NOT NULL DEFAULT '',
            field VARCHAR(100) NOT NULL DEFAULT '',
            message VARCHAR(500) NOT NULL,
            created_at DATETIME(6) NOT NULL,
            KEY idx_amazon_import_error_batch (batch_id),
            KEY idx_amazon_import_error_row (excel_row)
        ) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci
        """,
        """
        CREATE TABLE IF NOT EXISTS erp_amazon_import_item (
            id BIGINT AUTO_INCREMENT PRIMARY KEY,
            batch_id BIGINT NOT NULL,
            product_id BIGINT NULL,
            excel_row INT NOT NULL DEFAULT 0,
            outcome VARCHAR(20) NOT NULL,
            msku VARCHAR(200) NOT NULL DEFAULT '',
            store VARCHAR(100) NOT NULL DEFAULT '',
            row_json LONGTEXT NOT NULL,
            created_at DATETIME(6) NOT NULL,
            KEY idx_amazon_import_item_batch (batch_id),
            KEY idx_amazon_import_item_outcome (batch_id, outcome),
            KEY idx_amazon_import_item_row (batch_id, excel_row)
        ) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci
        """,
        """
        CREATE TABLE IF NOT EXISTS erp_amazon_product (
            id BIGINT AUTO_INCREMENT PRIMARY KEY,
            batch_id BIGINT NULL,
            excel_row INT NOT NULL DEFAULT 0,
            date_time VARCHAR(40) NOT NULL DEFAULT '',
            msku VARCHAR(200) NOT NULL,
            owner_name VARCHAR(100) NOT NULL DEFAULT '',
            department VARCHAR(100) NOT NULL DEFAULT '',
            group_name VARCHAR(20) NOT NULL DEFAULT '',
            store VARCHAR(100) NOT NULL,
            country VARCHAR(50) NOT NULL DEFAULT '',
            product_type VARCHAR(20) NOT NULL DEFAULT '',
            chinese_keyword VARCHAR(500) NOT NULL DEFAULT '',
            english_keyword VARCHAR(500) NOT NULL DEFAULT '',
            brand VARCHAR(100) NOT NULL DEFAULT '',
            category_node VARCHAR(500) NOT NULL DEFAULT '',
            price DECIMAL(12,2) NULL,
            length_cm DECIMAL(10,2) NULL,
            width_cm DECIMAL(10,2) NULL,
            height_cm DECIMAL(10,2) NULL,
            weight_g DECIMAL(12,2) NULL,
            quantity INT NULL,
            color VARCHAR(100) NOT NULL DEFAULT '',
            capacity VARCHAR(100) NOT NULL DEFAULT '',
            size VARCHAR(100) NOT NULL DEFAULT '',
            product_weight VARCHAR(100) NOT NULL DEFAULT '',
            power VARCHAR(100) NOT NULL DEFAULT '',
            other VARCHAR(500) NOT NULL DEFAULT '',
            manual_listing_json LONGTEXT NULL,
            original_asin VARCHAR(20) NOT NULL DEFAULT '',
            original_country VARCHAR(50) NOT NULL DEFAULT '',
            image_links_json LONGTEXT NOT NULL,
            manual_image_links_json LONGTEXT NULL,
            m3u8_url VARCHAR(1000) NOT NULL DEFAULT '',
            sample_source VARCHAR(50) NOT NULL DEFAULT '',
            sample_asins_json LONGTEXT NOT NULL,
            sample_data_json LONGTEXT NULL,
            ai_listing VARCHAR(20) NOT NULL DEFAULT '',
            ai_listing_requested_by_id BIGINT NULL,
            ai_listing_requested_by_name VARCHAR(100) NOT NULL DEFAULT '',
            upload_listing_json LONGTEXT NULL,
            upload_store VARCHAR(100) NOT NULL DEFAULT '',
            upload_result VARCHAR(50) NOT NULL DEFAULT '未上传',
            upload_file_name VARCHAR(255) NOT NULL DEFAULT '',
            upload_time DATETIME(6) NULL,
            restock_test VARCHAR(20) NOT NULL DEFAULT '',
            restock_test_asin VARCHAR(20) NOT NULL DEFAULT '',
            restock_test_fnsku VARCHAR(20) NOT NULL DEFAULT '',
            restock_test_storage_type VARCHAR(100) NOT NULL DEFAULT '',
            restock_test_link_status VARCHAR(30) NOT NULL DEFAULT 'idle',
            restock_test_result VARCHAR(30) NOT NULL DEFAULT 'idle',
            restock_test_error VARCHAR(1000) NOT NULL DEFAULT '',
            restock_test_time DATETIME(6) NULL,
            restock_test_updated_at DATETIME(6) NULL,
            sp_auto_pick VARCHAR(10) NOT NULL DEFAULT '',
            sp_manual_asin VARCHAR(10) NOT NULL DEFAULT '',
            sp_manual_keyword VARCHAR(10) NOT NULL DEFAULT '',
            sb_video VARCHAR(10) NOT NULL DEFAULT '',
            sd_asin VARCHAR(10) NOT NULL DEFAULT '',
            sd_audience VARCHAR(10) NOT NULL DEFAULT '',
            upload_video VARCHAR(10) NOT NULL DEFAULT '关',
            upload_video_result VARCHAR(50) NOT NULL DEFAULT '未上传',
            upload_video_file_name VARCHAR(255) NOT NULL DEFAULT '',
            upload_video_time DATETIME(6) NULL,
            ad_open_keywords_json LONGTEXT NULL,
            ad_open_feedback VARCHAR(1000) NOT NULL DEFAULT '',
            ad_open_feedback_time DATETIME(6) NULL,
            sp_auto_pick_feedback VARCHAR(500) NOT NULL DEFAULT '',
            sp_manual_asin_feedback VARCHAR(500) NOT NULL DEFAULT '',
            sp_manual_keyword_feedback VARCHAR(500) NOT NULL DEFAULT '',
            sb_video_feedback VARCHAR(500) NOT NULL DEFAULT '',
            sd_asin_feedback VARCHAR(500) NOT NULL DEFAULT '',
            sd_audience_feedback VARCHAR(500) NOT NULL DEFAULT '',
            sp_auto_pick_feedback_time DATETIME(6) NULL,
            sp_manual_asin_feedback_time DATETIME(6) NULL,
            sp_manual_keyword_feedback_time DATETIME(6) NULL,
            sb_video_feedback_time DATETIME(6) NULL,
            sd_asin_feedback_time DATETIME(6) NULL,
            sd_audience_feedback_time DATETIME(6) NULL,
            import_status VARCHAR(20) NOT NULL DEFAULT '可导入',
            raw_data_json LONGTEXT NOT NULL,
            created_at DATETIME(6) NOT NULL,
            updated_at DATETIME(6) NOT NULL,
            UNIQUE KEY uq_amazon_product_msku_store (msku, store),
            KEY idx_amazon_product_batch (batch_id),
            KEY idx_amazon_product_store (store),
            KEY idx_amazon_product_brand (brand),
            KEY idx_amazon_product_updated (updated_at)
        ) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci
        """,
        """
        CREATE TABLE IF NOT EXISTS erp_lingxing_ad_config (
            id BIGINT AUTO_INCREMENT PRIMARY KEY,
            owner_name VARCHAR(100) NOT NULL DEFAULT '',
            store_name VARCHAR(100) NOT NULL,
            store_id VARCHAR(64) NOT NULL,
            campaign_type VARCHAR(100) NOT NULL DEFAULT '',
            campaign_id VARCHAR(64) NOT NULL DEFAULT '',
            created_at DATETIME(6) NOT NULL DEFAULT CURRENT_TIMESTAMP(6),
            updated_at DATETIME(6) NOT NULL DEFAULT CURRENT_TIMESTAMP(6)
                ON UPDATE CURRENT_TIMESTAMP(6),
            UNIQUE KEY uq_lingxing_ad_owner_store_type
                (owner_name, store_id, campaign_type),
            KEY idx_lingxing_ad_store_name (store_name)
        ) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci
        """,
        """
        CREATE TABLE IF NOT EXISTS erp_amazon_listing_job (
            id BIGINT AUTO_INCREMENT PRIMARY KEY,
            product_id BIGINT NOT NULL,
            job_type VARCHAR(30) NOT NULL,
            asin VARCHAR(20) NOT NULL DEFAULT '',
            marketplace VARCHAR(10) NOT NULL DEFAULT '',
            sample_listing_id BIGINT NULL,
            status VARCHAR(20) NOT NULL DEFAULT 'pending',
            priority INT NOT NULL DEFAULT 100,
            attempts INT NOT NULL DEFAULT 0,
            max_attempts INT NOT NULL DEFAULT 3,
            scheduled_at DATETIME(6) NOT NULL,
            started_at DATETIME(6) NULL,
            finished_at DATETIME(6) NULL,
            last_error VARCHAR(1000) NOT NULL DEFAULT '',
            result_json LONGTEXT NOT NULL,
            created_at DATETIME(6) NOT NULL,
            updated_at DATETIME(6) NOT NULL,
            UNIQUE KEY uq_amazon_listing_job (product_id, job_type, asin, marketplace),
            KEY idx_amazon_listing_job_pick (status, scheduled_at, priority),
            KEY idx_amazon_listing_job_product (product_id)
        ) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci
        """,
        """
        CREATE TABLE IF NOT EXISTS erp_amazon_listing_generation (
            id BIGINT AUTO_INCREMENT PRIMARY KEY,
            product_id BIGINT NOT NULL,
            status VARCHAR(20) NOT NULL DEFAULT 'pending',
            attempts INT NOT NULL DEFAULT 0,
            max_attempts INT NOT NULL DEFAULT 3,
            source_updated_at DATETIME(6) NOT NULL,
            scheduled_at DATETIME(6) NOT NULL,
            started_at DATETIME(6) NULL,
            finished_at DATETIME(6) NULL,
            last_error VARCHAR(1000) NOT NULL DEFAULT '',
            candidates_json LONGTEXT NULL,
            result_json LONGTEXT NULL,
            review_status VARCHAR(20) NULL,
            review_attempts INT NOT NULL DEFAULT 0,
            review_max_attempts INT NOT NULL DEFAULT 3,
            review_scheduled_at DATETIME(6) NULL,
            review_started_at DATETIME(6) NULL,
            review_finished_at DATETIME(6) NULL,
            review_error VARCHAR(1000) NOT NULL DEFAULT '',
            review_result_json LONGTEXT NULL,
            requested_by_id BIGINT NULL,
            requested_by_name VARCHAR(100) NOT NULL DEFAULT '',
            created_at DATETIME(6) NOT NULL,
            updated_at DATETIME(6) NOT NULL,
            UNIQUE KEY uq_amazon_listing_generation_source (product_id, source_updated_at),
            KEY idx_amazon_listing_generation_pick (status, scheduled_at),
            KEY idx_amazon_listing_generation_product (product_id)
        ) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci
        """,
        """
        CREATE TABLE IF NOT EXISTS erp_amazon_sample_listing (
            id BIGINT AUTO_INCREMENT PRIMARY KEY,
            product_id BIGINT NOT NULL,
            source_type VARCHAR(20) NOT NULL DEFAULT 'asin',
            capture_source VARCHAR(20) NOT NULL DEFAULT '',
            sample_index INT NOT NULL DEFAULT 0,
            marketplace VARCHAR(10) NOT NULL DEFAULT '',
            asin VARCHAR(20) NOT NULL DEFAULT '',
            brand VARCHAR(200) NOT NULL DEFAULT '',
            title VARCHAR(500) NOT NULL DEFAULT '',
            bullets_json LONGTEXT NOT NULL,
            status VARCHAR(20) NOT NULL DEFAULT 'pending',
            is_active TINYINT(1) NOT NULL DEFAULT 1,
            error_message VARCHAR(500) NOT NULL DEFAULT '',
            content_hash CHAR(64) NOT NULL DEFAULT '',
            language_mismatch TINYINT(1) NOT NULL DEFAULT 0,
            captured_at DATETIME(6) NULL,
            created_at DATETIME(6) NOT NULL,
            updated_at DATETIME(6) NOT NULL,
            UNIQUE KEY uq_amazon_sample_listing (product_id, source_type, marketplace, asin),
            KEY idx_amazon_sample_listing_active (product_id, is_active, status)
        ) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci
        """,
        """
        CREATE TABLE IF NOT EXISTS erp_amazon_listing_cache (
            id BIGINT AUTO_INCREMENT PRIMARY KEY,
            asin VARCHAR(20) NOT NULL,
            marketplace VARCHAR(10) NOT NULL,
            status VARCHAR(20) NOT NULL DEFAULT 'success',
            last_error VARCHAR(500) NOT NULL DEFAULT '',
            brand VARCHAR(200) NOT NULL DEFAULT '',
            title VARCHAR(500) NOT NULL DEFAULT '',
            bullets_json LONGTEXT NOT NULL,
            images_json LONGTEXT NOT NULL,
            m3u8_url VARCHAR(1000) NOT NULL DEFAULT '',
            language_mismatch TINYINT(1) NOT NULL DEFAULT 0,
            captured_at DATETIME(6) NOT NULL,
            created_at DATETIME(6) NOT NULL,
            updated_at DATETIME(6) NOT NULL,
            UNIQUE KEY uq_amazon_listing_cache (asin, marketplace),
            KEY idx_amazon_listing_cache_time (captured_at)
        ) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci
        """,
        """
        CREATE TABLE IF NOT EXISTS erp_ai_prompt_config (
            config_key VARCHAR(64) PRIMARY KEY,
            config_value LONGTEXT NOT NULL,
            updated_by_id BIGINT NULL,
            updated_by_name VARCHAR(100) NOT NULL DEFAULT '',
            created_at DATETIME(6) NOT NULL,
            updated_at DATETIME(6) NOT NULL
        ) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci
        """,
        RPA_FEEDBACK_SNAPSHOT_TABLE_DDL,
        "DROP TABLE IF EXISTS erp_rpa_feedback_snapshot",
        "DROP TABLE IF EXISTS erp_rpa_feedback_snapshot_v2",
    ]
    connection = connect_db(database_name)
    try:
        with connection.cursor() as cursor:
            for statement in ddl_statements:
                cursor.execute(statement)
            seeded_at = datetime.now()
            for config_key, config_value in PROMPT_CONFIG_DEFAULTS.items():
                cursor.execute(
                    """
                    INSERT IGNORE INTO erp_ai_prompt_config
                        (config_key, config_value, updated_by_name, created_at, updated_at)
                    VALUES (%s, %s, '系统预置', %s, %s)
                    """,
                    (config_key, config_value, seeded_at, seeded_at),
                )
            cursor.execute(
                """
                INSERT IGNORE INTO erp_ai_prompt_config
                    (config_key, config_value, updated_by_name, created_at, updated_at)
                VALUES ('listing_prompt_schema', %s, '系统预置', %s, %s)
                """,
                (
                    json.dumps(PROMPT_SCHEMA_DEFAULT, ensure_ascii=False),
                    seeded_at,
                    seeded_at,
                ),
            )
            for column_name, definition in [
                ("department", "VARCHAR(100) NOT NULL DEFAULT ''"),
                ("manual_listing_json", "LONGTEXT NULL"),
                ("manual_image_links_json", "LONGTEXT NULL"),
                ("image_scrape_status", "VARCHAR(20) NOT NULL DEFAULT 'idle'"),
                ("image_scraped_at", "DATETIME(6) NULL"),
                ("image_scrape_error", "VARCHAR(500) NOT NULL DEFAULT ''"),
                ("m3u8_url", "VARCHAR(1000) NOT NULL DEFAULT ''"),
                ("upload_video", "VARCHAR(10) NOT NULL DEFAULT '关'"),
                ("upload_video_result", "VARCHAR(50) NOT NULL DEFAULT '未上传'"),
                ("upload_video_file_name", "VARCHAR(255) NOT NULL DEFAULT ''"),
                ("upload_video_time", "DATETIME(6) NULL"),
                ("sample_scrape_status", "VARCHAR(20) NOT NULL DEFAULT 'idle'"),
                ("sample_scraped_at", "DATETIME(6) NULL"),
                ("sample_scrape_error", "VARCHAR(500) NOT NULL DEFAULT ''"),
                ("sample_total_count", "INT NOT NULL DEFAULT 0"),
                ("sample_success_count", "INT NOT NULL DEFAULT 0"),
                ("sample_data_json", "LONGTEXT NULL"),
                ("ai_listing_candidates_json", "LONGTEXT NULL"),
                ("ai_listing_selected_json", "LONGTEXT NULL"),
                ("ai_listing_selected_variant", "INT NULL"),
                ("ai_listing_generated_at", "DATETIME(6) NULL"),
                ("ai_listing_prompt_json", "LONGTEXT NULL"),
                ("ai_listing_review_status", "VARCHAR(20) NOT NULL DEFAULT ''"),
                ("ai_listing_review_json", "LONGTEXT NULL"),
                ("ai_listing_review_updated_at", "DATETIME(6) NULL"),
                ("upload_listing_json", "LONGTEXT NULL"),
                ("upload_result", "VARCHAR(50) NOT NULL DEFAULT '未上传'"),
                ("upload_file_name", "VARCHAR(255) NOT NULL DEFAULT ''"),
                ("upload_time", "DATETIME(6) NULL"),
                ("restock_test_asin", "VARCHAR(20) NOT NULL DEFAULT ''"),
                ("restock_test_fnsku", "VARCHAR(20) NOT NULL DEFAULT ''"),
                ("restock_test_storage_type", "VARCHAR(100) NOT NULL DEFAULT ''"),
                ("restock_test_link_status", "VARCHAR(30) NOT NULL DEFAULT 'idle'"),
                ("restock_test_result", "VARCHAR(30) NOT NULL DEFAULT 'idle'"),
                ("restock_test_error", "VARCHAR(1000) NOT NULL DEFAULT ''"),
                ("restock_test_time", "DATETIME(6) NULL"),
                ("restock_test_updated_at", "DATETIME(6) NULL"),
                ("ad_open_feedback", "VARCHAR(1000) NOT NULL DEFAULT ''"),
                ("ad_open_keywords_json", "LONGTEXT NULL"),
                ("ad_open_feedback_time", "DATETIME(6) NULL"),
                ("sp_auto_pick_feedback", "VARCHAR(500) NOT NULL DEFAULT ''"),
                ("sp_manual_asin_feedback", "VARCHAR(500) NOT NULL DEFAULT ''"),
                ("sp_manual_keyword_feedback", "VARCHAR(500) NOT NULL DEFAULT ''"),
                ("sb_video_feedback", "VARCHAR(500) NOT NULL DEFAULT ''"),
                ("sd_asin_feedback", "VARCHAR(500) NOT NULL DEFAULT ''"),
                ("sd_audience_feedback", "VARCHAR(500) NOT NULL DEFAULT ''"),
                ("sp_auto_pick_feedback_time", "DATETIME(6) NULL"),
                ("sp_manual_asin_feedback_time", "DATETIME(6) NULL"),
                ("sp_manual_keyword_feedback_time", "DATETIME(6) NULL"),
                ("sb_video_feedback_time", "DATETIME(6) NULL"),
                ("sd_asin_feedback_time", "DATETIME(6) NULL"),
                ("sd_audience_feedback_time", "DATETIME(6) NULL"),
            ]:
                ensure_column(cursor, "erp_amazon_product", column_name, definition)
            for column_name, definition in [
                ("review_status", "VARCHAR(20) NULL"),
                ("review_attempts", "INT NOT NULL DEFAULT 0"),
                ("review_max_attempts", "INT NOT NULL DEFAULT 3"),
                ("review_scheduled_at", "DATETIME(6) NULL"),
                ("review_started_at", "DATETIME(6) NULL"),
                ("review_finished_at", "DATETIME(6) NULL"),
                ("review_error", "VARCHAR(1000) NOT NULL DEFAULT ''"),
                ("review_result_json", "LONGTEXT NULL"),
            ]:
                ensure_column(
                    cursor,
                    "erp_amazon_listing_generation",
                    column_name,
                    definition,
                )
            ensure_column(
                cursor,
                "erp_amazon_sample_listing",
                "capture_source",
                "VARCHAR(20) NOT NULL DEFAULT ''",
            )
            cursor.execute(
                """
                UPDATE erp_amazon_sample_listing s
                JOIN erp_amazon_listing_job j
                  ON j.product_id = s.product_id
                 AND j.job_type = 'sample_content'
                 AND j.marketplace = s.marketplace
                 AND j.asin = s.asin
                SET s.capture_source = CASE
                    WHEN j.result_json LIKE '%shadowbot-rpa%' THEN 'rpa'
                    ELSE 'worker'
                END
                WHERE s.source_type = 'asin'
                  AND COALESCE(s.capture_source, '') = ''
                """
            )
            cursor.execute(
                """
                UPDATE erp_amazon_sample_listing
                SET capture_source='manual'
                WHERE source_type='manual'
                  AND COALESCE(capture_source, '') = ''
                """
            )
            cursor.execute(
                "UPDATE erp_amazon_product SET sample_data_json='[]' WHERE sample_data_json IS NULL"
            )
            cursor.execute(
                """
                UPDATE erp_amazon_product
                SET upload_listing_json=COALESCE(
                    manual_listing_json,
                    ai_listing_selected_json
                )
                WHERE upload_listing_json IS NULL
                  AND COALESCE(
                      manual_listing_json,
                      ai_listing_selected_json,
                      ''
                  ) NOT IN ('', 'null', '{}')
                """
            )
            cursor.execute("SHOW COLUMNS FROM erp_amazon_product")
            legacy_columns = {
                str(row.get("Field") or "")
                for row in cursor.fetchall()
            }
            if "site" in legacy_columns:
                cursor.execute(
                    "ALTER TABLE erp_amazon_product DROP COLUMN `site`"
                )
            for column_name in (
                "manual_listing",
                "manual_upload_store",
                "restock_tested",
            ):
                if column_name in legacy_columns:
                    cursor.execute(
                        f"ALTER TABLE erp_amazon_product "
                        f"DROP COLUMN `{column_name}`"
                    )
            for column_name, definition in [
                ("status", "VARCHAR(20) NOT NULL DEFAULT 'success'"),
                ("last_error", "VARCHAR(500) NOT NULL DEFAULT ''"),
                ("m3u8_url", "VARCHAR(1000) NOT NULL DEFAULT ''"),
            ]:
                ensure_column(cursor, "erp_amazon_listing_cache", column_name, definition)
        connection.commit()
    finally:
        connection.close()


def verify_online_schema() -> None:
    required_tables = {
        "erp_amazon_import_batch",
        "erp_amazon_import_error",
        "erp_amazon_import_item",
        "erp_amazon_product",
        "erp_lingxing_ad_config",
        "erp_amazon_listing_job",
        "erp_amazon_listing_generation",
        "erp_amazon_sample_listing",
        "erp_amazon_listing_cache",
        "erp_ai_prompt_config",
        "erp_rpa_feedback_snapshot_v3",
        "erp_audit_log",
        "erp_audit_outbox",
        "erp_translation_cache",
    }
    connection = connect_db()
    try:
        with connection.cursor() as cursor:
            cursor.execute("SHOW TABLES")
            existing = {
                str(next(iter(row.values())))
                for row in cursor.fetchall()
            }
    finally:
        connection.close()
    missing = sorted(required_tables - existing)
    if missing:
        raise RuntimeError(
            "在线服务数据库结构尚未迁移，请先执行 "
            f"backend/manage.py migrate；缺少表：{', '.join(missing)}"
        )
    required_product_columns = {
        "department",
        "manual_listing_json",
        "manual_image_links_json",
        "ai_listing_candidates_json",
        "ai_listing_prompt_json",
        "ai_listing_selected_json",
        "sample_data_json",
        "sample_scrape_status",
        "upload_listing_json",
        "upload_file_name",
        "restock_test_asin",
        "restock_test_fnsku",
        "restock_test_storage_type",
        "restock_test_link_status",
        "restock_test_result",
        "restock_test_error",
        "restock_test_time",
        "restock_test_updated_at",
        "m3u8_url",
        "upload_video",
        "upload_video_result",
        "upload_video_file_name",
        "upload_video_time",
        "ad_open_feedback",
        "ad_open_keywords_json",
        "ad_open_feedback_time",
        "sp_auto_pick_feedback",
        "sp_manual_asin_feedback",
        "sp_manual_keyword_feedback",
        "sb_video_feedback",
        "sd_asin_feedback",
        "sd_audience_feedback",
        "sp_auto_pick_feedback_time",
        "sp_manual_asin_feedback_time",
        "sp_manual_keyword_feedback_time",
        "sb_video_feedback_time",
        "sd_asin_feedback_time",
        "sd_audience_feedback_time",
    }
    connection = connect_db()
    try:
        with connection.cursor() as cursor:
            cursor.execute("SHOW COLUMNS FROM erp_amazon_product")
            existing_columns = {
                str(row.get("Field") or "")
                for row in cursor.fetchall()
            }
    finally:
        connection.close()
    missing_columns = sorted(required_product_columns - existing_columns)
    if missing_columns:
        raise RuntimeError(
            "在线商品表结构尚未完成迁移；缺少字段："
            + ", ".join(missing_columns)
        )


def backfill_amazon_import_items() -> dict[str, int]:
    connection = connect_db()
    try:
        with connection.cursor() as cursor:
            cursor.execute(
                """
                INSERT INTO erp_amazon_import_item
                    (batch_id, product_id, excel_row, outcome, msku,
                     store, row_json, created_at)
                SELECT
                    p.batch_id,
                    p.id,
                    p.excel_row,
                    CASE
                        WHEN ABS(
                            TIMESTAMPDIFF(
                                SECOND, p.created_at, b.created_at
                            )
                        ) <= 10
                        THEN 'created'
                        ELSE 'updated'
                    END,
                    p.msku,
                    p.store,
                    p.raw_data_json,
                    b.created_at
                FROM erp_amazon_product p
                INNER JOIN erp_amazon_import_batch b
                    ON b.id = p.batch_id
                WHERE p.batch_id IS NOT NULL
                  AND NOT EXISTS (
                      SELECT 1
                      FROM erp_amazon_import_item i
                      WHERE i.batch_id = p.batch_id
                        AND i.excel_row = p.excel_row
                  )
                """
            )
            product_items = max(int(cursor.rowcount or 0), 0)
            cursor.execute(
                """
                INSERT INTO erp_amazon_import_item
                    (batch_id, product_id, excel_row, outcome, msku,
                     store, row_json, created_at)
                SELECT
                    e.batch_id,
                    NULL,
                    e.excel_row,
                    'failed',
                    MAX(e.msku),
                    MAX(e.store),
                    JSON_OBJECT(
                        'MSKU', MAX(e.msku),
                        '店铺', MAX(e.store)
                    ),
                    MIN(e.created_at)
                FROM erp_amazon_import_error e
                WHERE NOT EXISTS (
                    SELECT 1
                    FROM erp_amazon_import_item i
                    WHERE i.batch_id = e.batch_id
                      AND i.excel_row = e.excel_row
                )
                GROUP BY e.batch_id, e.excel_row
                """
            )
            failed_items = max(int(cursor.rowcount or 0), 0)
        connection.commit()
        return {
            "product_items": product_items,
            "failed_items": failed_items,
        }
    except Exception:
        connection.rollback()
        raise
    finally:
        connection.close()


def normalize_prompt_config_text(value) -> str:
    return "\n".join(
        line.strip()
        for line in str(value or "").replace("\r\n", "\n").replace("\r", "\n").splitlines()
        if line.strip()
    )


def get_prompt_config_values(scope="generate") -> dict:
    scope = normalize_ai_model_config_scope(scope)
    model_storage_key = get_ai_model_config_storage_key(scope)
    values = dict(PROMPT_CONFIG_DEFAULTS)
    values["listing_prompt_schema"] = PROMPT_SCHEMA_DEFAULT
    values[AI_MODEL_CONFIG_KEY] = get_default_ai_model_config(scope)
    connection = connect_db()
    try:
        with connection.cursor() as cursor:
            placeholders = ",".join(["%s"] * len(PROMPT_CONFIG_KEYS))
            cursor.execute(
                f"""
                SELECT config_key, config_value
                FROM erp_ai_prompt_config
                WHERE config_key IN
                    ({placeholders}, 'listing_prompt_schema', %s)
                """,
                (*PROMPT_CONFIG_KEYS, model_storage_key),
            )
            for row in cursor.fetchall():
                config_key = row["config_key"]
                if config_key == "listing_prompt_schema":
                    try:
                        values[config_key] = migrate_prompt_schema(
                            json.loads(row["config_value"])
                        )
                    except (TypeError, ValueError):
                        values[config_key] = PROMPT_SCHEMA_DEFAULT
                elif config_key == model_storage_key:
                    values[config_key] = normalize_ai_model_config(
                        row["config_value"],
                        scope,
                    )
                    values[AI_MODEL_CONFIG_KEY] = values.pop(config_key)
                else:
                    values[config_key] = normalize_prompt_config_text(
                        row["config_value"]
                    )
    finally:
        connection.close()
    values["listing_prompt_schema"] = apply_listing_length_prompt_rules(
        values["listing_prompt_schema"]
    )
    values[AI_MODEL_CONFIG_KEY] = normalize_ai_model_config(
        values[AI_MODEL_CONFIG_KEY],
        scope,
    )
    return values


def _upsert_prompt_rule(
    blocks: list,
    rule_id: str,
    content: str,
    insert_before_prefixes: tuple[str, ...],
) -> None:
    kept = False
    deduplicated = []
    for block in blocks:
        if not isinstance(block, dict) or block.get("id") != rule_id:
            deduplicated.append(block)
            continue
        if kept:
            continue
        block["type"] = "rule"
        block["content"] = content
        deduplicated.append(block)
        kept = True

    if kept:
        blocks[:] = deduplicated
        return

    insert_at = next(
        (
            index
            for index, block in enumerate(blocks)
            if isinstance(block, dict)
            and block.get("type") == "rule"
            and str(block.get("content") or "").lstrip().startswith(
                insert_before_prefixes
            )
        ),
        len(blocks),
    )
    blocks.insert(
        insert_at,
        {
            "id": rule_id,
            "type": "rule",
            "content": content,
        },
    )


def apply_listing_length_prompt_rules(schema: dict) -> dict:
    schema = sanitize_prompt_schema_rule_constraints(schema)
    stages = schema.get("stages") if isinstance(schema, dict) else None
    if not isinstance(stages, dict):
        return schema
    try:
        if int(schema.get("version") or 0) >= 4:
            return schema
    except (TypeError, ValueError):
        pass

    title_blocks = stages.get("title")
    if isinstance(title_blocks, list):
        _upsert_prompt_rule(
            title_blocks,
            "title.rule.base_rules",
            LISTING_TITLE_BASE_RULES,
            ("12、字符限制", "步骤2"),
        )
        for block in title_blocks:
            if not isinstance(block, dict) or block.get("type") != "rule":
                continue
            content = str(block.get("content") or "")
            stripped = content.lstrip()
            if stripped.startswith("步骤3：字符数验证"):
                block["content"] = LISTING_TITLE_STEP3_RULE
            elif stripped.startswith("步骤4：检查字符数是否符合要求"):
                block["content"] = LISTING_TITLE_STEP4_RULE
            elif stripped.startswith("步骤5：输出结果"):
                block["content"] = content.replace(
                    "不要展示你用Python计算的过程",
                    "不要展示任何字符计算过程",
                )
            elif stripped.startswith("【布局格式】"):
                block["content"] = LISTING_TITLE_LAYOUT_RULE

    bullet_blocks = stages.get("bullets")
    if isinstance(bullet_blocks, list):
        _upsert_prompt_rule(
            bullet_blocks,
            "bullets.rule.base_rules",
            LISTING_BULLET_BASE_RULES,
            ("9、长度限制", "步骤2", "步骤 2"),
        )
        for block in bullet_blocks:
            if not isinstance(block, dict) or block.get("type") != "rule":
                continue
            content = str(block.get("content") or "")
            stripped = content.lstrip()
            if stripped.startswith(("步骤3：长度验证", "步骤 3：长度验证")):
                block["content"] = LISTING_BULLET_STEP3_RULE
            elif stripped.startswith("步骤4：检查长度验证是否符合要求"):
                block["content"] = LISTING_BULLET_STEP4_RULE
            elif stripped.startswith("【布局格式】"):
                block["content"] = LISTING_BULLET_LAYOUT_RULE

    replacements = {
        "title": (
            ("字符限制", "商品标题"),
            LISTING_TITLE_LENGTH_RULE,
            "title.rule.character_limit",
        ),
        "bullets": (
            ("长度限制", "五点描述"),
            LISTING_BULLET_LENGTH_RULE,
            "bullets.rule.character_total",
        ),
        "keywords": (
            ("长度限制", "搜索关键词"),
            LISTING_KEYWORD_LENGTH_RULE,
            "keywords.rule.character_total",
        ),
    }
    for stage_key, (markers, content, fallback_id) in replacements.items():
        blocks = stages.get(stage_key)
        if not isinstance(blocks, list):
            continue
        target = next(
            (
                block
                for block in blocks
                if isinstance(block, dict)
                and block.get("type") == "rule"
                and all(marker in str(block.get("content") or "") for marker in markers)
            ),
            None,
        )
        if target is None:
            target = {
                "id": fallback_id,
                "type": "rule",
                "content": content,
            }
            blocks.append(target)
        else:
            target["content"] = content
    return schema


def persist_listing_length_prompt_rules(
    database_name: str | None = None,
) -> None:
    connection = connect_db(database_name)
    try:
        with connection.cursor() as cursor:
            cursor.execute(
                """
                SELECT config_value
                FROM erp_ai_prompt_config
                WHERE config_key='listing_prompt_schema'
                """
            )
            row = cursor.fetchone()
            if not row:
                connection.commit()
                return
            try:
                schema = json.loads(row["config_value"])
            except (TypeError, ValueError):
                connection.commit()
                return
            schema = apply_listing_length_prompt_rules(schema)
            cursor.execute(
                """
                UPDATE erp_ai_prompt_config
                SET config_value=%s, updated_at=%s
                WHERE config_key='listing_prompt_schema'
                """,
                (json.dumps(schema, ensure_ascii=False), datetime.now()),
            )
        connection.commit()
    except Exception:
        connection.rollback()
        raise
    finally:
        connection.close()


def persist_four_stage_prompt_schema(
    database_name: str | None = None,
) -> None:
    connection = connect_db(database_name)
    try:
        with connection.cursor() as cursor:
            cursor.execute(
                """
                SELECT config_value
                FROM erp_ai_prompt_config
                WHERE config_key='listing_prompt_schema'
                """
            )
            row = cursor.fetchone()
            now = datetime.now()
            if not row:
                cursor.execute(
                    """
                    INSERT INTO erp_ai_prompt_config
                        (config_key, config_value, updated_by_name,
                         created_at, updated_at)
                    VALUES ('listing_prompt_schema', %s, '系统迁移', %s, %s)
                    """,
                    (
                        json.dumps(PROMPT_SCHEMA_DEFAULT, ensure_ascii=False),
                        now,
                        now,
                    ),
                )
                connection.commit()
                return
            try:
                schema = json.loads(row["config_value"])
            except (TypeError, ValueError):
                schema = PROMPT_SCHEMA_DEFAULT
            schema = migrate_prompt_schema(schema)
            cursor.execute(
                """
                UPDATE erp_ai_prompt_config
                SET config_value=%s, updated_by_name='系统迁移', updated_at=%s
                WHERE config_key='listing_prompt_schema'
                """,
                (json.dumps(schema, ensure_ascii=False), now),
            )
        connection.commit()
    except Exception:
        connection.rollback()
        raise
    finally:
        connection.close()


def split_banned_entries(value) -> list[str]:
    entries = []
    seen = set()
    for line in normalize_prompt_config_text(value).splitlines():
        entry = line.strip()
        key = entry.casefold()
        if entry and key not in seen:
            entries.append(entry)
            seen.add(key)
    return entries


def get_listing_validation_config() -> dict:
    config = get_prompt_config_values()
    return {
        "limits": {
            "title_min_chars": LISTING_TITLE_MIN_CHARS,
            "title_max_chars": LISTING_TITLE_MAX_CHARS,
            "bullet_total_min_chars": LISTING_BULLET_TOTAL_MIN_CHARS,
            "bullet_total_max_chars": LISTING_BULLET_TOTAL_MAX_CHARS,
            "st_total_min_chars": LISTING_ST_TOTAL_MIN_CHARS,
            "st_total_max_chars": LISTING_ST_TOTAL_MAX_CHARS,
        },
        "banned_words": split_banned_entries(config.get("banned_words", "")),
        "banned_brands": split_banned_entries(config.get("banned_brands", "")),
    }


def _listing_validation_settings(config: dict | None = None) -> dict:
    if isinstance(config, dict) and isinstance(config.get("limits"), dict):
        return config
    return {
        "limits": {
            "title_min_chars": LISTING_TITLE_MIN_CHARS,
            "title_max_chars": LISTING_TITLE_MAX_CHARS,
            "bullet_total_min_chars": LISTING_BULLET_TOTAL_MIN_CHARS,
            "bullet_total_max_chars": LISTING_BULLET_TOTAL_MAX_CHARS,
            "st_total_min_chars": LISTING_ST_TOTAL_MIN_CHARS,
            "st_total_max_chars": LISTING_ST_TOTAL_MAX_CHARS,
        },
        "banned_words": [],
        "banned_brands": [],
    }


def _normalize_banned_match_text(value) -> str:
    text = unicodedata.normalize("NFKC", str(value or "")).casefold()
    text = re.sub(r"[^\w]+", " ", text, flags=re.UNICODE)
    return re.sub(r"\s+", " ", text).strip()


def find_listing_banned_matches(text: str, entries: list[str]) -> list[str]:
    normalized_text = f" {_normalize_banned_match_text(text)} "
    found = []
    seen = set()
    for entry in entries:
        normalized_entry = _normalize_banned_match_text(entry)
        if (
            normalized_entry
            and normalized_entry not in seen
            and f" {normalized_entry} " in normalized_text
        ):
            found.append(entry)
            seen.add(normalized_entry)
    return found


def validate_listing_candidate_sections(
    candidate: dict,
    config: dict | None = None,
) -> dict:
    settings = _listing_validation_settings(config)
    limits = settings["limits"]
    title = str(candidate.get("title") or "").strip()
    bullets = [
        str(item or "").strip()
        for item in candidate.get("bullets") or []
        if str(item or "").strip()
    ]
    keywords = [
        str(item or "").strip()
        for item in candidate.get("keywords") or []
        if str(item or "").strip()
    ]

    title_issues = []
    title_length = len(title)
    if not title:
        title_issues.append("标题为空")
    elif not (
        int(limits["title_min_chars"])
        <= title_length
        <= int(limits["title_max_chars"])
    ):
        title_issues.append(
            f"标题 {title_length} 字符，要求 "
            f"{limits['title_min_chars']}-{limits['title_max_chars']}"
        )
    title_banned_words = find_listing_banned_matches(
        title,
        settings.get("banned_words") or [],
    )
    title_banned_brands = find_listing_banned_matches(
        title,
        settings.get("banned_brands") or [],
    )
    if title and not re.fullmatch(r"[A-Za-z0-9 ,.'&+/%-]+", title):
        title_issues.append("标题包含不允许的字符")
    title_word_counts = {}
    for word in re.findall(
        r"[A-Za-z0-9]+(?:-[A-Za-z0-9]+)?",
        title.casefold(),
    ):
        if word in TITLE_COMMON_WORDS:
            continue
        title_word_counts[word] = title_word_counts.get(word, 0) + 1
    repeated_title_words = [
        word for word, count in title_word_counts.items() if count > 2
    ]
    if repeated_title_words:
        title_issues.append(
            "标题重复单词：" + "、".join(sorted(repeated_title_words))
        )
    if title_banned_words:
        title_issues.append("标题命中违禁词：" + "、".join(title_banned_words))
    if title_banned_brands:
        title_issues.append("标题命中违禁品牌：" + "、".join(title_banned_brands))

    bullet_issues = []
    bullet_lengths = [len(item) for item in bullets]
    bullet_total = sum(bullet_lengths)
    if len(bullets) != 5:
        bullet_issues.append(f"五点应为5条，当前{len(bullets)}条")
    if any(not length for length in bullet_lengths):
        bullet_issues.append("五点不能包含空条目")
    for index, bullet in enumerate(bullets, start=1):
        if not _starts_with_emoji(bullet):
            bullet_issues.append(f"五条第{index}条缺少开头Emoji")
        if "【" not in bullet or "】" not in bullet or "-" not in bullet:
            bullet_issues.append(f"五条第{index}条格式不完整")
    if not (
        int(limits["bullet_total_min_chars"])
        <= bullet_total
        <= int(limits["bullet_total_max_chars"])
    ):
        bullet_issues.append(
            f"五点合计 {bullet_total} 字符，要求 "
            f"{limits['bullet_total_min_chars']}-"
            f"{limits['bullet_total_max_chars']}"
        )
    bullet_banned_words = find_listing_banned_matches(
        " ".join(bullets),
        settings.get("banned_words") or [],
    )
    bullet_banned_brands = find_listing_banned_matches(
        " ".join(bullets),
        settings.get("banned_brands") or [],
    )
    if bullet_banned_words:
        bullet_issues.append("五点命中违禁词：" + "、".join(bullet_banned_words))
    if bullet_banned_brands:
        bullet_issues.append("五点命中违禁品牌：" + "、".join(bullet_banned_brands))

    keyword_issues = []
    keyword_text = "、".join(keywords)
    keyword_total = len(keyword_text)
    if not keywords:
        keyword_issues.append("ST词为空")
    if len({item.casefold() for item in keywords}) != len(keywords):
        keyword_issues.append("ST词存在重复项")
    invalid_keyword_lengths = []
    for keyword in keywords:
        english_words = re.findall(
            r"[A-Za-z0-9]+(?:['-][A-Za-z0-9]+)?",
            keyword,
        )
        has_arabic = bool(re.search(r"[\u0600-\u06ff]", keyword))
        if not has_arabic and not 2 <= len(english_words) <= 5:
            invalid_keyword_lengths.append(keyword)
    if invalid_keyword_lengths:
        keyword_issues.append(
            "ST词单词数应为2-5个：" + "、".join(invalid_keyword_lengths[:5])
        )
    if not (
        int(limits["st_total_min_chars"])
        <= keyword_total
        <= int(limits["st_total_max_chars"])
    ):
        keyword_issues.append(
            f"ST词合计 {keyword_total} 字符，要求 "
            f"{limits['st_total_min_chars']}-{limits['st_total_max_chars']}"
        )
    keyword_banned_words = find_listing_banned_matches(
        keyword_text,
        settings.get("banned_words") or [],
    )
    keyword_banned_brands = find_listing_banned_matches(
        keyword_text,
        settings.get("banned_brands") or [],
    )
    if keyword_banned_words:
        keyword_issues.append("ST词命中违禁词：" + "、".join(keyword_banned_words))
    if keyword_banned_brands:
        keyword_issues.append("ST词命中违禁品牌：" + "、".join(keyword_banned_brands))

    return {
        "valid": not (title_issues or bullet_issues or keyword_issues),
        "title": {
            "valid": not title_issues,
            "length": title_length,
            "issues": title_issues,
            "banned_words": title_banned_words,
            "banned_brands": title_banned_brands,
        },
        "bullets": {
            "valid": not bullet_issues,
            "lengths": bullet_lengths,
            "total_length": bullet_total,
            "issues": bullet_issues,
            "banned_words": bullet_banned_words,
            "banned_brands": bullet_banned_brands,
        },
        "keywords": {
            "valid": not keyword_issues,
            "total_length": keyword_total,
            "issues": keyword_issues,
            "banned_words": keyword_banned_words,
            "banned_brands": keyword_banned_brands,
        },
    }


def _listing_section_distance(
    candidate: dict,
    section: str,
    config: dict | None = None,
) -> int:
    validation = validate_listing_candidate_sections(candidate, config)
    result = validation[section]
    if result["valid"]:
        return 0
    length_distance = 0
    limits = _listing_validation_settings(config)["limits"]
    if section == "title":
        minimum = int(limits["title_min_chars"])
        maximum = int(limits["title_max_chars"])
        length = int(result["length"])
        length_distance = abs(length - minimum) if length < minimum else max(0, length - maximum)
    elif section == "bullets":
        minimum = int(limits["bullet_total_min_chars"])
        maximum = int(limits["bullet_total_max_chars"])
        length = int(result["total_length"])
        length_distance = abs(length - minimum) if length < minimum else max(0, length - maximum)
        length_distance += abs(5 - len(result["lengths"])) * 1000
    elif section == "keywords":
        minimum = int(limits["st_total_min_chars"])
        maximum = int(limits["st_total_max_chars"])
        length = int(result["total_length"])
        length_distance = abs(length - minimum) if length < minimum else max(0, length - maximum)
    return len(result["issues"]) * 10000 + length_distance


AI_LISTING_EXPORT_HEADERS = (
    "候选1审核意见",
    "候选1标题",
    "候选1五点1",
    "候选1五点2",
    "候选1五点3",
    "候选1五点4",
    "候选1五点5",
    "候选1 ST词",
    "候选2审核意见",
    "候选2标题",
    "候选2五点1",
    "候选2五点2",
    "候选2五点3",
    "候选2五点4",
    "候选2五点5",
    "候选2 ST词",
)


def _excel_export_text(value) -> str:
    text = str(value or "").strip()
    if text.startswith(("=", "+", "-", "@")):
        return "'" + text
    return text


def _listing_export_candidate_values(
    candidate: dict | None,
    validation_config: dict | None = None,
) -> tuple[str, list[str], str]:
    if not isinstance(candidate, dict):
        return "", [""] * 5, ""
    bullets = candidate.get("bullets")
    if isinstance(bullets, str):
        bullets = [line.strip() for line in bullets.splitlines() if line.strip()]
    bullets = (
        [_excel_export_text(item) for item in bullets]
        if isinstance(bullets, list)
        else []
    )
    keywords = candidate.get("keywords")
    if isinstance(keywords, str):
        keywords = parse_listing_keywords(keywords)
    keywords = (
        [_excel_export_text(item) for item in keywords]
        if isinstance(keywords, list)
        else []
    )
    title = _excel_export_text(candidate.get("title"))
    if not title and not bullets and not keywords:
        return "", [""] * 5, ""
    bullet_cells = [
        _excel_export_text(bullets[index]) if index < len(bullets) else ""
        for index in range(5)
    ]
    return title, bullet_cells, "\n".join(keywords)


def _listing_export_review_map(row: dict) -> dict[int, str]:
    review = row.get("ai_listing_review")
    if review is None:
        review = row.get("ai_listing_review_json")
    if isinstance(review, str):
        try:
            review = json.loads(review) if review else {}
        except (TypeError, ValueError):
            review = {}
    candidates = (
        review.get("candidates")
        if isinstance(review, dict)
        else []
    )
    result = {}
    for item in candidates if isinstance(candidates, list) else []:
        if not isinstance(item, dict):
            continue
        try:
            index = int(item.get("index") or 0)
        except (TypeError, ValueError):
            continue
        if index > 0:
            result[index] = _excel_export_text(item.get("text"))
    return result


def build_ai_listing_export_xlsx(
    rows: list[dict],
    validation_config: dict | None = None,
) -> bytes:
    import openpyxl
    from openpyxl.styles import Alignment, Border, Font, PatternFill, Side
    from openpyxl.utils import get_column_letter

    workbook = openpyxl.Workbook()
    worksheet = workbook.active
    worksheet.title = "AI Listing"
    worksheet.append(list(AI_LISTING_EXPORT_HEADERS))

    for row in rows:
        candidates = row.get("ai_listing_candidates")
        if candidates is None:
            candidates = row.get("ai_listing_candidates_json")
        if isinstance(candidates, str):
            try:
                candidates = json.loads(candidates)
            except (TypeError, ValueError):
                candidates = []
        if not isinstance(candidates, list):
            candidates = []
        selected = row.get("ai_listing_selected")
        if selected is None:
            selected = row.get("ai_listing_selected_json")
        if isinstance(selected, str):
            try:
                selected = json.loads(selected) if selected else None
            except (TypeError, ValueError):
                selected = None
        if isinstance(selected, dict):
            candidates = apply_ai_listing_selection_to_candidates(
                candidates,
                selected,
            )
        candidate_map = {}
        for index, candidate in enumerate(candidates):
            if not isinstance(candidate, dict):
                continue
            candidate_index = int(candidate.get("index") or index + 1)
            candidate_map[candidate_index] = candidate

        candidate_one_title, candidate_one_bullets, candidate_one_st = (
            _listing_export_candidate_values(
                candidate_map.get(1),
                validation_config,
            )
        )
        candidate_two_title, candidate_two_bullets, candidate_two_st = (
            _listing_export_candidate_values(
                candidate_map.get(2),
                validation_config,
            )
        )
        review_map = _listing_export_review_map(row)
        worksheet.append(
            [
                review_map.get(1, ""),
                candidate_one_title,
                *candidate_one_bullets,
                candidate_one_st,
                review_map.get(2, ""),
                candidate_two_title,
                *candidate_two_bullets,
                candidate_two_st,
            ]
        )

    header_fill = PatternFill("solid", fgColor="1F4E78")
    header_font = Font(name="Arial", size=10, bold=True, color="FFFFFF")
    body_font = Font(name="Arial", size=10, color="1F2937")
    thin_border = Border(
        left=Side(style="thin", color="D9E2F3"),
        right=Side(style="thin", color="D9E2F3"),
        top=Side(style="thin", color="D9E2F3"),
        bottom=Side(style="thin", color="D9E2F3"),
    )
    centered = Alignment(
        horizontal="center",
        vertical="center",
        wrap_text=True,
    )
    top_left = Alignment(
        horizontal="left",
        vertical="top",
        wrap_text=True,
    )

    header_range = worksheet.iter_rows(
        min_row=1,
        max_row=1,
        min_col=1,
        max_col=len(AI_LISTING_EXPORT_HEADERS),
    )
    for cell in next(header_range):
        cell.fill = header_fill
        cell.font = header_font
        cell.alignment = centered
        cell.border = thin_border
    worksheet.row_dimensions[1].height = 30

    for row_cells in worksheet.iter_rows(
        min_row=2,
        max_row=max(2, worksheet.max_row),
        min_col=1,
        max_col=len(AI_LISTING_EXPORT_HEADERS),
    ):
        for cell in row_cells:
            cell.font = body_font
            cell.alignment = top_left
            cell.border = thin_border
        worksheet.row_dimensions[row_cells[0].row].height = 105

    widths = (
        60,
        58,
        42,
        42,
        42,
        42,
        42,
        52,
        60,
        58,
        42,
        42,
        42,
        42,
        42,
        52,
    )
    for index, width in enumerate(widths, start=1):
        worksheet.column_dimensions[get_column_letter(index)].width = width
    worksheet.freeze_panes = "A2"
    worksheet.auto_filter.ref = (
        f"A1:{get_column_letter(len(AI_LISTING_EXPORT_HEADERS))}"
        f"{max(1, worksheet.max_row)}"
    )
    worksheet.sheet_view.showGridLines = False

    output = io.BytesIO()
    workbook.save(output)
    return output.getvalue()


def get_prompt_config_snapshot(scope="generate") -> dict:
    scope = normalize_ai_model_config_scope(scope)
    model_storage_key = get_ai_model_config_storage_key(scope)
    snapshot = {
        config_key: {
            "value": normalize_prompt_config_text(config_value),
            "updated_by": "",
            "updated_at": "",
        }
        for config_key, config_value in PROMPT_CONFIG_DEFAULTS.items()
        if config_key != AI_MODEL_CONFIG_KEY
    }
    snapshot[AI_MODEL_CONFIG_KEY] = {
        "value": get_default_ai_model_config(scope),
        "updated_by": "",
        "updated_at": "",
    }
    snapshot["listing_prompt_schema"] = {
        "value": PROMPT_SCHEMA_DEFAULT,
        "updated_by": "",
        "updated_at": "",
    }
    connection = connect_db()
    try:
        with connection.cursor() as cursor:
            placeholders = ",".join(["%s"] * len(PROMPT_CONFIG_KEYS))
            cursor.execute(
                f"""
                SELECT config_key, config_value, updated_by_name, updated_at
                FROM erp_ai_prompt_config
                WHERE config_key IN
                    ({placeholders}, 'listing_prompt_schema', %s)
                """,
                (*PROMPT_CONFIG_KEYS, model_storage_key),
            )
            for row in cursor.fetchall():
                updated_at = row.get("updated_at")
                config_key = row["config_key"]
                if config_key == "listing_prompt_schema":
                    try:
                        value = migrate_prompt_schema(json.loads(row["config_value"]))
                    except (TypeError, ValueError):
                        value = PROMPT_SCHEMA_DEFAULT
                elif config_key == model_storage_key:
                    value = normalize_ai_model_config(
                        row["config_value"],
                        scope,
                    )
                    config_key = AI_MODEL_CONFIG_KEY
                else:
                    value = normalize_prompt_config_text(row["config_value"])
                snapshot[config_key] = {
                    "value": value,
                    "updated_by": row.get("updated_by_name") or "",
                    "updated_at": (
                        updated_at.strftime("%Y-%m-%d %H:%M:%S")
                        if isinstance(updated_at, datetime)
                        else str(updated_at or "")
                    ),
                }
    finally:
        connection.close()
    return snapshot


def get_ai_review_config_snapshot() -> dict:
    snapshot = {
        AI_MODEL_CONFIG_KEY: get_prompt_config_snapshot("review")[
            AI_MODEL_CONFIG_KEY
        ],
        "listing_prompt_schema": {
            "value": REVIEW_PROMPT_SCHEMA_DEFAULT,
            "updated_by": "",
            "updated_at": "",
        },
        REVIEW_PROHIBITED_CONTENT_KEY: {
            "value": REVIEW_PROHIBITED_CONTENT_DEFAULT,
            "updated_by": "",
            "updated_at": "",
        },
        REVIEW_JUDGMENT_RULES_KEY: {
            "value": REVIEW_JUDGMENT_RULES_DEFAULT,
            "updated_by": "",
            "updated_at": "",
        },
    }
    connection = connect_db()
    try:
        with connection.cursor() as cursor:
            cursor.execute(
                """
                SELECT config_key, config_value, updated_by_name, updated_at
                FROM erp_ai_prompt_config
                WHERE config_key IN (%s, %s, %s)
                """,
                (
                    REVIEW_PROMPT_SCHEMA_STORAGE_KEY,
                    REVIEW_PROHIBITED_CONTENT_STORAGE_KEY,
                    REVIEW_JUDGMENT_RULES_STORAGE_KEY,
                ),
            )
            for row in cursor.fetchall():
                config_key = row["config_key"]
                if config_key == REVIEW_PROMPT_SCHEMA_STORAGE_KEY:
                    try:
                        value = normalize_review_prompt_schema(
                            json.loads(row["config_value"])
                        )
                    except (TypeError, ValueError):
                        value = REVIEW_PROMPT_SCHEMA_DEFAULT
                    snapshot_key = "listing_prompt_schema"
                else:
                    value = compact_review_text(row["config_value"])
                    snapshot_key = (
                        REVIEW_PROHIBITED_CONTENT_KEY
                        if config_key
                        == REVIEW_PROHIBITED_CONTENT_STORAGE_KEY
                        else REVIEW_JUDGMENT_RULES_KEY
                    )
                    if not value:
                        value = (
                            REVIEW_PROHIBITED_CONTENT_DEFAULT
                            if config_key
                            == REVIEW_PROHIBITED_CONTENT_STORAGE_KEY
                            else REVIEW_JUDGMENT_RULES_DEFAULT
                        )
                updated_at = row.get("updated_at")
                snapshot[snapshot_key] = {
                    "value": value,
                    "updated_by": row.get("updated_by_name") or "",
                    "updated_at": (
                        updated_at.strftime("%Y-%m-%d %H:%M:%S")
                        if isinstance(updated_at, datetime)
                        else str(updated_at or "")
                    ),
                }
    finally:
        connection.close()
    return snapshot


def save_ai_review_config_values(
    payload: dict,
    operator: dict,
    audit_callback=None,
) -> dict:
    updates = {}
    if AI_MODEL_CONFIG_KEY in payload:
        model_config = normalize_ai_model_config(
            payload.get(AI_MODEL_CONFIG_KEY),
            "review",
            strict_base_url=True,
        )
        updates[get_ai_model_config_storage_key("review")] = json.dumps(
            model_config,
            ensure_ascii=False,
        )
    if "listing_prompt_schema" in payload:
        schema = validate_review_prompt_schema(
            payload.get("listing_prompt_schema")
        )
        updates[REVIEW_PROMPT_SCHEMA_STORAGE_KEY] = json.dumps(
            schema,
            ensure_ascii=False,
        )
    for payload_key, storage_key, label, default_value in (
        (
            REVIEW_PROHIBITED_CONTENT_KEY,
            REVIEW_PROHIBITED_CONTENT_STORAGE_KEY,
            "违禁内容清单",
            REVIEW_PROHIBITED_CONTENT_DEFAULT,
        ),
        (
            REVIEW_JUDGMENT_RULES_KEY,
            REVIEW_JUDGMENT_RULES_STORAGE_KEY,
            "判定与输出规则",
            REVIEW_JUDGMENT_RULES_DEFAULT,
        ),
    ):
        if payload_key not in payload:
            continue
        value = compact_review_text(payload.get(payload_key))
        if not value:
            raise ValueError(f"{label}不能为空")
        if len(value) > PROMPT_CONFIG_MAX_LENGTH:
            raise ValueError(f"{label}内容过长")
        updates[storage_key] = value or default_value

    now = datetime.now()
    operator_id = operator.get("id")
    operator_name = (
        operator.get("user_name") or operator.get("username") or ""
    )
    connection = connect_db()
    try:
        with connection.cursor() as cursor:
            for config_key, value in updates.items():
                cursor.execute(
                    """
                    INSERT INTO erp_ai_prompt_config
                        (config_key, config_value, updated_by_id,
                         updated_by_name, created_at, updated_at)
                    VALUES (%s, %s, %s, %s, %s, %s)
                    ON DUPLICATE KEY UPDATE
                        config_value=VALUES(config_value),
                        updated_by_id=VALUES(updated_by_id),
                        updated_by_name=VALUES(updated_by_name),
                        updated_at=VALUES(updated_at)
                    """,
                    (
                        config_key,
                        value,
                        operator_id,
                        operator_name,
                        now,
                        now,
                    ),
                )
            if audit_callback:
                audit_callback(cursor)
        connection.commit()
    except Exception:
        connection.rollback()
        raise
    finally:
        connection.close()
    if get_ai_model_config_storage_key("review") in updates:
        with AI_BALANCE_CACHE_LOCK:
            AI_BALANCE_CACHE["value"] = None
            AI_BALANCE_CACHE["expires_at"] = 0.0
    return get_ai_review_config_payload()


def get_stored_mihomo_subscription() -> dict:
    connection = connect_db()
    try:
        with connection.cursor() as cursor:
            cursor.execute(
                """
                SELECT config_value, updated_by_name, updated_at
                FROM erp_ai_prompt_config
                WHERE config_key=%s
                LIMIT 1
                """,
                (MIHOMO_SUBSCRIPTION_CONFIG_KEY,),
            )
            row = cursor.fetchone() or {}
    finally:
        connection.close()
    updated_at = row.get("updated_at")
    return {
        "url": str(row.get("config_value") or "").strip(),
        "updated_by": row.get("updated_by_name") or "",
        "updated_at": (
            updated_at.strftime("%Y-%m-%d %H:%M:%S")
            if isinstance(updated_at, datetime)
            else str(updated_at or "")
        ),
    }


def get_proxy_config_payload() -> dict:
    stored = get_stored_mihomo_subscription()
    state = get_mihomo_proxy_state()
    return {
        "configured": bool(stored["url"]),
        "subscription_host": subscription_url_hint(stored["url"]),
        "updated_by": stored["updated_by"],
        "updated_at": stored["updated_at"],
        "running": bool(state.get("running")),
        "version": state.get("version") or "",
        "groups": state.get("groups") or [],
        "nodes": state.get("nodes") or [],
        "error": state.get("error") or "",
    }


def save_proxy_config(
    subscription_url,
    operator: dict,
    audit_callback=None,
) -> dict:
    submitted = str(subscription_url or "").strip()
    stored = get_stored_mihomo_subscription()
    effective_url = submitted or stored["url"]
    if not effective_url:
        raise ValueError("请填写 Clash/Mihomo 订阅地址")
    effective_url = validate_subscription_url(effective_url)
    apply_mihomo_subscription(effective_url)

    now = datetime.now()
    operator_id = operator.get("id")
    operator_name = (
        operator.get("user_name") or operator.get("username") or ""
    )
    connection = connect_db()
    try:
        with connection.cursor() as cursor:
            cursor.execute(
                """
                INSERT INTO erp_ai_prompt_config
                    (config_key, config_value, updated_by_id,
                     updated_by_name, created_at, updated_at)
                VALUES (%s, %s, %s, %s, %s, %s)
                ON DUPLICATE KEY UPDATE
                    config_value=VALUES(config_value),
                    updated_by_id=VALUES(updated_by_id),
                    updated_by_name=VALUES(updated_by_name),
                    updated_at=VALUES(updated_at)
                """,
                (
                    MIHOMO_SUBSCRIPTION_CONFIG_KEY,
                    effective_url,
                    operator_id,
                    operator_name,
                    now,
                    now,
                ),
            )
            if audit_callback:
                audit_callback(cursor)
        connection.commit()
    except Exception:
        connection.rollback()
        raise
    finally:
        connection.close()
    return get_proxy_config_payload()


def save_prompt_config_values(
    payload: dict,
    operator: dict,
    audit_callback=None,
    scope="generate",
) -> dict:
    scope = normalize_ai_model_config_scope(scope)
    model_storage_key = get_ai_model_config_storage_key(scope)
    updates = {}
    for config_key, label in PROMPT_CONFIG_LABELS.items():
        if config_key not in payload:
            raise ImportValidationError(f"缺少{label}配置")
        value = normalize_prompt_config_text(payload.get(config_key))
        if len(value) > PROMPT_CONFIG_MAX_LENGTH:
            raise ImportValidationError(f"{label}内容过长")
        updates[config_key] = value

    if "listing_prompt_schema" in payload:
        schema = validate_prompt_schema(payload.get("listing_prompt_schema"))
        serialized_schema = json.dumps(schema, ensure_ascii=False)
        if len(serialized_schema) > PROMPT_SCHEMA_MAX_LENGTH:
            raise ImportValidationError("Prompt 编排内容过长")
        updates["listing_prompt_schema"] = serialized_schema

    if AI_MODEL_CONFIG_KEY in payload:
        model_config = normalize_ai_model_config(
            payload.get(AI_MODEL_CONFIG_KEY),
            scope,
            strict_base_url=True,
        )
        updates[model_storage_key] = json.dumps(
            model_config,
            ensure_ascii=False,
        )

    now = datetime.now()
    operator_id = operator.get("id")
    operator_name = operator.get("user_name") or operator.get("username") or ""
    connection = connect_db()
    try:
        with connection.cursor() as cursor:
            for config_key, value in updates.items():
                cursor.execute(
                    """
                    INSERT INTO erp_ai_prompt_config
                        (config_key, config_value, updated_by_id, updated_by_name,
                         created_at, updated_at)
                    VALUES (%s, %s, %s, %s, %s, %s)
                    ON DUPLICATE KEY UPDATE
                        config_value=VALUES(config_value),
                        updated_by_id=VALUES(updated_by_id),
                        updated_by_name=VALUES(updated_by_name),
                        updated_at=VALUES(updated_at)
                    """,
                    (config_key, value, operator_id, operator_name, now, now),
                )
            if audit_callback:
                audit_callback(cursor)
        connection.commit()
    except Exception:
        connection.rollback()
        raise
    finally:
        connection.close()
    if model_storage_key in updates:
        with AI_BALANCE_CACHE_LOCK:
            AI_BALANCE_CACHE["value"] = None
            AI_BALANCE_CACHE["expires_at"] = 0.0
    return get_prompt_config_snapshot(scope)


def ensure_column(cursor, table_name: str, column_name: str, definition: str) -> None:
    cursor.execute(
        """
        SELECT COUNT(*) AS total
        FROM information_schema.columns
        WHERE table_schema = DATABASE()
          AND table_name = %s
          AND column_name = %s
        """,
        (table_name, column_name),
    )
    row = cursor.fetchone()
    if not row or not row.get("total"):
        cursor.execute(f"ALTER TABLE `{table_name}` ADD COLUMN `{column_name}` {definition}")


def normalize_cell(value):
    return normalize_cell_value(value)


def to_decimal(value: str):
    return to_decimal_value(value)


def to_int(value: str):
    return to_int_value(value)


def is_valid_asin(value: str) -> bool:
    return is_valid_asin_value(value)


def normalize_asin_value(value) -> str:
    return normalize_asin_value_impl(value, is_valid_asin)


def query_int(query: dict, key: str, default: int, minimum: int, maximum: int) -> int:
    try:
        value = int(query.get(key, [default])[0])
    except (TypeError, ValueError):
        raise ImportValidationError(f"{key} 必须是整数", 400)
    return min(max(value, minimum), maximum)


def parse_multipart(content_type: str, body: bytes):
    match = re.search(r"boundary=(?:\"([^\"]+)\"|([^;]+))", content_type or "", re.I)
    if not match:
        raise ValueError("上传请求缺少 multipart boundary")
    boundary = (match.group(1) or match.group(2)).strip().encode("utf-8")
    delimiter = b"--" + boundary
    for part in body.split(delimiter):
        if part in (b"", b"--", b"--\r\n"):
            continue
        if part.startswith(b"\r\n"):
            part = part[2:]
        if part.endswith(b"\r\n"):
            part = part[:-2]
        header_block, separator, data = part.partition(b"\r\n\r\n")
        if not separator:
            continue
        headers: dict[str, str] = {}
        for line in header_block.decode("utf-8", errors="replace").split("\r\n"):
            if ":" in line:
                key, value = line.split(":", 1)
                headers[key.strip().lower()] = value.strip()
        disposition = headers.get("content-disposition", "")
        name_match = re.search(r'name="([^"]*)"', disposition)
        file_match = re.search(r'filename="([^"]*)"', disposition)
        if name_match and name_match.group(1) == "file" and file_match:
            return file_match.group(1), data
    raise ValueError("未收到上传文件")


def read_json_body(handler, message: str, max_bytes: int = MAX_JSON_BODY_SIZE):
    try:
        content_length = int(handler.headers.get("Content-Length", "0"))
    except (TypeError, ValueError):
        raise ImportValidationError("Content-Length 格式错误")
    if content_length <= 0:
        raise ImportValidationError(message)
    if content_length > max_bytes:
        raise ImportValidationError("请求体过大", 413)
    try:
        payload = json.loads(handler.rfile.read(content_length).decode("utf-8"))
    except (UnicodeDecodeError, json.JSONDecodeError):
        raise ImportValidationError("请求 JSON 格式错误")
    if not isinstance(payload, dict):
        raise ImportValidationError("请求格式错误")
    return payload


def api_error(message: str, status: int = 400):
    return {"detail": message, "status": status}


class ImportValidationError(Exception):
    def __init__(self, message: str, status: int = 400):
        super().__init__(message)
        self.message = message
        self.status = status


def verify_token(handler) -> dict:
    header = handler.headers.get("Authorization", "")
    if not header.lower().startswith("bearer "):
        raise ImportValidationError("登录已过期，请重新登录", 401)
    token = header[7:].strip()
    cache_key = hashlib.sha256(token.encode("utf-8")).hexdigest()
    now = time.monotonic()
    with AUTH_VERIFY_CACHE_LOCK:
        cached = AUTH_VERIFY_CACHE.get(cache_key)
        if cached and cached[0] > now:
            return dict(cached[1])
        if cached:
            AUTH_VERIFY_CACHE.pop(cache_key, None)
    request = urllib_request.Request(
        DJANGO_API_BASE + "/auth/me/",
        headers={"Authorization": header},
    )
    try:
        with urllib_request.urlopen(request, timeout=5) as response:
            account = json.loads(response.read().decode("utf-8"))
        with AUTH_VERIFY_CACHE_LOCK:
            AUTH_VERIFY_CACHE[cache_key] = (
                now + AUTH_VERIFY_CACHE_SECONDS,
                dict(account),
            )
        return account
    except urllib_error.HTTPError as exc:
        if exc.code in (401, 403):
            with AUTH_VERIFY_CACHE_LOCK:
                AUTH_VERIFY_CACHE.pop(cache_key, None)
            raise ImportValidationError("登录已过期，请重新登录", 401)
        raise ImportValidationError("无法验证登录状态，请稍后重试", 502)
    except Exception:
        raise ImportValidationError("无法连接主服务，请稍后重试", 502)


def has_permission(account: dict, permission: str) -> bool:
    return bool(account.get("is_super_admin")) or permission in set(
        account.get("permission_codes") or []
    )


def validate_online_view_permissions(
    path: str,
    account: dict,
    component: str = "",
) -> None:
    if component:
        permission = ONLINE_COMPONENT_VIEW_PERMISSIONS.get(component)
        if permission and not has_permission(account, permission):
            raise ImportValidationError(
                "当前账号没有查看该在线表组件的权限",
                403,
            )
    if (
        path in SAMPLE_DETAIL_API_PATHS
        and not has_permission(account, "online.field.sample")
    ):
        raise ImportValidationError("当前账号没有查看竞品样本的权限", 403)


def require_permissions(handler, *permissions: str) -> dict:
    account = verify_token(handler)
    if account.get("must_change_password"):
        raise ImportValidationError("请先修改登录密码", 403)
    missing = [
        permission
        for permission in permissions
        if not has_permission(account, permission)
    ]
    if missing:
        record_online_audit(
            handler,
            account,
            "permission_denied",
            "online_api",
            detail=",".join(missing),
            success=False,
        )
        raise ImportValidationError("当前账号没有执行此操作的权限", 403)
    return account


def require_permission(handler, permission: str) -> dict:
    return require_permissions(handler, permission)


def require_component_permission(
    handler,
    component: str,
    action: str = "",
) -> dict:
    view_permission = ONLINE_COMPONENT_VIEW_PERMISSIONS.get(component)
    if not view_permission:
        raise ImportValidationError("在线表组件权限配置错误", 500)
    permissions = ["online.view", view_permission]
    if action:
        permissions.append(action)
    return require_permissions(handler, *permissions)


def require_any_component_view(handler) -> dict:
    account = verify_token(handler)
    if account.get("must_change_password"):
        raise ImportValidationError("请先修改登录密码", 403)
    allowed = has_permission(account, "online.view") and any(
        has_permission(account, permission)
        for permission in ONLINE_COMPONENT_VIEW_PERMISSION_CODES
    )
    if not allowed:
        record_online_audit(
            handler,
            account,
            "permission_denied",
            "online_api",
            detail="online component view",
            success=False,
        )
        raise ImportValidationError("当前账号没有查看该在线表组件的权限", 403)
    return account


def online_client_ip(handler) -> str | None:
    candidates = [
        handler.headers.get("X-Real-IP", "") if handler else "",
        (
            handler.client_address[0]
            if handler and handler.client_address
            else ""
        ),
    ]
    for value in candidates:
        try:
            return str(ipaddress.ip_address(str(value).strip()))
        except ValueError:
            continue
    return None


def enqueue_online_audit(
    cursor,
    handler,
    account: dict | None,
    action: str,
    resource_type: str,
    resource_id=None,
    detail: str = "",
    success: bool = True,
) -> str:
    now = datetime.now()
    event_id = uuid.uuid4().hex
    cursor.execute(
        """
        INSERT INTO erp_audit_outbox
            (event_id, actor_id, actor_username, action, resource_type,
             resource_id, `before`, `after`, detail, success,
             ip_address, request_id, attempts, last_error, created_at)
        VALUES (%s, %s, %s, %s, %s, %s, '{}', '{}', %s, %s, %s, %s, 0, '', %s)
        """,
        (
            event_id,
            account.get("id") if account else None,
            account.get("username", "") if account else "",
            action,
            resource_type,
            str(resource_id or ""),
            detail[:1000],
            bool(success),
            online_client_ip(handler),
            (
                handler.headers.get("X-Request-ID", "")[:64]
                if handler
                else ""
            ),
            now,
        ),
    )
    return event_id


def record_online_audit(
    handler,
    account: dict | None,
    action: str,
    resource_type: str,
    resource_id=None,
    detail: str = "",
    success: bool = True,
) -> None:
    connection = connect_db()
    try:
        with connection.cursor() as cursor:
            enqueue_online_audit(
                cursor,
                handler,
                account,
                action,
                resource_type,
                resource_id,
                detail,
                success,
            )
        connection.commit()
    except Exception:
        connection.rollback()
        traceback.print_exc()
    finally:
        connection.close()


def translation_cache_key(text: str) -> str:
    value = f"{FREE_TRANSLATE_TARGET}\0{text}"
    return hashlib.sha256(value.encode("utf-8")).hexdigest()


def call_free_translate_text(text: str) -> str:
    values = call_free_translate([text])
    return values[0] if values else ""


def call_free_translate(texts: list[str]) -> list[str]:
    if not texts:
        return []
    normalized = [str(text or "").strip() for text in texts]
    translator_options = {
        "transport": (
            FREE_TRANSLATE_TRANSPORT
            if FREE_TRANSLATE_TRANSPORT in {"auto", "curl", "httpx"}
            else "auto"
        ),
        "timeout": FREE_TRANSLATE_TIMEOUT,
        "raise_exception": True,
    }
    if FREE_TRANSLATE_PROXY_URL:
        translator_options["proxy"] = FREE_TRANSLATE_PROXY_URL
    try:
        with SyncTranslator(**translator_options) as translator:
            translated = translator.translate(
                normalized,
                dest=FREE_TRANSLATE_TARGET.lower(),
                src="auto",
            )
    except Exception as exc:
        raise ImportValidationError(
            "freetrans 翻译服务暂时不可用，请稍后重试",
            502,
        ) from exc
    if not isinstance(translated, list) or len(translated) != len(normalized):
        raise ImportValidationError("freetrans 翻译结果不完整", 502)
    results = []
    for item in translated:
        text = str(getattr(item, "text", item) or "").strip()
        if not text:
            raise ImportValidationError("freetrans 返回了空译文", 502)
        results.append(text)
    return results


def translate_sample_texts(handler, account: dict, texts) -> list[str]:
    if not isinstance(texts, list):
        raise ImportValidationError("texts 必须是字符串数组")
    if any(not isinstance(item, str) for item in texts):
        raise ImportValidationError("texts 只能包含字符串")
    if len(texts) > TRANSLATE_MAX_ITEMS:
        raise ImportValidationError(
            f"单次最多翻译 {TRANSLATE_MAX_ITEMS} 条文本"
        )
    normalized = [str(item or "").strip() for item in texts]
    if sum(len(item) for item in normalized) > TRANSLATE_MAX_CHARS:
        raise ImportValidationError(
            f"单次翻译不能超过 {TRANSLATE_MAX_CHARS} 个字符"
        )
    results = list(normalized)
    pending = [
        (index, text)
        for index, text in enumerate(normalized)
        if text and not re.search(r"[\u4e00-\u9fff]", text)
    ]
    if not pending:
        return results

    cache_keys = {
        index: translation_cache_key(text)
        for index, text in pending
    }
    cached = {}
    connection = connect_db()
    try:
        with connection.cursor() as cursor:
            key_values = list(cache_keys.values())
            placeholders = ", ".join(["%s"] * len(key_values))
            cursor.execute(
                f"""
                SELECT cache_key, translated_text
                FROM erp_translation_cache
                WHERE cache_key IN ({placeholders})
                """,
                key_values,
            )
            cached = {
                row["cache_key"]: row["translated_text"]
                for row in cursor.fetchall()
            }
    finally:
        connection.close()

    missing = []
    for index, text in pending:
        translation = cached.get(cache_keys[index])
        if translation:
            results[index] = translation
        else:
            missing.append((index, text))
    if not missing:
        return results

    translated_values = call_free_translate(
        [text for _index, text in missing]
    )
    now = datetime.now()
    connection = connect_db()
    try:
        with connection.cursor() as cursor:
            for (index, _text), translated in zip(missing, translated_values):
                results[index] = translated
                cursor.execute(
                    """
                    INSERT INTO erp_translation_cache
                        (cache_key, translated_text, created_at, last_used_at)
                    VALUES (%s, %s, %s, %s)
                    ON DUPLICATE KEY UPDATE
                        translated_text=VALUES(translated_text),
                        last_used_at=VALUES(last_used_at)
                    """,
                    (cache_keys[index], translated, now, now),
                )
            enqueue_online_audit(
                cursor,
                handler,
                account,
                "online_translate",
                "sample_translation",
                detail=(
                    f"items={len(normalized)};"
                    f"requested={len(missing)};"
                    f"cached={len(cached)}"
                ),
            )
        connection.commit()
    except Exception:
        connection.rollback()
        raise
    finally:
        connection.close()
    return results


def check_ai_quota(account: dict) -> None:
    if AI_MONTHLY_LIMIT_PER_ACCOUNT <= 0:
        return
    first_day = datetime.now().replace(
        day=1, hour=0, minute=0, second=0, microsecond=0
    )
    connection = connect_db()
    try:
        with connection.cursor() as cursor:
            cursor.execute(
                """
                SELECT
                    (
                        SELECT COUNT(*)
                        FROM erp_audit_outbox
                        WHERE actor_id=%s
                          AND action='online_ai_generate'
                          AND created_at>=%s
                    )
                    +
                    (
                        SELECT COUNT(*)
                        FROM erp_audit_log
                        WHERE actor_id=%s
                          AND action='online_ai_generate'
                          AND source_event_id IS NULL
                          AND created_at>=%s
                    ) AS total
                """,
                (account.get("id"), first_day, account.get("id"), first_day),
            )
            count = int(cursor.fetchone()["total"] or 0)
    finally:
        connection.close()
    if count >= AI_MONTHLY_LIMIT_PER_ACCOUNT:
        raise ImportValidationError(
            f"本月 AI 生成额度已用完（{AI_MONTHLY_LIMIT_PER_ACCOUNT} 次）",
            429,
        )


def get_ai_runtime_config(scope="generate") -> dict:
    scope = normalize_ai_model_config_scope(scope)
    config = normalize_ai_model_config(
        get_prompt_config_values(scope).get(AI_MODEL_CONFIG_KEY),
        scope,
    )
    provider = get_ai_provider(config["provider"])
    api_keys = list(config["api_keys"])
    if not api_keys and AI_API_KEY and scope == "generate":
        api_keys = [AI_API_KEY]
    return {
        **config,
        "provider_label": provider["label"],
        "api_base": config["base_url"],
        "api_keys": api_keys,
    }


def resolve_ai_balance_url(api_base: str = "") -> str:
    if AI_BALANCE_API_URL:
        return AI_BALANCE_API_URL
    from urllib.parse import urlparse

    parsed = urlparse(api_base or AI_API_BASE)
    if parsed.netloc.lower().endswith("deepseek.com"):
        return f"{parsed.scheme}://{parsed.netloc}/user/balance"
    return ""


def normalize_ai_balance_payload(payload: dict) -> dict:
    balances = payload.get("balance_infos")
    if not isinstance(balances, list):
        balances = []
    normalized_balances = []
    for item in balances:
        if not isinstance(item, dict):
            continue
        try:
            normalized_balances.append(
                {
                    "currency": text_value(item.get("currency")),
                    "total_balance": float(
                        Decimal(text_value(item.get("total_balance")) or "0")
                    ),
                    "granted_balance": float(
                        Decimal(
                            text_value(item.get("granted_balance")) or "0"
                        )
                    ),
                    "topped_up_balance": float(
                        Decimal(
                            text_value(item.get("topped_up_balance")) or "0"
                        )
                    ),
                }
            )
        except (InvalidOperation, TypeError, ValueError):
            continue
    selected = next(
        (item for item in normalized_balances if item["currency"] == "CNY"),
        normalized_balances[0] if normalized_balances else None,
    )
    total_balance = selected["total_balance"] if selected else 0.0
    available = bool(payload.get("is_available")) and total_balance > 0
    if not available:
        level = "unavailable"
        message = "AI Key 当前不可用或余额已经耗尽"
    elif total_balance <= AI_BALANCE_CRITICAL_THRESHOLD:
        level = "critical"
        message = (
            f"AI Key 余额仅剩 {selected['currency']} "
            f"{total_balance:.2f}，请立即充值"
        )
    elif total_balance <= AI_BALANCE_WARNING_THRESHOLD:
        level = "warning"
        message = (
            f"AI Key 余额仅剩 {selected['currency']} "
            f"{total_balance:.2f}，请及时充值"
        )
    else:
        level = "ok"
        message = ""
    return {
        "supported": True,
        "available": available,
        "level": level,
        "message": message,
        "balance": selected,
        "balances": normalized_balances,
        "warningThreshold": AI_BALANCE_WARNING_THRESHOLD,
        "criticalThreshold": AI_BALANCE_CRITICAL_THRESHOLD,
    }


def fetch_ai_provider_balance() -> dict:
    runtime_config = get_ai_runtime_config()
    endpoint = resolve_ai_balance_url(runtime_config["api_base"])
    checked_at = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
    if not endpoint:
        return {
            "supported": False,
            "available": True,
            "level": "unsupported",
            "message": "当前 AI 服务商不支持余额查询",
            "balance": None,
            "balances": [],
            "warningThreshold": AI_BALANCE_WARNING_THRESHOLD,
            "criticalThreshold": AI_BALANCE_CRITICAL_THRESHOLD,
            "checkedAt": checked_at,
        }
    api_keys = runtime_config["api_keys"]
    if not api_keys:
        return {
            "supported": True,
            "available": False,
            "level": "error",
            "message": "尚未在“模型选择”中配置 API Key",
            "balance": None,
            "balances": [],
            "warningThreshold": AI_BALANCE_WARNING_THRESHOLD,
            "criticalThreshold": AI_BALANCE_CRITICAL_THRESHOLD,
            "checkedAt": checked_at,
        }

    request = urllib_request.Request(
        endpoint,
        headers={
            "Authorization": f"Bearer {api_keys[0]}",
            "Accept": "application/json",
        },
    )
    opener = (
        urllib_request.build_opener(
            urllib_request.ProxyHandler(
                {"http": AI_PROXY_URL, "https": AI_PROXY_URL}
            )
        )
        if AI_PROXY_URL
        else urllib_request.build_opener()
    )
    try:
        with opener.open(
            request,
            timeout=min(AI_REQUEST_TIMEOUT, 20),
        ) as response:
            payload = json.loads(response.read().decode("utf-8"))
    except urllib_error.HTTPError as exc:
        return {
            "supported": True,
            "available": False,
            "level": "error",
            "message": f"查询 AI Key 余额失败（HTTP {exc.code}）",
            "balance": None,
            "balances": [],
            "warningThreshold": AI_BALANCE_WARNING_THRESHOLD,
            "criticalThreshold": AI_BALANCE_CRITICAL_THRESHOLD,
            "checkedAt": checked_at,
        }
    except (urllib_error.URLError, TimeoutError, ValueError) as exc:
        return {
            "supported": True,
            "available": True,
            "level": "error",
            "message": f"暂时无法查询 AI Key 余额：{exc}",
            "balance": None,
            "balances": [],
            "warningThreshold": AI_BALANCE_WARNING_THRESHOLD,
            "criticalThreshold": AI_BALANCE_CRITICAL_THRESHOLD,
            "checkedAt": checked_at,
        }
    result = normalize_ai_balance_payload(payload)
    result["checkedAt"] = checked_at
    return result


def get_ai_provider_balance(force: bool = False) -> dict:
    now_value = time.monotonic()
    with AI_BALANCE_CACHE_LOCK:
        cached = AI_BALANCE_CACHE.get("value")
        if (
            not force
            and cached
            and AI_BALANCE_CACHE.get("expires_at", 0) > now_value
        ):
            return {**cached, "fromCache": True}
        result = fetch_ai_provider_balance()
        AI_BALANCE_CACHE["value"] = result
        AI_BALANCE_CACHE["expires_at"] = (
            now_value + AI_BALANCE_CACHE_SECONDS
        )
        return {**result, "fromCache": False}


def ensure_ai_provider_available() -> dict:
    balance = get_ai_provider_balance()
    if balance.get("supported") and not balance.get("available"):
        raise ImportValidationError(
            balance.get("message") or "AI Key 当前不可用",
            503,
        )
    return balance


def can_manage_prompt_config(account: dict) -> bool:
    return has_permission(account, "prompt.manage")


def require_prompt_config_manager(handler) -> dict:
    return require_permission(handler, "prompt.manage")


def require_proxy_config_manager(handler) -> dict:
    return require_permission(handler, "proxy.manage")


def can_view_ai_listing_prompt(account: dict) -> bool:
    return has_permission(account, "online.field.prompt")


def column_index_from_string(letter: str) -> int:
    from openpyxl.utils import column_index_from_string as resolve_column

    return resolve_column(letter)


def read_workbook_config(workbook) -> dict:
    config = {"owners": {}, "stores": {}}
    if CONFIG_SHEET_NAME not in workbook.sheetnames:
        return config
    sheet = workbook[CONFIG_SHEET_NAME]
    for owner, department, group_name, store, country in sheet.iter_rows(
        min_row=2,
        max_row=1000,
        min_col=1,
        max_col=5,
        values_only=True,
    ):
        owner = normalize_cell(owner)
        department = normalize_cell(department)
        group_name = normalize_cell(group_name).removesuffix("组")
        if owner == "姓名" and department == "部门":
            continue
        if owner and department and group_name:
            config["owners"][owner] = {
                "department": department,
                "group_name": group_name,
            }

        store = normalize_cell(store)
        country = normalize_cell(country)
        if store and country:
            config["stores"][store] = {
                "country": country,
            }
    return config


def _workbook_option_values(
    sheet,
    column_index: int,
    *,
    start_row: int = 4,
    max_row: int = 1000,
) -> list[str]:
    values = []
    seen = set()
    for (value,) in sheet.iter_rows(
        min_row=start_row,
        max_row=max_row,
        min_col=column_index,
        max_col=column_index,
        values_only=True,
    ):
        normalized = normalize_cell(value)
        if normalized and normalized not in seen:
            seen.add(normalized)
            values.append(normalized)
    return values


def get_amazon_import_dropdown_options() -> dict:
    global IMPORT_DROPDOWN_OPTIONS_CACHE
    options = {
        "owners": [],
        "stores": [],
        "owner_departments": {},
        "owner_groups": {},
        "store_countries": {},
        "product_types": ["新品", "老品"],
        "switch_options": ["开", "关"],
        "source_countries": ["美国", "沙特", "阿联酋", "土耳其"],
        "sample_sources": ["样本ASIN处抓取", "直接提供样本数据"],
        "brands": ["Bolivia's", "X spring", "Arabest", "Joyzzz", "Aputue"],
    }
    template_path = AMAZON_IMPORT_TEMPLATE_PATH
    if not template_path.is_file():
        return options
    modified_at = template_path.stat().st_mtime
    with IMPORT_DROPDOWN_OPTIONS_CACHE_LOCK:
        cached = IMPORT_DROPDOWN_OPTIONS_CACHE
        if cached and cached[0] == modified_at:
            return cached[1]

    import openpyxl

    workbook = openpyxl.load_workbook(
        template_path,
        read_only=True,
        data_only=True,
        keep_vba=True,
    )
    try:
        if CONFIG_SHEET_NAME in workbook.sheetnames:
            config_sheet = workbook[CONFIG_SHEET_NAME]
            owners = []
            stores = []
            owner_departments = {}
            owner_groups = {}
            store_countries = {}
            seen_owners = set()
            seen_stores = set()
            for owner, department, group_name, store, country in (
                config_sheet.iter_rows(
                    min_row=4,
                    max_row=1000,
                    min_col=1,
                    max_col=5,
                    values_only=True,
                )
            ):
                owner = normalize_cell(owner)
                department = normalize_cell(department)
                group_name = normalize_cell(group_name).removesuffix("组")
                store = normalize_cell(store)
                country = normalize_cell(country)
                if owner:
                    if owner not in seen_owners:
                        seen_owners.add(owner)
                        owners.append(owner)
                    if department:
                        owner_departments[owner] = department
                    if group_name:
                        owner_groups[owner] = group_name
                if store:
                    if store not in seen_stores:
                        seen_stores.add(store)
                        stores.append(store)
                    if country:
                        store_countries[store] = country
            options.update(
                {
                    "owners": owners,
                    "stores": stores,
                    "owner_departments": owner_departments,
                    "owner_groups": owner_groups,
                    "store_countries": store_countries,
                }
            )

        if "下拉选项" in workbook.sheetnames:
            dropdown_sheet = workbook["下拉选项"]
            header_row = next(
                dropdown_sheet.iter_rows(
                    min_row=3,
                    max_row=3,
                    values_only=True,
                ),
                (),
            )
            header_columns = {
                normalize_cell(value): index
                for index, value in enumerate(header_row, start=1)
                if normalize_cell(value)
            }
            for option_key, header in (
                ("product_types", "新/老品"),
                ("switch_options", "开关"),
                ("source_countries", "原链接ASIN国家"),
                ("sample_sources", "样本来源"),
                ("brands", "品牌"),
            ):
                column_index = header_columns.get(header)
                if not column_index:
                    continue
                values = _workbook_option_values(
                    dropdown_sheet,
                    column_index,
                )
                if values:
                    options[option_key] = values
    finally:
        workbook.close()

    with IMPORT_DROPDOWN_OPTIONS_CACHE_LOCK:
        IMPORT_DROPDOWN_OPTIONS_CACHE = (modified_at, options)
    return options


def read_workbook_rows(file_bytes: bytes):
    import openpyxl

    if zipfile.is_zipfile(io.BytesIO(file_bytes)):
        with zipfile.ZipFile(io.BytesIO(file_bytes)) as archive:
            uncompressed_size = sum(item.file_size for item in archive.infolist())
        if uncompressed_size > MAX_UNCOMPRESSED_FILE_SIZE:
            raise ImportValidationError("文件解压后过大，已拒绝处理")

    workbook = openpyxl.load_workbook(
        io.BytesIO(file_bytes), data_only=True, read_only=True, keep_vba=False,
    )
    try:
        if SHEET_NAME not in workbook.sheetnames:
            raise ImportValidationError(f"文件中缺少“{SHEET_NAME}”工作表")
        config = read_workbook_config(workbook)
        sheet = workbook[SHEET_NAME]
        rows = []
        for row_number, cells in enumerate(
            sheet.iter_rows(
                min_row=DATA_START_ROW,
                max_col=column_index_from_string("BQ"),
                values_only=True,
            ),
            start=DATA_START_ROW,
        ):
            values = list(cells)
            if not any(normalize_cell(value) for value in values):
                continue
            rows.append((row_number, values))
            if len(rows) > MAX_IMPORT_ROWS:
                raise ImportValidationError(
                    f"单次导入不能超过 {MAX_IMPORT_ROWS} 行"
                )
        return rows, config
    finally:
        workbook.close()


def build_row(row_number: int, values: list, config: dict | None = None):
    config = config or {"owners": {}, "stores": {}}
    mapped = {}
    for letter, field, _label in DATA_COLUMNS:
        index = column_index_from_string(letter) - 1
        mapped[field] = normalize_cell(values[index] if index < len(values) else "")

    owner = mapped.get("owner_name", "")
    owner_config = config.get("owners", {}).get(owner)
    mapped["owner_config_found"] = bool(owner_config) if config.get("owners") else True
    if owner_config:
        mapped["department"] = owner_config["department"]
        mapped["group_name"] = owner_config["group_name"]

    store = mapped.get("store", "")
    store_config = config.get("stores", {}).get(store)
    mapped["store_config_found"] = bool(store_config) if config.get("stores") else True
    if store_config:
        mapped["country"] = store_config["country"]

    image_links = [
        normalize_cell(values[column_index_from_string(letter) - 1])
        for letter in IMAGE_COLUMNS
        if column_index_from_string(letter) - 1 < len(values)
    ]
    image_links = [item for item in image_links if item]
    manual_image_links = [
        normalize_cell(values[column_index_from_string(letter) - 1])
        for letter in MANUAL_IMAGE_COLUMNS
        if column_index_from_string(letter) - 1 < len(values)
    ]
    manual_image_links = [item for item in manual_image_links if item]

    sample_asins = []
    sample_asin_slots = []
    for sample_index, letter, marketplace in SAMPLE_ASIN_SLOTS:
        index = column_index_from_string(letter) - 1
        asin = normalize_cell(values[index] if index < len(values) else "")
        if not asin:
            continue
        slot = {
            "sample_index": sample_index,
            "asin": asin,
            "marketplace": marketplace,
        }
        sample_asins.append(slot)
        sample_asin_slots.append(slot)

    sample_points = [
        mapped.get(f"sample_point_{index}", "")
        for index in range(1, 6)
    ]
    sample_points = [item for item in sample_points if item]

    manual_listing_points = [
        mapped.get(f"manual_listing_point_{index}", "")
        for index in range(1, 6)
    ]
    manual_listing_points = [item for item in manual_listing_points if item]
    manual_listing_keywords = [
        item.strip()
        for item in mapped.get("manual_listing_keywords", "")
        .replace("\r\n", "\n")
        .replace("\r", "\n")
        .splitlines()
        if item.strip()
    ]
    manual_listing_data = None
    if (
        mapped.get("ai_listing") == "关"
        and mapped.get("upload_store") == "开"
    ):
        manual_listing_data = {
            "index": 1,
            "source_type": "manual",
            "title": mapped.get("manual_listing_title", ""),
            "bullets": manual_listing_points,
            "keywords": manual_listing_keywords,
        }

    raw_data = {}
    for letter, _field, label in DATA_COLUMNS:
        index = column_index_from_string(letter) - 1
        raw_data[label] = normalize_cell(values[index] if index < len(values) else "")
    for index, letter in enumerate(IMAGE_COLUMNS, start=1):
        raw_data[f"图片链接{index}"] = normalize_cell(
            values[column_index_from_string(letter) - 1]
            if column_index_from_string(letter) - 1 < len(values) else ""
        )
    for sample_index, _letter, _marketplace in SAMPLE_ASIN_SLOTS:
        raw_data[f"样本ASIN{sample_index}"] = mapped.get(
            f"sample_asin_{sample_index}",
            "",
        )
    for index in range(1, 6):
        raw_data[f"样本五点{index}"] = mapped.get(
            f"sample_point_{index}",
            "",
        )
    for index, letter in enumerate(MANUAL_IMAGE_COLUMNS, start=1):
        raw_data[f"手动上传图片链接{index}"] = normalize_cell(
            values[column_index_from_string(letter) - 1]
            if column_index_from_string(letter) - 1 < len(values) else ""
        )

    mapped["row_number"] = row_number
    mapped["image_links"] = image_links
    mapped["manual_image_links"] = manual_image_links
    mapped["manual_listing_data"] = manual_listing_data
    mapped["sample_asins"] = sample_asins
    mapped["sample_asin_slots"] = sample_asin_slots
    mapped["sample_points"] = sample_points
    mapped["raw_data"] = raw_data
    apply_field_exclusions(mapped, raw_data)
    return mapped


def excel_column_for_field(field: str) -> str:
    label = str(field or "").strip()
    exact_columns = {
        item[2]: item[0]
        for item in DATA_COLUMNS
    }
    if label in exact_columns:
        return exact_columns[label]

    fixed_ranges = {
        "图片链接": "BH-BP",
        "样本ASIN": "AR-AX",
        "样本数据": "AY-BE",
        "唯一键": "C/G",
        "原链接的ASIN": "BF",
        "原链接ASIN的国家": "BG",
        "发补货测试ASIN": "BQ",
    }
    if label in fixed_ranges:
        return fixed_ranges[label]

    sample_asin = re.fullmatch(r"样本(?:/竞品)?ASIN(\d+)", label)
    if sample_asin:
        index = int(sample_asin.group(1)) - 1
        if 0 <= index < len(SAMPLE_ASIN_COLUMNS):
            return SAMPLE_ASIN_COLUMNS[index]

    sample_point = re.fullmatch(r"样本五点(\d+)", label)
    if sample_point:
        index = int(sample_point.group(1)) - 1
        if 0 <= index < len(SAMPLE_DATA_POINT_COLUMNS):
            return SAMPLE_DATA_POINT_COLUMNS[index]
    return ""


def apply_field_exclusions(
    row: dict,
    raw_data: dict,
    *,
    template_mode: bool = True,
) -> None:
    field_labels = {
        field: label
        for _letter, field, label in DATA_COLUMNS
    }

    def clear_fields(fields):
        for field in fields:
            row[field] = ""
            label = field_labels.get(field)
            if label:
                raw_data[label] = ""
            if field == "original_asin":
                raw_data["原链接的ASIN"] = ""
            elif field == "original_country":
                raw_data["原链接ASIN的国家"] = ""
            elif field.startswith("image_"):
                index = field.removeprefix("image_")
                raw_data[f"图片链接{index}"] = ""
            elif field.startswith("sample_asin_"):
                index = field.removeprefix("sample_asin_")
                raw_data[f"样本ASIN{index}"] = ""

    ai_listing = row.get("ai_listing")
    upload_store = row.get("upload_store")
    restock_test = row.get("restock_test")
    product_type = row.get("product_type")
    source = row.get("sample_source")
    manual_listing_active = (
        ai_listing == "关" and upload_store == "开"
    )
    any_ad_open = any(
        row.get(field) == "开"
        for field in AD_SWITCH_FIELDS
    )

    row["manual_image_links"] = []
    row["sb_video"] = ""

    if not manual_listing_active:
        clear_fields(
            [field for field, _label in MANUAL_LISTING_REQUIRED_FIELDS]
        )
    manual_listing_points = [
        row.get(f"manual_listing_point_{index}", "")
        for index in range(1, 6)
    ]
    manual_listing_points = [
        item for item in manual_listing_points if item
    ]
    row["manual_listing_data"] = (
        {
            "index": 1,
            "source_type": "manual",
            "title": row.get("manual_listing_title", ""),
            "bullets": manual_listing_points,
            "keywords": [
                item.strip()
                for item in str(
                    row.get("manual_listing_keywords", "")
                ).replace("\r", "\n").splitlines()
                if item.strip()
            ],
        }
        if manual_listing_active
        else None
    )

    if ai_listing != "开":
        row["sample_source"] = ""
        raw_data["样本来源"] = ""
        row["sample_asins"] = []
        row["sample_asin_slots"] = []
        row["sample_points"] = []
        clear_fields(
            [
                *(f"sample_asin_{index}" for index in range(1, 8)),
                *(f"sample_point_{index}" for index in range(1, 6)),
                "sample_brand",
                "sample_title",
            ]
        )
    elif source == "样本ASIN处抓取":
        row["sample_brand"] = ""
        row["sample_title"] = ""
        row["sample_points"] = []
        clear_fields(
            [
                *(f"sample_point_{index}" for index in range(1, 6)),
                "sample_brand",
                "sample_title",
            ]
        )
    elif source == "直接提供样本数据":
        row["sample_asins"] = []
        row["sample_asin_slots"] = []
        clear_fields(
            [f"sample_asin_{index}" for index in range(1, 8)]
        )

    if template_mode:
        if ai_listing != "开":
            clear_fields(list(PRODUCT_ATTRIBUTE_FIELDS))
        if ai_listing != "开" and upload_store != "开":
            clear_fields(["english_keyword"])
        if not any_ad_open:
            clear_fields(["chinese_keyword"])
        if ai_listing != "开" and upload_store != "开":
            clear_fields(["brand"])
        if not (restock_test == "关" and any_ad_open):
            clear_fields(["restock_test_asin"])

    if upload_store != "开":
        clear_fields(
            [
                *(
                    field
                    for field, _label in UPLOAD_STORE_REQUIRED_FIELDS
                ),
                "original_asin",
                "original_country",
                *(f"image_{index}" for index in range(1, 10)),
            ]
        )
        row["image_links"] = []

    if product_type == "新品":
        clear_fields(["original_asin", "original_country"])
    elif product_type == "老品":
        clear_fields([f"image_{index}" for index in range(1, 10)])
        row["image_links"] = []

def validate_row(
    row: dict,
    allow_external_restock_data: bool = False,
    summary_mode: bool = False,
) -> list[tuple[str, str]]:
    for _letter, field, _label in DATA_COLUMNS:
        row.setdefault(field, "")
    for field in DERIVED_DATABASE_FIELDS:
        row.setdefault(field, "")
    row.setdefault("image_links", [])
    row.setdefault("manual_image_links", [])
    row.setdefault("sample_asins", [])
    row.setdefault("sample_asin_slots", [])
    row.setdefault("sample_points", [])
    row.setdefault("owner_config_found", True)
    row.setdefault("store_config_found", True)
    row.setdefault("upload_video", "关")

    errors: list[tuple[str, str]] = []

    def add(field: str, message: str):
        errors.append((field, message))

    ai_listing = row["ai_listing"]
    upload_store = row["upload_store"]
    restock_test = row["restock_test"]
    product_type = row["product_type"]
    source = row["sample_source"]
    manual_listing_active = (
        ai_listing == "关" and upload_store == "开"
    )
    any_ad_open = any(
        row.get(field) == "开"
        for field in AD_SWITCH_FIELDS
    )
    restock_data_active = restock_test == "关" and any_ad_open

    for field, label in REQUIRED_FIELDS:
        if not row[field]:
            add(label, f"{label}不能为空")

    if row["store"] and not row["store_config_found"]:
        add("店铺", "店铺未在「配置表」中配置")
    if row["owner_name"] and not row["owner_config_found"]:
        add("归属人", "归属人未在「配置表」中配置")
    if product_type and product_type not in {"新品", "老品"}:
        add("新/老品", "新/老品只能填写“新品”或“老品”")

    upload_video_open = normalize_cell(row.get("upload_video")) == "开"
    listing_requirements = {
        "chinese_keyword": any_ad_open,
        "english_keyword": (
            ai_listing == "开" or upload_store == "开" or upload_video_open
        ),
        "brand": (
            ai_listing == "开" or upload_store == "开" or upload_video_open
        ),
    }
    for field, label in LISTING_REQUIRED_FIELDS:
        if listing_requirements[field] and not row[field]:
            add(label, f"{label}不能为空")

    if upload_store == "开":
        for field, label in UPLOAD_STORE_REQUIRED_FIELDS:
            if not row[field]:
                add(label, f"上传店铺开启时，{label}不能为空")

    for _letter, field, label in SWITCH_COLUMNS:
        if field == "sb_video":
            continue
        value = row[field]
        if value and value not in SWITCH_VALUES:
            add(label, "流程开关只能选择“开”或“关”")
    if summary_mode:
        upload_video_value = normalize_cell(row.get("upload_video"))
        if upload_video_value and upload_video_value not in SWITCH_VALUES:
            add("上传视频", "上传视频开关只能选择“开”或“关”")
    if row["sb_video"] and not summary_mode:
        add("SB-视频", "SB-视频暂不允许填写")

    if ai_listing == "开":
        if not source:
            add("样本来源", "AI写listing开启时，样本来源不能为空")
        elif source not in ALLOWED_SAMPLE_SOURCES:
            add(
                "样本来源",
                "样本来源只能选择“样本ASIN处抓取”或“直接提供样本数据”",
            )
        if source == "样本ASIN处抓取":
            if not row["sample_asin_slots"]:
                add(
                    "样本ASIN",
                    "样本来源为ASIN抓取时，至少填写1个样本ASIN",
                )
            if not summary_mode and any(
                row.get(field)
                for field in [
                    "sample_brand",
                    "sample_title",
                    *(
                        f"sample_point_{index}"
                        for index in range(1, 6)
                    ),
                ]
            ):
                add(
                    "样本数据",
                    "样本来源为ASIN抓取时，样本品牌、标题和五点必须留空",
                )
        elif source == "直接提供样本数据":
            if not summary_mode and row["sample_asin_slots"]:
                add("样本ASIN", "直接提供样本数据时，样本ASIN必须留空")
            for field, label in SAMPLE_CONTENT_REQUIRED_FIELDS:
                if not row.get(field):
                    add(label, f"{label}不能为空")
    elif source and not summary_mode:
        add("样本来源", "AI写listing关闭时，样本来源必须留空")

    if manual_listing_active:
        for field, label in MANUAL_LISTING_REQUIRED_FIELDS:
            if not row.get(field):
                add(label, f"{label}不能为空")
    elif not summary_mode and any(
        row.get(field)
        for field, _label in MANUAL_LISTING_REQUIRED_FIELDS
    ):
        add(
            "手动Listing数据",
            "只有AI写listing关闭且上传店铺开启时，才可填写Listing数据",
        )

    if upload_store == "开":
        if product_type == "老品":
            if not row["original_asin"]:
                add("原链接的ASIN", "老品必须填写原链接ASIN")
            if not row["original_country"]:
                add(
                    "原链接ASIN的国家",
                    "老品必须填写原链接ASIN国家",
                )
            if not summary_mode and row["image_links"]:
                add("图片链接", "老品不能填写新品图片链接")
        elif product_type == "新品":
            if not row["image_links"] or not row["image_links"][0]:
                add("图片链接1", "新品第1个图片链接为主图，不能为空")
            if (
                not summary_mode
                and (row["original_asin"] or row["original_country"])
            ):
                add("原链接", "新品不能填写原链接ASIN或国家")
    else:
        if (
            not summary_mode
            and (row["original_asin"] or row["original_country"])
        ):
            add(
                "原链接",
                "上传店铺关闭时，原链接ASIN和国家必须留空",
            )
        if not summary_mode and row["image_links"]:
            add("图片链接", "上传店铺关闭时，新品图片链接必须留空")

    if restock_data_active:
        if not row["restock_test_asin"]:
            add(
                "ASIN",
                "发补货测试关闭且任一广告开启时，ASIN不能为空",
            )
    elif not summary_mode and not allow_external_restock_data and any(
        row.get(field)
        for field in [
            "restock_test_asin",
            "restock_test_fnsku",
            "restock_test_storage_type",
        ]
    ):
        add(
            "ASIN",
            "ASIN、FNSKU、仓储类型只允许在发补货测试关闭且广告开启时填写",
        )

    validate_original_asin = (
        not summary_mode
        or (upload_store == "开" and product_type == "老品")
    )
    if (
        validate_original_asin
        and row["original_asin"]
        and not is_valid_asin(row["original_asin"])
    ):
        add("原链接的ASIN", "原链接ASIN应为10位且以B开头")
    validate_restock_asin = not summary_mode or restock_data_active
    if (
        validate_restock_asin
        and row["restock_test_asin"]
        and not is_valid_asin(row["restock_test_asin"])
    ):
        add("ASIN", "ASIN应为10位且以B开头")
    validate_sample_asins = (
        not summary_mode
        or (ai_listing == "开" and source == "样本ASIN处抓取")
    )
    if validate_sample_asins:
        for slot in row["sample_asin_slots"]:
            asin = slot["asin"]
            if not is_valid_asin(asin):
                add(
                    f"样本ASIN{slot['sample_index']}",
                    "ASIN应为10位且以B开头",
                )

    if row["group_name"] and row["group_name"] not in ALLOWED_GROUPS:
        add("组名", "组名必须从下拉选项中选择")
    if (
        row["store"]
        and row["store_config_found"]
        and row["store"] not in ALLOWED_STORES
    ):
        add("店铺", "店铺必须从下拉选项中选择")
    if row["country"] and row["country"] not in ALLOWED_COUNTRIES:
        add("国家", "国家只能填写沙特、阿联酋或土耳其")
    require_brand_check = (
        not summary_mode
        or ai_listing == "开"
        or upload_store == "开"
    )
    if (
        require_brand_check
        and row["brand"]
        and row["brand"] not in ALLOWED_BRANDS
    ):
        add("品牌", "品牌必须从下拉选项中选择")

    for field, label in NUMERIC_FIELDS.items():
        if row[field] and to_decimal(row[field]) is None:
            add(label, "必须填写数字")
    for field, label in INTEGER_FIELDS.items():
        if row[field] and to_int(row[field]) is None:
            add(label, "必须填写整数")

    for field, limit in TEXT_LIMITS.items():
        if len(row.get(field, "")) > limit:
            add(field, f"内容超过 {limit} 个字符")

    return errors


def product_insert_values(row: dict, batch_id: int, now: datetime):
    database_fields = ["date_time"] + [
        item[1] for item in DATA_COLUMNS
        if item[1] not in VIRTUAL_DATA_FIELDS
    ] + DERIVED_DATABASE_FIELDS
    values = []
    for field in database_fields:
        if field == "date_time":
            values.append(now.strftime("%Y-%m-%d"))
            continue
        value = row[field]
        if field in NUMERIC_FIELDS:
            values.append(to_decimal(value))
        elif field in INTEGER_FIELDS:
            values.append(to_int(value))
        else:
            values.append(value)
    manual_listing_data = row.get("manual_listing_data")
    if (
        manual_listing_data is None
        and row.get("ai_listing") == "关"
        and row.get("upload_store") == "开"
    ):
        manual_listing_data = {
            "index": 1,
            "source_type": "manual",
            "title": row.get("manual_listing_title", ""),
            "bullets": [
                row.get(f"manual_listing_point_{index}", "")
                for index in range(1, 6)
                if row.get(f"manual_listing_point_{index}", "")
            ],
            "keywords": [
                item.strip()
                for item in str(
                    row.get("manual_listing_keywords", "")
                ).replace("\r", "\n").splitlines()
                if item.strip()
            ],
        }
    values.extend([
        json.dumps(row["image_links"], ensure_ascii=False),
        json.dumps(row.get("manual_image_links", []), ensure_ascii=False),
        json.dumps(row["sample_asins"], ensure_ascii=False),
        json.dumps(manual_listing_data, ensure_ascii=False),
        json.dumps(manual_listing_data, ensure_ascii=False),
        json.dumps([], ensure_ascii=False),
        batch_id,
        row["row_number"],
        "可导入",
        json.dumps(row["raw_data"], ensure_ascii=False, default=str),
        now,
        now,
    ])
    return PRODUCT_FIELDS, values


def import_item_row_json(row: dict) -> str:
    detail = dict(row.get("raw_data") or {})
    for _letter, field, label in DATA_COLUMNS:
        detail[label] = row.get(field, "")
    return json.dumps(detail, ensure_ascii=False, default=str)


def make_content_hash(brand: str, title: str, bullets: list[str]) -> str:
    payload = json.dumps(
        {"brand": brand, "title": title, "bullets": bullets},
        ensure_ascii=False,
        sort_keys=True,
        separators=(",", ":"),
    )
    return hashlib.sha256(payload.encode("utf-8")).hexdigest()


def clear_rpa_claim_rows(
    cursor,
    table_name: str,
    where_sql: str,
    params: tuple = (),
) -> int:
    """后台重置或重新排队后，立即释放对应 RPA 领取记录。"""

    if table_name not in RPA_CLAIM_TABLE_NAMES:
        raise ValueError(f"不支持的 RPA claim 表: {table_name}")
    cursor.execute(
        """
        SELECT 1
        FROM information_schema.TABLES
        WHERE TABLE_SCHEMA=DATABASE()
          AND TABLE_NAME=%s
        LIMIT 1
        """,
        (table_name,),
    )
    if not cursor.fetchone():
        return 0
    cursor.execute(
        f"DELETE FROM {table_name} WHERE {where_sql}",
        params,
    )
    return int(cursor.rowcount or 0)


def ensure_listing_job(
    cursor,
    product_id: int,
    job_type: str,
    asin: str,
    marketplace: str,
    sample_listing_id: int | None,
    now: datetime,
    priority: int = 100,
    refresh_after_hours: int = 24,
) -> int:
    cursor.execute(
        """
        SELECT id, status, finished_at
        FROM erp_amazon_listing_job
        WHERE product_id=%s AND job_type=%s AND asin=%s AND marketplace=%s
        FOR UPDATE
        """,
        (product_id, job_type, asin, marketplace),
    )
    job = cursor.fetchone()
    if job:
        if job["status"] in {"pending", "running"}:
            if sample_listing_id:
                cursor.execute(
                    "UPDATE erp_amazon_listing_job SET sample_listing_id=%s, updated_at=%s WHERE id=%s",
                    (sample_listing_id, now, job["id"]),
                )
            return 0
        if (
            job["status"] == "success"
            and job["finished_at"]
            and now - job["finished_at"] < timedelta(hours=refresh_after_hours)
        ):
            return 0
        cursor.execute(
            """
            UPDATE erp_amazon_listing_job
            SET status='pending', scheduled_at=%s, attempts=0, last_error='',
                started_at=NULL, finished_at=NULL, result_json='{}',
                sample_listing_id=%s, updated_at=%s
            WHERE id=%s
            """,
            (now, sample_listing_id, now, job["id"]),
        )
        clear_rpa_claim_rows(
            cursor,
            "erp_amazon_rpa_capture_claim",
            "job_id=%s",
            (job["id"],),
        )
        return 1

    cursor.execute(
        """
        INSERT INTO erp_amazon_listing_job
            (product_id, job_type, asin, marketplace, sample_listing_id,
             status, priority, attempts, max_attempts, scheduled_at,
             result_json, created_at, updated_at)
        VALUES (%s, %s, %s, %s, %s, 'pending', %s, 0, 3, %s, '{}', %s, %s)
        """,
        (
            product_id, job_type, asin, marketplace, sample_listing_id,
            priority, now, now, now,
        ),
    )
    return 1


def cancel_stale_sample_jobs(cursor, product_id: int, active_keys: list[tuple[str, str]], now: datetime) -> None:
    if not active_keys:
        cursor.execute(
            """
            UPDATE erp_amazon_listing_job
            SET status='cancelled', finished_at=%s, updated_at=%s
            WHERE product_id=%s AND job_type='sample_content'
              AND status IN ('pending', 'running')
            """,
            (now, now, product_id),
        )
        clear_rpa_claim_rows(
            cursor,
            "erp_amazon_rpa_capture_claim",
            """
            job_id IN (
                SELECT id
                FROM erp_amazon_listing_job
                WHERE product_id=%s
                  AND job_type='sample_content'
                  AND status='cancelled'
            )
            """,
            (product_id,),
        )
        return
    placeholders = ", ".join(["(%s, %s)"] * len(active_keys))
    params = [now, now, product_id]
    for marketplace, asin in active_keys:
        params.extend([marketplace, asin])
    cursor.execute(
        f"""
        UPDATE erp_amazon_listing_job
        SET status='cancelled', finished_at=%s, updated_at=%s
        WHERE product_id=%s AND job_type='sample_content'
          AND status IN ('pending', 'running')
          AND (marketplace, asin) NOT IN ({placeholders})
        """,
        params,
    )
    clear_rpa_claim_rows(
        cursor,
        "erp_amazon_rpa_capture_claim",
        """
        job_id IN (
            SELECT id
            FROM erp_amazon_listing_job
            WHERE product_id=%s
              AND job_type='sample_content'
              AND status='cancelled'
        )
        """,
        (product_id,),
    )


def refresh_product_sample_stats(
    cursor,
    product_id: int,
    now: datetime,
    *,
    preserve_inactive_data: bool = False,
) -> None:
    cursor.execute(
        """
        SELECT COUNT(*) AS total,
               COALESCE(SUM(status IN ('success', 'partial')), 0) AS success_count
        FROM erp_amazon_sample_listing
        WHERE product_id=%s AND is_active=1
        """,
        (product_id,),
    )
    stats = cursor.fetchone()
    total = int(stats["total"] or 0)
    success_count = int(stats["success_count"] or 0)

    cursor.execute(
        """
        SELECT sample_index, source_type, capture_source, marketplace, asin,
               brand, title, bullets_json, status, error_message
        FROM erp_amazon_sample_listing
        WHERE product_id=%s AND is_active=1
        ORDER BY sample_index ASC, id ASC
        """,
        (product_id,),
    )
    sample_rows = cursor.fetchall()
    sample_asins = []
    sample_data = []
    for sample in sample_rows:
        try:
            points = json.loads(sample["bullets_json"] or "[]")
        except (TypeError, ValueError):
            points = []
        if not isinstance(points, list):
            points = []
        sample_data.append(
            {
                "sample_index": int(sample["sample_index"] or 0),
                "source_type": sample["source_type"],
                "capture_source": (
                    sample.get("capture_source")
                    or (
                        "worker"
                        if sample["source_type"] == "asin"
                        else sample["source_type"] or ""
                    )
                ),
                "asin": sample["asin"],
                "marketplace": sample["marketplace"],
                "brand": sample["brand"] or "",
                "title": sample["title"] or "",
                "points": points,
                "status": sample["status"],
                "error_message": sample["error_message"] or "",
            }
        )
        if sample["source_type"] == "asin":
            sample_asins.append(
                {
                    "sample_index": int(sample["sample_index"] or 0),
                    "asin": sample["asin"],
                    "marketplace": sample["marketplace"],
                }
            )
    active_sample_pairs = {
        (
            normalize_cell(sample.get("marketplace")).lower(),
            normalize_cell(sample.get("asin")).upper(),
        )
        for sample in sample_rows
        if sample.get("source_type") == "asin"
    }
    cursor.execute(
        """
        SELECT sample_asins_json
        FROM erp_amazon_product
        WHERE id=%s
        """,
        (product_id,),
    )
    product_sample = cursor.fetchone() or {}
    try:
        stored_sample_asins = json.loads(
            product_sample.get("sample_asins_json") or "[]"
        )
    except (TypeError, ValueError):
        stored_sample_asins = []
    preserved_sample_asins = []
    if isinstance(stored_sample_asins, list):
        for slot in stored_sample_asins:
            if not isinstance(slot, dict):
                continue
            try:
                sample_index = int(slot.get("sample_index") or 0)
            except (TypeError, ValueError):
                continue
            asin = normalize_cell(slot.get("asin")).upper()
            marketplace = normalize_cell(slot.get("marketplace")).lower()
            if not sample_index or not asin:
                continue
            if (marketplace, asin) not in active_sample_pairs:
                continue
            preserved_sample_asins.append(
                {
                    "sample_index": sample_index,
                    "asin": asin,
                    "marketplace": marketplace,
                }
            )
    if preserved_sample_asins:
        preserved_sample_asins.sort(
            key=lambda item: item["sample_index"]
        )
        sample_asins = preserved_sample_asins

    cursor.execute(
        """
        SELECT SUM(status='pending') AS pending_count,
               SUM(status='running') AS running_count
        FROM erp_amazon_listing_job
        WHERE product_id=%s AND job_type='sample_content'
          AND status IN ('pending', 'running')
        """,
        (product_id,),
    )
    job_stats = cursor.fetchone()
    pending_jobs = int(job_stats["pending_count"] or 0)
    running_jobs = int(job_stats["running_count"] or 0)

    if total == 0:
        status = "idle"
    elif running_jobs:
        status = "running"
    elif pending_jobs:
        status = "pending"
    elif success_count == total:
        status = "success"
    elif success_count > 0:
        status = "partial"
    else:
        status = "failed"

    cursor.execute(
        """
        SELECT error_message
        FROM erp_amazon_sample_listing
        WHERE product_id=%s AND is_active=1 AND error_message<>''
        ORDER BY id DESC LIMIT 1
        """,
        (product_id,),
    )
    error_row = cursor.fetchone()
    error_message = error_row["error_message"] if error_row else ""
    if preserve_inactive_data and not sample_data:
        cursor.execute(
            """
            SELECT sample_asins_json, sample_data_json
            FROM erp_amazon_product
            WHERE id=%s
            """,
            (product_id,),
        )
        preserved = cursor.fetchone() or {}
        try:
            preserved_asins = json.loads(
                preserved.get("sample_asins_json") or "[]"
            )
        except (TypeError, ValueError):
            preserved_asins = []
        try:
            preserved_data = json.loads(
                preserved.get("sample_data_json") or "[]"
            )
        except (TypeError, ValueError):
            preserved_data = []
        if not sample_asins and isinstance(preserved_asins, list):
            sample_asins = preserved_asins
        if not sample_data and isinstance(preserved_data, list):
            sample_data = preserved_data
    scraped_at = now if status in {"success", "partial", "failed"} else None
    cursor.execute(
        """
        UPDATE erp_amazon_product
        SET sample_total_count=%s, sample_success_count=%s,
            sample_scrape_status=%s, sample_scrape_error=%s,
            sample_scraped_at=COALESCE(%s, sample_scraped_at),
            sample_asins_json=%s, sample_data_json=%s,
            updated_at=updated_at
        WHERE id=%s
        """,
        (
            total,
            success_count,
            status,
            error_message[:500],
            scraped_at,
            json.dumps(sample_asins, ensure_ascii=False),
            json.dumps(sample_data, ensure_ascii=False),
            product_id,
        ),
    )


def upsert_sample_row(
    cursor,
    product_id: int,
    sample_index: int,
    marketplace: str,
    asin: str,
    now: datetime,
):
    cursor.execute(
        """
        SELECT *
        FROM erp_amazon_sample_listing
        WHERE product_id=%s AND source_type='asin' AND marketplace=%s AND asin=%s
        FOR UPDATE
        """,
        (product_id, marketplace, asin),
    )
    existing = cursor.fetchone()
    if existing:
        next_status = existing["status"]
        next_error = existing["error_message"]
        next_capture_source = existing.get("capture_source") or "worker"
        if existing["status"] not in {"success", "partial"}:
            next_status = "pending"
            next_error = ""
            next_capture_source = "worker"
        cursor.execute(
            """
            UPDATE erp_amazon_sample_listing
            SET sample_index=%s, is_active=1, status=%s,
                error_message=%s, capture_source=%s, updated_at=%s
            WHERE id=%s
            """,
            (
                sample_index,
                next_status,
                next_error,
                next_capture_source,
                now,
                existing["id"],
            ),
        )
        existing["sample_index"] = sample_index
        existing["is_active"] = 1
        existing["status"] = next_status
        existing["error_message"] = next_error
        existing["capture_source"] = next_capture_source
        return existing

    cursor.execute(
        """
        INSERT INTO erp_amazon_sample_listing
            (product_id, source_type, capture_source, sample_index, marketplace, asin,
             brand, title, bullets_json, status, is_active, error_message,
             content_hash, language_mismatch, captured_at, created_at, updated_at)
        VALUES (%s, 'asin', 'worker', %s, %s, %s, '', '', '[]', 'pending', 1, '',
                '', 0, NULL, %s, %s)
        """,
        (product_id, sample_index, marketplace, asin, now, now),
    )
    cursor.execute(
        """
        SELECT *
        FROM erp_amazon_sample_listing
        WHERE product_id=%s AND source_type='asin' AND marketplace=%s AND asin=%s
        """,
        (product_id, marketplace, asin),
    )
    return cursor.fetchone()


def upsert_manual_sample(cursor, product_id: int, row: dict, now: datetime) -> None:
    bullets = row["sample_points"]
    content_hash = make_content_hash(row["sample_brand"], row["sample_title"], bullets)
    cursor.execute(
        """
        SELECT id
        FROM erp_amazon_sample_listing
        WHERE product_id=%s AND source_type='manual' AND marketplace='manual' AND asin=''
        FOR UPDATE
        """,
        (product_id,),
    )
    existing = cursor.fetchone()
    if existing:
        cursor.execute(
            """
            UPDATE erp_amazon_sample_listing
            SET sample_index=0, brand=%s, title=%s, bullets_json=%s,
                status='success', is_active=1, error_message='',
                content_hash=%s, language_mismatch=0,
                capture_source='manual', captured_at=%s, updated_at=%s
            WHERE id=%s
            """,
            (
                row["sample_brand"], row["sample_title"],
                json.dumps(bullets, ensure_ascii=False), content_hash,
                now, now, existing["id"],
            ),
        )
        return
    cursor.execute(
        """
        INSERT INTO erp_amazon_sample_listing
            (product_id, source_type, capture_source, sample_index, marketplace, asin,
             brand, title, bullets_json, status, is_active, error_message,
             content_hash, language_mismatch, captured_at, created_at, updated_at)
        VALUES (%s, 'manual', 'manual', 0, 'manual', '', %s, %s, %s, 'success', 1, '',
                %s, 0, %s, %s, %s)
        """,
        (
            product_id, row["sample_brand"], row["sample_title"],
            json.dumps(bullets, ensure_ascii=False), content_hash,
            now, now, now,
        ),
    )


def sync_own_gallery_job(
    cursor,
    product_id: int,
    row: dict,
    existing,
    now: datetime,
    force_refresh: bool = False,
    preserve_inactive_data: bool = False,
) -> int:
    asin = row["original_asin"]
    marketplace = COUNTRY_MARKETPLACE.get(row["original_country"], "")
    if (
        row["product_type"] != "老品"
        or not is_valid_asin(asin)
        or not marketplace
        or (
            preserve_inactive_data
            and row.get("upload_store") != "开"
        )
    ):
        cursor.execute(
            """
            UPDATE erp_amazon_listing_job
            SET status='cancelled', finished_at=%s, updated_at=%s
            WHERE product_id=%s AND job_type='own_gallery'
              AND status IN ('pending', 'running')
            """,
            (now, now, product_id),
        )
        clear_rpa_claim_rows(
            cursor,
            "erp_amazon_rpa_capture_claim",
            """
            job_id IN (
                SELECT id
                FROM erp_amazon_listing_job
                WHERE product_id=%s
                  AND job_type='own_gallery'
                  AND status='cancelled'
            )
            """,
            (product_id,),
        )
        if not preserve_inactive_data:
            cursor.execute(
                """
                UPDATE erp_amazon_product
                SET image_scrape_status='idle', image_scrape_error='',
                    m3u8_url='', upload_video='关',
                    upload_video_result='未上传',
                    upload_video_file_name='',
                    upload_video_time=NULL
                WHERE id=%s
                """,
                (product_id,),
            )
        return 0

    same_source = bool(
        existing
        and existing["original_asin"] == asin
        and existing["original_country"] == row["original_country"]
    )
    if (
        same_source
        and not force_refresh
        and existing["image_scrape_status"] == "success"
        and existing["image_scraped_at"]
        and now - existing["image_scraped_at"] < timedelta(hours=24)
    ):
        cursor.execute(
            """
            UPDATE erp_amazon_product
            SET image_scrape_status='success', image_scrape_error=''
            WHERE id=%s
            """,
            (product_id,),
        )
        return 0

    created = ensure_listing_job(
        cursor, product_id, "own_gallery", asin, marketplace,
        None, now, priority=80,
        refresh_after_hours=0 if force_refresh else 24,
    )
    cursor.execute(
        """
        SELECT status FROM erp_amazon_listing_job
        WHERE product_id=%s AND job_type='own_gallery' AND asin=%s AND marketplace=%s
        """,
        (product_id, asin, marketplace),
    )
    job = cursor.fetchone()
    job_status = job["status"] if job else "pending"
    product_status = "running" if job_status == "running" else "pending"
    cursor.execute(
        """
        UPDATE erp_amazon_product
        SET image_scrape_status=%s, image_scrape_error='',
            m3u8_url=IF(%s, m3u8_url, ''),
            upload_video='关',
            upload_video_result=IF(%s, upload_video_result, '未上传'),
            upload_video_file_name=IF(%s, upload_video_file_name, ''),
            upload_video_time=IF(%s, upload_video_time, NULL)
        WHERE id=%s
        """,
        (
            product_status,
            1 if same_source else 0,
            1 if same_source else 0,
            1 if same_source else 0,
            1 if same_source else 0,
            product_id,
        ),
    )
    return created


def sync_product_scrape_jobs(
    cursor,
    product_id: int,
    row: dict,
    existing,
    now: datetime,
    force_image_refresh: bool = False,
    preserve_inactive_data: bool = False,
) -> dict:
    jobs_created = 0
    has_manual_data = bool(
        row["sample_brand"] or row["sample_title"] or row["sample_points"]
    )

    if preserve_inactive_data and row.get("ai_listing") != "开":
        cancel_stale_sample_jobs(cursor, product_id, [], now)
    elif row["sample_source"] == "直接提供样本数据" and has_manual_data:
        cancel_stale_sample_jobs(cursor, product_id, [], now)
        cursor.execute(
            "UPDATE erp_amazon_sample_listing SET is_active=0, updated_at=%s WHERE product_id=%s AND is_active=1",
            (now, product_id),
        )
        upsert_manual_sample(cursor, product_id, row, now)
    elif (
        row["sample_source"] == "样本ASIN处抓取"
        and row["sample_asin_slots"]
        and row["ai_listing"] == "开"
    ):
        active_keys = [
            (slot["marketplace"], slot["asin"])
            for slot in row["sample_asin_slots"]
        ]
        cursor.execute(
            "UPDATE erp_amazon_sample_listing SET is_active=0, updated_at=%s WHERE product_id=%s AND is_active=1",
            (now, product_id),
        )
        cancel_stale_sample_jobs(cursor, product_id, active_keys, now)
        for slot in row["sample_asin_slots"]:
            sample_row = upsert_sample_row(
                cursor, product_id, slot["sample_index"],
                slot["marketplace"], slot["asin"], now,
            )
            if (
                sample_row["status"] in {"success", "partial"}
                and sample_row["captured_at"]
                and now - sample_row["captured_at"] < timedelta(hours=24)
            ):
                continue
            jobs_created += ensure_listing_job(
                cursor, product_id, "sample_content",
                slot["asin"], slot["marketplace"], sample_row["id"],
                now, priority=100 + slot["sample_index"],
                refresh_after_hours=0,
            )
    else:
        cancel_stale_sample_jobs(cursor, product_id, [], now)
        if not preserve_inactive_data:
            cursor.execute(
                "UPDATE erp_amazon_sample_listing SET is_active=0, updated_at=%s WHERE product_id=%s AND is_active=1",
                (now, product_id),
            )

    refresh_product_sample_stats(
        cursor,
        product_id,
        now,
        preserve_inactive_data=preserve_inactive_data,
    )
    jobs_created += sync_own_gallery_job(
        cursor,
        product_id,
        row,
        existing,
        now,
        force_refresh=force_image_refresh,
        preserve_inactive_data=preserve_inactive_data,
    )
    return {"jobs_created": jobs_created}


def ensure_sample_jobs_for_product(cursor, product_id: int, now: datetime) -> int:
    cursor.execute(
        """
        SELECT sample_source, sample_asins_json
        FROM erp_amazon_product
        WHERE id=%s
        FOR UPDATE
        """,
        (product_id,),
    )
    product = cursor.fetchone()
    if not product or product.get("sample_source") != "样本ASIN处抓取":
        return 0

    try:
        slots = json.loads(product.get("sample_asins_json") or "[]")
    except (TypeError, ValueError):
        slots = []
    normalized_slots = []
    if isinstance(slots, list):
        for slot in slots:
            if not isinstance(slot, dict):
                continue
            asin = normalize_cell(slot.get("asin")).upper()
            marketplace = normalize_cell(slot.get("marketplace")).lower()
            try:
                sample_index = int(slot.get("sample_index") or 0)
            except (TypeError, ValueError):
                continue
            if not asin or not marketplace or sample_index <= 0:
                continue
            normalized_slots.append(
                {
                    "asin": asin,
                    "marketplace": marketplace,
                    "sample_index": sample_index,
                }
            )

    active_keys = [
        (slot["marketplace"], slot["asin"]) for slot in normalized_slots
    ]
    cursor.execute(
        "UPDATE erp_amazon_sample_listing SET is_active=0, updated_at=%s WHERE product_id=%s AND is_active=1",
        (now, product_id),
    )
    cancel_stale_sample_jobs(cursor, product_id, active_keys, now)

    jobs_created = 0
    for slot in normalized_slots:
        sample_row = upsert_sample_row(
            cursor,
            product_id,
            slot["sample_index"],
            slot["marketplace"],
            slot["asin"],
            now,
        )
        if (
            sample_row["status"] in {"success", "partial"}
            and sample_row["captured_at"]
            and now - sample_row["captured_at"] < timedelta(hours=24)
        ):
            continue
        jobs_created += ensure_listing_job(
            cursor,
            product_id,
            "sample_content",
            slot["asin"],
            slot["marketplace"],
            sample_row["id"],
            now,
            priority=100 + slot["sample_index"],
            refresh_after_hours=0,
        )
    refresh_product_sample_stats(cursor, product_id, now)
    return jobs_created


def save_product_sample_source(
    product_id: int,
    payload: dict,
    audit_callback=None,
) -> dict:
    source = normalize_cell(payload.get("sample_source"))
    if source not in ALLOWED_SAMPLE_SOURCES:
        raise ImportValidationError(
            "样本来源只能选择“样本ASIN处抓取”或“直接提供样本数据”"
        )

    slots = []
    manual_brand = ""
    manual_title = ""
    manual_points = []
    if source == "样本ASIN处抓取":
        marketplace_by_index = {
            sample_index: marketplace
            for sample_index, _letter, marketplace in SAMPLE_ASIN_SLOTS
        }
        seen_indexes = set()
        raw_slots = payload.get("sample_asins")
        if not isinstance(raw_slots, list) or not raw_slots:
            raise ImportValidationError("请至少填写 1 个样本 ASIN")
        for item in raw_slots:
            if not isinstance(item, dict):
                raise ImportValidationError("样本 ASIN 格式错误")
            try:
                sample_index = int(item.get("sample_index") or 0)
            except (TypeError, ValueError):
                raise ImportValidationError("样本 ASIN 序号错误")
            marketplace = marketplace_by_index.get(sample_index)
            if not marketplace:
                raise ImportValidationError("样本 ASIN 序号超出允许范围")
            asin = normalize_cell(item.get("asin")).upper()
            if not is_valid_asin(asin):
                raise ImportValidationError(
                    f"样本 ASIN{sample_index} 应为10位且以B开头"
                )
            if sample_index in seen_indexes:
                raise ImportValidationError(f"样本 ASIN{sample_index} 重复填写")
            seen_indexes.add(sample_index)
            slots.append(
                {
                    "sample_index": sample_index,
                    "asin": asin,
                    "marketplace": marketplace,
                }
            )
        slots.sort(key=lambda item: item["sample_index"])
    else:
        manual_brand = normalize_cell(payload.get("sample_brand"))
        manual_title = normalize_cell(payload.get("sample_title"))
        raw_points = payload.get("sample_points")
        if raw_points is None:
            raw_points = []
        if not isinstance(raw_points, list):
            raise ImportValidationError("样本五点格式错误")
        manual_points = [
            normalize_cell(item) for item in raw_points if normalize_cell(item)
        ][:5]
        if not (manual_brand or manual_title or manual_points):
            raise ImportValidationError("请至少填写样本品牌、样本标题或样本五点")
        if len(manual_brand) > TEXT_LIMITS["sample_brand"]:
            raise ImportValidationError(
                f"样本品牌不能超过 {TEXT_LIMITS['sample_brand']} 个字符"
            )
        if len(manual_title) > TEXT_LIMITS["sample_title"]:
            raise ImportValidationError(
                f"样本标题不能超过 {TEXT_LIMITS['sample_title']} 个字符"
            )

    now = datetime.now()
    connection = connect_db()
    try:
        with connection.cursor() as cursor:
            cursor.execute(
                """
                SELECT id, import_status, ai_listing, upload_store
                FROM erp_amazon_product
                WHERE id=%s
                FOR UPDATE
                """,
                (product_id,),
            )
            product = cursor.fetchone()
            if not product:
                raise ImportValidationError("商品不存在或已被删除", 404)
            if product.get("import_status") != "可导入":
                raise ImportValidationError("商品导入校验未通过，不能修改样本来源")
            if (
                str(product.get("ai_listing") or "").strip() == "关"
                and str(product.get("upload_store") or "").strip() == "开"
            ):
                raise ImportValidationError(
                    "已选择手动上传Listing数据，不能修改样本来源"
                )

            cursor.execute(
                """
                UPDATE erp_amazon_listing_generation
                SET status='cancelled', finished_at=%s,
                    last_error=%s, updated_at=%s
                WHERE product_id=%s AND status<>'cancelled'
                """,
                (
                    now,
                    "样本来源已修改，原 AI Listing 任务已失效",
                    now,
                    product_id,
                ),
            )
            cursor.execute(
                """
                UPDATE erp_amazon_product
                SET sample_source=%s, sample_asins_json=%s,
                    sample_data_json='[]', ai_listing_candidates_json=NULL,
                    ai_listing_selected_json=NULL, ai_listing_selected_variant=NULL,
                    ai_listing_generated_at=NULL, upload_listing_json=NULL,
                    updated_at=%s
                WHERE id=%s
                """,
                (
                    source,
                    json.dumps(slots, ensure_ascii=False),
                    now,
                    product_id,
                ),
            )
            ai_listing_enabled = product.get("ai_listing") == "开"

            if source == "样本ASIN处抓取":
                if ai_listing_enabled:
                    ensure_sample_jobs_for_product(cursor, product_id, now)
                else:
                    cancel_stale_sample_jobs(cursor, product_id, [], now)
                    cursor.execute(
                        "UPDATE erp_amazon_sample_listing SET is_active=0, updated_at=%s WHERE product_id=%s AND is_active=1",
                        (now, product_id),
                    )
                    cursor.execute(
                        """
                        UPDATE erp_amazon_product
                        SET sample_scrape_status='idle', sample_scrape_error='',
                            sample_total_count=0, sample_success_count=0,
                            sample_scraped_at=NULL
                        WHERE id=%s
                        """,
                        (product_id,),
                    )
            else:
                cancel_stale_sample_jobs(cursor, product_id, [], now)
                cursor.execute(
                    "UPDATE erp_amazon_sample_listing SET is_active=0, updated_at=%s WHERE product_id=%s AND is_active=1",
                    (now, product_id),
                )
                upsert_manual_sample(
                    cursor,
                    product_id,
                    {
                        "sample_brand": manual_brand,
                        "sample_title": manual_title,
                        "sample_points": manual_points,
                    },
                    now,
                )
                refresh_product_sample_stats(cursor, product_id, now)
            if audit_callback:
                audit_callback(cursor)
        connection.commit()
    except Exception:
        connection.rollback()
        raise
    finally:
        connection.close()

    return {
        "id": product_id,
        "sample_source": source,
        "sample_asins": slots,
        "sample_scrape_status": (
            "pending"
            if source == "样本ASIN处抓取" and ai_listing_enabled
            else "idle"
            if source == "样本ASIN处抓取"
            else "success"
        ),
    }



def save_batch(
    file_name: str,
    rows: list,
    operator: dict,
    config: dict | None = None,
    audit_callback=None,
):
    connection = connect_db()
    now = datetime.now()
    batch_no = "IMP" + now.strftime("%Y%m%d%H%M%S") + uuid.uuid4().hex[:4].upper()
    operator_id = operator.get("id")
    operator_name = operator.get("user_name") or operator.get("username") or ""
    errors: list[dict] = []
    valid_rows: list[dict] = []
    prepared_rows: list[dict] = []
    row_outcomes: dict[int, str] = {}
    row_product_ids: dict[int, int] = {}
    seen_keys: set[tuple[str, str]] = set()

    try:
        with connection.cursor() as cursor:
            cursor.execute(
                """
                INSERT INTO erp_amazon_import_batch
                    (batch_no, file_name, total_rows, success_rows, failed_rows,
                     created_rows, updated_rows, operator_id, operator_name, created_at)
                VALUES (%s, %s, 0, 0, 0, 0, 0, %s, %s, %s)
                """,
                (batch_no, file_name, operator_id, operator_name, now),
            )
            batch_id = cursor.lastrowid

            for row_number, values in rows:
                row = build_row(row_number, values, config)
                row_errors = validate_row(row)
                key = (row["msku"], row["store"])
                if row["msku"] and row["store"] and key in seen_keys:
                    row_errors.append(("唯一键", "MSKU+店铺在文件内重复"))
                if row["msku"] and row["store"]:
                    seen_keys.add(key)
                prepared_rows.append({"row": row, "errors": row_errors})

                if row_errors:
                    for field, message in row_errors:
                        errors.append({
                            "row_number": row_number,
                            "msku": row["msku"],
                            "store": row["store"],
                            "column": excel_column_for_field(field),
                            "field": field,
                            "message": message,
                        })
                else:
                    valid_rows.append(row)

            if valid_rows:
                keys = [(row["msku"], row["store"]) for row in valid_rows]
                placeholders = ",".join(["(%s, %s)"] * len(keys))
                cursor.execute(
                    f"""
                    SELECT id, msku, store, product_type, original_asin,
                           original_country, image_links_json,
                           image_scrape_status, image_scraped_at, m3u8_url,
                           upload_video
                    FROM erp_amazon_product
                    WHERE (msku, store) IN ({placeholders})
                    FOR UPDATE
                    """,
                    [value for key in keys for value in key],
                )
                existing_map = {
                    (item["msku"], item["store"]): item
                    for item in cursor.fetchall()
                }
            else:
                existing_map = {}

            insert_fields, _ = product_insert_values(valid_rows[0], batch_id, now) if valid_rows else ([], [])
            jobs_created_total = 0
            if valid_rows:
                update_fields = [
                    field for field in insert_fields
                    if field not in {"msku", "store", "created_at"}
                ]
                placeholders = ", ".join(["%s"] * len(insert_fields))
                update_clause = "id=LAST_INSERT_ID(id), " + ", ".join(
                    f"{field}=VALUES({field})" for field in update_fields
                )
                field_list = ", ".join(insert_fields)
                sql = (
                    f"INSERT INTO erp_amazon_product ({field_list}) "
                    f"VALUES ({placeholders}) ON DUPLICATE KEY UPDATE {update_clause}"
                )
                for row in valid_rows:
                    key = (row["msku"], row["store"])
                    existing = existing_map.get(key)
                    if existing and row["product_type"] == "老品":
                        same_source = (
                            existing["original_asin"] == row["original_asin"]
                            and existing["original_country"] == row["original_country"]
                        )
                        if same_source:
                            try:
                                row["image_links"] = json.loads(
                                    existing["image_links_json"] or "[]"
                                )
                            except (TypeError, ValueError):
                                row["image_links"] = []
                        else:
                            row["image_links"] = []
                    _, values_to_insert = product_insert_values(row, batch_id, now)
                    cursor.execute(sql, values_to_insert)
                    product_id = cursor.lastrowid
                    if not product_id:
                        cursor.execute(
                            "SELECT id FROM erp_amazon_product WHERE msku=%s AND store=%s",
                            key,
                        )
                        product_id = cursor.fetchone()["id"]
                    sync_result = sync_product_scrape_jobs(
                        cursor, product_id, row, existing, now,
                    )
                    jobs_created_total += sync_result["jobs_created"]
                    sync_upload_video_switch(cursor, product_id, now)
                    row_outcomes[row["row_number"]] = (
                        "updated" if existing else "created"
                    )
                    row_product_ids[row["row_number"]] = product_id
                cursor.execute(
                    """
                    UPDATE erp_amazon_product
                    SET ai_listing_requested_by_id=%s,
                        ai_listing_requested_by_name=%s
                    WHERE batch_id=%s AND ai_listing='开'
                    """,
                    (operator_id, operator_name, batch_id),
                )

            error_now = datetime.now()
            for item in errors:
                cursor.execute(
                    """
                    INSERT INTO erp_amazon_import_error
                        (batch_id, excel_row, msku, store, field, message, created_at)
                    VALUES (%s, %s, %s, %s, %s, %s, %s)
                    """,
                    (
                        batch_id, item["row_number"], item["msku"], item["store"],
                        item["field"], item["message"][:500], error_now,
                    ),
                )

            for prepared in prepared_rows:
                row = prepared["row"]
                row_number = row["row_number"]
                outcome = (
                    "failed"
                    if prepared["errors"]
                    else row_outcomes.get(row_number, "")
                )
                if not outcome:
                    continue
                cursor.execute(
                    """
                    INSERT INTO erp_amazon_import_item
                        (batch_id, product_id, excel_row, outcome, msku,
                         store, row_json, created_at)
                    VALUES (%s, %s, %s, %s, %s, %s, %s, %s)
                    """,
                    (
                        batch_id,
                        row_product_ids.get(row_number),
                        row_number,
                        outcome,
                        row.get("msku", ""),
                        row.get("store", ""),
                        import_item_row_json(row),
                        error_now,
                    ),
                )

            created_rows = sum(
                1 for row in valid_rows
                if (row["msku"], row["store"]) not in existing_map
            )
            updated_rows = len(valid_rows) - created_rows
            success_rows = len(valid_rows)
            failed_rows = len(rows) - success_rows
            cursor.execute(
                """
                UPDATE erp_amazon_import_batch
                SET total_rows=%s, success_rows=%s, failed_rows=%s,
                    created_rows=%s, updated_rows=%s
                WHERE id=%s
                """,
                (len(rows), success_rows, failed_rows, created_rows, updated_rows, batch_id),
            )
            if audit_callback:
                audit_callback(cursor, batch_id)
        connection.commit()
        return {
            "id": batch_id,
            "batch_no": batch_no,
            "file_name": file_name,
            "total_rows": len(rows),
            "success_rows": success_rows,
            "failed_rows": failed_rows,
            "created_rows": created_rows,
            "updated_rows": updated_rows,
            "scrape_jobs_created": jobs_created_total,
            "operator_name": operator_name,
            "created_at": now.strftime("%Y-%m-%d %H:%M:%S"),
            "errors": errors[:MAX_ERRORS_IN_RESPONSE],
        }
    except Exception:
        connection.rollback()
        raise
    finally:
        connection.close()


def serialize_product(
    row: dict,
    include_prompt: bool = True,
    include_sample: bool = True,
    include_listing: bool = True,
    include_listing_candidates: bool = True,
    include_raw_data: bool = True,
):
    result = dict(row)
    try:
        selected_listing = json.loads(
            row.get("ai_listing_selected_json") or "null"
        )
    except (TypeError, ValueError):
        selected_listing = None
    try:
        sample_records = json.loads(row.get("sample_data_json") or "[]")
    except (TypeError, ValueError):
        sample_records = []
    try:
        imported_manual_listing = json.loads(
            row.get("manual_listing_json") or "null"
        )
    except (TypeError, ValueError):
        imported_manual_listing = None
    if not isinstance(imported_manual_listing, dict):
        imported_manual_listing = None
    try:
        unified_listing = json.loads(
            row.get("upload_listing_json") or "null"
        )
    except (TypeError, ValueError):
        unified_listing = None
    if not isinstance(unified_listing, dict):
        unified_listing = None
    sample_manual_listing = next(
        (
            sample
            for sample in sample_records
            if isinstance(sample, dict)
            and sample.get("source_type") == "manual"
            and (
                sample.get("brand")
                or sample.get("title")
                or sample.get("points")
            )
        ),
        None,
    )
    manual_listing = imported_manual_listing or sample_manual_listing
    canonical_listing = unified_listing
    field_pairs = [
        ("image_links_json", "image_links"),
        ("manual_image_links_json", "manual_image_links"),
        ("ad_open_keywords_json", "ad_open_keywords"),
    ]
    if include_raw_data:
        field_pairs.append(("raw_data_json", "raw_data"))
    else:
        result.pop("raw_data_json", None)
    if include_prompt:
        field_pairs.append(("ai_listing_prompt_json", "ai_listing_prompt"))
    else:
        result.pop("ai_listing_prompt_json", None)
    if include_sample:
        field_pairs.extend([
            ("sample_asins_json", "sample_asins"),
            ("sample_data_json", "sample_data"),
        ])
    else:
        result.pop("sample_asins_json", None)
        result.pop("sample_data_json", None)
    if include_listing:
        field_pairs.extend([
            ("ai_listing_selected_json", "ai_listing_selected"),
            ("manual_listing_json", "manual_listing_data"),
            ("ai_listing_review_json", "ai_listing_review"),
        ])
        result.pop("upload_listing_json", None)
        result["upload_listing"] = canonical_listing
        if include_listing_candidates:
            field_pairs.append(
                ("ai_listing_candidates_json", "ai_listing_candidates")
            )
        else:
            result.pop("ai_listing_candidates_json", None)
    else:
        result.pop("ai_listing_candidates_json", None)
        result.pop("ai_listing_selected_json", None)
        result.pop("manual_listing_json", None)
        result.pop("manual_listing_data", None)
        result.pop("upload_listing_json", None)
        result.pop("upload_listing", None)
        result.pop("ai_listing_review_json", None)
        result.pop("ai_listing_review_status", None)
        result.pop("ai_listing_review_updated_at", None)
    for source, target in field_pairs:
        raw = result.pop(source, None)
        try:
            result[target] = json.loads(raw) if raw else None
        except (TypeError, ValueError):
            result[target] = None
    if (
        isinstance(result.get("ai_listing_candidates"), list)
        and isinstance(result.get("ai_listing_selected"), dict)
    ):
        result["ai_listing_candidates"] = (
            apply_ai_listing_selection_to_candidates(
                result["ai_listing_candidates"],
                result["ai_listing_selected"],
            )
        )
    if (
        include_raw_data
        and not include_sample
        and isinstance(result.get("raw_data"), dict)
    ):
        result["raw_data"] = {
            key: value
            for key, value in result["raw_data"].items()
            if key not in {"样本来源", "样本品牌", "样本标题"}
            and not key.startswith(("样本ASIN", "样本五点"))
        }
    result["has_manual_sample"] = bool(manual_listing)
    result["has_listing_data"] = bool(
        canonical_listing
    )
    if include_listing and manual_listing:
        result["manual_listing_data"] = manual_listing
    for key, value in list(result.items()):
        if isinstance(value, Decimal):
            result[key] = float(value)
        elif isinstance(value, datetime):
            result[key] = value.strftime("%Y-%m-%d %H:%M:%S")
    return result


RPA_FEEDBACK_FILTER_LABELS = (
    "运行成功",
    "运行失败",
    "人工介入",
    "等待运行",
)
RPA_SUMMARY_FEEDBACK_TASK_ORDER = (
    "aiListing",
    "uploadStore",
    "restockTest",
    "spAutoPick",
    "spManualAsin",
    "spManualKeyword",
    "sdAsin",
    "sdAudience",
    "uploadVideo",
)
RPA_AD_FEEDBACK_TASK_ORDER = (
    "spAutoPick",
    "spManualAsin",
    "spManualKeyword",
    "sdAsin",
    "sdAudience",
)
RPA_AD_FEEDBACK_TASK_FIELDS = {
    "spAutoPick": ("sp_auto_pick", "sp_auto_pick_feedback"),
    "spManualAsin": ("sp_manual_asin", "sp_manual_asin_feedback"),
    "spManualKeyword": ("sp_manual_keyword", "sp_manual_keyword_feedback"),
    "sbVideo": ("sb_video", "sb_video_feedback"),
    "sdAsin": ("sd_asin", "sd_asin_feedback"),
    "sdAudience": ("sd_audience", "sd_audience_feedback"),
}
RPA_FEEDBACK_VALUE_PATTERN = re.compile(
    r"^(运行成功|运行失败|人工介入|等待运行)(?:\((\d+)/(\d+)\))?$"
)
RPA_SWITCH_FIELD_BY_TASK_KEY = {
    "aiListing": "ai_listing",
    "uploadStore": "upload_store",
    "restockTest": "restock_test",
    "uploadVideo": "upload_video",
    "spAutoPick": "sp_auto_pick",
    "spManualAsin": "sp_manual_asin",
    "spManualKeyword": "sp_manual_keyword",
    "sbVideo": "sb_video",
    "sdAsin": "sd_asin",
    "sdAudience": "sd_audience",
}
AD_OPEN_CAMPAIGN_TYPE_BY_TASK_KEY = {
    "spAutoPick": "SP-自动-捡",
    "spManualAsin": "SP-手动-捡-asin品类",
    "spManualKeyword": "SP-手动-捡-词-广泛+词组+精准",
    "sbVideo": "SB-视频",
    "sdAsin": "SD-转化量-内容-asin品类",
    "sdAudience": "SD-转化量-受众",
}
IMAGE_SCRAPE_FILTER_CODES = {
    "idle": "idle",
    "未开始": "idle",
    "未抓取": "idle",
    "pending": "pending",
    "等待中": "pending",
    "待抓取": "pending",
    "等待抓取": "pending",
    "running": "running",
    "进行中": "running",
    "抓取中": "running",
    "success": "success",
    "成功": "success",
    "抓取成功": "success",
    "partial": "partial",
    "部分成功": "partial",
    "failed": "failed",
    "失败": "failed",
    "抓取失败": "failed",
}


def _rpa_feedback_text_sql(column: str) -> str:
    return f"TRIM(COALESCE({column}, ''))"


def _rpa_feedback_lower_sql(column: str) -> str:
    return f"LOWER(TRIM(COALESCE({column}, '')))"


def _rpa_feedback_switch_sql(column: str) -> str:
    return f"COALESCE(TRIM({column}), '')='开'"


def _rpa_upload_result_conditions() -> tuple[str, str]:
    result = _rpa_feedback_text_sql("p.upload_result")
    lower = _rpa_feedback_lower_sql("p.upload_result")
    success = (
        f"({lower} IN ('已上传', '上传成功', 'success') "
        f"OR {result} LIKE '已上传%%' "
        f"OR {result} LIKE '上传成功%%' "
        f"OR {lower} LIKE 'success %%')"
    )
    failed = (
        f"({lower}='failed' OR {lower} LIKE 'failed %%' "
        f"OR {result} LIKE '%%失败%%')"
    )
    return success, failed


def _build_rpa_feedback_filter_specs() -> dict:
    text = _rpa_feedback_text_sql
    lower = _rpa_feedback_lower_sql
    switch = _rpa_feedback_switch_sql
    upload_success, upload_failed = _rpa_upload_result_conditions()

    ai_selected = (
        "(p.ai_listing_selected_json IS NOT NULL AND "
        "TRIM(COALESCE(p.ai_listing_selected_json, '')) "
        "NOT IN ('', 'null', '{}'))"
    )
    ai_candidates = (
        "(p.ai_listing_candidates_json IS NOT NULL AND "
        "TRIM(COALESCE(p.ai_listing_candidates_json, '')) "
        "NOT IN ('', 'null', '[]', '{}'))"
    )
    ai_on = switch("p.ai_listing")
    ai_task_status = lower("g.status")
    sample_failed = f"{lower('p.sample_scrape_status')}='failed'"
    ai_success_state = ai_selected
    ai_failed_state = (
        f"(NOT {ai_selected} AND NOT ({sample_failed}) "
        f"AND {ai_task_status}='failed')"
    )
    ai_manual_state = (
        f"(NOT {ai_selected} AND ({sample_failed} OR "
        f"(NOT ({ai_task_status}='failed') AND "
        f"({ai_task_status}='success' OR {ai_candidates}))))"
    )
    ai_waiting_state = (
        f"(NOT {ai_selected} AND NOT ({sample_failed}) "
        f"AND {ai_task_status} NOT IN ('failed', 'success') "
        f"AND NOT {ai_candidates})"
    )

    upload_on = switch("p.upload_store")
    has_listing_data = (
        "(p.upload_listing_json IS NOT NULL AND "
        "TRIM(COALESCE(p.upload_listing_json, '')) "
        "NOT IN ('', 'null', '{}', '[]'))"
    )
    upload_required_missing = "(" + " OR ".join(
        f"{text(column)}=''"
        for column in (
            "p.category_node",
            "p.brand",
            "p.price",
            "p.length_cm",
            "p.width_cm",
            "p.height_cm",
            "p.weight_g",
        )
    ) + ")"
    import_invalid = (
        "(TRIM(COALESCE(p.import_status, ''))<>'' "
        "AND TRIM(p.import_status)<>'可导入')"
    )
    upload_manual_state = (
        f"({import_invalid} OR NOT {has_listing_data} "
        f"OR {upload_required_missing})"
    )
    upload_waiting_state = (
        f"(NOT {upload_success} AND NOT {upload_failed} "
        f"AND NOT {upload_manual_state})"
    )
    upload_manual_state = (
        f"(NOT {upload_success} AND NOT {upload_failed} "
        f"AND {upload_manual_state})"
    )

    restock_on = switch("p.restock_test")
    restock_result = text("p.restock_test_result")
    restock_result_lower = lower("p.restock_test_result")
    restock_no_value = (
        f"({restock_result}='' OR "
        f"{restock_result_lower} IN ('null', 'idle') OR "
        f"{restock_result_lower} LIKE 'null %%' OR "
        f"{restock_result_lower} LIKE 'idle %%')"
    )
    restock_assigned = (
        f"({restock_result_lower}='assigned' OR "
        f"{restock_result_lower} LIKE 'assigned %%')"
    )
    restock_success = (
        f"({restock_result_lower} IN ('success', '成功', '测试成功') "
        f"OR {restock_result} LIKE '成功%%' "
        f"OR {restock_result} LIKE '测试成功%%' "
        f"OR {restock_result_lower} LIKE 'success %%')"
    )
    restock_failed = (
        f"(NOT {restock_no_value} AND NOT {restock_success} "
        f"AND NOT {restock_assigned})"
    )
    upload_time_missing = (
        "(p.upload_time IS NULL OR "
        "TRIM(COALESCE(p.upload_time, ''))='')"
    )
    restock_manual_state = (
        f"({import_invalid} OR "
        f"(COALESCE(TRIM(p.upload_store), '')='开' AND "
        f"{upload_success} AND {upload_time_missing}))"
    )

    valid_asin = (
        "(LENGTH(TRIM(COALESCE(p.restock_test_asin, '')))=10 "
        "AND UPPER(LEFT(TRIM(COALESCE(p.restock_test_asin, '')), 1))='B')"
    )
    upload_mode = (
        "(COALESCE(TRIM(p.ai_listing), '')='关' AND "
        "COALESCE(TRIM(p.upload_store), '')='开')"
    )
    ad_prereq_danger = (
        f"(NOT {valid_asin} AND ("
        f"({restock_on} AND {restock_failed}) OR "
        f"(NOT ({restock_on}) AND NOT {upload_mode})"
        f"))"
    )
    ad_required_missing = "(" + " OR ".join(
        f"{text(column)}=''"
        for column in (
            "p.date_time",
            "p.msku",
            "p.owner_name",
            "p.department",
            "p.group_name",
            "p.store",
            "p.country",
            "p.product_type",
            "p.chinese_keyword",
        )
    ) + ")"

    video_on = switch("p.upload_video")
    video_ready = (
        f"(TRIM(COALESCE(p.product_type, ''))='老品' "
        f"AND {text('p.m3u8_url')}<>'')"
    )
    video_brand = f"{text('p.brand')}<>''"
    video_english = f"{text('p.english_keyword')}<>''"
    video_result = text("p.upload_video_result")
    video_result_lower = lower("p.upload_video_result")
    video_success_result = (
        f"({video_result_lower} IN ('已上传', '上传成功', 'success') "
        f"OR {video_result} LIKE '已上传%%' "
        f"OR {video_result} LIKE '上传成功%%' "
        f"OR {video_result_lower} LIKE 'success %%')"
    )
    video_failed_result = (
        f"({video_result_lower}='failed' "
        f"OR {video_result_lower} LIKE 'failed %%' "
        f"OR {video_result} LIKE '%%失败%%')"
    )
    video_manual_state = (
        f"({video_ready} AND ({ad_prereq_danger} OR "
        f"({valid_asin} AND (NOT {video_brand} OR NOT {video_english}))))"
    )
    video_success_state = (
        f"({video_ready} AND {valid_asin} AND {video_brand} "
        f"AND {video_english} AND {video_success_result})"
    )
    video_failed_state = (
        f"({video_ready} AND {valid_asin} AND {video_brand} "
        f"AND {video_english} AND NOT {video_success_result} "
        f"AND {video_failed_result})"
    )

    specs = {
        "aiListing": {
            "switch": ai_on,
            "labels": {
                "运行成功": f"({ai_on} AND {ai_success_state})",
                "运行失败": f"({ai_on} AND {ai_failed_state})",
                "人工介入": f"({ai_on} AND {ai_manual_state})",
                "等待运行": f"({ai_on} AND {ai_waiting_state})",
            },
        },
        "uploadStore": {
            "switch": upload_on,
            "labels": {
                "运行成功": f"({upload_on} AND {upload_success})",
                "运行失败": (
                    f"({upload_on} AND NOT {upload_success} "
                    f"AND {upload_failed})"
                ),
                "人工介入": f"({upload_on} AND {upload_manual_state})",
                "等待运行": f"({upload_on} AND {upload_waiting_state})",
            },
        },
        "restockTest": {
            "switch": restock_on,
            "labels": {
                "运行成功": f"({restock_on} AND {restock_success})",
                "运行失败": f"({restock_on} AND {restock_failed})",
                "人工介入": (
                    f"({restock_on} AND {restock_no_value} "
                    f"AND {restock_manual_state})"
                ),
                "等待运行": (
                    f"({restock_on} AND ({restock_assigned} OR "
                    f"({restock_no_value} AND NOT {restock_manual_state})))"
                ),
            },
        },
    }
    for task_key, (switch_field, feedback_field) in (
        RPA_AD_FEEDBACK_TASK_FIELDS.items()
    ):
        ad_on = switch(f"p.{switch_field}")
        feedback = text(f"p.{feedback_field}")
        feedback_lower = lower(f"p.{feedback_field}")
        has_feedback = f"{feedback}<>''"
        ad_danger = (
            f"({feedback_lower}='failed' OR "
            f"{feedback} LIKE '%%失败%%' OR "
            f"{feedback} LIKE '%%错误%%')"
        )
        ad_warning = (
            f"({feedback_lower}='partial' OR "
            f"(NOT {ad_danger} AND ("
            f"{feedback} LIKE '%%运行中%%' OR "
            f"{feedback} LIKE '%%等待运行%%' OR "
            f"{feedback} LIKE '%%处理中%%')))"
        )
        ad_success = (
            f"({feedback_lower}='success' OR "
            f"(NOT {ad_danger} AND NOT {ad_warning} AND ("
            f"{feedback} LIKE '%%成功%%' OR "
            f"{feedback} LIKE '%%完成%%')))"
        )
        ad_waiting_with_feedback = (
            f"({has_feedback} AND NOT {ad_success} AND NOT {ad_danger})"
        )
        ad_manual_reason = (
            f"(NOT {has_feedback} AND ({ad_prereq_danger} "
            f"OR ({valid_asin} AND {ad_required_missing})))"
        )
        specs[task_key] = {
            "switch": ad_on,
            "labels": {
                "运行成功": f"({ad_on} AND {ad_success})",
                "运行失败": f"({ad_on} AND {ad_danger})",
                "人工介入": f"({ad_on} AND {ad_manual_reason})",
                "等待运行": (
                    f"({ad_on} AND NOT {ad_success} AND NOT {ad_danger} "
                    f"AND NOT {ad_manual_reason})"
                ),
            },
        }
    specs["uploadVideo"] = {
        "switch": video_on,
        "labels": {
            "运行成功": f"({video_on} AND {video_success_state})",
            "运行失败": f"({video_on} AND {video_failed_state})",
            "人工介入": f"({video_on} AND {video_manual_state})",
            "等待运行": (
                f"({video_on} AND NOT {video_success_state} "
                f"AND NOT {video_failed_state} "
                f"AND NOT {video_manual_state})"
            ),
        },
    }
    return specs


def _parse_rpa_feedback_filter_value(
    value: str,
    *,
    allow_disabled: bool = False,
) -> tuple[str, int | None, int | None]:
    normalized = str(value or "").strip()
    if allow_disabled and normalized == "未开启":
        return "未开启", None, None
    match = RPA_FEEDBACK_VALUE_PATTERN.fullmatch(normalized)
    if not match:
        raise ImportValidationError("反馈筛选值不支持")
    label = match.group(1)
    position = int(match.group(2)) if match.group(2) else None
    total = int(match.group(3)) if match.group(3) else None
    if position is not None and (
        total is None or total <= 0 or position <= 0 or position > total
    ):
        raise ImportValidationError("反馈筛选值不支持")
    return label, position, total


def _build_rpa_feedback_aggregate_clause(
    specs: dict,
    task_keys: tuple[str, ...],
    label: str,
    *,
    position: int | None = None,
    total: int | None = None,
) -> str:
    switches = [specs[key]["switch"] for key in task_keys]
    count_sql = "(" + " + ".join(
        f"(CASE WHEN {switch_sql} THEN 1 ELSE 0 END)"
        for switch_sql in switches
    ) + ")"
    if label == "未开启":
        return "(" + " AND ".join(
            f"NOT ({switch_sql})" for switch_sql in switches
        ) + ")"
    success_conditions = [
        specs[key]["labels"]["运行成功"] for key in task_keys
    ]
    if label == "运行成功":
        clauses = [f"({count_sql}>0)"]
        for switch_sql, success_sql in zip(switches, success_conditions):
            clauses.append(f"(NOT ({switch_sql}) OR {success_sql})")
        if total is not None:
            if position is not None and position != total:
                return "1=0"
            clauses.append(f"{count_sql}={int(total)}")
        return "(" + " AND ".join(clauses) + ")"

    candidate_clauses = []
    for index, task_key in enumerate(task_keys):
        label_sql = specs[task_key]["labels"].get(label)
        if not label_sql:
            continue
        parts = [label_sql]
        for earlier_index in range(index):
            earlier_key = task_keys[earlier_index]
            parts.append(
                f"(NOT ({specs[earlier_key]['switch']}) OR "
                f"{specs[earlier_key]['labels']['运行成功']})"
            )
        if position is not None:
            if index:
                before_count = "(" + " + ".join(
                    f"(CASE WHEN {specs[task_keys[earlier_index]]['switch']} "
                    "THEN 1 ELSE 0 END)"
                    for earlier_index in range(index)
                ) + ")"
            else:
                before_count = "0"
            parts.append(f"({before_count}={int(position) - 1})")
        candidate_clauses.append("(" + " AND ".join(parts) + ")")
    clause = (
        "(" + " OR ".join(candidate_clauses) + ")"
        if candidate_clauses
        else "1=0"
    )
    if total is not None:
        clause = f"({clause} AND {count_sql}={int(total)})"
    return clause


def _build_online_column_filter_clauses(
    query: dict,
) -> list[tuple[str, list]]:
    clauses: list[tuple[str, list]] = []

    def first_value(key: str) -> str:
        values = query.get(key) or [""]
        return str(values[0] or "").strip()

    text = _rpa_feedback_text_sql
    lower = _rpa_feedback_lower_sql
    switch = _rpa_feedback_switch_sql
    upload_success, _upload_failed = _rpa_upload_result_conditions()

    valid_asin = (
        "(LENGTH(TRIM(COALESCE(p.restock_test_asin, '')))=10 "
        "AND UPPER(LEFT(TRIM(COALESCE(p.restock_test_asin, '')), 1))='B')"
    )
    upload_mode = (
        "(COALESCE(TRIM(p.ai_listing), '')='关' AND "
        "COALESCE(TRIM(p.upload_store), '')='开')"
    )
    restock_on = switch("p.restock_test")
    restock_result = text("p.restock_test_result")
    restock_result_lower = lower("p.restock_test_result")
    restock_no_value = (
        f"({restock_result}='' OR "
        f"{restock_result_lower} IN ('null', 'idle') OR "
        f"{restock_result_lower} LIKE 'null %%' OR "
        f"{restock_result_lower} LIKE 'idle %%')"
    )
    restock_assigned = (
        f"({restock_result_lower}='assigned' OR "
        f"{restock_result_lower} LIKE 'assigned %%')"
    )
    restock_success = (
        f"({restock_result_lower} IN ('success', '成功', '测试成功') "
        f"OR {restock_result} LIKE '成功%%' "
        f"OR {restock_result} LIKE '测试成功%%' "
        f"OR {restock_result_lower} LIKE 'success %%')"
    )
    restock_failed = (
        f"(NOT {restock_no_value} AND NOT {restock_success} "
        f"AND NOT {restock_assigned})"
    )
    import_invalid = (
        "(TRIM(COALESCE(p.import_status, ''))<>'' "
        "AND TRIM(p.import_status)<>'可导入')"
    )

    restock_result_filter = first_value("restock_test_result")
    if restock_result_filter:
        if restock_result_filter in {"未测试", "未开始"}:
            clauses.append((restock_no_value, []))
        elif restock_result_filter in {"success", "成功", "测试成功"}:
            clauses.append((restock_success, []))
        elif restock_result_filter in {"assigned", "测试中"}:
            clauses.append((restock_assigned, []))
        elif restock_result_filter in {"failed", "失败", "测试失败"}:
            clauses.append((restock_failed, []))
        else:
            clauses.append(
                ("TRIM(COALESCE(p.restock_test_result, ''))=%s", [restock_result_filter])
            )

    restock_condition_value = first_value("restock_condition")
    if restock_condition_value:
        restock_present = (
            f"({restock_result}<>'' AND {restock_result_lower}<>'idle')"
        )
        upload_store_on = switch("p.upload_store")
        upload_time_missing = (
            "(p.upload_time IS NULL OR "
            "TRIM(COALESCE(p.upload_time, ''))='')"
        )
        upload_ready = (
            f"({upload_store_on} AND {upload_success})"
        )
        upload_elapsed = (
            "(p.upload_time IS NOT NULL AND "
            "TRIM(COALESCE(p.upload_time, ''))<>'' AND "
            "p.upload_time <= DATE_SUB(CONVERT_TZ("
            "UTC_TIMESTAMP(), '+00:00', '+08:00'), "
            "INTERVAL 3 HOUR))"
        )
        restock_conditions = {
            "已经进行测试": restock_present,
            "未开启": f"(NOT {restock_present} AND NOT {restock_on})",
            "导入校验未通过": (
                f"(NOT {restock_present} AND {restock_on} "
                f"AND {import_invalid})"
            ),
            "等待上传亚马逊后台": (
                f"(NOT {restock_present} AND {restock_on} "
                f"AND NOT {import_invalid} AND {upload_store_on} "
                f"AND NOT {upload_success})"
            ),
            "缺少上传时间": (
                f"(NOT {restock_present} AND {restock_on} "
                f"AND NOT {import_invalid} AND {upload_ready} "
                f"AND {upload_time_missing})"
            ),
            "距离上传时间未满3小时": (
                f"(NOT {restock_present} AND {restock_on} "
                f"AND NOT {import_invalid} AND {upload_ready} "
                f"AND NOT {upload_time_missing} "
                f"AND NOT {upload_elapsed})"
            ),
            "可以测试": (
                f"(NOT {restock_present} AND {restock_on} "
                f"AND NOT {import_invalid} AND "
                f"(NOT {upload_store_on} OR "
                f"({upload_ready} AND {upload_elapsed})))"
            ),
        }
        condition = restock_conditions.get(restock_condition_value)
        if not condition:
            raise ImportValidationError("发补货测试条件筛选值不支持")
        clauses.append((condition, []))

    product_type = text("p.product_type")
    is_new = f"({product_type}='新品')"
    is_old = f"({product_type}='老品')"
    is_other_product_type = (
        f"({product_type}<>'老品' AND {product_type}<>'新品')"
    )
    original_present = (
        f"({text('p.original_asin')}<>'' "
        f"AND {text('p.original_country')}<>'')"
    )
    has_m3u8 = f"({text('p.m3u8_url')}<>'')"
    image_status = lower("p.image_scrape_status")
    old_missing_source = (
        f"({is_old} AND NOT ({original_present} OR {has_m3u8}))"
    )
    old_no_video = (
        f"({is_old} AND NOT {old_missing_source} "
        f"AND {image_status}='success' AND NOT {has_m3u8})"
    )
    auto_base_pass = (
        f"({is_old} AND NOT {old_missing_source} "
        f"AND NOT {old_no_video})"
    )
    ad_prereq_restock_fail = (
        f"(NOT {valid_asin} AND {restock_on} AND {restock_failed})"
    )
    ad_prereq_restock_wait = (
        f"(NOT {valid_asin} AND {restock_on} AND NOT {restock_failed})"
    )
    ad_prereq_upload = (
        f"(NOT {valid_asin} AND NOT {restock_on} AND {upload_mode})"
    )
    ad_prereq_missing_asin = (
        f"(NOT {valid_asin} AND NOT {restock_on} AND NOT {upload_mode})"
    )
    auto_conditions = {
        "新品没有视频来源，无法开启开关": is_new,
        "非老品没有视频来源，无法开启开关": is_other_product_type,
        "老品缺少原链接网址，无法抓取视频来源": old_missing_source,
        "原链接没有视频，开关无法开启": old_no_video,
        "发补货测试失败且未获取ASIN": (
            f"({auto_base_pass} AND {ad_prereq_restock_fail})"
        ),
        "等待发补货测试回写 ASIN": (
            f"({auto_base_pass} AND {ad_prereq_restock_wait})"
        ),
        "等待上传生成 ASIN": (
            f"({auto_base_pass} AND {ad_prereq_upload})"
        ),
        "缺少：ASIN": (
            f"({auto_base_pass} AND {ad_prereq_missing_asin})"
        ),
        "已满足": (
            f"({auto_base_pass} AND {valid_asin} AND {has_m3u8})"
        ),
        "等待原链接抓取视频链接": (
            f"({auto_base_pass} AND {valid_asin} "
            f"AND NOT {has_m3u8} AND {image_status}='pending')"
        ),
        "正在原链接抓取视频链接": (
            f"({auto_base_pass} AND {valid_asin} "
            f"AND NOT {has_m3u8} AND {image_status}='running')"
        ),
        "原链接抓取失败，无法确认视频来源": (
            f"({auto_base_pass} AND {valid_asin} "
            f"AND NOT {has_m3u8} AND {image_status}='failed')"
        ),
        "原链接抓取尚未完成": (
            f"({auto_base_pass} AND {valid_asin} "
            f"AND NOT {has_m3u8} AND COALESCE({image_status}, '') "
            "NOT IN ('pending', 'running', 'failed'))"
        ),
    }
    upload_video_condition_value = first_value("condition")
    if upload_video_condition_value:
        condition = auto_conditions.get(upload_video_condition_value)
        if not condition:
            raise ImportValidationError("上传视频条件筛选值不支持")
        clauses.append((condition, []))

    upload_condition_value = first_value("upload_condition")
    if upload_condition_value:
        upload_video_on = f"COALESCE(TRIM(p.upload_video), '')='开'"
        brand_ok = f"{text('p.brand')}<>''"
        english_ok = f"{text('p.english_keyword')}<>''"
        upload_conditions = {
            "开关未开启": f"(NOT {upload_video_on})",
            "可以上传": (
                f"({upload_video_on} AND {auto_conditions['已满足']} "
                f"AND {brand_ok} AND {english_ok})"
            ),
            "不可以上传：缺少品牌、英文核心关键词": (
                f"({upload_video_on} AND {auto_conditions['已满足']} "
                f"AND NOT {brand_ok} AND NOT {english_ok})"
            ),
            "不可以上传：缺少品牌": (
                f"({upload_video_on} AND {auto_conditions['已满足']} "
                f"AND NOT {brand_ok} AND {english_ok})"
            ),
            "不可以上传：缺少英文核心关键词": (
                f"({upload_video_on} AND {auto_conditions['已满足']} "
                f"AND {brand_ok} AND NOT {english_ok})"
            ),
        }
        for reason, condition in auto_conditions.items():
            if reason == "已满足":
                continue
            upload_conditions[f"不可以上传：{reason}"] = (
                f"({upload_video_on} AND {condition})"
            )
        condition = upload_conditions.get(upload_condition_value)
        if not condition:
            raise ImportValidationError("上传视频上传条件筛选值不支持")
        clauses.append((condition, []))

    ad_switch_value = first_value("ad_switch")
    if ad_switch_value:
        ad_switch_columns = [
            "sp_auto_pick",
            "sp_manual_asin",
            "sp_manual_keyword",
            "sd_asin",
            "sd_audience",
        ]
        switch_parts = [switch(f"p.{field}") for field in ad_switch_columns]
        enabled_count = "(" + " + ".join(
            f"(CASE WHEN {part} THEN 1 ELSE 0 END)"
            for part in switch_parts
        ) + ")"
        if ad_switch_value == "关":
            condition = "(" + " AND ".join(
                f"NOT ({part})" for part in switch_parts
            ) + ")"
        else:
            match = re.fullmatch(r"开\s+(\d+)/(\d+)", ad_switch_value)
            if not match:
                raise ImportValidationError("广告总开关筛选值不支持")
            enabled = int(match.group(1))
            total = int(match.group(2))
            if total != 6 or enabled < 1 or enabled > len(ad_switch_columns):
                raise ImportValidationError("广告总开关筛选值不支持")
            condition = f"({enabled_count}={enabled})"
        clauses.append((condition, []))

    for key, values in query.items():
        if key.startswith("switch:"):
            task_key = key[len("switch:") :]
            field = RPA_SWITCH_FIELD_BY_TASK_KEY.get(task_key)
            if not field:
                continue
            value = str(values[0] or "").strip() if values else ""
            if not value:
                continue
            if task_key == "sbVideo" and value == "暂不允许填写":
                clauses.append(("1=1", []))
            elif value == "关":
                clauses.append(
                    (
                        f"(COALESCE(TRIM(p.{field}), '')='关' "
                        f"OR COALESCE(TRIM(p.{field}), '')='')",
                        [],
                    )
                )
            else:
                clauses.append(
                    (
                        f"COALESCE(TRIM(p.{field}), '')=%s",
                        [value],
                    )
                )
        elif key.startswith("condition:"):
            task_key = key[len("condition:") :]
            campaign_type = AD_OPEN_CAMPAIGN_TYPE_BY_TASK_KEY.get(
                task_key
            )
            value = str(values[0] or "").strip() if values else ""
            if not value:
                continue
            if not campaign_type:
                raise ImportValidationError("不支持的广告条件筛选列")
            if task_key == "sbVideo":
                if value != "禁用":
                    raise ImportValidationError("广告条件筛选值不支持")
                clauses.append(("1=1", []))
                continue
            switch_field, feedback_field = RPA_AD_FEEDBACK_TASK_FIELDS[
                task_key
            ]
            ad_on = switch(f"p.{switch_field}")
            feedback = text(f"p.{feedback_field}")
            feedback_lower = lower(f"p.{feedback_field}")
            has_feedback = f"{feedback}<>''"
            ad_danger = (
                f"({feedback_lower}='failed' OR "
                f"{feedback} LIKE '%%失败%%' OR "
                f"{feedback} LIKE '%%错误%%')"
            )
            ad_warning = (
                f"({feedback_lower}='partial' OR "
                f"(NOT {ad_danger} AND ("
                f"{feedback} LIKE '%%运行中%%' OR "
                f"{feedback} LIKE '%%等待运行%%' OR "
                f"{feedback} LIKE '%%处理中%%')))"
            )
            ad_success = (
                f"({feedback_lower}='success' OR "
                f"(NOT {ad_danger} AND NOT {ad_warning} AND ("
                f"{feedback} LIKE '%%成功%%' OR "
                f"{feedback} LIKE '%%完成%%')))"
            )
            ad_info = (
                f"({has_feedback} AND NOT {ad_success} "
                f"AND NOT {ad_danger} AND NOT {ad_warning})"
            )
            missing_required = "(" + " OR ".join(
                f"{text(column)}=''"
                for column in (
                    "p.date_time",
                    "p.msku",
                    "p.owner_name",
                    "p.department",
                    "p.group_name",
                    "p.store",
                    "p.country",
                    "p.product_type",
                    "p.chinese_keyword",
                )
            ) + ")"
            normalized_campaign_type = (
                "TRIM(TRAILING '-广告组' FROM "
                "REPLACE(REPLACE(REPLACE(REPLACE("
                "TRIM(adc.campaign_type), CHAR(13), ''), "
                "CHAR(10), ''), '（禁用）', ''), '(禁用)', ''))"
            )
            campaign_exists = (
                "EXISTS (SELECT 1 FROM erp_lingxing_ad_config adc "
                "WHERE TRIM(COALESCE(adc.store_name, ''))="
                "TRIM(COALESCE(p.store, '')) "
                "AND TRIM(COALESCE(adc.owner_name, ''))="
                "TRIM(COALESCE(p.owner_name, '')) "
                f"AND {normalized_campaign_type}='{campaign_type}' "
                "AND TRIM(COALESCE(adc.campaign_id, ''))<>'')"
            )
            no_feedback_on = f"(NOT ({has_feedback}) AND {ad_on})"
            conditions = {
                "已经创建": f"({ad_success})",
                "创建失败": f"({ad_danger})",
                "创建中": f"({ad_warning})",
                "已经提交": ad_info,
                "未开启": f"(NOT ({has_feedback}) AND NOT ({ad_on}))",
                "发补货测试失败": (
                    f"({no_feedback_on} AND {ad_prereq_restock_fail})"
                ),
                "等待发补货测试回写 ASIN": (
                    f"({no_feedback_on} AND {ad_prereq_restock_wait})"
                ),
                "等待上传生成 ASIN": (
                    f"({no_feedback_on} AND {ad_prereq_upload})"
                ),
                "前置数据缺失": (
                    f"({no_feedback_on} AND ("
                    f"({ad_prereq_missing_asin}) OR "
                    f"({valid_asin} AND ({missing_required} "
                    f"OR NOT ({campaign_exists})))))"
                ),
                "等待创建": (
                    f"({no_feedback_on} AND {valid_asin} "
                    f"AND NOT ({missing_required}) AND {campaign_exists})"
                ),
            }
            condition = conditions.get(value)
            if not condition:
                raise ImportValidationError("广告条件筛选值不支持")
            clauses.append((condition, []))
    return clauses


def build_amazon_product_query(query: dict) -> dict:
    product_clauses = []
    product_params = []
    exact_filters = {
        "owner_name": "p.owner_name",
        "department": "p.department",
        "group_name": "p.group_name",
        "store": "p.store",
        "country": "p.country",
        "product_name": "p.chinese_keyword",
        "chinese_keyword": "p.chinese_keyword",
        "english_keyword": "p.english_keyword",
        "product_type": "p.product_type",
        "category_node": "p.category_node",
        "brand": "p.brand",
        "import_status": "p.import_status",
        "ai_listing": "p.ai_listing",
        "sample_status": "p.sample_scrape_status",
        "upload_store": "p.upload_store",
        "upload_switch": "p.upload_store",
        "upload_video": "p.upload_video",
        "restock_test": "p.restock_test",
        "restock_link_status": "p.restock_test_link_status",
        "restock_storage_type": "p.restock_test_storage_type",
        "restock_asin": "p.restock_test_asin",
        "restock_fnsku": "p.restock_test_fnsku",
    }
    for key, column in exact_filters.items():
        value = query.get(key, [""])[0].strip()
        if value:
            product_clauses.append(f"{column}=%s")
            product_params.append(value)

    for key, values in query.items():
        value = str(values[0] or "").strip() if values else ""
        if not value:
            continue
        if key.startswith("attribute:"):
            attribute = key[len("attribute:") :]
            if attribute in {
                "quantity",
                "color",
                "capacity",
                "size",
                "product_weight",
                "power",
                "other",
            }:
                product_clauses.append(f"p.{attribute}=%s")
                product_params.append(value)
        elif key == "restock_storage":
            product_clauses.append("p.restock_test_storage_type=%s")
            product_params.append(value)
        elif key == "sample_source":
            sample_source_codes = {
                "ASIN 抓取": "样本ASIN处抓取",
                "手动提供": "直接提供样本数据",
                "样本ASIN处抓取": "样本ASIN处抓取",
                "直接提供样本数据": "直接提供样本数据",
            }
            if value == "未设置":
                product_clauses.append(
                    "TRIM(COALESCE(p.sample_source, '')) "
                    "NOT IN ('样本ASIN处抓取', '直接提供样本数据')"
                )
            elif value in sample_source_codes:
                product_clauses.append("p.sample_source=%s")
                product_params.append(sample_source_codes[value])
            else:
                raise ImportValidationError("样本来源筛选值不支持")

    def add_feedback_clause(condition: str, params=()):
        product_clauses.append(condition)
        product_params.extend(params)

    feedback_specs = _build_rpa_feedback_filter_specs()
    for key, values in query.items():
        if not key.startswith("feedback:"):
            continue
        label_value = values[0].strip() if values else ""
        if not label_value:
            continue
        task_key = key[len("feedback:") :]
        spec = feedback_specs.get(task_key)
        if not spec:
            raise ImportValidationError("不支持的反馈筛选项")
        label, _position, _total = _parse_rpa_feedback_filter_value(
            label_value
        )
        clause = spec["labels"].get(label)
        if not clause:
            raise ImportValidationError("反馈筛选值不支持")
        add_feedback_clause(f"({clause})")

    overall_feedback_value = query.get(
        "overall_feedback", [""]
    )[0].strip()
    if overall_feedback_value:
        label, position, total = _parse_rpa_feedback_filter_value(
            overall_feedback_value
        )
        add_feedback_clause(
            _build_rpa_feedback_aggregate_clause(
                feedback_specs,
                RPA_SUMMARY_FEEDBACK_TASK_ORDER,
                label,
                position=position,
                total=total,
            )
        )

    ad_feedback_value = query.get("ad_feedback", [""])[0].strip()
    if ad_feedback_value:
        label, position, total = _parse_rpa_feedback_filter_value(
            ad_feedback_value,
            allow_disabled=True,
        )
        add_feedback_clause(
            _build_rpa_feedback_aggregate_clause(
                feedback_specs,
                RPA_AD_FEEDBACK_TASK_ORDER,
                label,
                position=position,
                total=total,
            )
        )

    for condition_sql, condition_params in (
        _build_online_column_filter_clauses(query)
    ):
        product_clauses.append(condition_sql)
        product_params.extend(condition_params)

    for key, column in AD_OPEN_RESULT_FILTER_FIELDS.items():
        value = query.get(key, [""])[0].strip()
        if not value:
            continue
        normalized_value = value.casefold()
        normalized_column = f"LOWER(TRIM(COALESCE({column}, '')))"
        if normalized_value == "未创建":
            product_clauses.append(
                f"TRIM(COALESCE({column}, '')) = ''"
            )
        elif normalized_value == "禁用":
            if not key.endswith("_sb_video"):
                raise ImportValidationError("广告类型不支持禁用筛选")
        elif normalized_value in {"已创建", "成功"}:
            product_clauses.append(
                f"({normalized_column} IN ('success', '成功', '完成', '已创建') "
                f"OR {column} LIKE %s)"
            )
            product_params.append("%成功%")
        elif normalized_value == "部分成功":
            product_clauses.append(
                f"({normalized_column} IN ('partial', '部分成功') "
                f"OR {column} LIKE %s)"
            )
            product_params.append("%部分成功%")
        elif normalized_value in {"失败", "创建失败"}:
            product_clauses.append(
                f"({normalized_column}='failed' OR {column} LIKE %s "
                f"OR {column} LIKE %s)"
            )
            product_params.extend(("%失败%", "%错误%"))
        elif normalized_value in {"进行中", "运行中", "处理中"}:
            product_clauses.append(
                f"({normalized_column} IN ('pending', 'running') "
                f"OR {column} LIKE %s OR {column} LIKE %s "
                f"OR {column} LIKE %s)"
            )
            product_params.extend(("%运行中%", "%处理中%", "%等待%"))
        elif normalized_value == "未开始":
            product_clauses.append(f"{normalized_column} IN ('idle', '未开始')")
        else:
            product_clauses.append(f"{column}=%s")
            product_params.append(value)

    asin = query.get("asin", [""])[0].strip()
    if asin:
        product_clauses.append("p.restock_test_asin=%s")
        product_params.append(asin)

    m3u8_status = query.get("m3u8_status", [""])[0].strip()
    if m3u8_status == "有":
        product_clauses.append("TRIM(COALESCE(p.m3u8_url, '')) <> ''")
    elif m3u8_status == "无":
        product_clauses.append("TRIM(COALESCE(p.m3u8_url, '')) = ''")
    elif m3u8_status:
        raise ImportValidationError("m3u8 筛选值不支持")

    store_id = query.get("store_id", [""])[0].strip()
    if store_id:
        product_clauses.append(
            """
            EXISTS (
                SELECT 1
                FROM erp_lingxing_ad_config adc
                WHERE adc.store_name=p.store AND adc.store_id=%s
            )
            """
        )
        product_params.append(store_id)

    import_date = query.get("import_date", [""])[0].strip()
    if import_date:
        if not re.fullmatch(r"\d{4}-\d{2}-\d{2}", import_date):
            raise ImportValidationError("导入日期格式必须为 YYYY-MM-DD")
        product_clauses.append(
            "LEFT(REPLACE(TRIM(p.date_time), '/', '-'), 10)=%s"
        )
        product_params.append(import_date)

    image_scrape = query.get("image_scrape", [""])[0].strip()
    if image_scrape:
        image_code = IMAGE_SCRAPE_FILTER_CODES.get(image_scrape)
        if not image_code:
            raise ImportValidationError("图片抓取状态不支持")
        product_clauses.append("p.image_scrape_status=%s")
        product_params.append(image_code)

    upload_result = query.get("upload_result", [""])[0].strip()
    product_view = query.get("view", [""])[0].strip()
    if upload_result and product_view == "upload-video":
        result_raw = _rpa_feedback_text_sql("p.upload_video_result")
        result_lower = _rpa_feedback_lower_sql("p.upload_video_result")
        if upload_result == "未上传":
            product_clauses.append(
                f"({result_raw}='' OR {result_raw}='未上传' "
                f"OR {result_lower}='idle' "
                f"OR {result_lower} LIKE 'idle %%')"
            )
        elif upload_result == "上传成功":
            product_clauses.append(
                f"({result_lower} IN ('已上传', '上传成功', 'success') "
                f"OR {result_lower} LIKE 'success %%' "
                f"OR {result_raw} LIKE '%%上传成功%%' "
                f"OR ({result_raw} LIKE '%%成功%%' "
                f"AND {result_raw} NOT LIKE '%%失败%%'))"
            )
        elif upload_result == "上传失败":
            product_clauses.append(
                f"({result_lower}='failed' "
                f"OR {result_lower} LIKE 'failed %%' "
                f"OR {result_raw} LIKE '%%失败%%' "
                f"OR {result_raw} LIKE '%%错误%%')"
            )
        else:
            product_clauses.append(
                f"({result_raw}=%s OR {result_raw} LIKE %s)"
            )
            product_params.extend(
                [upload_result, f"{upload_result} %"]
            )
    elif upload_result == "未上传":
        product_clauses.append(
            "(p.upload_result IS NULL OR p.upload_result IN ('', '未上传'))"
        )
    elif upload_result == "已上传":
        product_clauses.append(
            "p.upload_result IN ('已上传', '上传成功', 'success')"
        )
    elif upload_result == "部分成功":
        product_clauses.append(
            "p.upload_result IN ('部分成功', 'partial')"
        )
    elif upload_result in {"上传失败", "失败"}:
        product_clauses.append(
            "(p.upload_result='failed' OR p.upload_result LIKE %s)"
        )
        product_params.append("%失败%")
    elif upload_result:
        product_clauses.append("p.upload_result=%s")
        product_params.append(upload_result)

    can_upload = query.get("can_upload", [""])[0].strip()
    if can_upload in {"可上传", "不可上传"}:
        product_clauses.append(
            UPLOAD_ELIGIBLE_SQL
            if can_upload == "可上传"
            else f"NOT {UPLOAD_ELIGIBLE_SQL}"
        )
    elif can_upload:
        raise ImportValidationError("是否可上传参数不支持")

    task_status = query.get("task_status", [""])[0].strip()
    if task_status:
        task_statuses = {
            "pending": ("pending",),
            "running": ("running",),
            "success": ("success",),
            "failed": ("failed",),
            "等待": ("pending", "running"),
            "成功": ("success",),
            "失败": ("failed",),
        }.get(task_status)
        if task_statuses:
            placeholders = ", ".join(["%s"] * len(task_statuses))
            product_clauses.append(f"g.status IN ({placeholders})")
            product_params.extend(task_statuses)
        elif task_status in {"idle", "-", "无"}:
            product_clauses.append("g.status IS NULL")

    listing_data = query.get("listing_data", [""])[0].strip()
    listing_data_sql = (
        "p.upload_listing_json IS NOT NULL "
        "AND p.upload_listing_json NOT IN ('', 'null', '{}')"
    )
    if listing_data in {"有", "已确认"}:
        product_clauses.append(listing_data_sql)
    elif listing_data in {"无", "未确认"}:
        product_clauses.append(f"NOT ({listing_data_sql})")

    search_mode = (
        query.get("search_mode", ["fuzzy"])[0].strip().lower()
    )
    exact_search = search_mode == "exact"
    search_field = query.get("search_field", ["msku"])[0]
    search_column = {
        "msku": "p.msku",
        "chinese_keyword": "p.chinese_keyword",
        "english_keyword": "p.english_keyword",
        "category_node": "p.category_node",
        "asin": "p.restock_test_asin",
        "brand": "p.brand",
        "fnsku": "p.restock_test_fnsku",
        "store": "p.store",
        "owner_name": "p.owner_name",
        "country": "p.country",
        "product_name": "p.chinese_keyword",
        "product_type": "p.product_type",
        "ai_listing": "p.ai_listing",
        "sample_status": "p.sample_scrape_status",
        "upload_store": "p.upload_store",
        "upload_switch": "p.upload_store",
        "upload_video": "p.upload_video",
        "restock_test": "p.restock_test",
        "restock_link_status": "p.restock_test_link_status",
        "restock_test_result": "p.restock_test_result",
        "restock_storage_type": "p.restock_test_storage_type",
        "restock_asin": "p.restock_test_asin",
        "restock_fnsku": "p.restock_test_fnsku",
    }.get(search_field)
    search_text = query.get("search", [""])[0].strip()
    if search_field == "store_id" and search_text:
        operator = "=" if exact_search else "LIKE"
        product_clauses.append(
            f"""
            EXISTS (
                SELECT 1
                FROM erp_lingxing_ad_config adc
                WHERE adc.store_name=p.store AND adc.store_id {operator} %s
            )
            """
        )
        product_params.append(
            search_text if exact_search else f"%{search_text}%"
        )
    elif search_column and search_text:
        operator = "=" if exact_search else "LIKE"
        product_clauses.append(f"{search_column} {operator} %s")
        product_params.append(
            search_text if exact_search else f"%{search_text}%"
        )
    batch_search = query.get("batch_search", [""])[0]
    batch_keywords = [
        item.strip()
        for item in batch_search.splitlines()
        if item.strip()
    ][:MAX_BATCH_SEARCH_KEYWORDS]
    if batch_keywords:
        if search_field == "store_id":
            operator = "=" if exact_search else "LIKE"
            product_clauses.append(
                "("
                + " OR ".join(
                    [
                        f"""
                        EXISTS (
                            SELECT 1
                            FROM erp_lingxing_ad_config adc
                            WHERE adc.store_name=p.store
                              AND adc.store_id {operator} %s
                        )
                        """
                    ]
                    * len(batch_keywords)
                )
                + ")"
            )
            product_params.extend(
                item if exact_search else f"%{item}%"
                for item in batch_keywords
            )
        elif search_column:
            operator = "=" if exact_search else "LIKE"
            product_clauses.append(
                "("
                + " OR ".join(
                    [f"{search_column} {operator} %s"]
                    * len(batch_keywords)
                )
                + ")"
            )
            product_params.extend(
                item if exact_search else f"%{item}%"
                for item in batch_keywords
            )

    product_where = (
        " WHERE " + " AND ".join(product_clauses)
        if product_clauses
        else ""
    )
    product_from = """
        FROM erp_amazon_product p
        LEFT JOIN (
            SELECT current_task.*
            FROM erp_amazon_listing_generation current_task
            INNER JOIN (
                SELECT product_id, MAX(id) AS id
                FROM erp_amazon_listing_generation
                GROUP BY product_id
            ) latest
                ON latest.id = current_task.id
        ) g ON g.product_id = p.id
    """
    return {
        "from_sql": product_from,
        "where_sql": product_where,
        "params": product_params,
    }


def _load_amazon_product_filter_facets() -> list[dict]:
    connection = connect_db()
    try:
        with connection.cursor() as cursor:
            cursor.execute(
                f"""
                SELECT p.id, p.msku, p.chinese_keyword, p.english_keyword,
                       p.category_node, p.date_time, p.owner_name,
                       p.department, p.group_name, p.store, p.country,
                       p.restock_test_asin AS display_asin,
                       p.product_type, p.brand, p.import_status,
                       p.ai_listing, p.sample_source,
                       p.sample_scrape_status, p.sample_scrape_error,
                       p.upload_store, p.upload_result, p.upload_time,
                       p.image_scrape_status,
                       p.m3u8_url, p.upload_video, p.upload_video_result,
                       p.original_asin, p.original_country,
                       p.restock_test, p.restock_test_asin,
                       p.restock_test_fnsku, p.restock_test_storage_type,
                       p.restock_test_link_status, p.restock_test_result,
                       p.restock_test_error, p.restock_test_time,
                       p.price, p.length_cm, p.width_cm, p.height_cm,
                       p.weight_g, p.quantity, p.color, p.capacity,
                       p.size, p.product_weight, p.power, p.other,
                       p.sp_auto_pick, p.sp_manual_asin,
                       p.sp_manual_keyword, p.sb_video,
                       p.sd_asin, p.sd_audience,
                       p.sp_auto_pick_feedback,
                       p.sp_manual_asin_feedback, p.sp_manual_keyword_feedback,
                       p.sb_video_feedback, p.sd_asin_feedback,
                       p.sd_audience_feedback,
                       p.upload_listing_json,
                       g.status AS ai_listing_task_status,
                       g.last_error AS ai_listing_task_error,
                       CASE
                           WHEN p.ai_listing_selected_json IS NOT NULL
                            AND TRIM(COALESCE(p.ai_listing_selected_json, ''))
                                NOT IN ('', 'null', '{{}}')
                           THEN 1 ELSE 0
                       END AS has_ai_listing_selected,
                       CASE
                           WHEN p.ai_listing_candidates_json IS NOT NULL
                            AND TRIM(COALESCE(p.ai_listing_candidates_json, ''))
                                NOT IN ('', 'null', '[]', '{{}}')
                           THEN 1 ELSE 0
                       END AS has_ai_listing_candidates,
                       CASE
                           WHEN p.sample_asins_json IS NOT NULL
                            AND TRIM(COALESCE(p.sample_asins_json, ''))
                                NOT IN ('', 'null', '[]')
                           THEN 1 ELSE 0
                       END AS has_sample_asins,
                       CASE
                           WHEN {UPLOAD_ELIGIBLE_SQL}
                           THEN '可上传'
                           ELSE '不可上传'
                        END AS upload_eligibility
                FROM erp_amazon_product p
                LEFT JOIN (
                    SELECT current_task.*
                    FROM erp_amazon_listing_generation current_task
                    INNER JOIN (
                        SELECT product_id, MAX(id) AS id
                        FROM erp_amazon_listing_generation
                        GROUP BY product_id
                    ) latest
                        ON latest.id = current_task.id
                ) g ON g.product_id=p.id
                """
            )
            rows = cursor.fetchall()
            cursor.execute(
                """
                SELECT store_name, MIN(store_id) AS store_id
                FROM erp_lingxing_ad_config
                WHERE TRIM(COALESCE(store_id, '')) <> ''
                GROUP BY store_name
                """
            )
            store_ids = {
                str(item.get("store_name") or "").strip():
                str(item.get("store_id") or "").strip()
                for item in cursor.fetchall()
            }
    finally:
        connection.close()

    def facet_text(value):
        return str(value or "").strip()

    def facet_datetime(value):
        return (
            value.strftime("%Y-%m-%d %H:%M:%S")
            if hasattr(value, "strftime")
            else facet_text(value)
        )

    def facet_number(value):
        if value is None or value == "":
            return None
        return float(value)

    facets = []
    for row in rows:
        import_date = str(row.get("date_time") or "").strip().replace("/", "-")[:10]
        image_status = str(row.get("image_scrape_status") or "").strip()
        upload_result = str(row.get("upload_result") or "").strip()
        upload_eligibility = str(
            row.get("upload_eligibility") or ""
        ).strip()
        task_status = str(row.get("ai_listing_task_status") or "").strip()
        upload_listing_json = str(
            row.get("upload_listing_json") or ""
        ).strip()
        has_listing = (
            bool(upload_listing_json)
            and upload_listing_json not in {"null", "{}"}
        )
        facets.append(
            {
                "msku": str(row.get("msku") or "").strip(),
                "chineseKeyword": str(
                    row.get("chinese_keyword") or ""
                ).strip(),
                "englishKeyword": str(
                    row.get("english_keyword") or ""
                ).strip(),
                "categoryNode": str(
                    row.get("category_node") or ""
                ).strip(),
                "importDate": (
                    import_date
                    if re.fullmatch(r"\d{4}-\d{2}-\d{2}", import_date)
                    else ""
                ),
                "ownerName": str(row.get("owner_name") or "").strip(),
                "department": str(row.get("department") or "").strip(),
                "groupName": str(row.get("group_name") or "").strip(),
                "store": str(row.get("store") or "").strip(),
                "storeId": store_ids.get(
                    str(row.get("store") or "").strip(),
                    "",
                ),
                "country": str(row.get("country") or "").strip(),
                "asin": str(row.get("display_asin") or "").strip(),
                "productName": str(
                    row.get("chinese_keyword") or ""
                ).strip(),
                "productType": str(row.get("product_type") or "").strip(),
                "brand": str(row.get("brand") or "").strip(),
                "importStatus": str(
                    row.get("import_status") or ""
                ).strip(),
                "aiListing": str(row.get("ai_listing") or "").strip(),
                "sampleStatus": str(
                    row.get("sample_scrape_status") or ""
                ).strip(),
                "taskStatus": task_status or "idle",
                "listingData": "已确认" if has_listing else "未确认",
                "uploadStore": str(
                    row.get("upload_store") or ""
                ).strip(),
                "imageScrape": image_status or "idle",
                "canUpload": upload_eligibility,
                "uploadResult": upload_result or "未上传",
                "uploadVideo": str(
                    row.get("upload_video") or "关"
                ).strip(),
                "m3u8Status": (
                    "有"
                    if str(row.get("m3u8_url") or "").strip()
                    else "无"
                ),
                "restockTest": str(
                    row.get("restock_test") or ""
                ).strip(),
                "restockAsin": str(
                    row.get("restock_test_asin") or ""
                ).strip(),
                "restockFnsku": str(
                    row.get("restock_test_fnsku") or ""
                ).strip(),
                "restockStorageType": str(
                    row.get("restock_test_storage_type") or ""
                ).strip(),
                "restockLinkStatus": (
                    str(row.get("restock_test_link_status") or "").strip()
                    or "idle"
                ),
                "restockTestResult": (
                    str(row.get("restock_test_result") or "").strip()
                    or "idle"
                ),
                "adFeedback": {
                    field: str(row.get(f"{field}_feedback") or "").strip()
                    for field in AD_OPEN_SWITCH_FIELDS.values()
                },
                "id": int(row.get("id") or 0),
                "date_time": facet_text(row.get("date_time")),
                "owner_name": facet_text(row.get("owner_name")),
                "group_name": facet_text(row.get("group_name")),
                "chinese_keyword": facet_text(
                    row.get("chinese_keyword")
                ),
                "english_keyword": facet_text(
                    row.get("english_keyword")
                ),
                "category_node": facet_text(row.get("category_node")),
                "product_type": facet_text(row.get("product_type")),
                "import_status": facet_text(row.get("import_status")),
                "ai_listing": facet_text(row.get("ai_listing")),
                "sample_source": facet_text(row.get("sample_source")),
                "sample_scrape_status": facet_text(
                    row.get("sample_scrape_status")
                ),
                "sample_scrape_error": facet_text(
                    row.get("sample_scrape_error")
                ),
                "sample_asins": (
                    [1] if row.get("has_sample_asins") else []
                ),
                "upload_store": facet_text(row.get("upload_store")),
                "upload_result": facet_text(row.get("upload_result")),
                "upload_time": facet_datetime(row.get("upload_time")),
                "image_scrape_status": facet_text(
                    row.get("image_scrape_status")
                ),
                "m3u8_url": facet_text(row.get("m3u8_url")),
                "upload_video": facet_text(row.get("upload_video")),
                "upload_video_result": facet_text(
                    row.get("upload_video_result")
                ),
                "original_asin": facet_text(row.get("original_asin")),
                "original_country": facet_text(
                    row.get("original_country")
                ),
                "restock_test": facet_text(row.get("restock_test")),
                "restock_test_asin": facet_text(
                    row.get("restock_test_asin")
                ),
                "restock_test_fnsku": facet_text(
                    row.get("restock_test_fnsku")
                ),
                "restock_test_storage_type": facet_text(
                    row.get("restock_test_storage_type")
                ),
                "restock_test_link_status": facet_text(
                    row.get("restock_test_link_status")
                ),
                "restock_test_result": facet_text(
                    row.get("restock_test_result")
                ),
                "restock_test_error": facet_text(
                    row.get("restock_test_error")
                ),
                "restock_test_time": facet_datetime(
                    row.get("restock_test_time")
                ),
                "price": facet_number(row.get("price")),
                "length_cm": facet_number(row.get("length_cm")),
                "width_cm": facet_number(row.get("width_cm")),
                "height_cm": facet_number(row.get("height_cm")),
                "weight_g": facet_number(row.get("weight_g")),
                "quantity": facet_number(row.get("quantity")),
                "color": facet_text(row.get("color")),
                "capacity": facet_text(row.get("capacity")),
                "size": facet_text(row.get("size")),
                "product_weight": facet_text(
                    row.get("product_weight")
                ),
                "power": facet_text(row.get("power")),
                "other": facet_text(row.get("other")),
                "has_listing_data": has_listing,
                "ai_listing_selected": (
                    {} if row.get("has_ai_listing_selected") else None
                ),
                "ai_listing_candidates": (
                    [1] if row.get("has_ai_listing_candidates") else []
                ),
                "ai_listing_task_status": facet_text(task_status),
                "ai_listing_task_error": facet_text(
                    row.get("ai_listing_task_error")
                ),
                **{
                    field: facet_text(row.get(field))
                    for field in AD_OPEN_SWITCH_FIELDS.values()
                },
                **{
                    f"{field}_feedback": facet_text(
                        row.get(f"{field}_feedback")
                    )
                    for field in AD_OPEN_SWITCH_FIELDS.values()
                },
            }
        )
    return facets


def get_amazon_product_filter_facets() -> list[dict]:
    global FILTER_FACETS_CACHE
    with FILTER_FACETS_CACHE_LOCK:
        now = time.monotonic()
        if (
            FILTER_FACETS_CACHE
            and now - FILTER_FACETS_CACHE[0] < FILTER_FACETS_CACHE_SECONDS
        ):
            return FILTER_FACETS_CACHE[1]
        facets = _load_amazon_product_filter_facets()
        FILTER_FACETS_CACHE = (now, facets)
        return facets


def get_amazon_product_revision() -> dict:
    """Return a short-lived revision for every online table data source."""

    now = time.monotonic()
    cached = _PRODUCT_REVISION_CACHE
    if cached["revision"] and now < cached["expires_at"]:
        return {"revision": cached["revision"]}
    with _PRODUCT_REVISION_LOCK:
        now = time.monotonic()
        if cached["revision"] and now < cached["expires_at"]:
            return {"revision": cached["revision"]}
        parts = []
        connection = connect_db()
        try:
            with connection.cursor() as cursor:
                for table_name in PRODUCT_REVISION_TABLES:
                    cursor.execute(f"CHECKSUM TABLE `{table_name}`")
                    row = cursor.fetchone() or {}
                    parts.append(
                        f"{table_name}:{row.get('Checksum') or ''}"
                    )
        finally:
            connection.close()
        revision = hashlib.sha256(
            "|".join(parts).encode("utf-8")
        ).hexdigest()[:24]
        cached["revision"] = revision
        cached["expires_at"] = now + PRODUCT_REVISION_CACHE_SECONDS
        return {"revision": revision}


def stream_amazon_product_revisions(handler) -> None:
    handler.send_response(200)
    handler.send_header("Content-Type", "application/x-ndjson; charset=utf-8")
    origin = handler.headers.get("Origin", "")
    if origin in ALLOWED_ORIGINS:
        handler.send_header("Access-Control-Allow-Origin", origin)
        handler.send_header("Vary", "Origin")
    handler.send_header("Cache-Control", "no-store")
    handler.send_header("X-Accel-Buffering", "no")
    handler.send_header("Connection", "close")
    handler.send_header(
        "X-Request-ID",
        handler.headers.get("X-Request-ID", uuid.uuid4().hex),
    )
    handler.end_headers()

    def send_revision(revision: str) -> None:
        payload = json.dumps(
            {"revision": revision},
            ensure_ascii=False,
        )
        handler.wfile.write((payload + "\n").encode("utf-8"))
        handler.wfile.flush()

    current = get_amazon_product_revision()["revision"]
    send_revision(current)
    deadline = time.monotonic() + PRODUCT_REVISION_STREAM_SECONDS
    try:
        while time.monotonic() < deadline:
            time.sleep(PRODUCT_REVISION_CACHE_SECONDS)
            revision = get_amazon_product_revision()["revision"]
            if revision == current:
                continue
            current = revision
            send_revision(revision)
    except (BrokenPipeError, ConnectionResetError, TimeoutError):
        return


def list_lingxing_ad_configs() -> list[dict]:
    connection = connect_db()
    try:
        with connection.cursor() as cursor:
            cursor.execute(
                """
                SELECT id, owner_name, store_name, store_id,
                       campaign_type, campaign_id, updated_at
                FROM erp_lingxing_ad_config
                ORDER BY id ASC
                """
            )
            return [dict(row) for row in cursor.fetchall()]
    finally:
        connection.close()


def call_ai_chat(
    messages: list[dict],
    usage_sink: list[dict] | None = None,
    purpose: str = "",
    api_key_override: str = "",
) -> str:
    runtime_config = get_ai_runtime_config()
    api_key = str(api_key_override or "").strip()
    if not api_key:
        api_key = next_ai_api_key(runtime_config["api_keys"])
    if not api_key:
        raise AIProviderError("请先在“模型选择”中配置 API Key")
    usage_before = len(usage_sink) if usage_sink is not None else 0
    started_at = time.perf_counter()
    try:
        answer = provider_call_ai_chat(
            messages,
            api_base=runtime_config["api_base"],
            api_key=api_key,
            model=runtime_config["model"],
            provider=runtime_config.get("provider", "deepseek"),
            reasoning_effort=runtime_config["reasoning_effort"],
            extra_body=runtime_config["extra_body"],
            proxy_url=AI_PROXY_URL,
            timeout=AI_REQUEST_TIMEOUT,
            usage_sink=usage_sink,
        )
    except Exception as exc:
        print(
            json.dumps(
                {
                    "event": "aux_ai_request_failed",
                    "purpose": purpose or "unspecified",
                    "key_tag": hashlib.sha256(api_key.encode("utf-8")).hexdigest()[:12],
                    "roles": [message.get("role") for message in messages],
                    "duration_ms": round(
                        (time.perf_counter() - started_at) * 1000
                    ),
                    "error": f"{type(exc).__name__}: {exc}",
                },
                ensure_ascii=False,
            ),
            flush=True,
        )
        raise
    usage = (
        usage_sink[-1]
        if usage_sink is not None and len(usage_sink) > usage_before
        else None
    )
    print(
        json.dumps(
            {
                "event": "aux_ai_request",
                "purpose": purpose or "unspecified",
                "key_tag": hashlib.sha256(api_key.encode("utf-8")).hexdigest()[:12],
                "roles": [message.get("role") for message in messages],
                "request_chars": sum(
                    len(str(message.get("content") or ""))
                    for message in messages
                ),
                "duration_ms": round((time.perf_counter() - started_at) * 1000),
                "answer_chars": len(answer),
                "answer_preview": answer[:300].replace("\n", "\\n"),
                "usage": usage,
            },
            ensure_ascii=False,
            default=str,
        ),
        flush=True,
    )
    return answer


def generate_listing_outputs(
    prompts: dict,
    usage_sink: list[dict] | None = None,
    api_key_override: str = "",
) -> dict:
    runtime_config = get_ai_runtime_config()
    pinned_key = str(api_key_override or "").strip()
    return provider_generate_listing_outputs(
        prompts,
        prompt_order=LISTING_PROMPT_ORDER,
        api_base=runtime_config["api_base"],
        api_key=pinned_key,
        model=runtime_config["model"],
        provider=runtime_config.get("provider", "deepseek"),
        reasoning_effort=runtime_config["reasoning_effort"],
        extra_body=runtime_config["extra_body"],
        proxy_url=AI_PROXY_URL,
        timeout=AI_REQUEST_TIMEOUT,
        usage_sink=usage_sink,
        api_key_provider=None
        if pinned_key
        else lambda: next_ai_api_key(runtime_config["api_keys"]),
        stage_validator=inspect_listing_stage_reply,
        max_stage_attempts=AI_LISTING_STAGE_ATTEMPTS,
    )


def summarize_ai_usage(entries: list[dict], model: str = "") -> dict:
    runtime_config = get_ai_runtime_config()
    return {
        "model": model or runtime_config["model"],
        "provider": runtime_config["provider"],
        "reasoning_effort": runtime_config["reasoning_effort"],
        "requests": len(entries),
        "prompt_tokens": sum(int(item.get("prompt_tokens") or 0) for item in entries),
        "completion_tokens": sum(
            int(item.get("completion_tokens") or 0) for item in entries
        ),
        "total_tokens": sum(int(item.get("total_tokens") or 0) for item in entries),
    }


def serialize_sample_listing(row: dict):
    result = dict(row)
    raw = result.pop("bullets_json", None)
    try:
        result["bullets"] = json.loads(raw) if raw else []
    except (TypeError, ValueError):
        result["bullets"] = []
    for key, value in list(result.items()):
        if isinstance(value, datetime):
            result[key] = value.strftime("%Y-%m-%d %H:%M:%S")
    return result


def serialize_listing_job(row: dict):
    result = dict(row)
    raw = result.pop("result_json", None)
    try:
        result["result"] = json.loads(raw) if raw else {}
    except (TypeError, ValueError):
        result["result"] = {}
    for key, value in list(result.items()):
        if isinstance(value, datetime):
            result[key] = value.strftime("%Y-%m-%d %H:%M:%S")
    return result



def clean_model_text(value) -> str:
    lines = []
    for line in str(value or "").splitlines():
        cleaned = line.strip().strip("*").strip()
        if cleaned and cleaned != "***":
            lines.append(cleaned)
    return "\n".join(lines)


def parse_labeled_sections(text: str, labels: list[str]):
    sections = {}
    pattern = re.compile(
        "|".join(f"(?:{label})" for label in labels),
        re.IGNORECASE,
    )
    matches = list(pattern.finditer(str(text or "")))
    for index, match in enumerate(matches):
        current = re.sub(r"\s+", " ", match.group(0)).strip(" ：:\n\t*")
        number_match = re.search(r"([12])", current)
        if not number_match:
            continue
        number = int(number_match.group(1))
        end = matches[index + 1].start() if index + 1 < len(matches) else len(str(text or ""))
        sections[number] = str(text or "")[match.end():end]
    return sections


STAGE_TITLE_LABEL_PATTERN = re.compile(
    r"(?im)^[ \t]*(?:[-*]\s*)?(?:\*\*)?商品标题[ \t]*([12])"
    r"[ \t]*[：:][ \t]*(?:\*\*)?[ \t]*(.*)$"
)
STAGE_BULLET_LABEL_PATTERN = re.compile(
    r"(?im)^[ \t]*(?:[-*]\s*)?(?:\*\*)?第[ \t]*([12])[ \t]*份"
    r"五点描述[ \t]*[：:][ \t]*(?:\*\*)?[ \t]*(.*)$"
)
STAGE_KEYWORD_LABEL_PATTERN = re.compile(
    r"(?im)^[ \t]*(?:[-*]\s*)?(?:\*\*)?整列搜索关键词"
    r"[ \t]*[：:][ \t]*(?:\*\*)?[ \t]*(.*)$"
)


def normalize_stage_reply(value) -> str:
    text = str(value or "").replace("\r\n", "\n").replace("\r", "\n")
    text = re.sub(r"```[A-Za-z0-9_-]*", "", text)
    return text.strip()


def extract_numbered_stage_sections(text: str, pattern: re.Pattern) -> dict[int, str]:
    source = normalize_stage_reply(text)
    matches = list(pattern.finditer(source))
    sections = {}
    for index, match in enumerate(matches):
        number = int(match.group(1))
        if number in sections:
            return {}
        end = matches[index + 1].start() if index + 1 < len(matches) else len(source)
        inline = match.group(2) or ""
        sections[number] = inline + "\n" + source[match.end():end]
    return sections


def clean_stage_section_lines(value: str) -> list[str]:
    lines = []
    for line in normalize_stage_reply(value).splitlines():
        cleaned = line.strip().strip("*").strip("`").strip()
        if not cleaned or cleaned == "***":
            continue
        if re.fullmatch(r"描述\s*[1-5](?:\s*[：:])?", cleaned):
            continue
        lines.append(cleaned)
    return lines


def split_stage_bullet_paragraphs(value: str) -> list[str]:
    body = normalize_stage_reply(value)
    paragraphs = []
    for block in re.split(r"\n[ \t]*\n+", body):
        lines = clean_stage_section_lines(block)
        if lines:
            paragraphs.append(re.sub(r"\s+", " ", " ".join(lines)).strip())
    if len(paragraphs) != 5:
        lines = clean_stage_section_lines(body)
        paragraphs = lines if len(lines) == 5 else []
    return paragraphs


def parse_stage_title_reply(value) -> list[str]:
    sections = extract_numbered_stage_sections(value, STAGE_TITLE_LABEL_PATTERN)
    if set(sections) != {1, 2}:
        return []
    titles = []
    for number in (1, 2):
        lines = clean_stage_section_lines(sections[number])
        title = re.sub(r"\s+", " ", " ".join(lines)).strip(" ,.-")
        if not title or "步骤" in title:
            return []
        titles.append(title)
    return titles


def parse_stage_bullet_reply(value) -> list[list[str]]:
    sections = extract_numbered_stage_sections(value, STAGE_BULLET_LABEL_PATTERN)
    if set(sections) != {1, 2}:
        return []
    result = []
    for number in (1, 2):
        paragraphs = split_stage_bullet_paragraphs(sections[number])
        if len(paragraphs) != 5 or any(not item for item in paragraphs):
            return []
        result.append(paragraphs)
    return result


def parse_stage_keyword_lines(value) -> list[str]:
    source = normalize_stage_reply(value)
    match = STAGE_KEYWORD_LABEL_PATTERN.search(source)
    if not match:
        return []
    body = (match.group(1) or "") + "\n" + source[match.end():]
    items = []
    for line in body.splitlines():
        cleaned = line.strip().strip("*").strip("`").strip()
        cleaned = re.sub(r"^(?:[-*•]\s*|\d+[.)、]\s*)", "", cleaned)
        if not cleaned or cleaned == "***":
            continue
        if re.fullmatch(r"(?:搜索)?关键词\s*\d+", cleaned, flags=re.IGNORECASE):
            continue
        items.append(cleaned)
    if len(items) < 2:
        inline = re.split(r"[,，、]", " ".join(items))
        items = [item.strip() for item in inline if item.strip()]
    return items


def parse_stage_keyword_reply(value) -> list[str]:
    keywords = parse_stage_keyword_lines(value)
    if len({item.casefold() for item in keywords}) != len(keywords):
        return []
    for keyword in keywords:
        english_words = re.findall(
            r"[A-Za-z0-9]+(?:['-][A-Za-z0-9]+)?",
            keyword,
        )
        has_arabic = bool(re.search(r"[\u0600-\u06ff]", keyword))
        if not has_arabic and not 2 <= len(english_words) <= 5:
            return []
    return keywords


def parse_stage_title_closest_reply(value) -> list[str]:
    sections = extract_numbered_stage_sections(value, STAGE_TITLE_LABEL_PATTERN)
    titles = []
    for number in (1, 2):
        lines = clean_stage_section_lines(sections.get(number, ""))
        title = re.sub(r"\s+", " ", " ".join(lines)).strip(" ,.-")
        titles.append(title)
    return titles


def parse_stage_bullet_closest_reply(value) -> list[list[str]]:
    sections = extract_numbered_stage_sections(value, STAGE_BULLET_LABEL_PATTERN)
    result = []
    for number in (1, 2):
        section = normalize_stage_reply(sections.get(number, ""))
        paragraphs = [
            re.sub(r"\s+", " ", " ".join(clean_stage_section_lines(block))).strip()
            for block in re.split(r"\n[ \t]*\n+", section)
        ]
        paragraphs = [item for item in paragraphs if item]
        if not paragraphs:
            paragraphs = clean_stage_section_lines(section)
        result.append(paragraphs[:5])
    return result


def parse_stage_keyword_closest_reply(value) -> list[str]:
    keywords = parse_stage_keyword_lines(value)
    if keywords:
        return keywords
    result = []
    for line in normalize_stage_reply(value).splitlines():
        cleaned = line.strip().strip("*").strip("`").strip()
        cleaned = re.sub(r"^(?:[-*•]\s*|\d+[.)、]\s*)", "", cleaned)
        if (
            not cleaned
            or cleaned == "***"
            or re.fullmatch(r"(?:搜索)?关键词\s*\d+", cleaned, re.IGNORECASE)
            or "：" in cleaned
            or ":" in cleaned
        ):
            continue
        result.append(cleaned)
    return result[:60]


def parse_ai_listing_candidates(result: dict) -> list[dict]:
    fallback = result.get("__validation_fallback__")
    if not isinstance(fallback, dict):
        fallback = {}
    titles = parse_stage_title_reply(result.get("title", ""))
    bullet_sets = parse_stage_bullet_reply(result.get("bullets", ""))
    keywords = parse_stage_keyword_reply(result.get("keywords", ""))
    if len(titles) != 2 and "title" in fallback:
        titles = parse_stage_title_closest_reply(result.get("title", ""))
    if len(bullet_sets) != 2 and "bullets" in fallback:
        bullet_sets = parse_stage_bullet_closest_reply(
            result.get("bullets", "")
        )
    if not keywords and "keywords" in fallback:
        keywords = parse_stage_keyword_closest_reply(
            result.get("keywords", "")
        )
    if len(titles) != 2 or len(bullet_sets) != 2 or not keywords:
        raise AIProviderError("AI 返回内容不符合四阶段 Prompt 输出契约，请重新生成")

    stage_labels = {
        "title": "标题生成",
        "bullets": "五点生成",
        "keywords": "关键词生成",
    }
    generation_issues = []
    for stage_key, info in fallback.items():
        if not isinstance(info, dict):
            continue
        label = stage_labels.get(stage_key, stage_key)
        for issue in info.get("issues") or []:
            generation_issues.append(
                {
                    "section": label,
                    "kind": "generation-validation",
                    "message": f"{label}：{issue}",
                }
            )
    candidates = []
    for index, (title, bullets) in enumerate(zip(titles, bullet_sets), start=1):
        padded_bullets = list(bullets[:5])
        padded_bullets.extend([""] * (5 - len(padded_bullets)))
        candidates.append(
            {
                "index": index,
                "title": title,
                "bullets": padded_bullets,
                "keywords": keywords,
                "needs_manual_adjustment": bool(fallback),
                "generation_issues": list(generation_issues),
            }
        )
    if not candidates:
        raise AIProviderError("AI 返回内容无法解析为 Listing 结果，请重新生成")
    return ensure_listing_bullet_emojis(candidates)


TITLE_COMMON_WORDS = {
    "a",
    "an",
    "and",
    "by",
    "for",
    "from",
    "in",
    "of",
    "on",
    "or",
    "the",
    "to",
    "with",
}
TITLE_DANGLING_CONNECTORS = {
    "and",
    "by",
    "for",
    "from",
    "in",
    "of",
    "on",
    "or",
    "the",
    "to",
    "with",
}


def _title_content_words(value: str) -> set[str]:
    return {
        word.casefold()
        for word in re.findall(r"[A-Za-z0-9]+(?:-[A-Za-z0-9]+)*", str(value or ""))
        if word.casefold() not in TITLE_COMMON_WORDS
    }


def _clean_title_phrase(value: str) -> str:
    text = str(value or "").replace("&", " and ")
    text = re.sub(r"[^A-Za-z0-9 .%-]", " ", text)
    text = re.sub(r"\.(?!\d)", " ", text)
    text = re.sub(r"\s+", " ", text)
    return text.strip(" .,-")


def _strip_dangling_title_connector(value: str) -> str:
    title = str(value or "").strip().rstrip(" ,.-")
    while " " in title:
        words = title.rsplit(" ", 1)
        if words[-1].casefold() not in TITLE_DANGLING_CONNECTORS:
            break
        title = words[0].rstrip(" ,.-")
    return title


def _collect_title_phrases(candidate: dict) -> list[str]:
    phrases = []
    seen = set()
    raw_phrases = []
    for bullet in candidate.get("bullets") or []:
        bullet_text = str(bullet or "")
        match = re.search(r"【([^】]+)】", bullet_text)
        if match:
            raw_phrases.append(match.group(1))
    raw_phrases.extend(candidate.get("keywords") or [])

    for raw_phrase in raw_phrases:
        phrase = _clean_title_phrase(raw_phrase)
        key = phrase.casefold()
        word_count = len(phrase.split())
        if (
            not phrase
            or key in seen
            or word_count < 2
            or len(phrase) > 70
        ):
            continue
        seen.add(key)
        phrases.append(phrase)
    return phrases


def complete_listing_title_lengths(
    product: dict,
    candidates: list[dict],
) -> list[dict]:
    added_count = 0
    for candidate in candidates:
        title = _strip_dangling_title_connector(candidate.get("title"))
        if not title:
            continue
        if len(title) > LISTING_TITLE_MAX_CHARS:
            shortened = title
            while len(shortened) > LISTING_TITLE_MAX_CHARS and " " in shortened:
                shortened = shortened.rsplit(" ", 1)[0].rstrip(" ,.-")
            shortened = _strip_dangling_title_connector(shortened)
            if len(shortened) <= LISTING_TITLE_MAX_CHARS:
                title = shortened
        used_words = _title_content_words(title)
        phrases = _collect_title_phrases(candidate)

        for phrase in phrases:
            title_length = len(title)
            if title_length >= LISTING_TITLE_TARGET_MIN_CHARS:
                break

            phrase_words = _title_content_words(phrase)
            new_words = phrase_words - used_words
            if not new_words:
                continue
            if len(new_words) == 1 and title_length < 165:
                continue

            separator = ", "
            expanded = f"{title}{separator}{phrase}"
            if len(expanded) > LISTING_TITLE_MAX_CHARS:
                continue
            title = expanded
            used_words.update(phrase_words)
            added_count += 1

        candidate["title"] = title

    if added_count:
        print(
            f"[title-length-completion] product={product.get('id')} "
            f"added={added_count}",
            flush=True,
        )
    return candidates


def build_title_length_repair_prompt(
    product: dict,
    candidates: list[dict],
    title_prompt: str,
    validation_config: dict | None = None,
) -> str:
    settings = _listing_validation_settings(validation_config)
    facts = {
        "brand": text_value(product.get("brand")),
        "english_core_keyword": text_value(product.get("english_keyword")),
        "important_keyword": (
            text_value(product.get("english_keyword"))
            or text_value(product.get("chinese_keyword"))
        ),
        "country": text_value(product.get("country")),
        "product_type": text_value(product.get("product_type")),
        "quantity": text_value(product.get("quantity")),
        "color": text_value(product.get("color")),
        "capacity": text_value(product.get("capacity")),
        "size": text_value(product.get("size")),
        "product_weight": text_value(product.get("product_weight")),
        "power": text_value(product.get("power")),
        "other": text_value(product.get("other")),
    }
    title_details = []
    for candidate in candidates:
        title = str(candidate.get("title") or "")
        length = len(title)
        if length < LISTING_TITLE_MIN_CHARS:
            adjustment = (
                f"当前{length}字符，至少需要增加"
                f"{LISTING_TITLE_MIN_CHARS - length}个字符；"
                f"必须调整到185至198字符"
            )
        elif length > LISTING_TITLE_MAX_CHARS:
            adjustment = (
                f"当前{length}字符，至少需要减少"
                f"{length - LISTING_TITLE_MAX_CHARS}个字符；"
                f"建议压缩到185-198字符"
            )
        else:
            adjustment = f"当前{length}字符，已满足范围"
        validation = validate_listing_candidate_sections(candidate, settings)
        issues = "；".join(validation["title"]["issues"]) or "无"
        source_phrases = _collect_title_phrases(candidate)[:8]
        title_details.append(
            f"商品标题 {candidate['index']}：{title}\n"
            f"当前精确长度：{length}字符；调整目标：{adjustment}\n"
            f"当前校验问题：{issues}\n"
            f"可用真实卖点短语：{json.dumps(source_phrases, ensure_ascii=False)}"
        )
    current_titles = "\n\n".join(title_details)
    return f"""
只修正下面两份亚马逊英文商品标题，不要重写五点描述或搜索关键词。

可使用的真实商品信息：
{json.dumps(facts, ensure_ascii=False)}

禁用词：
{json.dumps(settings.get("banned_words") or [], ensure_ascii=False)}

禁用品牌：
{json.dumps(settings.get("banned_brands") or [], ensure_ascii=False)}

当前标题：
{current_titles}

修正要求：
1. 每份标题必须为170至200个字符，必须优先达到185至198个字符。
2. 不允许缩短商品身份、核心关键词、关键参数和主要卖点。
3. 少于170字符时，从真实商品信息中补充参数、功能和精准使用场景。
4. 超过200字符时，删除重复词、泛化场景和低价值形容词。
5. 标题只能使用英文、数字、空格、逗号、连字符、小数点和百分号。
6. 必须消除“当前校验问题”中的全部违禁词和违禁品牌。
7. 不得输出少于170字符的标题，不要解释或输出字数计算过程。

严格按以下格式输出：
商品标题 1：
<修正后的标题>
商品标题 2：
<修正后的标题>
""".strip()


def repair_listing_title_lengths(
    product: dict,
    candidates: list[dict],
    title_prompt: str,
    usage_entries: list[dict],
    validation_config: dict | None = None,
    api_key_override: str = "",
) -> list[dict]:
    settings = _listing_validation_settings(validation_config)
    for attempt in range(1, MAX_TITLE_LENGTH_REPAIR_ATTEMPTS + 1):
        invalid = [
            candidate
            for candidate in candidates
            if not validate_listing_candidate_sections(
                candidate,
                settings,
            )["title"]["valid"]
        ]
        if not invalid:
            break

        prompts = [
            {
                "role": "user",
                "content": (
                    "你是严谨的亚马逊 Listing 标题编辑，只修改用户提供的标题，"
                    "不得虚构不存在的产品参数。必须按给出的精确字符差额修正。"
                    "\n\n"
                    + build_title_length_repair_prompt(
                        product,
                        invalid,
                        title_prompt,
                        settings,
                    )
                ),
            },
        ]
        try:
            repaired = call_ai_chat(
                prompts,
                usage_entries,
                purpose="title_repair",
                api_key_override=api_key_override,
            )
        except Exception:
            traceback.print_exc()
            break

        sections = parse_labeled_sections(
            repaired,
            [r"\**\s*商品标题\s*1\s*[：:]", r"\**\s*商品标题\s*2\s*[：:]"],
        )
        repaired_titles = {
            number: re.sub(
                r"\s+",
                " ",
                clean_model_text(title),
            ).strip()
            for number, title in sections.items()
        }
        for candidate in invalid:
            repaired_title = repaired_titles.get(int(candidate.get("index") or 0))
            if not repaired_title:
                continue
            current_distance = _listing_section_distance(
                candidate,
                "title",
                settings,
            )
            repaired_candidate = {
                **candidate,
                "title": repaired_title,
            }
            repaired_distance = _listing_section_distance(
                repaired_candidate,
                "title",
                settings,
            )
            if repaired_distance < current_distance:
                candidate["title"] = repaired_title
        print(
            f"[title-length-repair] product={product.get('id')} "
            f"attempt={attempt} remaining="
            f"{sum(1 for candidate in candidates if not validate_listing_candidate_sections(candidate, settings)['title']['valid'])}",
            flush=True,
        )
    short_candidates = [
        candidate
        for candidate in candidates
        if not validate_listing_candidate_sections(candidate, settings)["title"]["valid"]
        and len(str(candidate.get("title") or "")) < LISTING_TITLE_MIN_CHARS
    ]
    complete_listing_title_lengths(product, short_candidates)
    return candidates


def build_bullet_length_repair_prompt(
    product: dict,
    candidates: list[dict],
    bullet_prompt: str,
    validation_config: dict | None = None,
) -> str:
    settings = _listing_validation_settings(validation_config)
    candidate_details = []
    for candidate in candidates:
        bullets = [
            str(item or "").strip()
            for item in candidate.get("bullets") or []
        ]
        total = sum(len(item) for item in bullets)
        if total < LISTING_BULLET_TOTAL_MIN_CHARS:
            adjustment = (
                f"至少需要增加{1000 - total}个字符；"
                f"建议调整到1200-1600字符"
            )
        elif total > LISTING_BULLET_TOTAL_MAX_CHARS:
            adjustment = (
                f"至少需要减少{total - 2000}个字符；"
                f"建议压缩到1200-1600字符"
            )
        else:
            adjustment = "已满足范围"
        validation = validate_listing_candidate_sections(candidate, settings)
        issues = "；".join(validation["bullets"]["issues"]) or "无"
        candidate_details.append(
            "\n".join(
                [
                    f"第{candidate['index']}份五点描述：",
                    f"当前合计精确长度：{total}字符",
                    f"各条长度：{[len(item) for item in bullets]}",
                    f"调整目标：{adjustment}",
                    f"当前校验问题：{issues}",
                    *[
                        f"描述{index + 1}：{item}"
                        for index, item in enumerate(bullets)
                    ],
                ]
            )
        )
    return f"""
只修正下面两份亚马逊五点描述的字符长度和内容充实度。
不要修改商品标题，不要重写搜索关键词。

原始五点规则：
{bullet_prompt}

商品信息：
{json.dumps({
    "brand": text_value(product.get("brand")),
    "english_core_keyword": text_value(product.get("english_keyword")),
    "country": text_value(product.get("country")),
    "quantity": text_value(product.get("quantity")),
    "color": text_value(product.get("color")),
    "capacity": text_value(product.get("capacity")),
    "size": text_value(product.get("size")),
    "product_weight": text_value(product.get("product_weight")),
    "power": text_value(product.get("power")),
    "other": text_value(product.get("other")),
}, ensure_ascii=False)}

禁用词：
{json.dumps(settings.get("banned_words") or [], ensure_ascii=False)}

禁用品牌：
{json.dumps(settings.get("banned_brands") or [], ensure_ascii=False)}

待修正内容：
{chr(10).join(candidate_details)}

修正要求：
1. 每份必须恰好5条，每条保留一个Emoji、【英文核心卖点关键词】和“-”描述。
2. 每条目标230至340个字符，每份5条合计目标1200至1600字符。
3. 合计少于1000字符时，补充真实参数、使用场景和可验证收益。
4. 合计超过2000字符时，删除重复表达和低价值形容词。
5. 每条至少包含5个清晰短句。
6. 必须消除“当前校验问题”中的全部违禁词和违禁品牌。
7. 不得虚构参数，不得输出分析、字符计算或额外文字。

严格按以下格式输出：
第1份五点描述：
描述1
描述2
描述3
描述4
描述5
第2份五点描述：
描述1
描述2
描述3
描述4
描述5
""".strip()


def parse_bullet_candidates(text: str) -> dict[int, list[str]]:
    bullet_sets = parse_stage_bullet_reply(text)
    if len(bullet_sets) != 2:
        return {}
    return {1: bullet_sets[0], 2: bullet_sets[1]}


def _starts_with_emoji(value: str) -> bool:
    text = str(value or "").lstrip()
    if not text:
        return False
    first = text[0]
    codepoint = ord(first)
    return (
        0x1F000 <= codepoint <= 0x1FAFF
        or 0x2600 <= codepoint <= 0x27BF
        or 0x2B00 <= codepoint <= 0x2BFF
        or codepoint in {0x00A9, 0x00AE, 0x2122}
    )


def ensure_listing_bullet_emojis(candidates: list[dict]) -> list[dict]:
    added_count = 0
    for candidate in candidates:
        bullets = candidate.get("bullets")
        if not isinstance(bullets, list):
            continue
        normalized = []
        for index, item in enumerate(bullets):
            text = str(item or "").strip()
            if text and not _starts_with_emoji(text):
                emoji = LISTING_BULLET_EMOJIS[index % len(LISTING_BULLET_EMOJIS)]
                separator = "" if text.startswith("【") else " "
                text = f"{emoji}{separator}{text}"
                added_count += 1
            normalized.append(text)
        candidate["bullets"] = normalized
    if added_count:
        print(
            f"[bullet-emoji-repair] added={added_count}",
            flush=True,
        )
    return candidates


def repair_listing_bullet_lengths(
    product: dict,
    candidates: list[dict],
    bullet_prompt: str,
    usage_entries: list[dict],
    validation_config: dict | None = None,
    api_key_override: str = "",
) -> list[dict]:
    settings = _listing_validation_settings(validation_config)
    ensure_listing_bullet_emojis(candidates)
    if not bullet_prompt:
        return candidates
    for attempt in range(1, MAX_BULLET_LENGTH_REPAIR_ATTEMPTS + 1):
        invalid = [
            candidate
            for candidate in candidates
            if not validate_listing_candidate_sections(
                candidate,
                settings,
            )["bullets"]["valid"]
        ]
        if not invalid:
            break
        prompts = [
            {
                "role": "user",
                "content": (
                    "你是严谨的亚马逊五点描述编辑，只修改提供的五点描述，"
                    "必须按精确字符差额补充事实信息，不得虚构产品参数。"
                    "\n\n"
                    + build_bullet_length_repair_prompt(
                        product,
                        invalid,
                        bullet_prompt,
                        settings,
                    )
                ),
            },
        ]
        try:
            repaired = call_ai_chat(
                prompts,
                usage_entries,
                purpose="bullet_repair",
                api_key_override=api_key_override,
            )
        except Exception:
            traceback.print_exc()
            break
        repaired_sets = parse_bullet_candidates(repaired)
        for candidate in invalid:
            bullets = repaired_sets.get(int(candidate.get("index") or 0))
            if not bullets or len(bullets) != 5:
                continue
            ensure_listing_bullet_emojis(
                [{"bullets": bullets}]
            )
            current_distance = _listing_section_distance(
                candidate,
                "bullets",
                settings,
            )
            repaired_candidate = {
                **candidate,
                "bullets": bullets,
            }
            repaired_distance = _listing_section_distance(
                repaired_candidate,
                "bullets",
                settings,
            )
            if repaired_distance < current_distance:
                candidate["bullets"] = bullets
        print(
            f"[bullet-length-repair] product={product.get('id')} "
            f"attempt={attempt} remaining="
            f"{sum(1 for candidate in candidates if not validate_listing_candidate_sections(candidate, settings)['bullets']['valid'])}",
            flush=True,
        )
    return ensure_listing_bullet_emojis(candidates)


def parse_listing_keywords(value) -> list[str]:
    return parse_stage_keyword_lines(value)


def inspect_listing_stage_reply(stage_key: str, answer: str) -> dict:
    text = str(answer or "").strip()
    if not text:
        return {
            "valid": False,
            "issues": ["AI 返回内容为空"],
            "details": {},
        }
    if stage_key == "learning":
        normalized = re.sub(r"\s+", " ", text).casefold()
        matched_markers = [
            marker
            for marker in ("学习完成", "已学习完毕", "learning complete")
            if marker in normalized
        ]
        return {
            "valid": bool(matched_markers),
            "issues": []
            if matched_markers
            else ["未识别到学习完成标识"],
            "details": {
                "matched_markers": matched_markers,
                "reply_chars": len(text),
            },
        }
    if stage_key == "title":
        sections = extract_numbered_stage_sections(
            text,
            STAGE_TITLE_LABEL_PATTERN,
        )
        issues = []
        title_lengths = {}
        if set(sections) != {1, 2}:
            issues.append(
                "标题编号段不完整或重复，要求商品标题1和商品标题2各一个"
            )
        for number in (1, 2):
            if number not in sections:
                continue
            title = re.sub(
                r"\s+",
                " ",
                " ".join(clean_stage_section_lines(sections[number])),
            ).strip(" ,.-")
            title_lengths[str(number)] = len(title)
            if not title:
                issues.append(f"商品标题{number}为空")
            elif "步骤" in title:
                issues.append(f"商品标题{number}混入步骤说明")
        return {
            "valid": not issues,
            "issues": issues,
            "details": {"title_lengths": title_lengths},
        }
    if stage_key == "bullets":
        sections = extract_numbered_stage_sections(
            text,
            STAGE_BULLET_LABEL_PATTERN,
        )
        issues = []
        bullet_counts = {}
        if set(sections) != {1, 2}:
            issues.append(
                "五点编号段不完整或重复，要求第1份和第2份各一个"
            )
        for number in (1, 2):
            if number not in sections:
                continue
            paragraphs = split_stage_bullet_paragraphs(sections[number])
            bullet_counts[str(number)] = len(paragraphs)
            if len(paragraphs) != 5:
                issues.append(
                    f"第{number}份五点应为5条，当前识别为{len(paragraphs)}条"
                )
            elif any(not item for item in paragraphs):
                issues.append(f"第{number}份五点存在空条目")
        return {
            "valid": not issues,
            "issues": issues,
            "details": {"bullet_counts": bullet_counts},
        }
    if stage_key == "keywords":
        keywords = parse_stage_keyword_lines(text)
        issues = []
        if not STAGE_KEYWORD_LABEL_PATTERN.search(normalize_stage_reply(text)):
            issues.append("缺少“整列搜索关键词：”标签")
        duplicate_keywords = sorted(
            {
                keyword
                for keyword in keywords
                if [item.casefold() for item in keywords].count(
                    keyword.casefold()
                ) > 1
            }
        )
        if duplicate_keywords:
            issues.append("关键词重复：" + "、".join(duplicate_keywords))
        invalid_word_counts = []
        for keyword in keywords:
            english_words = re.findall(
                r"[A-Za-z0-9]+(?:['-][A-Za-z0-9]+)?",
                keyword,
            )
            has_arabic = bool(re.search(r"[\u0600-\u06ff]", keyword))
            if not has_arabic and not 2 <= len(english_words) <= 5:
                invalid_word_counts.append(
                    f"{keyword}({len(english_words)}词)"
                )
        if invalid_word_counts:
            issues.append(
                "英文关键词单词数应为2-5个：" + "、".join(invalid_word_counts)
            )
        return {
            "valid": not issues,
            "issues": issues,
            "details": {
                "keyword_count": len(keywords),
                "total_chars": sum(len(item) for item in keywords),
            },
        }
    return {
        "valid": False,
        "issues": [f"未知阶段：{stage_key}"],
        "details": {},
    }


def validate_listing_stage_reply(stage_key: str, answer: str) -> bool:
    return bool(inspect_listing_stage_reply(stage_key, answer)["valid"])


def build_keyword_validation_repair_prompt(
    product: dict,
    candidate: dict,
    keyword_prompt: str,
    validation_config: dict | None = None,
) -> str:
    settings = _listing_validation_settings(validation_config)
    keywords = [
        str(item or "").strip()
        for item in candidate.get("keywords") or []
        if str(item or "").strip()
    ]
    validation = validate_listing_candidate_sections(candidate, settings)
    keyword_validation = validation["keywords"]
    return f"""
只修正下面这份亚马逊英文搜索关键词（ST词），不要修改标题，不要修改五点描述。

原始ST词规则：
{keyword_prompt}

商品信息：
{json.dumps({
    "brand": text_value(product.get("brand")),
    "english_core_keyword": text_value(product.get("english_keyword")),
    "important_keyword": (
        text_value(product.get("english_keyword"))
        or text_value(product.get("chinese_keyword"))
    ),
    "country": text_value(product.get("country")),
}, ensure_ascii=False)}

禁用词：
{json.dumps(settings.get("banned_words") or [], ensure_ascii=False)}

禁用品牌：
{json.dumps(settings.get("banned_brands") or [], ensure_ascii=False)}

当前ST词：
{json.dumps(keywords, ensure_ascii=False)}

当前数量：{len(keywords)}个
当前精确合计长度：{keyword_validation["total_length"]}字符
当前校验问题：{"；".join(keyword_validation["issues"]) or "无"}

修正要求：
1. ST词合计必须为200至500个字符，优先调整到320至420个字符。
2. 必须消除“当前校验问题”中的全部违禁词和违禁品牌。
3. 只输出英文搜索关键词，每行一个，不要解释或输出检查过程。
4. 不要输出标题、五点描述或其他文字。

严格按以下格式输出：
整列搜索关键词：
关键词1
关键词2
关键词3
""".strip()


def repair_listing_keyword_lengths(
    product: dict,
    candidates: list[dict],
    keyword_prompt: str,
    usage_entries: list[dict],
    validation_config: dict | None = None,
    api_key_override: str = "",
) -> list[dict]:
    settings = _listing_validation_settings(validation_config)
    invalid_groups: dict[tuple[str, ...], list[dict]] = {}
    for candidate in candidates:
        validation = validate_listing_candidate_sections(candidate, settings)
        if validation["keywords"]["valid"]:
            continue
        key = tuple(
            str(item or "").strip()
            for item in candidate.get("keywords") or []
        )
        invalid_groups.setdefault(key, []).append(candidate)

    group_number = 0
    for candidates_in_group in invalid_groups.values():
        group_number += 1
        for attempt in range(1, MAX_KEYWORD_LENGTH_REPAIR_ATTEMPTS + 1):
            representative = candidates_in_group[0]
            if validate_listing_candidate_sections(
                representative,
                settings,
            )["keywords"]["valid"]:
                break
            prompts = [
                {
                    "role": "user",
                    "content": (
                        "你是严谨的亚马逊搜索关键词编辑，只修改ST词，"
                        "不得虚构单词，不得输出标题或五点描述。"
                        "\n\n"
                        + build_keyword_validation_repair_prompt(
                            product,
                            representative,
                            keyword_prompt,
                            settings,
                        )
                    ),
                },
            ]
            try:
                repaired = call_ai_chat(
                    prompts,
                    usage_entries,
                    purpose="keyword_repair",
                    api_key_override=api_key_override,
                )
            except Exception:
                traceback.print_exc()
                break
            repaired_keywords = parse_listing_keywords(repaired)
            if not repaired_keywords:
                continue

            accepted = False
            for candidate in candidates_in_group:
                current_distance = _listing_section_distance(
                    candidate,
                    "keywords",
                    settings,
                )
                repaired_candidate = {
                    **candidate,
                    "keywords": repaired_keywords,
                }
                repaired_distance = _listing_section_distance(
                    repaired_candidate,
                    "keywords",
                    settings,
                )
                if repaired_distance < current_distance:
                    candidate["keywords"] = list(repaired_keywords)
                    accepted = True
            print(
                f"[keyword-length-repair] product={product.get('id')} "
                f"group={group_number} attempt={attempt} "
                f"remaining="
                f"{sum(1 for candidate in candidates_in_group if not validate_listing_candidate_sections(candidate, settings)['keywords']['valid'])}",
                flush=True,
            )
            if not accepted:
                continue

    return candidates


def repair_listing_validation_sections(
    product: dict,
    candidates: list[dict],
    prompts: dict,
    usage_entries: list[dict],
    validation_config: dict | None = None,
    api_key_override: str = "",
) -> list[dict]:
    settings = _listing_validation_settings(validation_config)
    candidates = repair_listing_title_lengths(
        product,
        candidates,
        prompts.get("title", ""),
        usage_entries,
        settings,
        api_key_override,
    )
    candidates = repair_listing_bullet_lengths(
        product,
        candidates,
        prompts.get("bullets", ""),
        usage_entries,
        settings,
        api_key_override,
    )
    return repair_listing_keyword_lengths(
        product,
        candidates,
        prompts.get("keywords", ""),
        usage_entries,
        settings,
        api_key_override,
    )


def save_ai_listing_prompt(product_id: int, prompts: dict) -> None:
    connection = connect_db()
    try:
        with connection.cursor() as cursor:
            cursor.execute(
                "UPDATE erp_amazon_product SET ai_listing_prompt_json=%s WHERE id=%s",
                (json.dumps(prompts, ensure_ascii=False), product_id),
            )
        connection.commit()
    finally:
        connection.close()


def save_ai_listing_candidates(product_id: int, candidates: list[dict]) -> None:
    connection = connect_db()
    try:
        with connection.cursor() as cursor:
            cursor.execute(
                """
                UPDATE erp_amazon_product
                SET ai_listing_candidates_json=%s,
                    ai_listing_generated_at=%s
                WHERE id=%s
                """,
                (
                    json.dumps(candidates, ensure_ascii=False),
                    datetime.now(),
                    product_id,
                ),
            )
        connection.commit()
    except Exception:
        connection.rollback()
        raise
    finally:
        connection.close()


def apply_ai_listing_selection_to_candidates(
    candidates: list[dict],
    selection: dict,
) -> list[dict]:
    if not isinstance(candidates, list) or not isinstance(selection, dict):
        return candidates
    updated = [
        dict(candidate) if isinstance(candidate, dict) else candidate
        for candidate in candidates
    ]
    raw_sources = selection.get("component_sources")
    sources = raw_sources if isinstance(raw_sources, dict) else {}

    def candidate_for(field: str):
        try:
            source_index = int(
                sources.get(field) or selection.get("index") or 0
            )
        except (TypeError, ValueError):
            source_index = 0
        if source_index <= 0:
            return None
        for position, candidate in enumerate(updated, start=1):
            if not isinstance(candidate, dict):
                continue
            try:
                candidate_index = int(candidate.get("index") or position)
            except (TypeError, ValueError):
                candidate_index = position
            if candidate_index == source_index:
                return candidate
        return None

    title = str(selection.get("title") or "").strip()
    if title:
        candidate = candidate_for("title")
        if candidate is not None:
            candidate["title"] = title

    bullets = selection.get("bullets")
    if isinstance(bullets, list):
        bullets = [
            str(item).strip()
            for item in bullets
            if str(item).strip()
        ][:5]
        if bullets:
            candidate = candidate_for("bullets")
            if candidate is not None:
                candidate["bullets"] = bullets

    keywords = selection.get("keywords")
    if isinstance(keywords, list):
        keywords = [
            str(item).strip()
            for item in keywords
            if str(item).strip()
        ][:100]
        if keywords:
            candidate = candidate_for("keywords")
            if candidate is not None:
                candidate["keywords"] = keywords
    return updated


def save_ai_listing_selection(
    product_id: int,
    variant_index: int,
    selection: dict,
    audit_callback=None,
) -> dict:
    bullets = selection.get("bullets") or []
    if isinstance(bullets, str):
        bullets = [line.strip() for line in bullets.splitlines() if line.strip()]
    if not isinstance(bullets, list):
        bullets = []
    title = str(selection.get("title") or "").strip()
    bullets = [str(item).strip() for item in bullets if str(item).strip()][:5]
    raw_keywords = selection.get("keywords") or []
    if isinstance(raw_keywords, str):
        raw_keywords = re.split(r"\r?\n|、|，|,", raw_keywords)
    keywords = [
        str(item).strip()
        for item in raw_keywords
        if str(item).strip()
    ][:100] if isinstance(raw_keywords, list) else []
    if not title or len(title) > 500:
        raise ImportValidationError("Listing 标题不能为空且不能超过 500 字符")
    if not bullets or any(len(item) > 1000 for item in bullets):
        raise ImportValidationError("Listing 五点应为 1-5 条且每条不超过 1000 字符")
    if any(len(item) > 200 for item in keywords):
        raise ImportValidationError("单个搜索关键词不能超过 200 字符")
    raw_sources = selection.get("component_sources")
    component_sources = {}
    if isinstance(raw_sources, dict):
        for field in ("title", "bullets", "keywords"):
            try:
                source_index = int(raw_sources.get(field) or 0)
            except (TypeError, ValueError):
                source_index = 0
            if source_index > 0:
                component_sources[field] = source_index
    normalized = {
        "index": variant_index,
        "title": title,
        "bullets": bullets,
        "keywords": keywords,
        "component_sources": component_sources,
    }
    now = datetime.now()
    connection = connect_db()
    try:
        with connection.cursor() as cursor:
            cursor.execute(
                """
                SELECT id, ai_listing_candidates_json
                FROM erp_amazon_product
                WHERE id=%s
                FOR UPDATE
                """,
                (product_id,),
            )
            product = cursor.fetchone()
            if not product:
                raise ImportValidationError("商品不存在或已被删除", 404)
            candidates_json = product.get("ai_listing_candidates_json")
            try:
                candidates = json.loads(candidates_json or "[]")
            except (TypeError, ValueError):
                candidates = None
            if isinstance(candidates, list):
                candidates_json = json.dumps(
                    apply_ai_listing_selection_to_candidates(
                        candidates,
                        normalized,
                    ),
                    ensure_ascii=False,
                )
            cursor.execute(
                """
                UPDATE erp_amazon_product
                SET ai_listing_selected_json=%s,
                    ai_listing_selected_variant=%s,
                    upload_listing_json=%s,
                    ai_listing_candidates_json=%s,
                    updated_at=%s
                WHERE id=%s
                """,
                (
                    json.dumps(normalized, ensure_ascii=False),
                    variant_index,
                    json.dumps(normalized, ensure_ascii=False),
                    candidates_json,
                    now,
                    product_id,
                ),
            )
            if audit_callback:
                audit_callback(cursor)
        connection.commit()
    except Exception:
        connection.rollback()
        raise
    finally:
        connection.close()
    return normalized


def save_product_upload_store(
    product_id: int,
    value: str,
    audit_callback=None,
) -> dict:
    if value not in {"开", "关"}:
        raise ImportValidationError("上传开关只能是“开”或“关”")
    now = datetime.now()
    connection = connect_db()
    try:
        with connection.cursor() as cursor:
            cursor.execute(
                """
                SELECT id, upload_store
                FROM erp_amazon_product
                WHERE id=%s
                FOR UPDATE
                """,
                (product_id,),
            )
            product = cursor.fetchone()
            if not product:
                raise ImportValidationError("商品不存在或已被删除", 404)
            cursor.execute(
                """
                UPDATE erp_amazon_product
                SET upload_store=%s, updated_at=%s
                WHERE id=%s
                """,
                (value, now, product_id),
            )
            if audit_callback:
                audit_callback(cursor)
        connection.commit()
    except Exception:
        connection.rollback()
        raise
    finally:
        connection.close()
    return {
        "id": product_id,
        "upload_store": value,
        "updated_at": now.strftime("%Y-%m-%d %H:%M:%S"),
    }


def upload_video_condition(
    row: dict,
    *,
    require_product_inputs: bool | None = None,
) -> dict:
    if require_product_inputs is None:
        require_product_inputs = (
            text_value(row.get("upload_video")) == "开"
        )
    product_type = text_value(row.get("product_type"))
    if product_type != "老品":
        return {
            "allowed": False,
            "permanent": True,
            "reason": (
                "新品没有视频来源，无法开启开关"
                if product_type == "新品"
                else "非老品没有视频来源，无法开启开关"
            ),
        }
    if (
        not text_value(row.get("original_asin"))
        or not text_value(row.get("original_country"))
    ) and not text_value(row.get("m3u8_url")):
        return {
            "allowed": False,
            "permanent": True,
            "reason": "老品缺少原链接网址，无法抓取视频来源",
        }
    if (
        text_value(row.get("image_scrape_status")) == "success"
        and not text_value(row.get("m3u8_url"))
    ):
        return {
            "allowed": False,
            "permanent": True,
            "reason": "原链接没有视频，开关无法开启",
        }

    reasons = []
    if not text_value(row.get("m3u8_url")):
        image_status = text_value(row.get("image_scrape_status"))
        reasons.append(
            {
                "pending": "等待原链接抓取视频链接",
                "running": "正在原链接抓取视频链接",
                "failed": "原链接抓取失败，无法确认视频来源",
            }.get(image_status, "原链接抓取尚未完成")
        )
    if require_product_inputs:
        missing_video_fields = []
        if not text_value(row.get("brand")):
            missing_video_fields.append("品牌")
        if not text_value(row.get("english_keyword")):
            missing_video_fields.append("英文核心关键词")
        if missing_video_fields:
            reasons.append(
                "缺少" + "、".join(missing_video_fields)
            )
    prerequisite_reason = ad_open_prerequisite_reason(row)
    if prerequisite_reason:
        return {
            "allowed": False,
            "permanent": False,
            "reason": prerequisite_reason,
        }
    return {
        "allowed": not reasons,
        "permanent": False,
        "reason": "；".join(reasons),
    }


def sync_upload_video_switch(
    cursor,
    product_id: int,
    now: datetime | None = None,
) -> dict:
    cursor.execute(
        """
        SELECT product_type, m3u8_url, ai_listing, upload_store,
               restock_test, restock_test_result, restock_test_asin,
               sp_auto_pick, sp_manual_asin,
               sp_manual_keyword, sd_asin, sd_audience, upload_video
        FROM erp_amazon_product
        WHERE id=%s
        FOR UPDATE
        """,
        (product_id,),
    )
    product = cursor.fetchone()
    if not product:
        return {"id": product_id, "upload_video": "关", "allowed": False}
    # 开关只由老品、视频链接和 ASIN 等自动开启条件派生。
    # 品牌、英文关键词是开关开启后的上传资格，不能反过来关闭开关。
    check = upload_video_condition(
        product,
        require_product_inputs=False,
    )
    next_value = "开" if check["allowed"] else "关"
    updated_at = now or datetime.now()
    if product.get("upload_video") != next_value:
        cursor.execute(
            """
            UPDATE erp_amazon_product
            SET upload_video=%s, updated_at=%s
            WHERE id=%s
            """,
            (next_value, updated_at, product_id),
        )
    return {
        "id": product_id,
        "upload_video": next_value,
        "allowed": check["allowed"],
        "permanent": check.get("permanent", False),
        "reason": check["reason"],
    }


def sync_auto_upload_video_switches(
    now: datetime | None = None,
    limit: int = 500,
) -> int:
    current = now or datetime.now()
    connection = connect_db()
    try:
        with connection.cursor() as cursor:
            cursor.execute(
                """
                SELECT id, product_type, m3u8_url,
                       original_asin, original_country,
                       image_scrape_status, ai_listing, upload_store,
                       restock_test, restock_test_result, restock_test_asin,
                       sp_auto_pick, sp_manual_asin,
                       sp_manual_keyword, sd_asin, sd_audience
                FROM erp_amazon_product
                WHERE product_type='老品'
                  AND COALESCE(upload_video, '') <> '开'
                  AND TRIM(COALESCE(m3u8_url, '')) <> ''
                ORDER BY id
                LIMIT %s
                """,
                (max(1, int(limit)),),
            )
            products = cursor.fetchall()
            updated = 0
            for product in products:
                check = upload_video_condition(
                    product,
                    require_product_inputs=False,
                )
                if not check["allowed"]:
                    continue
                cursor.execute(
                    """
                    UPDATE erp_amazon_product
                    SET upload_video='开', updated_at=%s
                    WHERE id=%s AND COALESCE(upload_video, '') <> '开'
                    """,
                    (current, product["id"]),
                )
                updated += cursor.rowcount
        connection.commit()
    except Exception:
        connection.rollback()
        raise
    finally:
        connection.close()
    return updated


def save_product_upload_video_switch(
    product_id: int,
    value: str,
    audit_callback=None,
) -> dict:
    if value not in SWITCH_VALUES:
        raise ImportValidationError("上传视频开关只能是“开”或“关”")
    now = datetime.now()
    connection = connect_db()
    try:
        with connection.cursor() as cursor:
            cursor.execute(
                """
                SELECT product_type, m3u8_url, ai_listing, upload_store,
                       restock_test, restock_test_result, restock_test_asin,
                       sp_auto_pick, sp_manual_asin,
                       sp_manual_keyword, sd_asin, sd_audience, upload_video
                FROM erp_amazon_product
                WHERE id=%s
                FOR UPDATE
                """,
                (product_id,),
            )
            product = cursor.fetchone()
            if not product:
                raise ImportValidationError("商品不存在或已被删除", 404)
            check = upload_video_condition(
                product,
                require_product_inputs=False,
            )
            if value == "开" and not check["allowed"]:
                raise ImportValidationError(
                    f"当前数据不可上传视频：{check['reason']}",
                    409,
                )
            cursor.execute(
                """
                UPDATE erp_amazon_product
                SET upload_video=%s, updated_at=%s
                WHERE id=%s
                """,
                (value, now, product_id),
            )
            if audit_callback:
                audit_callback(cursor)
        connection.commit()
    except Exception:
        connection.rollback()
        raise
    finally:
        connection.close()
    return {
        "id": product_id,
        "upload_video": value,
        "updated_at": now.strftime("%Y-%m-%d %H:%M:%S"),
    }


def save_product_upload_video_data(
    product_id: int,
    payload: dict,
    audit_callback=None,
) -> dict:
    """上传视频表的数据调整只允许修改英文核心关键词和品牌。"""

    if not isinstance(payload, dict):
        raise ImportValidationError("上传视频调整数据格式错误")
    allowed_fields = {"brand", "english_keyword"}
    unknown_fields = sorted(set(payload) - allowed_fields)
    if unknown_fields:
        raise ImportValidationError(
            "上传视频数据调整只允许修改英文核心关键词和品牌"
        )
    missing_fields = sorted(allowed_fields - set(payload))
    if missing_fields:
        raise ImportValidationError("请同时提交英文核心关键词和品牌")
    brand = normalize_cell(payload.get("brand"))
    english_keyword = normalize_cell(payload.get("english_keyword"))
    if not brand:
        raise ImportValidationError("品牌不能为空")
    if len(brand) > 100:
        raise ImportValidationError("品牌不能超过 100 个字符")
    if not english_keyword:
        raise ImportValidationError("英文核心关键词不能为空")
    if len(english_keyword) > 500:
        raise ImportValidationError("英文核心关键词不能超过 500 个字符")

    now = datetime.now()
    connection = connect_db()
    try:
        with connection.cursor() as cursor:
            cursor.execute(
                "SELECT id FROM erp_amazon_product WHERE id=%s FOR UPDATE",
                (product_id,),
            )
            if not cursor.fetchone():
                raise ImportValidationError("商品不存在或已被删除", 404)
            cursor.execute(
                """
                UPDATE erp_amazon_product
                SET brand=%s,
                    english_keyword=%s,
                    updated_at=%s
                WHERE id=%s
                """,
                (brand, english_keyword, now, product_id),
            )
            if audit_callback:
                audit_callback(cursor)
        connection.commit()
    except Exception:
        connection.rollback()
        raise
    finally:
        connection.close()
    return {
        "id": product_id,
        "brand": brand,
        "english_keyword": english_keyword,
        "updated_at": now.strftime("%Y-%m-%d %H:%M:%S"),
    }


def reset_product_upload(
    product_id: int,
    audit_callback=None,
) -> dict:
    """清空本次上传记录，供影刀 RPA 重新生成并上传文件。"""

    connection = connect_db()
    try:
        with connection.cursor() as cursor:
            cursor.execute(
                """
                SELECT id, upload_result, upload_file_name
                FROM erp_amazon_product
                WHERE id=%s
                FOR UPDATE
                """,
                (product_id,),
            )
            product = cursor.fetchone()
            if not product:
                raise ImportValidationError("商品不存在或已被删除", 404)
            result = str(product.get("upload_result") or "").strip()
            if not result or result.casefold() in {"未上传", "idle"}:
                raise ImportValidationError("当前商品尚未上传，无需重新上传", 409)
            cursor.execute(
                """
                UPDATE erp_amazon_product
                SET upload_result='未上传',
                    upload_file_name='',
                    upload_time=NULL
                WHERE id=%s
                """,
                (product_id,),
            )
            clear_rpa_claim_rows(
                cursor,
                "erp_amazon_rpa_upload_claim",
                "product_id=%s",
                (product_id,),
            )
            if audit_callback:
                audit_callback(cursor)
        connection.commit()
    except Exception:
        connection.rollback()
        raise
    finally:
        connection.close()
    return {
        "id": product_id,
        "upload_result": "未上传",
        "upload_file_name": "",
        "upload_time": None,
    }


def reset_product_upload_video(
    product_id: int,
    audit_callback=None,
) -> dict:
    connection = connect_db()
    try:
        with connection.cursor() as cursor:
            cursor.execute(
                """
                SELECT id, upload_video_result, upload_video_file_name
                FROM erp_amazon_product
                WHERE id=%s
                FOR UPDATE
                """,
                (product_id,),
            )
            product = cursor.fetchone()
            if not product:
                raise ImportValidationError("商品不存在或已被删除", 404)
            result = str(
                product.get("upload_video_result") or ""
            ).strip()
            if not result or result.casefold() in {"未上传", "idle"}:
                raise ImportValidationError(
                    "当前商品尚未上传视频，无需重新上传",
                    409,
                )
            cursor.execute(
                """
                UPDATE erp_amazon_product
                SET upload_video_result='未上传',
                    upload_video_file_name='',
                    upload_video_time=NULL
                WHERE id=%s
                """,
                (product_id,),
            )
            clear_rpa_claim_rows(
                cursor,
                "erp_amazon_rpa_upload_video_claim",
                "product_id=%s",
                (product_id,),
            )
            if audit_callback:
                audit_callback(cursor)
        connection.commit()
    except Exception:
        connection.rollback()
        raise
    finally:
        connection.close()
    return {
        "id": product_id,
        "upload_video_result": "未上传",
        "upload_video_file_name": "",
        "upload_video_time": None,
    }


def save_product_restock_test(
    product_id: int,
    value: str,
    audit_callback=None,
) -> dict:
    if value not in {"开", "关"}:
        raise ImportValidationError("发补货开关只能是“开”或“关”")
    connection = connect_db()
    try:
        with connection.cursor() as cursor:
            cursor.execute(
                """
                SELECT id, restock_test
                FROM erp_amazon_product
                WHERE id=%s
                FOR UPDATE
                """,
                (product_id,),
            )
            product = cursor.fetchone()
            if not product:
                raise ImportValidationError("商品不存在或已被删除", 404)
            cursor.execute(
                """
                UPDATE erp_amazon_product
                SET restock_test=%s
                WHERE id=%s
                """,
                (value, product_id),
            )
            if audit_callback:
                audit_callback(cursor)
        connection.commit()
    except Exception:
        connection.rollback()
        raise
    finally:
        connection.close()
    return {
        "id": product_id,
        "restock_test": value,
    }


def normalize_ad_open_campaign_type(value) -> str:
    campaign_type = (
        str(value or "")
        .replace("\r", "")
        .replace("\n", "")
        .replace("（禁用）", "")
        .replace("(禁用)", "")
        .strip()
    )
    return re.sub(r"-广告组$", "", campaign_type).strip()


def ad_open_flow_mode(row: dict) -> str:
    ai_listing = text_value(row.get("ai_listing"))
    upload_store = text_value(row.get("upload_store"))
    restock_test = text_value(row.get("restock_test"))
    if ai_listing == "开":
        return "ai"
    if ai_listing != "关":
        return "invalid"
    if upload_store == "开":
        return "upload"
    if upload_store != "关":
        return "invalid"
    if restock_test == "开":
        return "restock"
    if restock_test != "关":
        return "invalid"
    if any(text_value(row.get(field)) == "开" for field in AD_SWITCH_FIELDS):
        return "ad"
    return "idle"


def ad_open_prerequisite_reason(row: dict) -> str:
    mode = ad_open_flow_mode(row)
    asin = normalize_asin_value(row.get("restock_test_asin"))
    if asin:
        return ""
    if mode == "upload":
        return "上传店铺尚未生成 ASIN"
    return "缺少 ASIN"


def save_product_ad_open_switch(
    product_id: int,
    campaign_type: str,
    value: str,
    audit_callback=None,
) -> dict:
    if value not in SWITCH_VALUES:
        raise ImportValidationError("开广告开关只能是“开”或“关”")
    normalized_type = normalize_ad_open_campaign_type(campaign_type)
    field = AD_OPEN_SWITCH_FIELDS.get(normalized_type)
    if not field:
        raise ImportValidationError("广告类型不支持")

    now = datetime.now()
    connection = connect_db()
    try:
        with connection.cursor() as cursor:
            cursor.execute(
                """
                SELECT id, ai_listing, upload_store, restock_test,
                       restock_test_result, restock_test_asin
                FROM erp_amazon_product
                WHERE id=%s
                FOR UPDATE
                """,
                (product_id,),
            )
            product = cursor.fetchone()
            if not product:
                raise ImportValidationError("商品不存在或已被删除", 404)
            if value == "开":
                blocked_reason = ad_open_prerequisite_reason(product)
                if blocked_reason:
                    raise ImportValidationError(
                        f"{blocked_reason}，不能开启广告"
                    )
            cursor.execute(
                f"""
                UPDATE erp_amazon_product
                SET {field}=%s, updated_at=%s
                WHERE id=%s
                """,
                (value, now, product_id),
            )
            if audit_callback:
                audit_callback(cursor)
        connection.commit()
    except Exception:
        connection.rollback()
        raise
    finally:
        connection.close()
    return {
        "id": product_id,
        "campaign_type": normalized_type,
        field: value,
        "updated_at": now.strftime("%Y-%m-%d %H:%M:%S"),
    }


def save_product_ad_open_feedback(
    product_id: int,
    payload: dict,
    audit_callback=None,
) -> dict:
    if not isinstance(payload, dict):
        raise ImportValidationError("开广告反馈格式错误")
    campaign_type = normalize_ad_open_campaign_type(
        payload.get("campaign_type")
    )
    feedback_key = campaign_type or "整体"
    field = AD_OPEN_FEEDBACK_FIELDS.get(feedback_key)
    if not field:
        raise ImportValidationError("广告类型不支持")
    time_field = AD_OPEN_FEEDBACK_TIME_FIELDS.get(feedback_key)
    result = str(
        payload.get("result") or payload.get("feedback") or ""
    ).strip()[:1000]

    now = datetime.now()
    connection = connect_db()
    try:
        with connection.cursor() as cursor:
            cursor.execute(
                "SELECT id FROM erp_amazon_product WHERE id=%s FOR UPDATE",
                (product_id,),
            )
            if not cursor.fetchone():
                raise ImportValidationError("商品不存在或已被删除", 404)
            params = (
                (result, now, now, now, product_id)
                if time_field
                else (result, now, now, product_id)
            )
            cursor.execute(
                f"""
                UPDATE erp_amazon_product
                SET {field}=%s,
                    {time_field + '=%s,' if time_field else ''}
                    ad_open_feedback_time=%s,
                    updated_at=%s
                WHERE id=%s
                """,
                params,
            )
            clear_rpa_claim_rows(
                cursor,
                "erp_amazon_rpa_ad_open_claim",
                "product_id=%s",
                (product_id,),
            )
            if audit_callback:
                audit_callback(cursor)
        connection.commit()
    except Exception:
        connection.rollback()
        raise
    finally:
        connection.close()
    return {
        "id": product_id,
        "campaign_type": campaign_type or "整体",
        "feedback": result,
        "feedback_time": now.strftime("%Y-%m-%d %H:%M:%S"),
    }


def _has_ad_open_feedback(value) -> bool:
    return bool(str(value or "").strip())


def reset_product_ad_open_feedback(
    product_id: int,
    campaign_type: str | list[str] | None = None,
    audit_callback=None,
) -> dict:
    normalized_types: set[str] | None
    if isinstance(campaign_type, (list, tuple, set)):
        normalized_types = {
            normalize_ad_open_campaign_type(value)
            for value in campaign_type
            if normalize_ad_open_campaign_type(value)
        }
        if not normalized_types:
            raise ImportValidationError("请选择至少一个广告类型")
    else:
        normalized_type = normalize_ad_open_campaign_type(campaign_type)
        normalized_types = {normalized_type} if normalized_type else None
    campaign_fields = [
        (
            key,
            AD_OPEN_FEEDBACK_FIELDS[key],
            AD_OPEN_FEEDBACK_TIME_FIELDS[key],
        )
        for key in AD_OPEN_FEEDBACK_FIELDS
        if key != "整体"
    ]
    if normalized_types is not None:
        campaign_fields = [
            item for item in campaign_fields if item[0] in normalized_types
        ]
    if not campaign_fields:
        raise ImportValidationError("广告类型不支持重新创建")

    selected_columns = [
        field
        for _key, field, _time_field in campaign_fields
    ]
    now = datetime.now()
    connection = connect_db()
    try:
        with connection.cursor() as cursor:
            cursor.execute(
                f"""
                SELECT id, ad_open_feedback, {", ".join(selected_columns)}
                FROM erp_amazon_product
                WHERE id=%s
                FOR UPDATE
                """,
                (product_id,),
            )
            product = cursor.fetchone()
            if not product:
                raise ImportValidationError("商品不存在或已被删除", 404)
            clearable_fields = [
                item
                for item in campaign_fields
                if _has_ad_open_feedback(product.get(item[1]))
            ]
            if not clearable_fields:
                raise ImportValidationError(
                    "所选广告没有可重新创建的反馈",
                    409,
                )
            clear_fields = []
            for _key, field, time_field in clearable_fields:
                clear_fields.extend(
                    [
                        f"{field}=''",
                        f"{time_field}=NULL",
                    ]
                )
            if (
                normalized_types is None
                and _has_ad_open_feedback(product.get("ad_open_feedback"))
            ):
                clear_fields.extend(
                    [
                        "ad_open_feedback=''",
                        "ad_open_feedback_time=NULL",
                    ]
                )
            clear_fields.append("updated_at=%s")
            cursor.execute(
                f"""
                UPDATE erp_amazon_product
                SET {", ".join(clear_fields)}
                WHERE id=%s
                """,
                (now, product_id),
            )
            clear_rpa_claim_rows(
                cursor,
                "erp_amazon_rpa_ad_open_claim",
                "product_id=%s",
                (product_id,),
            )
            if audit_callback:
                audit_callback(cursor)
        connection.commit()
    except Exception:
        connection.rollback()
        raise
    finally:
        connection.close()
    return {
        "id": product_id,
        "campaign_type": (
            "全部"
            if normalized_types is None
            else sorted(normalized_types)
        ),
        "cleared_campaign_types": [
            key for key, _field, _time_field in clearable_fields
        ],
        "feedback": "",
        "feedback_time": None,
    }


def restock_test_can_reset(row: dict) -> tuple[bool, str]:
    result = str(row.get("restock_test_result") or "").strip()
    normalized_result = result.casefold()
    if not normalized_result or normalized_result == "idle":
        return False, "测试条件必须为已经进行测试"
    if normalized_result in {
        value.casefold() for value in RESTOCK_TEST_SUCCESS_RESULTS
    }:
        return False, "测试成功时不能重新测试"
    link_status = str(row.get("restock_test_link_status") or "").strip()
    if link_status in RESTOCK_TEST_BLOCKED_LINK_STATUSES:
        return False, f"链接状态为“{link_status}”时不能重新测试"
    return True, ""


def reset_product_restock_test(
    product_id: int,
    audit_callback=None,
) -> dict:
    connection = connect_db()
    try:
        with connection.cursor() as cursor:
            cursor.execute(
                """
                SELECT id, store, msku,
                       restock_test_result, restock_test_link_status
                FROM erp_amazon_product
                WHERE id=%s
                FOR UPDATE
                """,
                (product_id,),
            )
            product = cursor.fetchone()
            if not product:
                raise ImportValidationError("商品不存在或已被删除", 404)
            cursor.execute(
                """
                UPDATE erp_amazon_product
                SET restock_test_asin='',
                    restock_test_fnsku='',
                    restock_test_storage_type='',
                    restock_test_link_status='',
                    restock_test_result='',
                    restock_test_error='',
                    restock_test_time=NULL,
                    restock_test_updated_at=NULL
                WHERE id=%s
                """,
                (product_id,),
            )
            clear_rpa_claim_rows(
                cursor,
                "erp_amazon_rpa_restock_test_claim",
                "store=%s AND msku=%s",
                (
                    str(product.get("store") or "").strip(),
                    str(product.get("msku") or "").strip(),
                ),
            )
            sync_upload_video_switch(cursor, product_id)
            if audit_callback:
                audit_callback(cursor)
        connection.commit()
    except Exception:
        connection.rollback()
        raise
    finally:
        connection.close()
    return {"id": product_id, "reset": True}


def save_product_restock_test_result(
    product_id: int,
    payload: dict,
    audit_callback=None,
) -> dict:
    if not isinstance(payload, dict):
        raise ImportValidationError("发补货测试结果格式错误")
    test_result = str(payload.get("test_result") or "").strip()
    if not test_result:
        raise ImportValidationError("缺少测试结果")
    fields = {
        "restock_test_asin": normalize_asin_value(payload.get("asin")),
        "restock_test_fnsku": str(payload.get("fnsku") or "").strip()[:20],
        "restock_test_storage_type": str(
            payload.get("storage_type") or ""
        ).strip()[:100],
        "restock_test_link_status": str(
            payload.get("link_status") or ""
        ).strip()[:30],
        "restock_test_result": test_result[:30],
        "restock_test_error": str(
            payload.get("error")
            or payload.get("failure_reason")
            or ""
        ).strip()[:1000],
    }
    now = datetime.now()
    connection = connect_db()
    try:
        with connection.cursor() as cursor:
            cursor.execute(
                """
                SELECT id
                FROM erp_amazon_product
                WHERE id=%s
                FOR UPDATE
                """,
                (product_id,),
            )
            if not cursor.fetchone():
                raise ImportValidationError("商品不存在或已被删除", 404)
            assignments = ", ".join(
                f"{column}=%s" for column in fields
            )
            cursor.execute(
                f"""
                UPDATE erp_amazon_product
                SET {assignments},
                    restock_test_time=%s,
                    restock_test_updated_at=%s
                WHERE id=%s
                """,
                (*fields.values(), now, now, product_id),
            )
            upload_video_state = sync_upload_video_switch(
                cursor,
                product_id,
                now,
            )
            cursor.execute(
                """
                SELECT restock_test_time,
                       restock_test_updated_at
                FROM erp_amazon_product
                WHERE id=%s
                """,
                (product_id,),
            )
            updated = cursor.fetchone()
            if audit_callback:
                audit_callback(cursor)
        connection.commit()
    except Exception:
        connection.rollback()
        raise
    finally:
        connection.close()
    return {
        "id": product_id,
        "test_time": (
            updated["restock_test_time"].strftime(
                "%Y-%m-%d %H:%M:%S"
            )
            if updated.get("restock_test_time")
            else ""
        ),
        "upload_video": upload_video_state["upload_video"],
        "upload_video_reason": upload_video_state["reason"],
    }


def parse_original_amazon_link(value, fallback_country: str = "") -> tuple[str, str]:
    from urllib.parse import urlparse

    raw = text_value(value)
    if not raw:
        raise ImportValidationError("老品必须填写原链接")
    candidate = raw if "://" in raw else f"https://{raw}"
    parsed = urlparse(candidate)
    host = parsed.netloc.lower().split(":", 1)[0]
    domain_match = re.search(r"(?:^|\.)amazon\.(com|sa|ae)$", host)
    if not domain_match:
        if is_valid_asin(raw.upper()):
            country = text_value(fallback_country)
            marketplace = COUNTRY_MARKETPLACE.get(country)
            if marketplace:
                return raw.upper(), country
        raise ImportValidationError(
            "原链接仅支持 amazon.com、amazon.sa、amazon.ae，或直接填写有效 ASIN"
        )

    marketplace = domain_match.group(1)
    country = {
        "com": "美国",
        "sa": "沙特",
        "ae": "阿联酋",
    }[marketplace]
    asin_match = re.search(
        r"/(?:dp|gp/product)/([A-Z0-9]{10})(?:[/?#]|$)",
        parsed.path + ("?" + parsed.query if parsed.query else ""),
        re.IGNORECASE,
    )
    if not asin_match:
        asin_match = re.search(r"\b(B[0-9A-Z]{9})\b", raw, re.IGNORECASE)
    if not asin_match:
        raise ImportValidationError("无法从原链接中识别 Amazon ASIN")
    return asin_match.group(1).upper(), country


def save_product_upload_data(
    product_id: int,
    payload: dict,
    audit_callback=None,
) -> dict:
    if not isinstance(payload, dict):
        raise ImportValidationError("调整数据格式错误")
    now = datetime.now()
    connection = connect_db()
    try:
        with connection.cursor() as cursor:
            cursor.execute(
                "SELECT * FROM erp_amazon_product WHERE id=%s FOR UPDATE",
                (product_id,),
            )
            product = cursor.fetchone()
            if not product:
                raise ImportValidationError("商品不存在或已被删除", 404)
            product_type = text_value(product.get("product_type"))
            if product_type not in {"新品", "老品"}:
                raise ImportValidationError("商品类型必须为新品或老品")

            original_asin = text_value(product.get("original_asin"))
            original_country = text_value(product.get("original_country"))
            image_links = []
            image_job_created = False
            if product_type == "新品":
                raw_images = payload.get("image_links")
                if not isinstance(raw_images, list) or not any(
                    text_value(item) for item in raw_images
                ):
                    raise ImportValidationError("新品至少填写 1 个图片链接")
                image_links = [
                    text_value(item) for item in raw_images[:9]
                ]
                image_links.extend([""] * (9 - len(image_links)))
                original_asin = ""
                original_country = ""
                image_scrape_status = "success"
                image_scraped_at = now
                image_scrape_error = ""
                cursor.execute(
                    """
                    UPDATE erp_amazon_listing_job
                    SET status='cancelled', finished_at=%s, updated_at=%s
                    WHERE product_id=%s AND job_type='own_gallery'
                      AND status IN ('pending', 'running')
                    """,
                    (now, now, product_id),
                )
                clear_rpa_claim_rows(
                    cursor,
                    "erp_amazon_rpa_capture_claim",
                    """
                    job_id IN (
                        SELECT id
                        FROM erp_amazon_listing_job
                        WHERE product_id=%s
                          AND job_type='own_gallery'
                          AND status='cancelled'
                    )
                    """,
                    (product_id,),
                )
            else:
                original_link = text_value(payload.get("original_link"))
                original_asin, original_country = parse_original_amazon_link(
                    original_link,
                    product.get("country") or original_country,
                )
                marketplace = COUNTRY_MARKETPLACE[original_country]
                cursor.execute(
                    """
                    UPDATE erp_amazon_listing_job
                    SET status='cancelled', finished_at=%s, updated_at=%s
                    WHERE product_id=%s AND job_type='own_gallery'
                      AND status IN ('pending', 'running')
                      AND NOT (asin=%s AND marketplace=%s)
                    """,
                    (now, now, product_id, original_asin, marketplace),
                )
                clear_rpa_claim_rows(
                    cursor,
                    "erp_amazon_rpa_capture_claim",
                    """
                    job_id IN (
                        SELECT id
                        FROM erp_amazon_listing_job
                        WHERE product_id=%s
                          AND job_type='own_gallery'
                          AND status='cancelled'
                    )
                    """,
                    (product_id,),
                )
                cursor.execute(
                    """
                    SELECT id
                    FROM erp_amazon_listing_job
                    WHERE product_id=%s AND job_type='own_gallery'
                      AND asin=%s AND marketplace=%s
                    FOR UPDATE
                    """,
                    (product_id, original_asin, marketplace),
                )
                job = cursor.fetchone()
                if job:
                    cursor.execute(
                        """
                        UPDATE erp_amazon_listing_job
                        SET status='pending', scheduled_at=%s, attempts=0,
                            last_error='', started_at=NULL, finished_at=NULL,
                            result_json='{}', updated_at=%s
                        WHERE id=%s
                        """,
                        (now, now, job["id"]),
                    )
                    clear_rpa_claim_rows(
                        cursor,
                        "erp_amazon_rpa_capture_claim",
                        "job_id=%s",
                        (job["id"],),
                    )
                else:
                    cursor.execute(
                        """
                        INSERT INTO erp_amazon_listing_job
                            (product_id, job_type, asin, marketplace,
                             sample_listing_id, status, priority, attempts,
                             max_attempts, scheduled_at, result_json,
                             created_at, updated_at)
                        VALUES (%s, 'own_gallery', %s, %s, NULL, 'pending',
                                80, 0, 3, %s, '{}', %s, %s)
                        """,
                        (
                            product_id,
                            original_asin,
                            marketplace,
                            now,
                            now,
                            now,
                        ),
                    )
                image_job_created = True
                image_scrape_status = "pending"
                image_scraped_at = None
                image_scrape_error = ""

            brand = text_value(payload.get("brand"))
            category_node = text_value(payload.get("category_node"))
            if len(brand) > 100:
                raise ImportValidationError("品牌不能超过 100 字符")
            if len(category_node) > 500:
                raise ImportValidationError("类目节点不能超过 500 字符")

            selected_listing_json = product.get("ai_listing_selected_json")
            listing_payload = payload.get("listing")
            if listing_payload is not None:
                if not isinstance(listing_payload, dict):
                    raise ImportValidationError("Listing 调整数据格式错误")
                try:
                    selected_listing = json.loads(
                        selected_listing_json or "{}"
                    )
                except (TypeError, json.JSONDecodeError):
                    selected_listing = {}
                if not isinstance(selected_listing, dict):
                    selected_listing = {}
                listing_title = text_value(listing_payload.get("title"))
                if not listing_title:
                    raise ImportValidationError("Listing 标题不能为空")
                raw_bullets = listing_payload.get("bullets")
                if not isinstance(raw_bullets, list):
                    raise ImportValidationError("Listing 五点格式错误")
                listing_bullets = [
                    text_value(item) for item in raw_bullets[:5]
                ]
                listing_bullets.extend(
                    [""] * (5 - len(listing_bullets))
                )
                raw_keywords = listing_payload.get("keywords")
                if not isinstance(raw_keywords, list):
                    raise ImportValidationError("Listing ST 词格式错误")
                listing_keywords = [
                    text_value(item)
                    for item in raw_keywords
                    if text_value(item)
                ]
                selected_listing.update(
                    {
                        "brand": (
                            text_value(listing_payload.get("brand"))
                            or text_value(selected_listing.get("brand"))
                            or brand
                        ),
                        "title": listing_title,
                        "bullets": listing_bullets,
                        "keywords": listing_keywords,
                    }
                )
                selected_listing.pop("points", None)
                selected_listing_json = json.dumps(
                    selected_listing,
                    ensure_ascii=False,
                )

            def decimal_value(value):
                return (
                    to_decimal(str(value))
                    if value is not None and str(value).strip() != ""
                    else None
                )

            numeric_fields = {
                "price": decimal_value(payload.get("price")),
                "length_cm": decimal_value(payload.get("length_cm")),
                "width_cm": decimal_value(payload.get("width_cm")),
                "height_cm": decimal_value(payload.get("height_cm")),
                "weight_g": decimal_value(payload.get("weight_g")),
            }
            cursor.execute(
                """
                UPDATE erp_amazon_product
                SET brand=%s,
                    category_node=%s,
                    price=%s,
                    length_cm=%s,
                    width_cm=%s,
                    height_cm=%s,
                    weight_g=%s,
                    original_asin=%s,
                    original_country=%s,
                    image_links_json=%s,
                    m3u8_url='',
                    upload_video='关',
                    image_scrape_status=%s,
                    image_scraped_at=%s,
                    image_scrape_error=%s,
                    upload_result='未上传',
                    upload_file_name='',
                    upload_time=NULL,
                    upload_video_result='未上传',
                    upload_video_file_name='',
                    upload_video_time=NULL,
                    ai_listing_selected_json=%s,
                    upload_listing_json=%s,
                    updated_at=%s
                WHERE id=%s
                """,
                (
                    brand,
                    category_node,
                    numeric_fields["price"],
                    numeric_fields["length_cm"],
                    numeric_fields["width_cm"],
                    numeric_fields["height_cm"],
                    numeric_fields["weight_g"],
                    original_asin,
                    original_country,
                    json.dumps(image_links, ensure_ascii=False),
                    image_scrape_status,
                    image_scraped_at,
                    image_scrape_error,
                    selected_listing_json,
                    selected_listing_json,
                    now,
                    product_id,
                ),
            )
            clear_rpa_claim_rows(
                cursor,
                "erp_amazon_rpa_upload_claim",
                "product_id=%s",
                (product_id,),
            )
            clear_rpa_claim_rows(
                cursor,
                "erp_amazon_rpa_upload_video_claim",
                "product_id=%s",
                (product_id,),
            )
            if audit_callback:
                audit_callback(cursor)
        connection.commit()
    except Exception:
        connection.rollback()
        raise
    finally:
        connection.close()
    return {
        "id": product_id,
        "product_type": product_type,
        "brand": brand,
        "category_node": category_node,
        "image_links": image_links,
        "m3u8_url": "",
        "upload_video": "关",
        "original_asin": original_asin,
        "original_country": original_country,
        "image_scrape_status": image_scrape_status,
        "image_job_created": image_job_created,
        **{
            key: float(value) if value is not None else None
            for key, value in numeric_fields.items()
        },
        "upload_result": "未上传",
        "upload_file_name": "",
        "upload_time": None,
        "updated_at": now.strftime("%Y-%m-%d %H:%M:%S"),
    }


def save_product_ad_open_keywords(
    product_id: int,
    raw_keywords,
    audit_callback=None,
) -> dict:
    if isinstance(raw_keywords, str):
        keyword_values = re.split(r"\r?\n|、|，|,", raw_keywords)
    elif isinstance(raw_keywords, list):
        keyword_values = raw_keywords
    else:
        raise ImportValidationError("广告关键词格式错误")
    keywords = [
        text_value(item)
        for item in keyword_values
        if text_value(item)
    ]
    if len(keywords) > 100:
        raise ImportValidationError("广告关键词最多 100 个")
    if any(len(item) > 200 for item in keywords):
        raise ImportValidationError("单个广告关键词不能超过 200 字符")

    now = datetime.now()
    connection = connect_db()
    try:
        with connection.cursor() as cursor:
            cursor.execute(
                """
                SELECT id
                FROM erp_amazon_product
                WHERE id=%s
                FOR UPDATE
                """,
                (product_id,),
            )
            product = cursor.fetchone()
            if not product:
                raise ImportValidationError("商品不存在或已被删除", 404)
            cursor.execute(
                """
                UPDATE erp_amazon_product
                SET ad_open_keywords_json=%s,
                    updated_at=%s
                WHERE id=%s
                """,
                (
                    json.dumps(keywords, ensure_ascii=False),
                    now,
                    product_id,
                ),
            )
            if audit_callback:
                audit_callback(cursor)
        connection.commit()
    except Exception:
        connection.rollback()
        raise
    finally:
        connection.close()
    return {
        "id": product_id,
        "keywords": keywords,
        "updated_at": now.strftime("%Y-%m-%d %H:%M:%S"),
    }


def decode_edit_json(raw, default):
    if isinstance(raw, (dict, list)):
        return raw
    if not raw:
        return default
    try:
        value = json.loads(raw)
    except (TypeError, ValueError):
        return default
    return value


def canonical_json_value(value) -> str:
    return json.dumps(
        value,
        ensure_ascii=False,
        sort_keys=True,
        separators=(",", ":"),
        default=str,
    )


def build_product_edit_row(product: dict, payload: dict) -> dict:
    row = {}
    field_labels = {
        field: label
        for _letter, field, label in DATA_COLUMNS
    }
    for _letter, field, _label in DATA_COLUMNS:
        row[field] = (
            ""
            if field in VIRTUAL_DATA_FIELDS
            else normalize_cell(product.get(field))
        )
    for field in DERIVED_DATABASE_FIELDS:
        row[field] = normalize_cell(product.get(field))
    for _letter, field, _label in DATA_COLUMNS:
        if field in payload:
            row[field] = normalize_cell(payload.get(field))
    for field in DERIVED_DATABASE_FIELDS:
        if field in payload:
            row[field] = normalize_cell(payload.get(field))
    row["upload_video"] = normalize_cell(
        payload.get("upload_video", product.get("upload_video") or "关")
    )
    ad_ready_with_asin = (
        any(
            normalize_cell(row.get(field)) == "开"
            for field in AD_SWITCH_FIELDS
        )
        and is_valid_asin(normalize_cell(row.get("restock_test_asin")))
    )
    for field in (
        "restock_test_fnsku",
        "restock_test_storage_type",
    ):
        row[field] = normalize_cell(
            payload[field] if field in payload else product.get(field)
        )

    existing_listing = decode_edit_json(
        product.get("manual_listing_json"),
        {},
    )
    if not isinstance(existing_listing, dict):
        existing_listing = {}
    existing_bullets = existing_listing.get("bullets")
    if not isinstance(existing_bullets, list):
        existing_bullets = []
    existing_keywords = existing_listing.get("keywords")
    if isinstance(existing_keywords, list):
        existing_keywords_text = "\n".join(
            normalize_cell(item)
            for item in existing_keywords
            if normalize_cell(item)
        )
    else:
        existing_keywords_text = normalize_cell(existing_keywords)

    for index in range(1, 6):
        field = f"manual_listing_point_{index}"
        if field not in payload:
            row[field] = normalize_cell(
                existing_bullets[index - 1]
                if index - 1 < len(existing_bullets)
                else ""
            )
    if "manual_listing_title" not in payload:
        row["manual_listing_title"] = normalize_cell(
            existing_listing.get("title")
        )
    if "manual_listing_keywords" not in payload:
        row["manual_listing_keywords"] = existing_keywords_text

    sample_data = decode_edit_json(product.get("sample_data_json"), [])
    if not isinstance(sample_data, list):
        sample_data = []
    manual_sample = next(
        (
            sample
            for sample in sample_data
            if isinstance(sample, dict)
            and sample.get("source_type") == "manual"
            and (
                sample.get("brand")
                or sample.get("title")
                or sample.get("points")
            )
        ),
        {},
    )
    existing_sample_points = manual_sample.get("points")
    if not isinstance(existing_sample_points, list):
        existing_sample_points = []
    if normalize_cell(row.get("sample_source")) != "直接提供样本数据":
        # ASIN 抓取的样本展示值只读，不能覆盖历史手工样本。
        row["sample_brand"] = normalize_cell(manual_sample.get("brand"))
        row["sample_title"] = normalize_cell(manual_sample.get("title"))
        sample_points = [
            normalize_cell(item)
            for item in existing_sample_points
            if normalize_cell(item)
        ][:5]
    else:
        if (
            "sample_brand" not in payload
            or (
                ad_ready_with_asin
                and not normalize_cell(payload.get("sample_brand"))
            )
        ):
            row["sample_brand"] = normalize_cell(manual_sample.get("brand"))
        if (
            "sample_title" not in payload
            or (
                ad_ready_with_asin
                and not normalize_cell(payload.get("sample_title"))
            )
        ):
            row["sample_title"] = normalize_cell(manual_sample.get("title"))
        if "sample_points" in payload:
            if not isinstance(payload.get("sample_points"), list):
                raise ImportValidationError("样本五点格式错误")
            incoming_sample_points = [
                normalize_cell(item)
                for item in payload["sample_points"]
                if normalize_cell(item)
            ][:5]
            sample_points = (
                existing_sample_points[:5]
                if ad_ready_with_asin and not incoming_sample_points
                else incoming_sample_points
            )
        else:
            sample_points = [
                normalize_cell(item)
                for item in existing_sample_points
                if normalize_cell(item)
            ][:5]
    row["sample_points"] = sample_points
    for index in range(1, 6):
        row[f"sample_point_{index}"] = (
            sample_points[index - 1]
            if index - 1 < len(sample_points)
            else ""
        )

    for payload_key, product_key in (
        ("image_links", "image_links_json"),
        ("manual_image_links", "manual_image_links_json"),
    ):
        if payload_key in payload:
            if not isinstance(payload.get(payload_key), list):
                raise ImportValidationError(
                    "图片链接格式错误，应为链接列表"
                )
            links = [
                normalize_cell(item)
                for item in payload[payload_key]
            ]
        else:
            existing_links = decode_edit_json(
                product.get(product_key),
                [],
            )
            links = (
                [normalize_cell(item) for item in existing_links]
                if isinstance(existing_links, list)
                else []
            )
        links = links[:9]
        links.extend([""] * (9 - len(links)))
        row[payload_key] = links

    marketplace_by_index = {
        sample_index: marketplace
        for sample_index, _letter, marketplace in SAMPLE_ASIN_SLOTS
    }
    if "sample_asins" in payload:
        raw_slots = payload.get("sample_asins")
        if not isinstance(raw_slots, list):
            raise ImportValidationError("样本 ASIN 格式错误")
        if not raw_slots and normalize_cell(row.get("ai_listing")) != "开":
            existing_slots = decode_edit_json(
                product.get("sample_asins_json"),
                [],
            )
            if isinstance(existing_slots, list):
                raw_slots = existing_slots
    else:
        raw_slots = decode_edit_json(
            product.get("sample_asins_json"),
            [],
        )
        if not isinstance(raw_slots, list):
            raw_slots = []
    slots = []
    seen_indexes = set()
    for item in raw_slots:
        if not isinstance(item, dict):
            raise ImportValidationError("样本 ASIN 格式错误")
        try:
            sample_index = int(item.get("sample_index") or 0)
        except (TypeError, ValueError):
            raise ImportValidationError("样本 ASIN 序号错误")
        asin = normalize_cell(item.get("asin")).upper()
        if not asin:
            continue
        marketplace = marketplace_by_index.get(sample_index)
        if not marketplace:
            raise ImportValidationError("样本 ASIN 序号超出允许范围")
        if sample_index in seen_indexes:
            raise ImportValidationError(f"样本 ASIN{sample_index} 重复填写")
        seen_indexes.add(sample_index)
        slots.append(
            {
                "sample_index": sample_index,
                "asin": asin,
                "marketplace": marketplace,
            }
        )
    slots.sort(key=lambda item: item["sample_index"])
    row["sample_asins"] = slots
    row["sample_asin_slots"] = slots
    manual_listing_values = [
        row.get("manual_listing_title", ""),
        *(
            row.get(f"manual_listing_point_{index}", "")
            for index in range(1, 6)
        ),
        row.get("manual_listing_keywords", ""),
    ]
    row["manual_listing_data"] = None
    if any(normalize_cell(value) for value in manual_listing_values):
        row["manual_listing_data"] = {
            "index": 1,
            "source_type": "manual",
            "title": row.get("manual_listing_title", ""),
            "bullets": [
                row.get(f"manual_listing_point_{index}", "")
                for index in range(1, 6)
                if row.get(f"manual_listing_point_{index}", "")
            ],
            "keywords": [
                item.strip()
                for item in str(
                    row.get("manual_listing_keywords", "")
                ).replace("\r", "\n").splitlines()
                if item.strip()
            ],
        }

    raw_data = decode_edit_json(product.get("raw_data_json"), {})
    if not isinstance(raw_data, dict):
        raw_data = {}
    for _letter, field, label in DATA_COLUMNS:
        raw_data[label] = normalize_cell(row.get(field))
    for index, value in enumerate(row["image_links"], start=1):
        raw_data[f"图片链接{index}"] = normalize_cell(value)
    for index, value in enumerate(row["manual_image_links"], start=1):
        raw_data[f"手动上传图片链接{index}"] = normalize_cell(value)
    for slot in slots:
        raw_data[f"样本ASIN{slot['sample_index']}"] = slot["asin"]
    for index, value in enumerate(sample_points, start=1):
        raw_data[f"样本五点{index}"] = value

    row["row_number"] = int(product.get("excel_row") or 1)
    row["raw_data"] = raw_data
    row["owner_config_found"] = True
    row["store_config_found"] = True
    existing_image_links = decode_edit_json(
        product.get("image_links_json"),
        [],
    )
    if (
        row.get("product_type") == "老品"
        and isinstance(existing_image_links, list)
        and any(normalize_cell(item) for item in existing_image_links)
        and not any(normalize_cell(item) for item in row["image_links"])
    ):
        row["image_links"] = (
            [normalize_cell(item) for item in existing_image_links][:9]
            + [""] * 9
        )[:9]
        for index, value in enumerate(row["image_links"], start=1):
            raw_data[f"图片链接{index}"] = value

    return row


def upload_inputs_changed(product: dict, row: dict) -> bool:
    scalar_fields = [
        "msku",
        "owner_name",
        "department",
        "group_name",
        "store",
        "country",
        "brand",
        "category_node",
        "price",
        "length_cm",
        "width_cm",
        "height_cm",
        "weight_g",
        "product_type",
        "original_asin",
        "original_country",
        "sample_source",
    ]
    if any(
        normalize_cell(product.get(field)) != normalize_cell(row.get(field))
        for field in scalar_fields
    ):
        return True

    def image_inputs(value) -> list[str]:
        items = value if isinstance(value, list) else []
        normalized = [normalize_cell(item) for item in items[:9]]
        normalized.extend([""] * (9 - len(normalized)))
        return normalized

    existing = {
        "image_links": image_inputs(
            decode_edit_json(product.get("image_links_json"), [])
        ),
        "manual_image_links": image_inputs(
            decode_edit_json(
                product.get("manual_image_links_json"),
                [],
            )
        ),
    }
    current = {
        "image_links": image_inputs(row.get("image_links", [])),
        "manual_image_links": image_inputs(
            row.get("manual_image_links", [])
        ),
    }
    return canonical_json_value(existing) != canonical_json_value(current)


def save_product_summary_data(
    product_id: int,
    payload: dict,
    audit_callback=None,
) -> dict:
    if not isinstance(payload, dict):
        raise ImportValidationError("商品编辑数据格式错误")
    regenerate_worker_images = (
        payload.get("regenerate_worker_images") is True
    )
    reset_worker_listing = payload.get("reset_worker_listing") is True
    reset_rpa_upload = payload.get("reset_rpa_upload") is True
    reset_rpa_upload_video = (
        payload.get("reset_rpa_upload_video") is True
    )
    now = datetime.now()
    connection = connect_db()
    try:
        with connection.cursor() as cursor:
            cursor.execute(
                "SELECT * FROM erp_amazon_product WHERE id=%s FOR UPDATE",
                (product_id,),
            )
            product = cursor.fetchone()
            if not product:
                raise ImportValidationError("商品不存在或已被删除", 404)
            row = build_product_edit_row(product, payload)
            row_errors = validate_row(
                row,
                allow_external_restock_data=True,
                summary_mode=True,
            )
            if row_errors:
                detail = "；".join(
                    f"{field}：{message}"
                    for field, message in row_errors[:12]
                )
                raise ImportValidationError(
                    f"商品资料缺少当前流程必填数据：{detail}"
                )

            database_fields = [
                field
                for _letter, field, _label in DATA_COLUMNS
                if field not in VIRTUAL_DATA_FIELDS
            ] + DERIVED_DATABASE_FIELDS + [
                "restock_test_fnsku",
                "restock_test_storage_type",
                "upload_video",
            ]
            values: dict[str, object] = {}
            for field in database_fields:
                value = row.get(field, "")
                if field in NUMERIC_FIELDS:
                    values[field] = to_decimal(value)
                elif field in INTEGER_FIELDS:
                    values[field] = to_int(value)
                else:
                    values[field] = normalize_cell(value)

            manual_listing_active = (
                normalize_cell(row.get("ai_listing")) == "关"
                and normalize_cell(row.get("upload_store")) == "开"
            )
            manual_listing_json = (
                json.dumps(
                    row["manual_listing_data"],
                    ensure_ascii=False,
                )
                if manual_listing_active
                and row.get("manual_listing_data")
                else None
            )
            existing_sample_data = decode_edit_json(
                product.get("sample_data_json"),
                [],
            )
            if not isinstance(existing_sample_data, list):
                existing_sample_data = []
            existing_manual_sample = next(
                (
                    sample
                    for sample in existing_sample_data
                    if isinstance(sample, dict)
                    and sample.get("source_type") == "manual"
                ),
                {},
            )
            existing_sample_source = normalize_cell(
                product.get("sample_source")
            )
            next_sample_source = normalize_cell(
                row.get("sample_source")
            )
            existing_manual_sample_fp = (
                {
                    "brand": normalize_cell(
                        existing_manual_sample.get("brand")
                    ),
                    "title": normalize_cell(
                        existing_manual_sample.get("title")
                    ),
                    "points": (
                        existing_manual_sample.get("points")
                        if isinstance(
                            existing_manual_sample.get("points"),
                            list,
                        )
                        else []
                    ),
                }
                if existing_sample_source == "直接提供样本数据"
                else {}
            )
            next_manual_sample_fp = (
                {
                    "brand": row.get("sample_brand", ""),
                    "title": row.get("sample_title", ""),
                    "points": row.get("sample_points", []),
                }
                if next_sample_source == "直接提供样本数据"
                else {}
            )
            existing_sample_fingerprint = canonical_json_value(
                {
                    "sample_source": existing_sample_source,
                    "sample_asins": decode_edit_json(
                        product.get("sample_asins_json"),
                        [],
                    ),
                    "manual_sample": existing_manual_sample_fp,
                }
            )
            next_sample_fingerprint = canonical_json_value(
                {
                    "sample_source": next_sample_source,
                    "sample_asins": row.get("sample_asins", []),
                    "manual_sample": next_manual_sample_fp,
                }
            )
            sample_context_changed = (
                existing_sample_fingerprint
                != next_sample_fingerprint
            )
            existing_manual_listing = decode_edit_json(
                product.get("manual_listing_json"),
                None,
            )
            existing_upload_listing = decode_edit_json(
                product.get("upload_listing_json"),
                None,
            )
            baseline_manual_listing = (
                existing_manual_listing
                if existing_manual_listing
                else existing_upload_listing
            )
            manual_listing_changed = (
                manual_listing_active
                and canonical_json_value(baseline_manual_listing)
                != canonical_json_value(
                    row.get("manual_listing_data")
                )
            )
            listing_changed = (
                sample_context_changed
                or manual_listing_changed
            )
            ai_was_enabled = str(product.get("ai_listing") or "") == "开"
            ai_enabled = str(row.get("ai_listing") or "") == "开"
            ai_disabled = ai_was_enabled and not ai_enabled
            invalidate_ai = sample_context_changed

            restock_changed = any(
                normalize_cell(product.get(field))
                != normalize_cell(row.get(field))
                for field in (
                    "restock_test_asin",
                    "restock_test_fnsku",
                    "restock_test_storage_type",
                )
            )
            upload_result_reset = listing_changed or upload_inputs_changed(
                product,
                row,
            )

            assignments = {
                **values,
                "image_links_json": json.dumps(
                    row["image_links"],
                    ensure_ascii=False,
                ),
                "manual_image_links_json": json.dumps(
                    row["manual_image_links"],
                    ensure_ascii=False,
                ),
                "sample_asins_json": json.dumps(
                    row["sample_asins"],
                    ensure_ascii=False,
                ),
                "raw_data_json": json.dumps(
                    row["raw_data"],
                    ensure_ascii=False,
                    default=str,
                ),
                "import_status": "可导入",
                "updated_at": now,
            }
            if manual_listing_active:
                assignments["manual_listing_json"] = manual_listing_json
            if sample_context_changed:
                assignments["sample_data_json"] = "[]"
            if manual_listing_active:
                assignments["upload_listing_json"] = manual_listing_json
            if invalidate_ai:
                assignments.update(
                    {
                        "ai_listing_candidates_json": None,
                        "ai_listing_selected_json": None,
                        "ai_listing_selected_variant": None,
                        "ai_listing_generated_at": None,
                    }
                )
            if upload_result_reset:
                assignments.update(
                    {
                        "upload_result": "未上传",
                        "upload_file_name": "",
                        "upload_time": None,
                    }
                )
            if reset_worker_listing:
                assignments.update(
                    {
                        "manual_listing_json": None,
                        "upload_listing_json": None,
                        "ai_listing_candidates_json": None,
                        "ai_listing_selected_json": None,
                        "ai_listing_selected_variant": None,
                        "ai_listing_generated_at": None,
                        "upload_result": "未上传",
                        "upload_file_name": "",
                        "upload_time": None,
                    }
                )
            if reset_rpa_upload:
                assignments.update(
                    {
                        "upload_result": "未上传",
                        "upload_file_name": "",
                        "upload_time": None,
                    }
                )
            if reset_rpa_upload_video:
                assignments.update(
                    {
                        "upload_video_result": "未上传",
                        "upload_video_file_name": "",
                        "upload_video_time": None,
                    }
                )
            if restock_changed:
                assignments.update(
                    {
                        "restock_test_link_status": "idle",
                        "restock_test_result": "idle",
                        "restock_test_error": "",
                        "restock_test_time": None,
                        "restock_test_updated_at": now,
                    }
                )

            if invalidate_ai or ai_disabled or reset_worker_listing:
                cursor.execute(
                    """
                    UPDATE erp_amazon_listing_generation
                    SET status='failed', finished_at=%s,
                        last_error=%s, updated_at=%s
                    WHERE product_id=%s AND status IN ('pending', 'running')
                    """,
                    (
                        now,
                        "商品编辑已改变 Listing/样本来源，原 AI 任务已失效",
                        now,
                        product_id,
                    ),
                )

            assignment_sql = ", ".join(
                f"{field}=%s" for field in assignments
            )
            cursor.execute(
                f"""
                UPDATE erp_amazon_product
                SET {assignment_sql}
                WHERE id=%s
                """,
                (
                    *assignments.values(),
                    product_id,
                ),
            )
            sync_result = sync_product_scrape_jobs(
                cursor,
                product_id,
                row,
                product,
                now,
                force_image_refresh=regenerate_worker_images,
                preserve_inactive_data=True,
            )
            if (
                upload_result_reset
                or reset_worker_listing
                or reset_rpa_upload
            ):
                clear_rpa_claim_rows(
                    cursor,
                    "erp_amazon_rpa_upload_claim",
                    "product_id=%s",
                    (product_id,),
                )
            if reset_rpa_upload_video:
                clear_rpa_claim_rows(
                    cursor,
                    "erp_amazon_rpa_upload_video_claim",
                    "product_id=%s",
                    (product_id,),
                )
            if restock_changed:
                clear_rpa_claim_rows(
                    cursor,
                    "erp_amazon_rpa_restock_test_claim",
                    "store=%s AND msku=%s",
                    (
                        normalize_cell(row.get("store")),
                        normalize_cell(row.get("msku")),
                    ),
                )
            sync_upload_video_switch(cursor, product_id, now)
            if audit_callback:
                audit_callback(cursor)
        connection.commit()
    except pymysql.err.IntegrityError as exc:
        connection.rollback()
        if "uq_amazon_product_msku_store" in str(exc):
            raise ImportValidationError(
                "MSKU + 店铺已存在，不能重复",
                409,
            ) from exc
        raise
    except Exception:
        connection.rollback()
        raise
    finally:
        connection.close()
    return {
        "id": product_id,
        "import_status": "可导入",
        "sample_source": row.get("sample_source", ""),
        "sample_asins": row.get("sample_asins", []),
        "ai_listing": row.get("ai_listing", ""),
        "listing_invalidated": invalidate_ai,
        "upload_result_reset": upload_result_reset or reset_worker_listing,
        "worker_listing_reset": reset_worker_listing,
        "worker_images_requeued": regenerate_worker_images,
        "rpa_upload_reset": reset_rpa_upload,
        "rpa_upload_video_reset": reset_rpa_upload_video,
        "scrape_jobs_created": sync_result["jobs_created"],
        "updated_at": now.strftime("%Y-%m-%d %H:%M:%S"),
    }


def delete_product_summary(
    product_id: int,
    audit_callback=None,
) -> dict:
    connection = connect_db()
    try:
        with connection.cursor() as cursor:
            cursor.execute(
                """
                SELECT id, msku, store, original_asin, original_country
                FROM erp_amazon_product
                WHERE id=%s
                FOR UPDATE
                """,
                (product_id,),
            )
            product = cursor.fetchone()
            if not product:
                raise ImportValidationError("商品不存在或已被删除", 404)
            cursor.execute(
                """
                SELECT asin, marketplace
                FROM erp_amazon_sample_listing
                WHERE product_id=%s
                """,
                (product_id,),
            )
            cache_keys = {
                (
                    text_value(row.get("asin")).upper(),
                    text_value(row.get("marketplace")).casefold(),
                )
                for row in cursor.fetchall()
                if text_value(row.get("asin"))
                and text_value(row.get("marketplace"))
            }
            original_asin = text_value(
                product.get("original_asin")
            ).upper()
            original_marketplace = COUNTRY_MARKETPLACE.get(
                text_value(product.get("original_country")),
                "",
            ).casefold()
            if original_asin and original_marketplace:
                cache_keys.add((original_asin, original_marketplace))
            for table in (
                "erp_amazon_listing_job",
                "erp_amazon_listing_generation",
                "erp_amazon_sample_listing",
            ):
                cursor.execute(
                    f"DELETE FROM {table} WHERE product_id=%s",
                    (product_id,),
                )
            cursor.execute(
                """
                SELECT TABLE_NAME
                FROM information_schema.TABLES
                WHERE TABLE_SCHEMA=DATABASE()
                  AND TABLE_NAME LIKE 'erp_amazon_rpa_%%_claim'
                """
            )
            claim_tables = {
                str(row.get("TABLE_NAME") or "")
                for row in cursor.fetchall()
            }
            for table in (
                "erp_amazon_rpa_ad_open_claim",
                "erp_amazon_rpa_capture_claim",
                "erp_amazon_rpa_upload_claim",
                "erp_amazon_rpa_upload_video_claim",
            ):
                if table in claim_tables:
                    cursor.execute(
                        f"DELETE FROM {table} WHERE product_id=%s",
                        (product_id,),
                    )
            if "erp_amazon_rpa_restock_test_claim" in claim_tables:
                cursor.execute(
                    """
                    DELETE FROM erp_amazon_rpa_restock_test_claim
                    WHERE store=%s AND msku=%s
                    """,
                    (
                        text_value(product.get("store")),
                        text_value(product.get("msku")),
                    ),
                )
            cursor.execute(
                """
                UPDATE erp_amazon_import_item
                SET product_id=NULL
                WHERE product_id=%s
                """,
                (product_id,),
            )
            cursor.execute(
                "DELETE FROM erp_amazon_product WHERE id=%s",
                (product_id,),
            )
            for asin, marketplace in cache_keys:
                cursor.execute(
                    """
                    SELECT 1
                    FROM erp_amazon_sample_listing
                    WHERE UPPER(TRIM(asin))=%s
                      AND LOWER(TRIM(marketplace))=%s
                    LIMIT 1
                    """,
                    (asin, marketplace),
                )
                if cursor.fetchone():
                    continue
                cursor.execute(
                    """
                    SELECT original_asin, original_country
                    FROM erp_amazon_product
                    WHERE UPPER(TRIM(COALESCE(original_asin, '')))=%s
                    """,
                    (asin,),
                )
                still_referenced = any(
                    COUNTRY_MARKETPLACE.get(
                        text_value(row.get("original_country")),
                        "",
                    ).casefold()
                    == marketplace
                    for row in cursor.fetchall()
                )
                if still_referenced:
                    continue
                cursor.execute(
                    """
                    DELETE FROM erp_amazon_listing_cache
                    WHERE UPPER(TRIM(asin))=%s
                      AND LOWER(TRIM(marketplace))=%s
                    """,
                    (asin, marketplace),
                )
            if audit_callback:
                audit_callback(cursor)
        connection.commit()
    except Exception:
        connection.rollback()
        raise
    finally:
        connection.close()
    return {
        "id": product_id,
        "msku": product["msku"],
        "store": product["store"],
        "deleted": True,
    }


def text_value(value) -> str:
    if value is None:
        return ""
    return str(value).strip()


def proper_case(value) -> str:
    lower = text_value(value).lower()

    def upper(match):
        return match.group(1) + match.group(2).upper()

    return re.sub(r"(^|[\s\-'])([a-z])", upper, lower)


def product_samples(product: dict) -> list[dict]:
    samples = product.get("sample_data")
    if samples is None:
        try:
            samples = json.loads(product.get("sample_data_json") or "[]")
        except (TypeError, ValueError):
            samples = []
    if not isinstance(samples, list):
        return []
    normalized = []
    for index, sample in enumerate(samples):
        if not isinstance(sample, dict):
            continue
        points = sample.get("points")
        if not isinstance(points, list):
            points = []
        normalized.append(
            {
                **sample,
                "position": int(sample.get("sample_index") or index + 1),
                "brand": text_value(sample.get("brand")),
                "title": text_value(sample.get("title")),
                "points": [text_value(item) for item in points if text_value(item)],
            }
        )
    normalized = [
        sample
        for sample in normalized
        if sample["brand"] or sample["title"] or sample["points"]
    ]
    normalized.sort(key=lambda item: item["position"])
    return normalized[:8]


def extract_prompt_tokens(content) -> set[str]:
    return {match.group(1) for match in PROMPT_TOKEN_PATTERN.finditer(str(content or ""))}


def migrate_prompt_schema(schema) -> dict:
    if not isinstance(schema, dict):
        return schema
    try:
        migrated = json.loads(json.dumps(schema, ensure_ascii=False))
    except (TypeError, ValueError):
        return schema
    source_stages = migrated.get("stages")
    source_stages = source_stages if isinstance(source_stages, dict) else {}

    def normalize_blocks(blocks) -> list[dict]:
        normalized = []
        for block in blocks if isinstance(blocks, list) else []:
            if not isinstance(block, dict):
                continue
            block_type = block.get("type")
            if block_type not in {"rule", "data"}:
                continue
            current = dict(block)
            current.pop("when", None)
            if block_type == "rule":
                current["content"] = compact_prompt_text(
                    sanitize_listing_prompt_rule_text(
                        current.get("content")
                    )
                )
                previous = normalized[-1] if normalized else None
                if previous and previous.get("type") == "rule":
                    previous["content"] = "\n\n".join(
                        item
                        for item in (
                            compact_prompt_text(previous.get("content")),
                            current["content"],
                        )
                        if item
                    )
                    continue
            normalized.append(current)
        return normalized

    normalized_stages = {}
    for stage_key in PROMPT_STAGE_KEYS:
        default_blocks = PROMPT_SCHEMA_DEFAULT["stages"][stage_key]
        blocks = normalize_blocks(source_stages.get(stage_key))
        if stage_key == "learning":
            existing_ids = {block.get("id") for block in blocks}
            if {"learning.intro", "learning.rule"} - existing_ids:
                blocks = json.loads(json.dumps(default_blocks, ensure_ascii=False))
            else:
                marketplace_blocks = [
                    block
                    for block in default_blocks
                    if block.get("source")
                    in {
                        "marketplace.compliance_guidance",
                        "marketplace.prohibited_content",
                    }
                ]
                for marketplace_block in marketplace_blocks:
                    if marketplace_block["id"] in existing_ids:
                        continue
                    anchor_id = (
                        "learning.intro"
                        if marketplace_block.get("source")
                        == "marketplace.compliance_guidance"
                        else "learning.marketplace_compliance_guidance"
                    )
                    anchor_index = next(
                        (
                            index
                            for index, block in enumerate(blocks)
                            if block.get("id") == anchor_id
                        ),
                        -1,
                    )
                    blocks.insert(
                        anchor_index + 1 if anchor_index >= 0 else 0,
                        json.loads(
                            json.dumps(marketplace_block, ensure_ascii=False)
                        ),
                    )
                    existing_ids.add(marketplace_block["id"])
        elif not any(block.get("type") == "rule" for block in blocks):
            blocks = json.loads(json.dumps(default_blocks, ensure_ascii=False))
        normalized_stages[stage_key] = blocks

    return {"version": PROMPT_SCHEMA_VERSION, "stages": normalized_stages}


def validate_prompt_schema(schema) -> dict:
    if not isinstance(schema, dict):
        raise ImportValidationError("Prompt 编排格式错误")
    try:
        normalized = migrate_prompt_schema(schema)
    except (TypeError, ValueError) as exc:
        raise ImportValidationError("Prompt 编排内容不是合法 JSON") from exc

    stages = normalized.get("stages")
    if not isinstance(stages, dict):
        raise ImportValidationError("Prompt 编排缺少阶段配置")
    extra_stages = set(stages) - set(PROMPT_STAGE_KEYS)
    if extra_stages:
        raise ImportValidationError(
            f"Prompt 编排包含不可见阶段：{', '.join(sorted(extra_stages))}"
        )
    for stage_key in PROMPT_STAGE_KEYS:
        if not isinstance(stages.get(stage_key), list):
            raise ImportValidationError(f"Prompt 编排缺少阶段：{stage_key}")

    seen_ids = set()

    def check_block(block, where: str):
        if not isinstance(block, dict):
            raise ImportValidationError(f"{where} 存在无效块")
        block_id = str(block.get("id") or "").strip()
        if not block_id:
            raise ImportValidationError(f"{where} 存在缺少 ID 的块")
        if block_id in seen_ids:
            raise ImportValidationError(f"Prompt 块 ID 重复：{block_id}")
        seen_ids.add(block_id)

        block_type = block.get("type")
        if block_type not in {"rule", "data"}:
            raise ImportValidationError(f"Prompt 块类型错误：{block_id}")
        if block.get("when") is not None:
            raise ImportValidationError(f"Prompt 块不能设置隐藏条件：{block_id}")
        if block_type == "rule":
            content = compact_prompt_text(block.get("content"))
            block["content"] = content
            if not isinstance(content, str) or not content.strip():
                raise ImportValidationError(f"规则块内容不能为空：{block_id}")
            if len(content) > PROMPT_RULE_MAX_LENGTH:
                raise ImportValidationError(f"规则块内容过长：{block_id}")
            unknown = extract_prompt_tokens(content) - set(PROMPT_TOKEN_CATALOG)
            if unknown:
                raise ImportValidationError(
                    f"规则块引用了未知数据：{block_id} -> {', '.join(sorted(unknown))}"
                )
        elif block_type == "data":
            if block.get("source") not in DATA_BLOCK_CATALOG:
                raise ImportValidationError(f"数据块来源不支持：{block_id}")
            if "content" in block:
                raise ImportValidationError(f"数据块不可写入内容：{block_id}")
    for stage_key in PROMPT_STAGE_KEYS:
        for block in stages[stage_key]:
            check_block(block, f"stages.{stage_key}")

    learning_ids = {block.get("id") for block in stages["learning"]}
    if {"learning.intro", "learning.rule"} - learning_ids:
        raise ImportValidationError("竞品学习阶段缺少必需规则块")
    learning_sources = {
        block.get("source") for block in stages["learning"] if block.get("type") == "data"
    }
    required_learning_sources = {
        "samples.titles",
        "samples.bullets",
        "samples.brands",
        "product.brand",
        "product.core_keyword",
        "product.important_keyword",
        "product.attributes",
        "banned.words",
        "banned.brands",
        "marketplace.compliance_guidance",
        "marketplace.prohibited_content",
    }
    missing_learning = required_learning_sources - learning_sources
    if missing_learning:
        raise ImportValidationError(
            f"竞品学习阶段缺少必需数据块：{', '.join(sorted(missing_learning))}"
        )

    for stage_key in ("title", "bullets", "keywords"):
        blocks = stages[stage_key]
        if not any(block.get("type") == "rule" for block in blocks):
            raise ImportValidationError(f"{stage_key} 阶段缺少生成规则块")

    normalized["version"] = PROMPT_SCHEMA_VERSION
    return normalized


def build_prompt_context(
    product: dict,
    attempt: int = 1,
    avoid_titles: list[str] | None = None,
    banned_words: str = "",
    banned_brands: str = "",
    marketplace_compliance_guidance: str = "",
    marketplace_prohibited_content: str = "",
) -> dict:
    seed_text = "|".join(
        [
            text_value(product.get("msku")),
            text_value(product.get("store")),
            text_value(product.get("country")),
            text_value(product.get("id")),
        ]
    )
    digest = hashlib.sha256(seed_text.encode("utf-8")).hexdigest()
    attempt_offset = max(int(attempt or 1) - 1, 0)
    angle = LISTING_DIFFERENTIATION_ANGLES[
        (int(digest[:8], 16) + attempt_offset) % len(LISTING_DIFFERENTIATION_ANGLES)
    ]
    tone = LISTING_TONE_STYLES[
        (int(digest[8:16], 16) + attempt_offset) % len(LISTING_TONE_STYLES)
    ]
    msku = text_value(product.get("msku")) or f"商品ID {text_value(product.get('id'))}"
    store = text_value(product.get("store")) or "未填写"
    country = text_value(product.get("country")) or "未填写"
    product_type = text_value(product.get("product_type")) or "未填写"
    sample_source = text_value(product.get("sample_source")) or "未填写"
    brand = text_value(product.get("brand"))
    core_keyword = proper_case(product.get("english_keyword"))
    important_keyword = (
        text_value(product.get("english_keyword"))
        or text_value(product.get("chinese_keyword"))
    )
    cleaned_avoid_titles = []
    for title in avoid_titles or []:
        cleaned = re.sub(r"\s+", " ", str(title or "")).strip()
        if cleaned:
            cleaned_avoid_titles.append(cleaned)

    return {
        "product": product,
        "samples": product_samples(product),
        "labels": LISTING_TEMPLATES.get("labels", {}),
        "digest": digest,
        "msku": msku,
        "store": store,
        "country": country,
        "product_type": product_type,
        "sample_source": sample_source,
        "brand": brand,
        "core_keyword": core_keyword,
        "important_keyword": important_keyword,
        "banned_words": normalize_prompt_config_text(banned_words),
        "banned_brands": normalize_prompt_config_text(banned_brands),
        "marketplace_compliance_guidance": normalize_prompt_config_text(
            marketplace_compliance_guidance
        ),
        "marketplace_prohibited_content": normalize_prompt_config_text(
            marketplace_prohibited_content
        ),
        "avoid_titles": cleaned_avoid_titles[:10],
        "token_values": {
            "differentiation.focus": angle["focus"],
            "differentiation.structure": angle["structure"],
            "differentiation.tone": tone,
        },
    }


def render_rule_text(content: str, context: dict) -> str:
    def replace(match):
        token = match.group(1)
        if token not in context["token_values"]:
            raise ValueError(f"规则引用了未知数据：{token}")
        return str(context["token_values"][token])

    return PROMPT_TOKEN_PATTERN.sub(replace, str(content or ""))


def block_is_active(block: dict, context: dict) -> bool:
    condition = block.get("when")
    if not condition:
        return True
    if condition == "avoid_titles":
        return bool(context["avoid_titles"])
    return False


def render_data_block(source: str, context: dict) -> str:
    labels = context["labels"]
    samples = context["samples"]
    if source == "product.msku":
        return f"- MSKU：{context['msku']}"
    if source == "product.store":
        return f"- 店铺：{context['store']}"
    if source == "product.country":
        return f"- 国家：{context['country']}"
    if source == "product.product_type":
        return f"- 产品类型：{context['product_type']}"
    if source == "product.sample_source":
        return f"- 样本来源：{context['sample_source']}"
    if source == "product.differentiation_profile":
        return f"- 差异化档案编号：{context['digest'][:6].upper()}"
    if source == "samples.titles":
        return "\n\n".join(
            f"竞争对手商品标题{sample['position']}：{sample['title']}"
            for sample in samples
            if sample["title"]
        )
    if source == "samples.bullets":
        groups = []
        for sample in samples:
            if not sample["points"]:
                continue
            groups.append(
                f"\n五点描述 {sample['position']}:" + "\n".join(sample["points"])
            )
        if not groups:
            return ""
        return "竞争对手五点描述:\n\n" + "\n\n".join(groups)
    if source == "samples.brands":
        return "\n\n".join(
            f"竞争对手品牌名称{sample['position']}：{sample['brand']}"
            for sample in samples
            if sample["brand"]
        )
    if source == "product.brand":
        return labels.get("brand", "") + context["brand"]
    if source == "product.core_keyword":
        return labels.get("coreKeyword", "") + context["core_keyword"]
    if source == "product.important_keyword":
        return labels.get("importantKeyword", "") + context["important_keyword"]
    if source == "product.attributes":
        return "\n\n".join(
            f"产品属性参数{index + 1}：{text_value(context['product'].get(field))}"
            for index, field in enumerate(PRODUCT_ATTRIBUTE_FIELDS)
            if text_value(context["product"].get(field))
        )
    if source == "banned.words":
        return labels.get("bannedWords", "") + context["banned_words"]
    if source == "banned.brands":
        return labels.get("bannedBrands", "") + context["banned_brands"]
    if source == "marketplace.compliance_guidance":
        return context["marketplace_compliance_guidance"]
    if source == "marketplace.prohibited_content":
        return context["marketplace_prohibited_content"]
    raise ValueError(f"未知数据块来源：{source}")


def render_prompt_stage(schema: dict, stage_key: str, context: dict) -> dict:
    segments = []

    def walk(blocks: list[dict], active_refs: set[str]):
        for block in blocks:
            if not block_is_active(block, context):
                continue
            block_type = block.get("type")
            if block_type == "rule":
                text = render_rule_text(block.get("content", ""), context)
                if text:
                    segments.append(
                        {"type": "rule", "id": block.get("id", ""), "text": text}
                    )
                continue
            if block_type == "data":
                source = block.get("source", "")
                text = render_data_block(source, context)
                if text:
                    segments.append(
                        {
                            "type": "data",
                            "id": block.get("id", ""),
                            "source": source,
                            "editable_source": bool(
                                DATA_BLOCK_CATALOG.get(source, {}).get("editable_source")
                            ),
                            "text": text,
                        }
                    )

    walk(schema["stages"][stage_key], set())

    inline_data_sources = {
        "product.msku",
        "product.store",
        "product.country",
        "product.product_type",
        "product.sample_source",
        "product.differentiation_profile",
    }
    compacted_segments = []
    previous = None
    for segment in segments:
        text = compact_prompt_text(segment.get("text"))
        if not text:
            continue
        separator = ""
        if previous is not None:
            same_inline_data = (
                previous.get("type") == "data"
                and segment.get("type") == "data"
                and previous.get("source") in inline_data_sources
                and segment.get("source") in inline_data_sources
            )
            separator = "\n" if same_inline_data else "\n\n"
        compacted_segments.append({**segment, "text": text})
        if previous is not None:
            compacted_segments[-1]["text"] = separator + text
        previous = segment
    rendered_text = re.sub(
        r"\n{3,}",
        "\n\n",
        "".join(segment["text"] for segment in compacted_segments),
    ).strip("\n")
    return {"text": rendered_text, "segments": compacted_segments}


def get_preview_product(product_id=None) -> dict:
    if product_id in (None, ""):
        connection = connect_db()
        try:
            with connection.cursor() as cursor:
                cursor.execute(
                    """
                    SELECT id
                    FROM erp_amazon_product
                    WHERE import_status='可导入'
                    ORDER BY id ASC
                    LIMIT 1
                    """
                )
                first_product = cursor.fetchone()
        finally:
            connection.close()
        if not first_product:
            return PREVIEW_PRODUCT
        product_id = first_product["id"]
    connection = connect_db()
    try:
        with connection.cursor() as cursor:
            cursor.execute(
                "SELECT * FROM erp_amazon_product WHERE id=%s",
                (int(product_id),),
            )
            product = cursor.fetchone()
            if product:
                cursor.execute(
                    """
                    SELECT sample_index, source_type, capture_source, marketplace, asin,
                           brand, title, bullets_json, status, error_message
                    FROM erp_amazon_sample_listing
                    WHERE product_id=%s AND is_active=1
                    ORDER BY sample_index ASC, id ASC
                    """,
                    (product["id"],),
                )
                sample_data = []
                for sample in cursor.fetchall():
                    try:
                        points = json.loads(sample["bullets_json"] or "[]")
                    except (TypeError, ValueError):
                        points = []
                    if not isinstance(points, list):
                        points = []
                    if not (
                        text_value(sample.get("brand"))
                        or text_value(sample.get("title"))
                        or any(text_value(item) for item in points)
                    ):
                        continue
                    sample_data.append(
                        {
                            "sample_index": int(sample["sample_index"] or 0),
                            "source_type": sample["source_type"],
                            "capture_source": (
                                sample.get("capture_source")
                                or (
                                    "worker"
                                    if sample["source_type"] == "asin"
                                    else sample["source_type"] or ""
                                )
                            ),
                            "marketplace": sample["marketplace"],
                            "asin": sample["asin"],
                            "brand": sample.get("brand") or "",
                            "title": sample.get("title") or "",
                            "points": points,
                            "status": sample.get("status") or "",
                            "error_message": sample.get("error_message") or "",
                        }
                    )
                if sample_data:
                    product["sample_data"] = sample_data
    finally:
        connection.close()
    if not product:
        raise ImportValidationError("预览商品不存在或已被删除", 404)
    return dict(product)


def list_preview_products() -> list[dict]:
    connection = connect_db()
    try:
        with connection.cursor() as cursor:
            cursor.execute(
                """
                SELECT id, msku, store, country, brand, sample_scrape_status
                FROM erp_amazon_product
                WHERE import_status='可导入'
                ORDER BY id ASC
                LIMIT 50
                """
            )
            return [dict(row) for row in cursor.fetchall()]
    finally:
        connection.close()


def build_prompt_preview(
    schema: dict,
    banned_words: str,
    banned_brands: str,
    product_id=None,
    *,
    marketplace_compliance_guidance: str = "",
    marketplace_prohibited_content: str = "",
) -> dict:
    product = get_preview_product(product_id)
    context = build_prompt_context(
        product,
        attempt=1,
        avoid_titles=None,
        banned_words=banned_words,
        banned_brands=banned_brands,
        marketplace_compliance_guidance=marketplace_compliance_guidance,
        marketplace_prohibited_content=marketplace_prohibited_content,
    )
    stages = []
    prompts = {}
    for stage in PROMPT_STAGE_META:
        rendered = render_prompt_stage(schema, stage["key"], context)
        stages.append({**stage, **rendered})
        prompts[stage["key"]] = rendered["text"]

    data_values = {}
    for source in DATA_BLOCK_CATALOG:
        try:
            data_values[source] = render_data_block(source, context).strip()
        except ValueError:
            data_values[source] = ""

    warnings = []
    if not context["samples"]:
        warnings.append("当前预览商品没有竞品样本数据，竞品相关数据块将为空。")
    if not context["banned_words"]:
        warnings.append("当前违禁词为空。")
    if not context["banned_brands"]:
        warnings.append("当前违禁品牌为空。")

    return {
        "stages": stages,
        "prompts": prompts,
        "data_values": data_values,
        "warnings": warnings,
        "product": {
            "id": product.get("id"),
            "msku": product.get("msku") or "",
            "store": product.get("store") or "",
            "country": product.get("country") or "",
            "brand": product.get("brand") or "",
            "sample_count": len(context["samples"]),
            "is_demo": product.get("id") in (None, 0, "0"),
        },
    }


def get_ai_review_config_payload() -> dict:
    payload = get_ai_review_config_snapshot()
    payload["config_scope"] = "review"
    payload["ai_provider_catalog"] = list(AI_PROVIDER_CATALOG)
    payload["ai_reasoning_effort_options"] = list(
        AI_REASONING_EFFORT_OPTIONS
    )
    payload["ai_api_key_rotation_rule"] = AI_API_KEY_ROTATION_RULE
    payload["stage_meta"] = list(REVIEW_STAGE_META)
    payload["block_catalog"] = [
        {"source": source, **meta}
        for source, meta in REVIEW_DATA_BLOCK_CATALOG.items()
    ]
    payload["token_catalog"] = []
    payload["default_listing_prompt_schema"] = REVIEW_PROMPT_SCHEMA_DEFAULT
    payload["preview_products"] = []
    payload["permissions"] = {"can_edit": True}
    return payload


def get_prompt_config_payload(scope="generate") -> dict:
    scope = normalize_ai_model_config_scope(scope)
    if scope == "review":
        return get_ai_review_config_payload()
    payload = get_prompt_config_snapshot(scope)
    payload["config_scope"] = scope
    payload["ai_provider_catalog"] = list(AI_PROVIDER_CATALOG)
    payload["ai_reasoning_effort_options"] = list(
        AI_REASONING_EFFORT_OPTIONS
    )
    payload["ai_api_key_rotation_rule"] = AI_API_KEY_ROTATION_RULE
    payload["stage_meta"] = list(PROMPT_STAGE_META)
    payload["block_catalog"] = [
        {"source": source, **meta}
        for source, meta in DATA_BLOCK_CATALOG.items()
    ]
    payload["token_catalog"] = [
        {"key": key, **meta}
        for key, meta in PROMPT_TOKEN_CATALOG.items()
    ]
    payload["default_listing_prompt_schema"] = PROMPT_SCHEMA_DEFAULT
    try:
        payload["preview_products"] = list_preview_products()
    except Exception:
        traceback.print_exc()
        payload["preview_products"] = []
    payload["permissions"] = {"can_edit": True}
    return payload


def build_amazon_listing_prompts(
    product: dict,
    attempt: int = 1,
    avoid_titles: list[str] | None = None,
) -> dict:
    if not LISTING_TEMPLATES:
        raise ValueError("缺少 Amazon Listing Prompt 模板")
    prompt_config = get_prompt_config_values()
    schema = prompt_config.get("listing_prompt_schema")
    try:
        schema = validate_prompt_schema(schema or PROMPT_SCHEMA_DEFAULT)
    except Exception:
        traceback.print_exc()
        schema = PROMPT_SCHEMA_DEFAULT
    context = build_prompt_context(
        product,
        attempt=attempt,
        avoid_titles=avoid_titles,
        banned_words=prompt_config.get("banned_words", ""),
        banned_brands=prompt_config.get("banned_brands", ""),
        marketplace_compliance_guidance=prompt_config.get(
            MARKETPLACE_COMPLIANCE_GUIDANCE_KEY, ""
        ),
        marketplace_prohibited_content=prompt_config.get(
            MARKETPLACE_PROHIBITED_CONTENT_KEY, ""
        ),
    )
    return {
        stage_key: render_prompt_stage(schema, stage_key, context)["text"]
        for stage_key in PROMPT_STAGE_KEYS
    }


def requeue_legacy_ai_quota_failures() -> int:
    now = datetime.now()
    connection = connect_db()
    try:
        with connection.cursor() as cursor:
            cursor.execute(
                """
                UPDATE erp_amazon_listing_generation
                SET status='pending',
                    scheduled_at=%s,
                    attempts=0,
                    started_at=NULL,
                    finished_at=NULL,
                    last_error='',
                    updated_at=%s
                WHERE status='failed'
                  AND last_error LIKE %s
                """,
                (now, now, "%本月 AI 生成额度已用完%"),
            )
            count = int(cursor.rowcount or 0)
        connection.commit()
    except Exception:
        connection.rollback()
        raise
    finally:
        connection.close()
    return count


def create_pending_ai_listing_tasks() -> int:
    return amazon_ai_task_store.create_pending_ai_listing_tasks(
        connect_db,
        AI_LISTING_RUNNING_STALE_MINUTES,
    )


def claim_ai_listing_task(task_id: int | None = None):
    return amazon_ai_task_store.claim_ai_listing_task(
        connect_db,
        task_id,
    )


def publish_pending_ai_listing_tasks(limit: int = 500) -> int:
    return amazon_ai_task_store.publish_pending_ai_listing_tasks(
        connect_db,
        limit,
    )


def claim_ai_listing_review_task():
    return amazon_ai_task_store.claim_ai_listing_review_task(connect_db)


def finish_ai_listing_review_task(task_id: int, result: dict) -> None:
    amazon_ai_task_store.finish_ai_listing_review_task(
        connect_db,
        task_id,
        result,
    )


def fail_ai_listing_review_task(
    task_id: int,
    message: str,
    *,
    allow_retry: bool = True,
) -> None:
    amazon_ai_task_store.fail_ai_listing_review_task(
        connect_db,
        task_id,
        message,
        allow_retry=allow_retry,
    )


def finish_ai_listing_task(
    task_id: int,
    result: dict,
    candidates: list[dict],
    audit_callback=None,
) -> None:
    amazon_ai_task_store.finish_ai_listing_task(
        connect_db,
        task_id,
        result,
        candidates,
        audit_callback,
    )


def fail_ai_listing_task(
    task_id: int,
    message: str,
    *,
    allow_retry: bool = True,
) -> None:
    amazon_ai_task_store.fail_ai_listing_task(
        connect_db,
        task_id,
        message,
        allow_retry=allow_retry,
    )


def process_ai_listing_task(
    task: dict,
    api_key_override: str = "",
) -> None:
    connection = connect_db()
    try:
        with connection.cursor() as cursor:
            cursor.execute(
                "SELECT * FROM erp_amazon_product WHERE id=%s",
                (task["product_id"],),
            )
            product = cursor.fetchone()
    finally:
        connection.close()
    if not product:
        fail_ai_listing_task(task["id"], "商品不存在或已被删除")
        return

    attempt = int(task.get("attempts") or 1)
    usage_entries: list[dict] = []
    requested_by_id = task.get("requested_by_id")
    try:
        ensure_ai_provider_available()
    except ImportValidationError as exc:
        fail_ai_listing_task(
            task["id"],
            exc.message,
            allow_retry=False,
        )
        return
    if requested_by_id:
        requester = {
            "id": requested_by_id,
            "username": task.get("requested_by_name") or "",
        }
        try:
            check_ai_quota(requester)
        except ImportValidationError as exc:
            fail_ai_listing_task(
                task["id"],
                exc.message,
                allow_retry=False,
            )
            return
        record_online_audit(
            None,
            requester,
            "online_ai_generate",
            "amazon_product",
            product["id"],
            detail=f"task:{task['id']}",
        )
    prompts = build_amazon_listing_prompts(product, attempt=attempt)
    validation_config = get_listing_validation_config()
    print(
        json.dumps(
            {
                "event": "listing_task_start",
                "task_id": task["id"],
                "product_id": product["id"],
                "msku": product.get("msku"),
                "key_tag": hashlib.sha256(
                    api_key_override.encode("utf-8")
                ).hexdigest()[:12]
                if api_key_override
                else "rotating",
                "sample_status": product.get("sample_scrape_status"),
                "sample_success_count": product.get("sample_success_count"),
                "prompt_lengths": {
                    key: len(str(value))
                    for key, value in prompts.items()
                },
            },
            ensure_ascii=False,
        ),
        flush=True,
    )
    save_ai_listing_prompt(int(product["id"]), prompts)
    result = generate_listing_outputs(
        prompts,
        usage_entries,
        api_key_override=api_key_override,
    )
    candidates = parse_ai_listing_candidates(result)
    print(
        json.dumps(
            {
                "event": "listing_candidates_pre_repair",
                "task_id": task["id"],
                "product_id": product["id"],
                "validation": [
                    validate_listing_candidate_sections(
                        candidate,
                        validation_config,
                    )
                    for candidate in candidates
                ],
            },
            ensure_ascii=False,
            default=str,
        ),
        flush=True,
    )
    validation_fallback = result.get("__validation_fallback__")
    if isinstance(validation_fallback, dict) and validation_fallback:
        print(
            json.dumps(
                {
                    "event": "listing_validation_fallback",
                    "task_id": task["id"],
                    "product_id": product["id"],
                    "stages": validation_fallback,
                },
                ensure_ascii=False,
                default=str,
            ),
            flush=True,
        )
    else:
        candidates = repair_listing_validation_sections(
            product,
            candidates,
            prompts,
            usage_entries,
            validation_config,
            api_key_override,
        )
    print(
        json.dumps(
            {
                "event": "listing_candidates_post_repair",
                "task_id": task["id"],
                "product_id": product["id"],
                "validation": [
                    validate_listing_candidate_sections(
                        candidate,
                        validation_config,
                    )
                    for candidate in candidates
                ],
            },
            ensure_ascii=False,
            default=str,
        ),
        flush=True,
    )
    finish_ai_listing_task(
        task["id"],
        result,
        candidates,
        lambda cursor: enqueue_online_audit(
            cursor,
            None,
            requester if requested_by_id else None,
            "online_ai_usage",
            "amazon_product",
            product["id"],
            detail=json.dumps(
                summarize_ai_usage(usage_entries),
                ensure_ascii=False,
            ),
        ),
    )


def process_ai_listing_review_task(
    task: dict,
    api_key_override: str = "",
) -> None:
    try:
        candidates = json.loads(task.get("candidates_json") or "[]")
    except (TypeError, ValueError):
        candidates = []
    if not isinstance(candidates, list) or not candidates:
        fail_ai_listing_review_task(
            task["id"],
            "生成结果为空，无法执行 Listing 审核",
            allow_retry=False,
        )
        return

    snapshot = get_ai_review_config_snapshot()
    schema = validate_review_prompt_schema(
        snapshot["listing_prompt_schema"]["value"]
    )
    prohibited_content = snapshot[REVIEW_PROHIBITED_CONTENT_KEY]["value"]
    judgment_rules = snapshot[REVIEW_JUDGMENT_RULES_KEY]["value"]
    runtime = get_ai_runtime_config("review")
    api_keys = [
        str(item or "").strip()
        for item in runtime.get("api_keys") or []
        if str(item or "").strip()
    ]
    if api_key_override:
        api_keys = [str(api_key_override).strip()]
    if not api_keys:
        raise AIProviderError("审核 Listing 尚未配置 API Key")

    usage_entries: list[dict] = []
    candidate_results = []
    for candidate in candidates:
        if not isinstance(candidate, dict):
            continue
        candidate_index = int(candidate.get("index") or 0)
        rendered = render_review_prompt_for_candidate(
            schema,
            prohibited_content,
            judgment_rules,
            candidate,
        )
        api_key = api_keys[0] if api_key_override else next_ai_api_key(
            runtime["api_keys"]
        )
        started_at = time.perf_counter()
        answer = provider_call_ai_chat(
            [{"role": "user", "content": rendered["text"]}],
            api_base=runtime["api_base"],
            api_key=api_key,
            model=runtime["model"],
            provider=runtime.get("provider", "deepseek"),
            reasoning_effort=runtime["reasoning_effort"],
            extra_body=runtime["extra_body"],
            proxy_url=AI_PROXY_URL,
            timeout=AI_REQUEST_TIMEOUT,
            usage_sink=usage_entries,
        )
        candidate_results.append(
            {
                "index": candidate_index,
                "status": "success",
                "text": str(answer or "").strip(),
                "duration_ms": round(
                    (time.perf_counter() - started_at) * 1000
                ),
            }
        )

    usage_summary = {
        "requests": len(candidate_results),
        "prompt_tokens": sum(
            int(item.get("prompt_tokens") or 0) for item in usage_entries
        ),
        "completion_tokens": sum(
            int(item.get("completion_tokens") or 0)
            for item in usage_entries
        ),
        "total_tokens": sum(
            int(item.get("total_tokens") or 0) for item in usage_entries
        ),
    }
    result = {
        "generation_task_id": int(task["id"]),
        "product_id": int(task["product_id"]),
        "provider": runtime["provider"],
        "model": runtime["model"],
        "candidates": candidate_results,
        "usage": usage_summary,
        "finished_at": datetime.now().strftime("%Y-%m-%d %H:%M:%S"),
    }
    finish_ai_listing_review_task(task["id"], result)
    print(
        json.dumps(
            {
                "event": "listing_review_finished",
                "task_id": task["id"],
                "product_id": task["product_id"],
                "candidate_count": len(candidate_results),
                "model": runtime["model"],
                "usage": usage_summary,
            },
            ensure_ascii=False,
        ),
        flush=True,
    )


def get_ai_listing_review_state(product_id: int) -> dict:
    connection = connect_db()
    try:
        with connection.cursor() as cursor:
            cursor.execute(
                """
                SELECT id, ai_listing_review_status,
                       ai_listing_review_json
                FROM erp_amazon_product
                WHERE id=%s
                """,
                (product_id,),
            )
            product = cursor.fetchone()
            if not product:
                raise ImportValidationError("商品不存在或已被删除", 404)
            cursor.execute(
                """
                SELECT id, review_status, review_result_json,
                       review_error, review_finished_at
                FROM erp_amazon_listing_generation
                WHERE product_id=%s
                ORDER BY id DESC
                LIMIT 1
                """,
                (product_id,),
            )
            task = cursor.fetchone() or {}
    finally:
        connection.close()

    def decode(value):
        if not value:
            return None
        if isinstance(value, dict):
            return value
        try:
            return json.loads(value)
        except (TypeError, ValueError):
            return None

    review = decode(task.get("review_result_json")) or decode(
        product.get("ai_listing_review_json")
    )
    finished_at = task.get("review_finished_at")
    return {
        "product_id": product["id"],
        "status": task.get("review_status")
        or product.get("ai_listing_review_status")
        or "",
        "review": review,
        "error": task.get("review_error") or "",
        "finished_at": (
            finished_at.strftime("%Y-%m-%d %H:%M:%S")
            if isinstance(finished_at, datetime)
            else str(finished_at or "")
        ),
    }


def retry_ai_listing_task(
    product_id: int,
    requested_by: dict | None = None,
    audit_callback=None,
) -> dict:
    now = datetime.now()
    connection = connect_db()
    try:
        with connection.cursor() as cursor:
            cursor.execute(
                """
                SELECT id, status, source_updated_at
                FROM erp_amazon_listing_generation
                WHERE product_id=%s
                ORDER BY id DESC
                LIMIT 1
                FOR UPDATE
                """,
                (product_id,),
            )
            task = cursor.fetchone()
            cursor.execute(
                """
                SELECT id, updated_at, import_status, ai_listing, sample_scrape_status
                FROM erp_amazon_product
                WHERE id=%s
                FOR UPDATE
                """,
                (product_id,),
            )
            product = cursor.fetchone()
            if not product:
                raise ValueError("商品不存在或已被删除")
            if (
                product["import_status"] != "可导入"
                or product["ai_listing"] != "开"
                or product["sample_scrape_status"] not in {"success", "partial"}
            ):
                raise ValueError("当前商品状态不允许生成 Listing")
            if task and task["status"] == "running":
                raise ValueError("当前商品正在生成 Listing，请等待本轮完成")
            requested_by_id = requested_by.get("id") if requested_by else None
            requested_by_name = (
                (requested_by.get("user_name") or requested_by.get("username") or "")
                if requested_by
                else ""
            )
            if task:
                cursor.execute(
                    """
                    UPDATE erp_amazon_listing_generation
                    SET status='pending', attempts=0, source_updated_at=%s,
                        scheduled_at=%s, started_at=NULL, finished_at=NULL,
                        last_error='', candidates_json=NULL, result_json=NULL,
                        review_status=NULL, review_attempts=0,
                        review_scheduled_at=NULL, review_started_at=NULL,
                        review_finished_at=NULL, review_error='',
                        review_result_json=NULL,
                        requested_by_id=%s, requested_by_name=%s,
                        updated_at=%s
                    WHERE id=%s
                    """,
                    (
                        product["updated_at"], now,
                        requested_by_id, requested_by_name, now, task["id"],
                    ),
                )
                task_id = task["id"]
            else:
                cursor.execute(
                    """
                    INSERT INTO erp_amazon_listing_generation
                        (product_id, status, attempts, max_attempts,
                         source_updated_at, scheduled_at, requested_by_id,
                         requested_by_name, created_at, updated_at)
                    VALUES (%s, 'pending', 0, 3, %s, %s, %s, %s, %s, %s)
                    """,
                    (
                        product_id, product["updated_at"],
                        now, requested_by_id, requested_by_name, now, now,
                    ),
                )
                task_id = cursor.lastrowid
            cursor.execute(
                """
                UPDATE erp_amazon_product
                SET ai_listing_candidates_json=NULL,
                    ai_listing_generated_at=NULL,
                    ai_listing_review_status='',
                    ai_listing_review_json=NULL,
                    ai_listing_review_updated_at=NULL
                WHERE id=%s
                """,
                (product_id,),
            )
            if audit_callback:
                audit_callback(cursor)
        connection.commit()
        get_ai_task_coordinator().publish_task(task_id)
        return {"task_id": task_id, "status": "pending"}
    except Exception:
        connection.rollback()
        raise
    finally:
        connection.close()


def ai_listing_task_creation_loop() -> None:
    coordinator = get_ai_task_coordinator()
    next_reconcile_at = 0.0
    while True:
        try:
            create_pending_ai_listing_tasks()
            if (
                coordinator.enabled
                and time.monotonic() >= next_reconcile_at
            ):
                publish_pending_ai_listing_tasks()
                next_reconcile_at = (
                    time.monotonic()
                    + coordinator.reconcile_interval_seconds
                )
        except Exception:
            traceback.print_exc()
        time.sleep(AI_LISTING_POLL_SECONDS)


def ai_listing_task_worker_loop(api_key_override: str = "") -> None:
    while True:
        task = None
        try:
            task = claim_ai_listing_task()
            if not task:
                time.sleep(2)
                continue
            process_ai_listing_task(
                task,
                api_key_override=api_key_override,
            )
        except Exception as exc:
            traceback.print_exc()
            if task:
                fail_ai_listing_task(task["id"], f"{type(exc).__name__}: {exc}")
            else:
                time.sleep(5)


def start_ai_listing_background_workers() -> None:
    if not AI_LISTING_WORKERS_ENABLED:
        print("AI listing background workers are disabled", flush=True)
        return
    Thread(
        target=ai_listing_task_creation_loop,
        name="ai-listing-task-creator",
        daemon=True,
    ).start()
    coordinator = get_ai_task_coordinator()
    if coordinator.enabled:
        print(
            "Redis AI dispatch is enabled; embedded MySQL task workers "
            "are disabled. Run services/amazon/amazon_ai_worker.py.",
            flush=True,
        )
        return
    for index in range(AI_LISTING_WORKER_COUNT):
        Thread(
            target=ai_listing_task_worker_loop,
            name=f"ai-listing-worker-{index + 1}",
            daemon=True,
        ).start()


RPA_FEEDBACK_HISTORY_MAX_DAYS = 366


def capture_rpa_feedback_snapshot(
    now: datetime | None = None,
) -> dict:
    current = (now or datetime.now()).replace(microsecond=0)
    connection = connect_db()
    try:
        with connection.cursor() as cursor:
            cursor.execute(
                """
                SELECT
                    p.ai_listing,
                    p.ai_listing_selected_json,
                    p.upload_store,
                    p.upload_result,
                    p.import_status,
                    p.category_node,
                    p.brand,
                    p.price,
                    p.length_cm,
                    p.width_cm,
                    p.height_cm,
                    p.weight_g,
                    p.upload_time,
                    p.product_type,
                    p.m3u8_url,
                    p.upload_video,
                    p.upload_video_result,
                    p.restock_test,
                    p.restock_test_asin,
                    p.restock_test_result,
                    p.date_time,
                    COALESCE(b.created_at, p.created_at) AS import_at,
                    p.owner_name,
                    p.department,
                    p.group_name,
                    p.store,
                    p.country,
                    p.chinese_keyword,
                    p.english_keyword,
                    p.manual_listing_json,
                    p.upload_listing_json,
                    p.sp_auto_pick,
                    p.sp_manual_asin,
                    p.sp_manual_keyword,
                    p.sb_video,
                    p.sd_asin,
                    p.sd_audience,
                    p.ad_open_feedback,
                    p.sp_auto_pick_feedback,
                    p.sp_manual_asin_feedback,
                    p.sp_manual_keyword_feedback,
                    p.sb_video_feedback,
                    p.sd_asin_feedback,
                    p.sd_audience_feedback,
                    g.status AS ai_listing_task_status
                FROM erp_amazon_product p
                LEFT JOIN erp_amazon_import_batch b
                    ON b.id=p.batch_id
                LEFT JOIN (
                    SELECT current_task.*
                    FROM erp_amazon_listing_generation current_task
                    INNER JOIN (
                        SELECT product_id, MAX(id) AS id
                        FROM erp_amazon_listing_generation
                        GROUP BY product_id
                    ) latest ON latest.id=current_task.id
                ) g ON g.product_id=p.id
                ORDER BY p.id
                """
            )
            rows = cursor.fetchall()
            groups = build_grouped_rpa_feedback_snapshot(rows, current)
            snapshot_hour = current.replace(
                minute=0,
                second=0,
                microsecond=0,
            )
            cursor.execute(
                """
                DELETE FROM erp_rpa_feedback_snapshot_v3
                WHERE snapshot_hour=%s
                """,
                (snapshot_hour,),
            )
            for group in groups:
                status_counts = group["status_counts"]
                waiting_counts = group["task_waiting_counts"]
                cursor.execute(
                    """
                    INSERT INTO erp_rpa_feedback_snapshot_v3 (
                        snapshot_hour, captured_at, import_date,
                        owner_name, department, group_name,
                        product_count, enabled_task_count,
                        success_count, failed_count, manual_count,
                        waiting_count, ai_listing_waiting_count,
                        upload_store_waiting_count,
                        restock_test_waiting_count, ad_waiting_count,
                        upload_video_waiting_count, no_feedback_count,
                        waiting_over_5d_count, manual_over_3d_count,
                        created_at, updated_at
                    )
                    VALUES (
                        %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s,
                        %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s
                    )
                    """,
                    (
                        snapshot_hour,
                        current,
                        group["import_date"],
                        group["owner_name"],
                        group["department"],
                        group["group_name"],
                        group["product_count"],
                        group["enabled_task_count"],
                        status_counts["success"],
                        status_counts["failed"],
                        status_counts["manual"],
                        status_counts["waiting"],
                        waiting_counts["aiListing"],
                        waiting_counts["uploadStore"],
                        waiting_counts["restockTest"],
                        waiting_counts["adOpen"],
                        waiting_counts["uploadVideo"],
                        group["no_feedback_count"],
                        group["waiting_over_5d_count"],
                        group["manual_over_3d_count"],
                        current,
                        current,
                    ),
                )
        connection.commit()
    finally:
        connection.close()
    return {
        "snapshot_hour": snapshot_hour.strftime("%Y-%m-%d %H:%M:%S"),
        "captured_at": current.strftime("%Y-%m-%d %H:%M:%S"),
        "scope_count": len(groups),
        "product_count": sum(item["product_count"] for item in groups),
        "enabled_task_count": sum(
            item["enabled_task_count"] for item in groups
        ),
    }


def parse_rpa_feedback_history_time(
    value: str | None,
    default: datetime,
    *,
    end_of_day: bool = False,
) -> datetime:
    raw = str(value or "").strip()
    if not raw:
        return default
    if re.fullmatch(r"\d{4}-\d{2}-\d{2}", raw):
        parsed = datetime.strptime(raw, "%Y-%m-%d")
        if end_of_day:
            parsed += timedelta(days=1, microseconds=-1)
        return parsed
    try:
        parsed = datetime.fromisoformat(raw.replace("Z", "+00:00"))
    except ValueError as exc:
        raise ImportValidationError(
            "时间筛选格式必须为 YYYY-MM-DD HH:mm:ss",
            400,
        ) from exc
    if parsed.tzinfo is not None:
        parsed = parsed.astimezone().replace(tzinfo=None)
    return parsed


def list_rpa_feedback_history(
    start_value: str | None = None,
    end_value: str | None = None,
) -> dict:
    now = datetime.now()
    start = parse_rpa_feedback_history_time(
        start_value,
        now - timedelta(days=7),
    )
    end = parse_rpa_feedback_history_time(
        end_value,
        now,
        end_of_day=True,
    )
    if end < start:
        raise ImportValidationError("结束时间不能早于开始时间", 400)
    if end - start > timedelta(days=RPA_FEEDBACK_HISTORY_MAX_DAYS):
        raise ImportValidationError("时间范围不能超过 366 天", 400)

    connection = connect_db()
    try:
        with connection.cursor() as cursor:
            cursor.execute(
                """
                SELECT snapshot_hour, captured_at, import_date,
                       owner_name, department, group_name,
                       product_count, enabled_task_count,
                       success_count, failed_count, manual_count,
                       waiting_count, ai_listing_waiting_count,
                       upload_store_waiting_count,
                       restock_test_waiting_count, ad_waiting_count,
                       upload_video_waiting_count, no_feedback_count,
                       waiting_over_5d_count, manual_over_3d_count
                FROM erp_rpa_feedback_snapshot_v3
                WHERE captured_at >= %s AND captured_at <= %s
                ORDER BY captured_at, import_date, owner_name
                """,
                (start, end),
            )
            rows = cursor.fetchall()
    finally:
        connection.close()

    snapshots = []
    for row in rows:
        snapshots.append(
            {
                "snapshotHour": (
                    row["snapshot_hour"].strftime("%Y-%m-%d %H:%M:%S")
                    if isinstance(row.get("snapshot_hour"), datetime)
                    else str(row.get("snapshot_hour") or "")
                ),
                "capturedAt": (
                    row["captured_at"].strftime("%Y-%m-%d %H:%M:%S")
                    if isinstance(row.get("captured_at"), datetime)
                    else str(row.get("captured_at") or "")
                ),
                "productCount": int(row.get("product_count") or 0),
                "enabledTaskCount": int(
                    row.get("enabled_task_count") or 0
                ),
                "importDate": (
                    row["import_date"].strftime("%Y-%m-%d")
                    if hasattr(row.get("import_date"), "strftime")
                    else str(row.get("import_date") or "")
                ),
                "ownerName": str(row.get("owner_name") or ""),
                "department": str(row.get("department") or ""),
                "groupName": str(row.get("group_name") or ""),
                "statusCounts": {
                    "success": int(row.get("success_count") or 0),
                    "failed": int(row.get("failed_count") or 0),
                    "manual": int(row.get("manual_count") or 0),
                    "waiting": int(row.get("waiting_count") or 0),
                },
                "taskWaitingCounts": {
                    "aiListing": int(
                        row.get("ai_listing_waiting_count") or 0
                    ),
                    "uploadStore": int(
                        row.get("upload_store_waiting_count") or 0
                    ),
                    "restockTest": int(
                        row.get("restock_test_waiting_count") or 0
                    ),
                    "adOpen": int(row.get("ad_waiting_count") or 0),
                    "uploadVideo": int(
                        row.get("upload_video_waiting_count") or 0
                    ),
                },
                "noFeedbackCount": int(
                    row.get("no_feedback_count") or 0
                ),
                "waitingOver5dCount": int(
                    row.get("waiting_over_5d_count") or 0
                ),
                "manualOver3dCount": int(
                    row.get("manual_over_3d_count") or 0
                ),
            }
        )
    return {
        "start": start.strftime("%Y-%m-%d %H:%M:%S"),
        "end": end.strftime("%Y-%m-%d %H:%M:%S"),
        "snapshots": snapshots,
        "tasks": rpa_summary_task_catalog(),
    }


def rpa_feedback_snapshot_loop() -> None:
    try:
        capture_rpa_feedback_snapshot()
    except Exception:
        traceback.print_exc()
    while True:
        now = datetime.now()
        next_hour = now.replace(
            minute=0,
            second=0,
            microsecond=0,
        ) + timedelta(hours=1)
        time.sleep(max(1, (next_hour - now).total_seconds()))
        try:
            capture_rpa_feedback_snapshot()
        except Exception:
            traceback.print_exc()


def start_rpa_feedback_snapshot_scheduler() -> None:
    Thread(
        target=rpa_feedback_snapshot_loop,
        name="rpa-feedback-snapshot-scheduler",
        daemon=True,
    ).start()


def backfill_missing_m3u8_jobs() -> int:
    now = datetime.now()
    queued = 0
    connection = connect_db()
    try:
        with connection.cursor() as cursor:
            cursor.execute(
                """
                SELECT id, original_asin, original_country,
                       image_links_json, image_scrape_status,
                       image_scraped_at, m3u8_url
                FROM erp_amazon_product
                WHERE product_type='老品'
                  AND TRIM(COALESCE(m3u8_url, ''))=''
                  AND image_scrape_status='idle'
                ORDER BY id
                FOR UPDATE
                """
            )
            rows = cursor.fetchall()
            for row in rows:
                asin = text_value(row.get("original_asin"))
                country = text_value(row.get("original_country"))
                marketplace = COUNTRY_MARKETPLACE.get(country, "")
                if not is_valid_asin(asin) or not marketplace:
                    continue
                queued += sync_own_gallery_job(
                    cursor,
                    int(row["id"]),
                    {
                        "product_type": "老品",
                        "original_asin": asin,
                        "original_country": country,
                    },
                    row,
                    now,
                )
        connection.commit()
    except Exception:
        connection.rollback()
        raise
    finally:
        connection.close()
    return queued


def reset_due_restock_tests(now: datetime | None = None) -> int:
    current = now or datetime.now()
    scheduled_at = current.replace(
        hour=RESTOCK_RETEST_SCHEDULE_HOUR,
        minute=RESTOCK_RETEST_SCHEDULE_MINUTE,
        second=0,
        microsecond=0,
    )
    if current < scheduled_at:
        return 0
    start_of_today = datetime.combine(current.date(), datetime.min.time())
    connection = connect_db()
    try:
        with connection.cursor() as cursor:
            cursor.execute(
                """
                SELECT id, restock_test_result, restock_test_link_status
                FROM erp_amazon_product
                WHERE restock_test_time IS NOT NULL
                  AND restock_test_time < %s
                ORDER BY id
                """,
                (start_of_today,),
            )
            rows = cursor.fetchall()
    finally:
        connection.close()

    reset_count = 0
    for row in rows:
        can_reset, _reason = restock_test_can_reset(row)
        if not can_reset:
            continue
        reset_product_restock_test(int(row["id"]))
        reset_count += 1
    if reset_count:
        print(
            f"Automatically reset {reset_count} restock test row(s)",
            flush=True,
        )
    return reset_count


def restock_retest_scheduler_loop() -> None:
    while True:
        try:
            reset_due_restock_tests()
        except Exception:
            traceback.print_exc()
        time.sleep(RESTOCK_RETEST_POLL_SECONDS)


def start_restock_retest_scheduler() -> None:
    Thread(
        target=restock_retest_scheduler_loop,
        name="restock-retest-scheduler",
        daemon=True,
    ).start()


def upload_video_switch_sync_loop() -> None:
    while True:
        try:
            updated = sync_auto_upload_video_switches()
            if updated:
                print(
                    f"Automatically enabled upload video for {updated} product(s)",
                    flush=True,
                )
        except Exception:
            traceback.print_exc()
        time.sleep(UPLOAD_VIDEO_SYNC_POLL_SECONDS)


def start_upload_video_switch_sync_scheduler() -> None:
    Thread(
        target=upload_video_switch_sync_loop,
        name="upload-video-switch-sync",
        daemon=True,
    ).start()


class Handler(BaseHTTPRequestHandler):
    server_version = "ZhishuAmazonImport/1.0"

    def log_message(self, format, *args):
        sys.stdout.write("%s - %s\n" % (self.address_string(), format % args))
        sys.stdout.flush()

    def _send_json(self, status: int, payload):
        body = json.dumps(payload, ensure_ascii=False, default=str).encode("utf-8")
        self._send_bytes(
            status,
            body,
            "application/json; charset=utf-8",
        )

    def _send_bytes(
        self,
        status: int,
        body: bytes,
        content_type: str,
        extra_headers: dict | None = None,
    ):
        self.send_response(status)
        self.send_header("Content-Type", content_type)
        self.send_header("Content-Length", str(len(body)))
        origin = self.headers.get("Origin", "")
        if origin in ALLOWED_ORIGINS:
            self.send_header("Access-Control-Allow-Origin", origin)
            self.send_header("Vary", "Origin")
        self.send_header("Access-Control-Allow-Headers", "Authorization, Content-Type")
        self.send_header("Access-Control-Allow-Methods", "GET, POST, OPTIONS")
        self.send_header("Cache-Control", "no-store")
        self.send_header("X-Content-Type-Options", "nosniff")
        self.send_header("X-Request-ID", self.headers.get("X-Request-ID", uuid.uuid4().hex))
        for key, value in (extra_headers or {}).items():
            self.send_header(key, value)
        self.end_headers()
        self.wfile.write(body)

    def do_OPTIONS(self):
        self.send_response(204)
        origin = self.headers.get("Origin", "")
        if origin in ALLOWED_ORIGINS:
            self.send_header("Access-Control-Allow-Origin", origin)
            self.send_header("Vary", "Origin")
        self.send_header("Access-Control-Allow-Headers", "Authorization, Content-Type")
        self.send_header("Access-Control-Allow-Methods", "GET, POST, OPTIONS")
        self.send_header("Access-Control-Max-Age", "86400")
        self.end_headers()

    def do_GET(self):
        try:
            if self.path.startswith("/api/health/"):
                database_status = "ok"
                try:
                    connection = connect_db()
                    try:
                        with connection.cursor() as cursor:
                            cursor.execute("SELECT 1")
                    finally:
                        connection.close()
                except Exception:
                    database_status = "error"
                redis_status = "ok"
                scrape_pause_seconds = 0
                try:
                    limiter = get_rate_limiter()
                    limiter.ping()
                    scrape_pause_seconds = int(
                        limiter.pause_remaining()
                    )
                except RateLimiterUnavailable:
                    redis_status = "error"
                healthy = (
                    database_status == "ok"
                    and redis_status == "ok"
                )
                self._send_json(
                    200 if healthy else 503,
                    {
                        "ok": healthy,
                        "service": "zhishu-amazon-import",
                        "port": PORT,
                        "database": database_status,
                        "redis": redis_status,
                        "scrape_pause_seconds": scrape_pause_seconds,
                    },
                )
                return

            path = self.path.split("?", 1)[0]
            from urllib.parse import parse_qs, urlparse

            query = parse_qs(urlparse(self.path).query)
            product_view = query.get("view", [""])[0].strip()
            if path == "/api/ai-prompt-config/":
                require_prompt_config_manager(self)
                config_scope = normalize_ai_model_config_scope(
                    query.get("scope", ["generate"])[0]
                )
                self._send_json(
                    200,
                    get_prompt_config_payload(config_scope),
                )
                return
            if path == "/api/proxy-config/":
                if not PROXY_CONFIG_API_ENABLED:
                    raise ImportValidationError("代理配置暂不可访问", 404)
                require_proxy_config_manager(self)
                self._send_json(200, get_proxy_config_payload())
                return
            if path == "/api/amazon-listing/validation-config/":
                require_permissions(
                    self,
                    "online.view",
                    "online.ai_listing.view",
                    "online.field.listing",
                )
                self._send_json(200, get_listing_validation_config())
                return
            if path == "/api/amazon-import/template/":
                require_component_permission(
                    self,
                    "product-data",
                    "online.import",
                )
                if not AMAZON_IMPORT_TEMPLATE_PATH.is_file():
                    raise ImportValidationError("导入模板文件不存在", 404)
                from urllib.parse import quote

                self._send_bytes(
                    200,
                    AMAZON_IMPORT_TEMPLATE_PATH.read_bytes(),
                    "application/vnd.ms-excel.sheet.macroEnabled.12",
                    {
                        "Content-Disposition": (
                            "attachment; filename=amazon-import-template.xlsm; "
                            f"filename*=UTF-8''{quote(AMAZON_IMPORT_TEMPLATE_FILE_NAME)}"
                        )
                    },
                )
                return
            if path == "/api/ai-balance/":
                require_component_permission(
                    self,
                    "temp-sheet",
                    "online.ai_generate",
                )
                self._send_json(200, get_ai_provider_balance())
                return
            if path == "/api/amazon-products/revision/":
                require_any_component_view(self)
                self._send_json(200, get_amazon_product_revision())
                return
            if path == "/api/amazon-products/revision-stream/":
                require_any_component_view(self)
                stream_amazon_product_revisions(self)
                return

            component = ""
            if path == "/api/lingxing-ad-configs/":
                component = "ad-open"
            elif path == "/api/rpa-feedback-history/":
                component = "rpa-charts"
            elif path in {
                "/api/amazon-import-batches/",
                "/api/amazon-import-items/",
            }:
                component = "product-data"
            elif path == "/api/amazon-products/export/":
                component = "temp-sheet"
            elif (
                path.startswith("/api/amazon-products/")
                and path.endswith("/ai-listing-prompt/")
            ):
                component = "temp-sheet"
            elif path in SAMPLE_DETAIL_API_PATHS:
                component = "temp-sheet"
            else:
                component = (
                    product_view
                    if product_view
                    in ONLINE_COMPONENT_VIEW_PERMISSIONS
                    else ""
                )

            account = (
                require_component_permission(self, component)
                if component
                else require_any_component_view(self)
            )
            validate_online_view_permissions(
                path,
                account,
                component,
            )
            if (
                path == "/api/amazon-import-items/"
                and not has_permission(
                    account,
                    "online.import_records.detail",
                )
            ):
                raise ImportValidationError(
                    "当前账号没有查看导入明细的权限",
                    403,
                )
            include_ai_listing_prompt = can_view_ai_listing_prompt(account)
            can_edit_summary = (
                product_view == "rpa-summary"
                and has_permission(account, "online.summary.update")
            )
            include_sample = (
                has_permission(account, "online.field.sample")
                or can_edit_summary
            )
            include_listing = (
                has_permission(account, "online.field.listing")
                or can_edit_summary
            )
            include_listing_candidates = True
            include_raw_data = True
            prompt_path_match = re.fullmatch(
                r"/api/amazon-products/(\d+)/ai-listing-prompt/",
                path,
            )
            if prompt_path_match:
                if not include_ai_listing_prompt:
                    raise ImportValidationError(
                        "当前账号没有查看 AI Listing Prompt 的权限",
                        403,
                    )
                connection = connect_db()
                try:
                    with connection.cursor() as cursor:
                        cursor.execute(
                            """
                            SELECT ai_listing_prompt_json
                            FROM erp_amazon_product
                            WHERE id=%s
                            """,
                            (int(prompt_path_match.group(1)),),
                        )
                        row = cursor.fetchone()
                finally:
                    connection.close()
                if not row:
                    raise ImportValidationError("商品不存在", 404)
                raw_prompt = row.get("ai_listing_prompt_json")
                try:
                    prompt = json.loads(raw_prompt) if raw_prompt else {}
                except (TypeError, ValueError):
                    prompt = {}
                self._send_json(200, {"prompt": prompt})
                return
            review_path_match = re.fullmatch(
                r"/api/amazon-products/(\d+)/ai-listing-review/",
                path,
            )
            if review_path_match:
                if not include_listing:
                    raise ImportValidationError(
                        "当前账号没有查看 AI Listing 审核结果的权限",
                        403,
                    )
                self._send_json(
                    200,
                    get_ai_listing_review_state(
                        int(review_path_match.group(1))
                    ),
                )
                return
            if path == "/api/amazon-product-filter-options/":
                self._send_json(
                    200,
                    {"rows": get_amazon_product_filter_facets()},
                )
                return
            if path == "/api/amazon-import-dropdown-options/":
                self._send_json(
                    200,
                    get_amazon_import_dropdown_options(),
                )
                return
            if path == "/api/lingxing-ad-configs/":
                self._send_json(
                    200,
                    {"rows": list_lingxing_ad_configs()},
                )
                return
            if path == "/api/rpa-feedback-history/":
                from urllib.parse import parse_qs, urlparse

                history_query = parse_qs(urlparse(self.path).query)
                self._send_json(
                    200,
                    list_rpa_feedback_history(
                        history_query.get("start", [None])[0],
                        history_query.get("end", [None])[0],
                    ),
                )
                return
            if product_view:
                include_sample = (
                    include_sample
                    and product_view in {"temp-sheet", "rpa-summary"}
                )
                include_listing = include_listing and product_view in {
                    "temp-sheet",
                    "upload-store",
                    "rpa-summary",
                }
                include_listing_candidates = product_view == "temp-sheet"
                include_raw_data = False
            product_list_columns = amazon_product_list_columns(product_view)
            page_size = query_int(
                query, "page_size", DEFAULT_PAGE_SIZE, 1, MAX_PAGE_SIZE
            )
            page = query_int(query, "page", 1, 1, 2_147_483_647)
            offset = (page - 1) * page_size
            product_query = build_amazon_product_query(query)
            product_params = product_query["params"]
            product_where = product_query["where_sql"]
            product_from = product_query["from_sql"]
            export_validation_config = (
                get_listing_validation_config()
                if path == "/api/amazon-products/export/"
                else None
            )

            connection = connect_db()
            try:
                with connection.cursor() as cursor:
                    if path == "/api/amazon-products/export/":
                        if not (
                            include_listing
                            and has_permission(
                                account,
                                "online.ai_listing.export",
                            )
                        ):
                            raise ImportValidationError(
                                "当前账号没有导出 AI Listing 结果的权限",
                                403,
                            )
                        cursor.execute(
                            f"""
                            SELECT p.msku, p.owner_name, p.store,
                                   p.ai_listing_candidates_json,
                                   p.ai_listing_review_json
                            {product_from}
                            {product_where}
                            ORDER BY p.id DESC
                            """,
                            product_params,
                        )
                        export_rows = cursor.fetchall()
                        export_bytes = build_ai_listing_export_xlsx(
                            export_rows,
                            export_validation_config,
                        )
                        from urllib.parse import quote

                        export_name = (
                            "AI_Listing_导出_"
                            f"{datetime.now().strftime('%Y%m%d_%H%M%S')}.xlsx"
                        )
                        self._send_bytes(
                            200,
                            export_bytes,
                            (
                                "application/vnd.openxmlformats-officedocument."
                                "spreadsheetml.sheet"
                            ),
                            {
                                "Content-Disposition": (
                                    "attachment; filename=ai-listing-export.xlsx; "
                                    f"filename*=UTF-8''{quote(export_name)}"
                                )
                            },
                        )
                        return
                    if path == "/api/amazon-products/":
                        cursor.execute(
                            f"SELECT COUNT(*) {product_from} {product_where}",
                            product_params,
                        )
                        total = int(cursor.fetchone()["COUNT(*)"] or 0)
                        cursor.execute(
                            f"""
                            SELECT {product_list_columns},
                                   g.id AS ai_listing_task_id,
                                   g.status AS ai_listing_task_status,
                                   g.last_error AS ai_listing_task_error
                            {product_from}
                            {product_where}
                            ORDER BY p.id DESC
                            LIMIT %s OFFSET %s
                            """,
                            (*product_params, page_size, offset),
                        )
                        rows = cursor.fetchall()
                        serialized_rows = [
                            serialize_product(
                                row,
                                include_prompt=False,
                                include_sample=include_sample,
                                include_listing=include_listing,
                                include_listing_candidates=(
                                    include_listing_candidates
                                ),
                                include_raw_data=include_raw_data,
                            )
                            for row in rows
                        ]
                        self._send_json(
                            200,
                            {
                                "count": total,
                                "page": page,
                                "page_size": page_size,
                                "results": serialized_rows,
                            },
                        )
                        return
                    if path == "/api/amazon-listing-jobs/":
                        product_id = query.get("product_id", [None])[0]
                        status = query.get("status", [None])[0]
                        clauses = []
                        params = []
                        if product_id:
                            clauses.append("product_id=%s")
                            params.append(int(product_id))
                        if status:
                            clauses.append("status=%s")
                            params.append(status)
                        where = (" WHERE " + " AND ".join(clauses)) if clauses else ""
                        params.extend((page_size, offset))
                        cursor.execute(
                            f"SELECT * FROM erp_amazon_listing_job{where} ORDER BY id DESC LIMIT %s OFFSET %s",
                            params,
                        )
                        self._send_json(200, [serialize_listing_job(row) for row in cursor.fetchall()])
                        return
                    if path == "/api/amazon-sample-listings/":
                        product_id = query.get("product_id", [None])[0]
                        active = query.get("active", [None])[0]
                        clauses = []
                        params = []
                        if product_id:
                            clauses.append("product_id=%s")
                            params.append(int(product_id))
                        if active in {"0", "1"}:
                            clauses.append("is_active=%s")
                            params.append(int(active))
                        where = (" WHERE " + " AND ".join(clauses)) if clauses else ""
                        params.extend((page_size, offset))
                        cursor.execute(
                            f"SELECT * FROM erp_amazon_sample_listing{where} ORDER BY product_id DESC, sample_index ASC, id ASC LIMIT %s OFFSET %s",
                            params,
                        )
                        self._send_json(200, [serialize_sample_listing(row) for row in cursor.fetchall()])
                        return
                    if path == "/api/amazon-import-items/":
                        raw_batch_id = query.get("batch_id", [""])[0].strip()
                        if not raw_batch_id.isdigit():
                            raise ImportValidationError("批次 ID 格式错误")
                        batch_id = int(raw_batch_id)
                        result_filter = query.get(
                            "result", ["all"]
                        )[0].strip()
                        result_filter = {
                            "全部": "all",
                            "新增": "created",
                            "更新": "updated",
                            "失败": "failed",
                        }.get(result_filter, result_filter)
                        if result_filter not in {
                            "all",
                            "created",
                            "updated",
                            "failed",
                        }:
                            raise ImportValidationError("导入明细类型不支持")

                        clauses = ["batch_id=%s"]
                        params = [batch_id]
                        if result_filter != "all":
                            clauses.append("outcome=%s")
                            params.append(result_filter)
                        where = " AND ".join(clauses)
                        cursor.execute(
                            f"""
                            SELECT COUNT(*)
                            FROM erp_amazon_import_item
                            WHERE {where}
                            """,
                            params,
                        )
                        total = int(cursor.fetchone()["COUNT(*)"] or 0)
                        cursor.execute(
                            f"""
                            SELECT id, batch_id, product_id, excel_row,
                                   outcome, msku, store, row_json, created_at
                            FROM erp_amazon_import_item
                            WHERE {where}
                            ORDER BY excel_row ASC, id ASC
                            LIMIT %s OFFSET %s
                            """,
                            (*params, page_size, offset),
                        )
                        item_rows = cursor.fetchall()
                        failed_row_numbers = [
                            int(row["excel_row"])
                            for row in item_rows
                            if row["outcome"] == "failed"
                        ]
                        error_map: dict[int, list[dict]] = {}
                        if failed_row_numbers:
                            placeholders = ", ".join(
                                ["%s"] * len(failed_row_numbers)
                            )
                            cursor.execute(
                                f"""
                                SELECT excel_row, field, message
                                FROM erp_amazon_import_error
                                WHERE batch_id=%s
                                  AND excel_row IN ({placeholders})
                                ORDER BY id ASC
                                """,
                                (batch_id, *failed_row_numbers),
                            )
                            for error in cursor.fetchall():
                                error_map.setdefault(
                                    int(error["excel_row"]), []
                                ).append({
                                    "column": excel_column_for_field(
                                        error["field"]
                                    ),
                                    "field": error["field"],
                                    "message": error["message"],
                                })
                        results = []
                        for item in item_rows:
                            try:
                                import_data = json.loads(
                                    item.get("row_json") or "{}"
                                )
                            except (TypeError, ValueError):
                                import_data = {}
                            results.append({
                                "id": item["id"],
                                "batch_id": item["batch_id"],
                                "product_id": item["product_id"],
                                "row_number": item["excel_row"],
                                "outcome": item["outcome"],
                                "msku": item["msku"],
                                "store": item["store"],
                                "data": import_data,
                                "errors": error_map.get(
                                    int(item["excel_row"]), []
                                ),
                            })
                        self._send_json(
                            200,
                            {
                                "count": total,
                                "page": page,
                                "page_size": page_size,
                                "results": results,
                            },
                        )
                        return
                    if path == "/api/amazon-import-batches/":
                        cursor.execute("SELECT COUNT(*) FROM erp_amazon_import_batch")
                        total = int(cursor.fetchone()["COUNT(*)"] or 0)
                        cursor.execute(
                            "SELECT * FROM erp_amazon_import_batch ORDER BY id DESC LIMIT %s OFFSET %s",
                            (page_size, offset),
                        )
                        rows = cursor.fetchall()
                        self._send_json(
                            200,
                            {
                                "count": total,
                                "page": page,
                                "page_size": page_size,
                                "results": rows,
                            },
                        )
                        return
                    if path == "/api/amazon-import-errors/":
                        batch_id = query.get("batch_id", [None])[0]
                        if batch_id:
                            cursor.execute(
                                "SELECT COUNT(*) FROM erp_amazon_import_error WHERE batch_id=%s",
                                (int(batch_id),),
                            )
                            total = int(cursor.fetchone()["COUNT(*)"] or 0)
                            cursor.execute(
                                "SELECT * FROM erp_amazon_import_error WHERE batch_id=%s ORDER BY id ASC LIMIT %s OFFSET %s",
                                (int(batch_id), page_size, offset),
                            )
                        else:
                            cursor.execute("SELECT COUNT(*) FROM erp_amazon_import_error")
                            total = int(cursor.fetchone()["COUNT(*)"] or 0)
                            cursor.execute(
                                "SELECT * FROM erp_amazon_import_error ORDER BY id DESC LIMIT %s OFFSET %s",
                                (page_size, offset),
                            )
                        rows = [
                            {
                                **row,
                                "column": excel_column_for_field(
                                    row["field"]
                                ),
                            }
                            for row in cursor.fetchall()
                        ]
                        self._send_json(
                            200,
                            {
                                "count": total,
                                "page": page,
                                "page_size": page_size,
                                "results": rows,
                            },
                        )
                        return
            finally:
                connection.close()

            self._send_json(404, {"detail": "接口不存在"})
        except ImportValidationError as exc:
            self._send_json(exc.status, {"detail": exc.message})
        except Exception:
            error_id = uuid.uuid4().hex[:8]
            traceback.print_exc()
            self._send_json(
                500,
                {"detail": "服务异常，请稍后重试", "error_id": error_id},
            )

    def do_POST(self):
        try:
            path = self.path.split("?", 1)[0]
            if path == "/api/proxy-config/":
                if not PROXY_CONFIG_API_ENABLED:
                    raise ImportValidationError("代理配置暂不可访问", 404)
                operator = require_proxy_config_manager(self)
                payload = read_json_body(
                    self,
                    "未收到代理配置",
                    max_bytes=min(MAX_JSON_BODY_SIZE, 100_000),
                )
                result = save_proxy_config(
                    payload.get("subscription_url"),
                    operator,
                    lambda cursor: enqueue_online_audit(
                        cursor,
                        self,
                        operator,
                        "proxy_config_update",
                        "mihomo_proxy_config",
                    ),
                )
                self._send_json(200, result)
                return
            if path == "/api/translate/":
                operator = require_component_permission(
                    self,
                    "temp-sheet",
                    "online.field.sample",
                )
                payload = read_json_body(
                    self,
                    "未收到翻译文本",
                    max_bytes=min(MAX_JSON_BODY_SIZE, 100_000),
                )
                translations = translate_sample_texts(
                    self,
                    operator,
                    payload.get("texts"),
                )
                self._send_json(200, {"translations": translations})
                return

            if path == "/api/ai-prompt-config/":
                operator = require_prompt_config_manager(self)
                payload = read_json_body(self, "未收到 Prompt 配置")
                from urllib.parse import parse_qs, urlparse

                query = parse_qs(urlparse(self.path).query)
                config_scope = normalize_ai_model_config_scope(
                    query.get("scope", ["generate"])[0]
                )
                if config_scope == "review":
                    save_ai_review_config_values(
                        payload,
                        operator,
                        lambda cursor: enqueue_online_audit(
                            cursor,
                            self,
                            operator,
                            "ai_review_config_update",
                            "ai_review_prompt_config",
                        ),
                    )
                else:
                    save_prompt_config_values(
                        payload,
                        operator,
                        lambda cursor: enqueue_online_audit(
                            cursor,
                            self,
                            operator,
                            "prompt_config_update",
                            "ai_prompt_config",
                        ),
                        scope=config_scope,
                    )
                self._send_json(
                    200,
                    get_prompt_config_payload(config_scope),
                )
                return

            if path == "/api/ai-prompt-config/preview/":
                require_prompt_config_manager(self)
                payload = read_json_body(self, "未收到 Prompt 预览数据")
                from urllib.parse import parse_qs, urlparse

                query = parse_qs(urlparse(self.path).query)
                config_scope = normalize_ai_model_config_scope(
                    query.get("scope", ["generate"])[0]
                )
                if config_scope == "review":
                    config = get_ai_review_config_snapshot()
                    schema = validate_review_prompt_schema(
                        payload.get("listing_prompt_schema")
                        or config["listing_prompt_schema"]["value"]
                    )
                    prohibited_content = (
                        payload.get(REVIEW_PROHIBITED_CONTENT_KEY)
                        if REVIEW_PROHIBITED_CONTENT_KEY in payload
                        else config[REVIEW_PROHIBITED_CONTENT_KEY][
                            "value"
                        ]
                    )
                    judgment_rules = (
                        payload.get(REVIEW_JUDGMENT_RULES_KEY)
                        if REVIEW_JUDGMENT_RULES_KEY in payload
                        else config[REVIEW_JUDGMENT_RULES_KEY]["value"]
                    )
                    stage = render_review_prompt(
                        schema,
                        prohibited_content,
                        judgment_rules,
                    )
                    self._send_json(
                        200,
                        {
                            "config_scope": "review",
                            "stages": [stage],
                            "prompts": {stage["key"]: stage["text"]},
                        },
                    )
                    return
                config = get_prompt_config_values()
                schema = validate_prompt_schema(
                    payload.get("listing_prompt_schema")
                    or config.get("listing_prompt_schema")
                )
                banned_words = (
                    payload.get("banned_words")
                    if "banned_words" in payload
                    else config.get("banned_words", "")
                )
                banned_brands = (
                    payload.get("banned_brands")
                    if "banned_brands" in payload
                    else config.get("banned_brands", "")
                )
                marketplace_compliance_guidance = (
                    payload.get(MARKETPLACE_COMPLIANCE_GUIDANCE_KEY)
                    if MARKETPLACE_COMPLIANCE_GUIDANCE_KEY in payload
                    else config.get(MARKETPLACE_COMPLIANCE_GUIDANCE_KEY, "")
                )
                marketplace_prohibited_content = (
                    payload.get(MARKETPLACE_PROHIBITED_CONTENT_KEY)
                    if MARKETPLACE_PROHIBITED_CONTENT_KEY in payload
                    else config.get(MARKETPLACE_PROHIBITED_CONTENT_KEY, "")
                )
                self._send_json(
                    200,
                    build_prompt_preview(
                        schema,
                        banned_words,
                        banned_brands,
                        payload.get("product_id"),
                        marketplace_compliance_guidance=(
                            marketplace_compliance_guidance
                        ),
                        marketplace_prohibited_content=(
                            marketplace_prohibited_content
                        ),
                    ),
                )
                return

            if path == "/api/amazon-listing/generate/":
                operator = require_component_permission(
                    self,
                    "temp-sheet",
                    "online.ai_generate",
                )
                payload = read_json_body(self, "未收到商品 ID")
                product_id = payload.get("product_id")
                if product_id in (None, ""):
                    raise ImportValidationError("缺少商品 ID")
                product_id = int(product_id)
                check_ai_quota(operator)
                ensure_ai_provider_available()
                task = retry_ai_listing_task(
                    product_id,
                    operator,
                    lambda cursor: enqueue_online_audit(
                        cursor,
                        self,
                        operator,
                        "online_ai_request",
                        "amazon_product",
                        product_id,
                    ),
                )
                self._send_json(202, task)
                return

            if path == "/api/amazon-listing/select/":
                operator = require_component_permission(
                    self,
                    "temp-sheet",
                    "online.ai_listing.select",
                )
                payload = read_json_body(self, "未收到选择结果")
                product_id = int(payload.get("product_id") or 0)
                variant_index = int(payload.get("variant_index") or 0)
                selection = payload.get("selection")
                if not product_id:
                    raise ValueError("缺少商品 ID")
                if variant_index <= 0:
                    raise ValueError("请选择第几份 Listing")
                if not isinstance(selection, dict):
                    raise ValueError("selection 必须是对象")
                normalized = save_ai_listing_selection(
                    product_id,
                    variant_index,
                    selection,
                    lambda cursor: enqueue_online_audit(
                        cursor,
                        self,
                        operator,
                        "online_listing_select",
                        "amazon_product",
                        product_id,
                    ),
                )
                self._send_json(200, {"selected": normalized})
                return

            if path == "/api/amazon-listing/retry/":
                operator = require_component_permission(
                    self,
                    "temp-sheet",
                    "online.ai_generate",
                )
                payload = read_json_body(self, "未收到商品 ID")
                product_id = int(payload.get("product_id") or 0)
                if not product_id:
                    raise ValueError("缺少商品 ID")
                check_ai_quota(operator)
                ensure_ai_provider_available()
                task = retry_ai_listing_task(
                    product_id,
                    operator,
                    lambda cursor: enqueue_online_audit(
                        cursor,
                        self,
                        operator,
                        "online_ai_request",
                        "amazon_product",
                        product_id,
                    ),
                )
                self._send_json(200, task)
                return

            if path.startswith("/api/amazon-products/") and path.endswith("/edit/"):
                operator = require_component_permission(
                    self,
                    "rpa-summary",
                    "online.summary.update",
                )
                raw_product_id = path[
                    len("/api/amazon-products/") : -len("/edit/")
                ].strip("/")
                if not raw_product_id.isdigit():
                    raise ImportValidationError("商品 ID 格式错误")
                product_id = int(raw_product_id)
                payload = read_json_body(self, "未收到商品编辑数据")
                result = save_product_summary_data(
                    product_id,
                    payload,
                    lambda cursor: enqueue_online_audit(
                        cursor,
                        self,
                        operator,
                        "online_product_edit",
                        "amazon_product",
                        product_id,
                    ),
                )
                result["ai_tasks_queued"] = (
                    create_pending_ai_listing_tasks()
                )
                self._send_json(200, result)
                return

            if path.startswith("/api/amazon-products/") and path.endswith("/delete/"):
                operator = require_component_permission(
                    self,
                    "rpa-summary",
                    "online.summary.delete",
                )
                raw_product_id = path[
                    len("/api/amazon-products/") : -len("/delete/")
                ].strip("/")
                if not raw_product_id.isdigit():
                    raise ImportValidationError("商品 ID 格式错误")
                product_id = int(raw_product_id)
                result = delete_product_summary(
                    product_id,
                    lambda cursor: enqueue_online_audit(
                        cursor,
                        self,
                        operator,
                        "online_product_delete",
                        "amazon_product",
                        product_id,
                        detail=raw_product_id,
                    ),
                )
                self._send_json(200, result)
                return

            if path.startswith("/api/amazon-products/") and path.endswith("/sample-source/"):
                operator = require_component_permission(
                    self,
                    "temp-sheet",
                    "online.ai_listing.sample_source",
                )
                raw_product_id = path[
                    len("/api/amazon-products/") : -len("/sample-source/")
                ].strip("/")
                if not raw_product_id.isdigit():
                    raise ImportValidationError("商品 ID 格式错误")
                payload = read_json_body(self, "未收到样本来源数据")
                result = save_product_sample_source(
                    int(raw_product_id),
                    payload,
                    lambda cursor: enqueue_online_audit(
                        cursor,
                        self,
                        operator,
                        "online_sample_source_update",
                        "amazon_product",
                        raw_product_id,
                    ),
                )
                result["ai_tasks_queued"] = create_pending_ai_listing_tasks()
                self._send_json(200, result)
                return

            if path.startswith("/api/amazon-products/") and path.endswith("/upload-store/"):
                operator = require_component_permission(
                    self,
                    "upload-store",
                    "online.upload_store.update",
                )
                raw_product_id = path[
                    len("/api/amazon-products/") : -len("/upload-store/")
                ].strip("/")
                if not raw_product_id.isdigit():
                    raise ImportValidationError("商品 ID 格式错误")
                payload = read_json_body(self, "未收到上传开关值")
                value = str(payload.get("upload_store") or "").strip()
                result = save_product_upload_store(
                    int(raw_product_id),
                    value,
                    lambda cursor: enqueue_online_audit(
                        cursor,
                        self,
                        operator,
                        "online_upload_toggle",
                        "amazon_product",
                        raw_product_id,
                        detail=value,
                    ),
                )
                self._send_json(200, result)
                return

            if path.startswith("/api/amazon-products/") and path.endswith("/upload-video-data/"):
                operator = require_component_permission(
                    self,
                    "upload-video",
                    "online.upload_video.update",
                )
                raw_product_id = path[
                    len("/api/amazon-products/") : -len("/upload-video-data/")
                ].strip("/")
                if not raw_product_id.isdigit():
                    raise ImportValidationError("商品 ID 格式错误")
                payload = read_json_body(self, "未收到上传视频调整数据")
                result = save_product_upload_video_data(
                    int(raw_product_id),
                    payload,
                    lambda cursor: enqueue_online_audit(
                        cursor,
                        self,
                        operator,
                        "online_upload_video_data_update",
                        "amazon_product",
                        raw_product_id,
                    ),
                )
                self._send_json(200, result)
                return

            if path.startswith("/api/amazon-products/") and path.endswith("/upload-video-switch/"):
                operator = require_component_permission(
                    self,
                    "upload-video",
                    "online.upload_video.update",
                )
                raw_product_id = path[
                    len("/api/amazon-products/") : -len("/upload-video-switch/")
                ].strip("/")
                if not raw_product_id.isdigit():
                    raise ImportValidationError("商品 ID 格式错误")
                payload = read_json_body(self, "未收到上传视频开关值")
                value = str(
                    payload.get("upload_video")
                    or payload.get("value")
                    or ""
                ).strip()
                result = save_product_upload_video_switch(
                    int(raw_product_id),
                    value,
                    lambda cursor: enqueue_online_audit(
                        cursor,
                        self,
                        operator,
                        "online_upload_video_toggle",
                        "amazon_product",
                        raw_product_id,
                        detail=value,
                    ),
                )
                self._send_json(200, result)
                return

            if path.startswith("/api/amazon-products/") and path.endswith("/reset-upload/"):
                operator = require_component_permission(
                    self,
                    "upload-store",
                    "online.upload_store.reset",
                )
                raw_product_id = path[
                    len("/api/amazon-products/") : -len("/reset-upload/")
                ].strip("/")
                if not raw_product_id.isdigit():
                    raise ImportValidationError("商品 ID 格式错误")
                result = reset_product_upload(
                    int(raw_product_id),
                    lambda cursor: enqueue_online_audit(
                        cursor,
                        self,
                        operator,
                        "online_upload_reset",
                        "amazon_product",
                        raw_product_id,
                    ),
                )
                self._send_json(200, result)
                return

            if path.startswith("/api/amazon-products/") and path.endswith("/reset-upload-video/"):
                operator = require_component_permission(
                    self,
                    "upload-video",
                    "online.upload_video.reset",
                )
                raw_product_id = path[
                    len("/api/amazon-products/") : -len("/reset-upload-video/")
                ].strip("/")
                if not raw_product_id.isdigit():
                    raise ImportValidationError("商品 ID 格式错误")
                result = reset_product_upload_video(
                    int(raw_product_id),
                    lambda cursor: enqueue_online_audit(
                        cursor,
                        self,
                        operator,
                        "online_upload_video_reset",
                        "amazon_product",
                        raw_product_id,
                    ),
                )
                self._send_json(200, result)
                return

            if path.startswith("/api/amazon-products/") and path.endswith("/restock-test/"):
                operator = require_component_permission(
                    self,
                    "restock-test",
                    "online.restock_test.update",
                )
                raw_product_id = path[
                    len("/api/amazon-products/") : -len("/restock-test/")
                ].strip("/")
                if not raw_product_id.isdigit():
                    raise ImportValidationError("商品 ID 格式错误")
                payload = read_json_body(self, "未收到发补货开关值")
                value = str(
                    payload.get("restock_test")
                    or payload.get("value")
                    or ""
                ).strip()
                result = save_product_restock_test(
                    int(raw_product_id),
                    value,
                    lambda cursor: enqueue_online_audit(
                        cursor,
                        self,
                        operator,
                        "online_restock_test_toggle",
                        "amazon_product",
                        raw_product_id,
                        detail=value,
                    ),
                )
                self._send_json(200, result)
                return

            if path.startswith("/api/amazon-products/") and path.endswith("/reset-restock-test/"):
                operator = require_component_permission(
                    self,
                    "restock-test",
                    "online.restock_test.reset",
                )
                raw_product_id = path[
                    len("/api/amazon-products/") : -len("/reset-restock-test/")
                ].strip("/")
                if not raw_product_id.isdigit():
                    raise ImportValidationError("商品 ID 格式错误")
                result = reset_product_restock_test(
                    int(raw_product_id),
                    lambda cursor: enqueue_online_audit(
                        cursor,
                        self,
                        operator,
                        "online_restock_test_reset",
                        "amazon_product",
                        raw_product_id,
                    ),
                )
                self._send_json(200, result)
                return

            if path.startswith("/api/amazon-products/") and path.endswith("/restock-test-result/"):
                operator = require_component_permission(
                    self,
                    "restock-test",
                    "online.restock_test.update",
                )
                raw_product_id = path[
                    len("/api/amazon-products/") : -len("/restock-test-result/")
                ].strip("/")
                if not raw_product_id.isdigit():
                    raise ImportValidationError("商品 ID 格式错误")
                payload = read_json_body(self, "未收到发补货测试结果")
                result = save_product_restock_test_result(
                    int(raw_product_id),
                    payload,
                    lambda cursor: enqueue_online_audit(
                        cursor,
                        self,
                        operator,
                        "online_restock_test_result",
                        "amazon_product",
                        raw_product_id,
                        detail=str(payload.get("test_result") or ""),
                    ),
                )
                self._send_json(200, result)
                return

            if path.startswith("/api/amazon-products/") and path.endswith("/ad-open-switch/"):
                operator = require_component_permission(
                    self,
                    "ad-open",
                    "online.ad_open.update",
                )
                raw_product_id = path[
                    len("/api/amazon-products/") : -len("/ad-open-switch/")
                ].strip("/")
                if not raw_product_id.isdigit():
                    raise ImportValidationError("商品 ID 格式错误")
                payload = read_json_body(self, "未收到开广告开关值")
                campaign_type = normalize_ad_open_campaign_type(
                    payload.get("campaign_type")
                )
                value = str(
                    payload.get("value") or payload.get("switch") or ""
                ).strip()
                result = save_product_ad_open_switch(
                    int(raw_product_id),
                    campaign_type,
                    value,
                    lambda cursor: enqueue_online_audit(
                        cursor,
                        self,
                        operator,
                        "online_ad_open_toggle",
                        "amazon_product",
                        raw_product_id,
                        detail=f"{campaign_type}={value}",
                    ),
                )
                self._send_json(200, result)
                return

            if path.startswith("/api/amazon-products/") and path.endswith("/ad-open-feedback/"):
                operator = require_component_permission(
                    self,
                    "ad-open",
                    "online.ad_open.update",
                )
                raw_product_id = path[
                    len("/api/amazon-products/") : -len("/ad-open-feedback/")
                ].strip("/")
                if not raw_product_id.isdigit():
                    raise ImportValidationError("商品 ID 格式错误")
                payload = read_json_body(self, "未收到开广告反馈")
                result = save_product_ad_open_feedback(
                    int(raw_product_id),
                    payload,
                    lambda cursor: enqueue_online_audit(
                        cursor,
                        self,
                        operator,
                        "online_ad_open_feedback",
                        "amazon_product",
                        raw_product_id,
                        detail=(
                            normalize_ad_open_campaign_type(
                                payload.get("campaign_type")
                            )
                            or "整体"
                        ),
                    ),
                )
                self._send_json(200, result)
                return

            if path.startswith("/api/amazon-products/") and path.endswith("/ad-open-reset/"):
                operator = require_component_permission(
                    self,
                    "ad-open",
                    "online.ad_open.reset",
                )
                raw_product_id = path[
                    len("/api/amazon-products/") : -len("/ad-open-reset/")
                ].strip("/")
                if not raw_product_id.isdigit():
                    raise ImportValidationError("商品 ID 格式错误")
                payload = read_json_body(self, "未收到重新创建参数")
                raw_campaign_types = payload.get("campaign_types")
                if isinstance(raw_campaign_types, list):
                    campaign_filter = [
                        normalize_ad_open_campaign_type(value)
                        for value in raw_campaign_types
                    ]
                    campaign_filter = [
                        value for value in campaign_filter if value
                    ]
                    if not campaign_filter:
                        raise ImportValidationError(
                            "请选择至少一个广告类型"
                        )
                    audit_campaign_type = "、".join(campaign_filter)
                else:
                    campaign_filter = normalize_ad_open_campaign_type(
                        payload.get("campaign_type")
                    )
                    audit_campaign_type = campaign_filter or "全部"
                result = reset_product_ad_open_feedback(
                    int(raw_product_id),
                    campaign_filter,
                    lambda cursor: enqueue_online_audit(
                        cursor,
                        self,
                        operator,
                        "online_ad_open_reset",
                        "amazon_product",
                        raw_product_id,
                        detail=audit_campaign_type,
                    ),
                )
                self._send_json(200, result)
                return

            if path.startswith("/api/amazon-products/") and path.endswith("/ad-open-keywords/"):
                operator = require_component_permission(
                    self,
                    "ad-open",
                    "online.ad_open.keywords",
                )
                raw_product_id = path[
                    len("/api/amazon-products/") : -len("/ad-open-keywords/")
                ].strip("/")
                if not raw_product_id.isdigit():
                    raise ImportValidationError("商品 ID 格式错误")
                product_id = int(raw_product_id)
                payload = read_json_body(self, "未收到 Listing 关键词")
                result = save_product_ad_open_keywords(
                    product_id,
                    payload.get("keywords"),
                    lambda cursor: enqueue_online_audit(
                        cursor,
                        self,
                        operator,
                        "online_ad_open_keywords_update",
                        "amazon_product",
                        product_id,
                    ),
                )
                self._send_json(200, result)
                return

            if path.startswith("/api/amazon-products/") and path.endswith("/upload-data/"):
                operator = require_component_permission(
                    self,
                    "upload-store",
                    "online.upload_store.update",
                )
                raw_product_id = path[
                    len("/api/amazon-products/") : -len("/upload-data/")
                ].strip("/")
                if not raw_product_id.isdigit():
                    raise ImportValidationError("商品 ID 格式错误")
                payload = read_json_body(self, "未收到调整数据")
                result = save_product_upload_data(
                    int(raw_product_id),
                    payload,
                    lambda cursor: enqueue_online_audit(
                        cursor,
                        self,
                        operator,
                        "online_upload_data_update",
                        "amazon_product",
                        raw_product_id,
                    ),
                )
                self._send_json(200, result)
                return

            if path.startswith("/api/amazon-products/") and path.endswith("/ai-listing/"):
                operator = require_component_permission(
                    self,
                    "temp-sheet",
                    "online.ai_listing.update",
                )
                raw_product_id = path[
                    len("/api/amazon-products/") : -len("/ai-listing/")
                ].strip("/")
                if not raw_product_id.isdigit():
                    raise ImportValidationError("商品 ID 格式错误")
                product_id = int(raw_product_id)
                payload = read_json_body(self, "未收到生成开关值")
                value = str(payload.get("ai_listing") or "").strip()
                if value not in {"开", "关"}:
                    raise ImportValidationError("生成开关只能是“开”或“关”")
                now = datetime.now()
                changed = False
                connection = connect_db()
                try:
                    with connection.cursor() as cursor:
                        cursor.execute(
                            """
                            SELECT ai_listing, upload_store, sample_source,
                                   sample_asins_json
                            FROM erp_amazon_product
                            WHERE id=%s
                            FOR UPDATE
                            """,
                            (product_id,),
                        )
                        product = cursor.fetchone()
                        if not product:
                            raise ImportValidationError("商品不存在或已被删除", 404)
                        changed = str(product.get("ai_listing") or "") != value
                        if changed:
                            if (
                                value == "开"
                                and str(
                                    product.get("upload_store") or ""
                                ).strip()
                                == "开"
                            ):
                                raise ImportValidationError(
                                    "已选择手动上传Listing数据，AI写listing开关必须保持“关”"
                                )
                            if (
                                value == "开"
                                and product.get("sample_source") == "样本ASIN处抓取"
                            ):
                                try:
                                    sample_slots = json.loads(
                                        product.get("sample_asins_json") or "[]"
                                    )
                                except (TypeError, ValueError):
                                    sample_slots = []
                                has_sample_asin = isinstance(
                                    sample_slots, list
                                ) and any(
                                    isinstance(slot, dict)
                                    and normalize_cell(slot.get("asin"))
                                    for slot in sample_slots
                                )
                                if not has_sample_asin:
                                    raise ImportValidationError(
                                        "样本来源为 ASIN 抓取，请先填写至少 1 个样本 ASIN 后再开启生成开关"
                                    )
                            elif (
                                value == "开"
                                and product.get("sample_source")
                                == "直接提供样本数据"
                            ):
                                cursor.execute(
                                    """
                                    SELECT 1
                                    FROM erp_amazon_sample_listing
                                    WHERE product_id=%s
                                      AND is_active=1
                                      AND source_type='manual'
                                      AND (
                                          TRIM(COALESCE(brand, '')) <> ''
                                          OR TRIM(COALESCE(title, '')) <> ''
                                          OR (
                                              COALESCE(bullets_json, '') <> ''
                                              AND bullets_json <> '[]'
                                          )
                                      )
                                    LIMIT 1
                                    """,
                                    (product_id,),
                                )
                                if not cursor.fetchone():
                                    raise ImportValidationError(
                                        "样本来源为直接提供样本数据，请先填写样本数据后再开启生成开关"
                                    )
                            cursor.execute(
                                """
                                UPDATE erp_amazon_product
                                SET ai_listing=%s,
                                    ai_listing_requested_by_id=%s,
                                    ai_listing_requested_by_name=%s,
                                    updated_at=%s
                                WHERE id=%s
                                """,
                                (
                                    value,
                                    operator.get("id"),
                                    operator.get("user_name")
                                    or operator.get("username")
                                    or "",
                                    now,
                                    product_id,
                                ),
                            )
                            if value == "关":
                                cursor.execute(
                                    """
                                    UPDATE erp_amazon_listing_generation
                                    SET status='failed', last_error=%s,
                                        finished_at=%s, updated_at=%s
                                    WHERE product_id=%s AND status IN ('pending', 'running')
                                    """,
                                    ("生成开关已关闭，任务已取消", now, now, product_id),
                                )
                            else:
                                ensure_sample_jobs_for_product(
                                    cursor, product_id, now
                                )
                        enqueue_online_audit(
                            cursor,
                            self,
                            operator,
                            "online_ai_toggle",
                            "amazon_product",
                            product_id,
                            detail=value,
                        )
                    connection.commit()
                except Exception:
                    connection.rollback()
                    raise
                finally:
                    connection.close()

                ai_tasks_queued = (
                    create_pending_ai_listing_tasks()
                    if changed and value == "开"
                    else 0
                )
                self._send_json(
                    200,
                    {
                        "id": product_id,
                        "ai_listing": value,
                        "ai_tasks_queued": ai_tasks_queued,
                        "updated_at": now.strftime("%Y-%m-%d %H:%M:%S"),
                    },
                )
                return

            if path != "/api/amazon-import/upload/":
                self._send_json(404, {"detail": "接口不存在"})
                return

            operator = require_component_permission(
                self,
                "product-data",
                "online.import",
            )
            content_length = int(self.headers.get("Content-Length", "0"))
            if content_length <= 0:
                raise ImportValidationError("未收到上传文件")
            if content_length > MAX_FILE_SIZE + 1024 * 1024:
                raise ImportValidationError("文件不能超过 20MB")
            body = self.rfile.read(content_length)
            file_name, file_bytes = parse_multipart(self.headers.get("Content-Type", ""), body)
            if not re.search(r"\.(xlsm|xlsx)$", file_name, re.I):
                raise ImportValidationError("请选择 .xlsm 或 .xlsx 文件")
            if len(file_bytes) > MAX_FILE_SIZE:
                raise ImportValidationError("文件不能超过 20MB")

            rows, config = read_workbook_rows(file_bytes)
            if not rows:
                raise ImportValidationError("未读取到可导入数据，请从第 5 行开始填写")

            result = save_batch(
                file_name,
                rows,
                operator,
                config=config,
                audit_callback=lambda cursor, batch_id: enqueue_online_audit(
                    cursor,
                    self,
                    operator,
                    "online_import",
                    "amazon_import_batch",
                    batch_id,
                    detail=file_name,
                ),
            )
            result["ai_tasks_queued"] = create_pending_ai_listing_tasks()
            self._send_json(200, result)
        except ImportValidationError as exc:
            self._send_json(exc.status, {"detail": exc.message})
        except AIProviderError as exc:
            self._send_json(502, {"detail": str(exc)})
        except ValueError as exc:
            self._send_json(400, {"detail": str(exc)})
        except Exception:
            error_id = uuid.uuid4().hex[:8]
            traceback.print_exc()
            self._send_json(
                500,
                {"detail": "导入失败，请稍后重试", "error_id": error_id},
            )


def main():
    init_db()
    verify_online_schema()
    try:
        backfilled_items = backfill_amazon_import_items()
        if any(backfilled_items.values()):
            print(
                "Backfilled import items: "
                f"{backfilled_items['product_items']} product row(s), "
                f"{backfilled_items['failed_items']} failed row(s)",
                flush=True,
            )
    except Exception:
        traceback.print_exc()
    try:
        queued_m3u8_jobs = backfill_missing_m3u8_jobs()
        if queued_m3u8_jobs:
            print(
                f"Queued {queued_m3u8_jobs} image job(s) for m3u8 backfill",
                flush=True,
            )
    except Exception:
        traceback.print_exc()
    try:
        requeued_quota_tasks = requeue_legacy_ai_quota_failures()
        if requeued_quota_tasks:
            print(
                f"Requeued {requeued_quota_tasks} legacy AI quota task(s)",
                flush=True,
            )
    except Exception:
        traceback.print_exc()
    start_ai_listing_background_workers()
    start_restock_retest_scheduler()
    start_upload_video_switch_sync_scheduler()
    start_rpa_feedback_snapshot_scheduler()
    server = ThreadingHTTPServer((HOST, PORT), Handler)
    server.daemon_threads = True
    print(f"Amazon import service listening on http://{HOST}:{PORT}", flush=True)
    try:
        server.serve_forever()
    except KeyboardInterrupt:
        pass
    finally:
        server.server_close()


if __name__ == "__main__":
    main()
