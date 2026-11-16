from __future__ import annotations

import json
import re
from datetime import datetime, timedelta


RPA_FEEDBACK_STATES = {
    "MANUAL": "manual",
    "WAITING": "waiting",
    "RUNNING": "running",
    "SUCCESS": "success",
    "FAILED": "failed",
    "DISABLED": "disabled",
    "BLOCKED": "blocked",
}
FEEDBACK_STATE_ORDER = (
    "manual",
    "failed",
    "blocked",
    "running",
    "waiting",
    "success",
    "disabled",
)
SUMMARY_PRIORITY = (
    "manual",
    "failed",
    "blocked",
    "running",
    "waiting",
    "success",
)
RESTOCK_TEST_SUCCESS_RESULTS = {"success", "成功", "测试成功"}
RESTOCK_READY_HOURS = 3

RPA_TASK_DEFINITIONS = (
    {
        "key": "aiListing",
        "label": "AI写Listing",
        "switch_field": "ai_listing",
        "kind": "ai_listing",
    },
    {
        "key": "uploadStore",
        "label": "上传店铺",
        "switch_field": "upload_store",
        "kind": "upload_store",
    },
    {
        "key": "restockTest",
        "label": "发补货测试",
        "switch_field": "restock_test",
        "kind": "restock_test",
    },
    {
        "key": "spAutoFixed",
        "label": "SP-自动-激-固定",
        "switch_field": "sp_auto_fixed",
        "feedback_field": "sp_auto_fixed_feedback",
        "kind": "ad_open",
    },
    {
        "key": "spAutoPick",
        "label": "SP-自动-捡",
        "switch_field": "sp_auto_pick",
        "feedback_field": "sp_auto_pick_feedback",
        "kind": "ad_open",
    },
    {
        "key": "spManualAsin",
        "label": "SP-手动-捡-asin品类-固定",
        "switch_field": "sp_manual_asin",
        "feedback_field": "sp_manual_asin_feedback",
        "kind": "ad_open",
    },
    {
        "key": "spManualKeyword",
        "label": "SP-手动-捡-词-广泛+词组+精准",
        "switch_field": "sp_manual_keyword",
        "feedback_field": "sp_manual_keyword_feedback",
        "kind": "ad_open",
    },
    {
        "key": "sbVideo",
        "label": "SB-视频-固定",
        "switch_field": "sb_video",
        "feedback_field": "sb_video_feedback",
        "kind": "ad_open",
        "disabled": True,
    },
    {
        "key": "sdAsin",
        "label": "SD-转化量-内容-asin品类",
        "switch_field": "sd_asin",
        "feedback_field": "sd_asin_feedback",
        "kind": "ad_open",
    },
    {
        "key": "sdAudience",
        "label": "SD-转化量-受众",
        "switch_field": "sd_audience",
        "feedback_field": "sd_audience_feedback",
        "kind": "ad_open",
    },
    {
        "key": "uploadVideo",
        "label": "上传视频",
        "switch_field": "upload_video",
        "kind": "upload_video",
    },
)


def _text(value) -> str:
    return "" if value is None else str(value).strip()


def _result(state: str, label: str = "") -> dict:
    return {"state": state, "label": label}


def _parse_json(value):
    if value is None or value == "":
        return None
    if isinstance(value, (dict, list)):
        return value
    try:
        return json.loads(value)
    except (TypeError, ValueError):
        return None


def _normalize_upload_result(value) -> str:
    return re.sub(
        r"\s+\d{4}[-/.]\d{1,2}[-/.]\d{1,2}"
        r"(?:\s+\d{1,2}:\d{2}(?::\d{2})?)?$",
        "",
        _text(value),
    )


def _normalize_restock_result(value) -> str:
    return _normalize_upload_result(value)


def _parse_datetime(value):
    if isinstance(value, datetime):
        return value
    raw = _text(value)
    if not raw:
        return None
    try:
        return datetime.fromisoformat(raw.replace("/", "-").replace(" ", "T"))
    except ValueError:
        return None


def _has_listing_data(row: dict) -> bool:
    if bool(row.get("has_manual_listing")):
        return True
    selected = _parse_json(row.get("ai_listing_selected_json"))
    return isinstance(selected, dict) and bool(selected)


def _ai_listing_feedback(row: dict) -> dict:
    task_status = _text(row.get("ai_listing_task_status")).lower()
    selected = _parse_json(row.get("ai_listing_selected_json"))
    if selected is not None:
        return _result("success")
    if task_status == "failed":
        return _result("manual")
    if task_status in {"pending", "running"}:
        return _result("running")
    if _text(row.get("ai_listing")) != "开":
        return _result("disabled")
    return _result("waiting")


def _upload_store_feedback(row: dict) -> dict:
    upload_result = _normalize_upload_result(row.get("upload_result"))
    normalized = upload_result.lower()
    if normalized in {"已上传", "上传成功", "success"}:
        return _result("success")
    if normalized == "failed" or "失败" in upload_result:
        return _result("failed")
    if _text(row.get("upload_store")) != "开":
        return _result("disabled")
    if (
        _text(row.get("import_status"))
        and _text(row.get("import_status")) != "可导入"
    ):
        return _result("manual")
    if not _has_listing_data(row):
        return _result("manual")
    required_fields = (
        "category_node",
        "brand",
        "price",
        "length_cm",
        "width_cm",
        "height_cm",
        "weight_g",
    )
    if any(not _text(row.get(field)) for field in required_fields):
        return _result("manual")
    if upload_result:
        return _result("running")
    return _result("waiting")


def _restock_feedback(row: dict, now: datetime) -> dict:
    test_result = _normalize_restock_result(row.get("restock_test_result"))
    normalized = test_result.lower()
    if test_result and normalized != "idle":
        state = (
            "success"
            if normalized in RESTOCK_TEST_SUCCESS_RESULTS
            else "failed"
        )
        return _result(state)
    if _text(row.get("restock_test")) != "开":
        return _result("disabled")
    if not _has_listing_data(row):
        return _result("manual")
    if _text(row.get("upload_result")) != "已上传":
        return _result("blocked")

    upload_time = _parse_datetime(row.get("upload_time"))
    if upload_time is None:
        return _result("manual")
    if now - upload_time < timedelta(hours=RESTOCK_READY_HOURS):
        return _result("blocked")
    return _result("waiting")


def _ad_feedback_state(value) -> str | None:
    feedback = _text(value)
    if not feedback:
        return None
    if "失败" in feedback or "错误" in feedback:
        return "failed"
    if any(word in feedback for word in ("运行中", "等待运行", "处理中")):
        return "running"
    if "成功" in feedback or "完成" in feedback:
        return "success"
    return "running"


def _has_import_date(value) -> bool:
    raw = _text(value)
    return bool(
        re.match(r"^\d{4}[-/]\d{2}[-/]\d{2}", raw)
        or re.fullmatch(r"\d{8}", raw)
    )


def _ad_open_feedback(row: dict, task: dict, now: datetime) -> dict:
    if task.get("disabled"):
        return _result("disabled")

    feedback_state = _ad_feedback_state(row.get(task["feedback_field"]))
    if feedback_state:
        return _result(feedback_state)
    if _text(row.get(task["switch_field"])) != "开":
        return _result("disabled")

    missing = (
        not _has_import_date(row.get("date_time")),
        not _text(row.get("owner_name")),
        not _text(row.get("store")),
        not _text(row.get("country")),
        not _text(row.get("chinese_keyword")),
    )
    if any(missing):
        return _result("manual")
    if not _text(row.get("restock_test_asin")):
        upstream = _restock_feedback(row, now)
        if upstream["state"] in {"manual", "failed", "success"}:
            return _result("manual")
        return _result("blocked")
    return _result("waiting")


def _upload_video_feedback(row: dict) -> dict:
    if _text(row.get("product_type")) != "老品":
        return _result("disabled")
    if (
        (
            not _text(row.get("original_asin"))
            or not _text(row.get("original_country"))
        )
        and not _text(row.get("m3u8_url"))
    ):
        return _result("disabled")
    if (
        _text(row.get("image_scrape_status")) == "success"
        and not _text(row.get("m3u8_url"))
    ):
        return _result("disabled")
    if not _text(row.get("m3u8_url")):
        return _result("blocked")
    normalized_result = _text(
        row.get("restock_test_result")
    ).casefold()
    if normalized_result not in RESTOCK_TEST_SUCCESS_RESULTS:
        return _result("blocked")
    if _text(row.get("upload_video")) != "开":
        return _result("disabled")
    upload_result = _normalize_upload_result(
        row.get("upload_video_result")
    )
    normalized = upload_result.casefold()
    if normalized in {"已上传", "上传成功", "success"}:
        return _result("success")
    if normalized == "failed" or "失败" in upload_result:
        return _result("failed")
    if upload_result:
        return _result("running")
    return _result("waiting")


def build_rpa_task_feedback(
    row: dict,
    task: dict,
    now: datetime | None = None,
) -> dict:
    current = now or datetime.now()
    kind = task["kind"]
    if kind == "ai_listing":
        return _ai_listing_feedback(row)
    if kind == "upload_store":
        return _upload_store_feedback(row)
    if kind == "restock_test":
        return _restock_feedback(row, current)
    if kind == "upload_video":
        return _upload_video_feedback(row)
    return _ad_open_feedback(row, task, current)


def rpa_task_enabled(row: dict, task: dict) -> bool:
    return (
        not task.get("disabled")
        and _text(row.get(task["switch_field"])) == "开"
    )


def _workflow_state_priority(states: list[str]) -> str:
    for state in SUMMARY_PRIORITY:
        if state in states:
            return state
    return "success"


def _summarize_row_workflow(
    row: dict,
    feedbacks: dict[str, dict],
) -> str:
    enabled_tasks = [
        task for task in RPA_TASK_DEFINITIONS
        if rpa_task_enabled(row, task)
    ]
    if not enabled_tasks:
        return "disabled"

    task_indexes = {
        task["key"]: index
        for index, task in enumerate(RPA_TASK_DEFINITIONS)
    }
    branch_items = [
        feedbacks[task["key"]]
        for task in RPA_TASK_DEFINITIONS[
            task_indexes["restockTest"] + 1:
        ]
        if rpa_task_enabled(row, task)
    ]
    branch_success = any(
        feedback["state"] == "success"
        for feedback in branch_items
    )
    listing_passed = (
        feedbacks["aiListing"]["state"] == "success"
        or feedbacks["uploadStore"]["state"] == "success"
        or feedbacks["restockTest"]["state"] == "success"
        or branch_success
    )
    upload_passed = (
        feedbacks["uploadStore"]["state"] == "success"
        or feedbacks["restockTest"]["state"] == "success"
        or branch_success
    )
    restock_passed = feedbacks["restockTest"]["state"] == "success"
    restock_and_later_enabled = any(
        rpa_task_enabled(row, task)
        for task in RPA_TASK_DEFINITIONS[
            task_indexes["restockTest"]:
        ]
    )
    branches_enabled = bool(branch_items)

    if (
        not listing_passed
        and (
            rpa_task_enabled(row, RPA_TASK_DEFINITIONS[task_indexes["aiListing"]])
            or restock_and_later_enabled
        )
    ):
        state = feedbacks["aiListing"]["state"]
        return "blocked" if state in {"disabled", "blocked"} else state
    if (
        listing_passed
        and not upload_passed
        and (
            rpa_task_enabled(
                row,
                RPA_TASK_DEFINITIONS[task_indexes["uploadStore"]],
            )
            or restock_and_later_enabled
        )
    ):
        state = feedbacks["uploadStore"]["state"]
        return "blocked" if state in {"disabled", "blocked"} else state
    if (
        upload_passed
        and not restock_passed
        and (
            rpa_task_enabled(
                row,
                RPA_TASK_DEFINITIONS[task_indexes["restockTest"]],
            )
            or branches_enabled
        )
    ):
        state = feedbacks["restockTest"]["state"]
        return "blocked" if state in {"disabled", "blocked"} else state

    if not branch_items:
        return "success"
    if all(item["state"] == "success" for item in branch_items):
        return "success"
    return _workflow_state_priority(
        [item["state"] for item in branch_items]
    )


def build_rpa_feedback_snapshot(
    rows: list[dict],
    now: datetime | None = None,
) -> dict:
    current = now or datetime.now()
    status_counts = {state: 0 for state in FEEDBACK_STATE_ORDER}
    task_counts = {
        task["key"]: {state: 0 for state in FEEDBACK_STATE_ORDER}
        for task in RPA_TASK_DEFINITIONS
    }
    enabled_task_count = 0

    for row in rows:
        feedbacks = {}
        for task in RPA_TASK_DEFINITIONS:
            feedback = build_rpa_task_feedback(row, task, current)
            feedbacks[task["key"]] = feedback
            task_counts[task["key"]][feedback["state"]] += 1
            if rpa_task_enabled(row, task):
                enabled_task_count += 1
        overall_state = _summarize_row_workflow(row, feedbacks)
        status_counts[overall_state] += 1

    return {
        "product_count": len(rows),
        "enabled_task_count": enabled_task_count,
        "status_counts": status_counts,
        "task_counts": task_counts,
    }


def rpa_task_catalog() -> list[dict]:
    return [
        {
            "key": task["key"],
            "label": task["label"],
            "disabled": bool(task.get("disabled")),
        }
        for task in RPA_TASK_DEFINITIONS
    ]
