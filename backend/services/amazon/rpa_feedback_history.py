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
AD_SWITCH_FIELDS = (
    "sp_auto_fixed",
    "sp_auto_pick",
    "sp_manual_asin",
    "sp_manual_keyword",
    "sd_asin",
    "sd_audience",
)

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

SUMMARY_FEEDBACK_STATES = ("success", "failed", "manual", "waiting")
SUMMARY_AD_TASK_KEYS = (
    "spAutoFixed",
    "spAutoPick",
    "spManualAsin",
    "spManualKeyword",
    "sbVideo",
    "sdAsin",
    "sdAudience",
)
SUMMARY_TASK_GROUPS = (
    {
        "key": "aiListing",
        "label": "AI生成Listing",
        "task_keys": ("aiListing",),
    },
    {
        "key": "uploadStore",
        "label": "上传店铺",
        "task_keys": ("uploadStore",),
    },
    {
        "key": "restockTest",
        "label": "发补货测试",
        "task_keys": ("restockTest",),
    },
    {
        "key": "adOpen",
        "label": "广告",
        "task_keys": SUMMARY_AD_TASK_KEYS,
    },
    {
        "key": "uploadVideo",
        "label": "视频-自动开启",
        "task_keys": ("uploadVideo",),
    },
)
SUMMARY_STATE_PRIORITY = ("manual", "failed", "waiting", "success")
WAITING_RISK_HOURS = 5 * 24
MANUAL_RISK_HOURS = 3 * 24


def _summary_feedback_state(state: str) -> str | None:
    if state == "success":
        return "success"
    if state == "failed":
        return "failed"
    if state == "manual":
        return "manual"
    if state in {"waiting", "running", "blocked", "disabled"}:
        return "waiting"
    return None


def _combine_summary_states(states: list[str]) -> str | None:
    available = set(states)
    for state in SUMMARY_STATE_PRIORITY:
        if state in available:
            return state
    return None


def _text(value) -> str:
    return "" if value is None else str(value).strip()


def _has_restock_asin(value) -> bool:
    return bool(re.fullmatch(r"B[A-Z0-9]{9}", _text(value).upper()))


def _flow_mode(row: dict) -> str:
    ai_listing = _text(row.get("ai_listing"))
    upload_store = _text(row.get("upload_store"))
    restock_test = _text(row.get("restock_test"))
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
    if any(_text(row.get(field)) == "开" for field in AD_SWITCH_FIELDS):
        return "ad"
    return "idle"


def _ad_prerequisite_state(row: dict) -> str | None:
    mode = _flow_mode(row)
    asin = _has_restock_asin(row.get("restock_test_asin"))
    if asin:
        return None
    return "blocked" if mode == "upload" else "manual"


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
    unified = _parse_json(row.get("upload_listing_json"))
    if isinstance(unified, dict) and unified:
        return True
    if bool(row.get("has_manual_listing")):
        return True
    selected = _parse_json(row.get("ai_listing_selected_json"))
    return isinstance(selected, dict) and bool(selected)


def _ai_listing_feedback(row: dict) -> dict:
    task_status = _text(row.get("ai_listing_task_status")).lower()
    selected = _parse_json(row.get("ai_listing_selected_json"))
    sample_status = _text(row.get("sample_scrape_status")).lower()
    candidates = _parse_json(row.get("ai_listing_candidates_json"))
    if _text(row.get("ai_listing")) != "开":
        return _result("disabled")
    if selected is not None:
        return _result("success")
    if sample_status == "failed":
        return _result("manual")
    if task_status == "failed":
        return _result("failed")
    if task_status in {"pending", "running"}:
        return _result("running")
    if task_status == "success" or (
        isinstance(candidates, list) and bool(candidates)
    ):
        return _result("manual")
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
        "department",
        "group_name",
        "country",
        "site",
        "product_type",
        "chinese_keyword",
        "english_keyword",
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
    if (
        _text(row.get("import_status"))
        and _text(row.get("import_status")) != "可导入"
    ):
        return _result("manual")
    if _text(row.get("upload_store")) != "开":
        return _result("waiting")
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

    prerequisite_state = _ad_prerequisite_state(row)
    if prerequisite_state:
        return _result(prerequisite_state)

    missing = (
        not _has_import_date(row.get("date_time")),
        not _text(row.get("msku")),
        not _text(row.get("owner_name")),
        not _text(row.get("department")),
        not _text(row.get("group_name")),
        not _text(row.get("store")),
        not _text(row.get("country")),
        not _text(row.get("site")),
        not _text(row.get("product_type")),
        not _text(row.get("chinese_keyword")),
        not _text(row.get("english_keyword")),
        not _text(row.get("brand")),
    )
    if any(missing):
        return _result("manual")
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
    prerequisite_state = _ad_prerequisite_state(row)
    if prerequisite_state:
        return _result(prerequisite_state)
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


def _summary_feedback_for_groups(row, task_feedback):
    definitions = {
        task["key"]: task
        for task in RPA_TASK_DEFINITIONS
    }
    group_states = {}
    for group in SUMMARY_TASK_GROUPS:
        states = []
        for task_key in group["task_keys"]:
            task = definitions.get(task_key)
            if not task or not rpa_task_enabled(row, task):
                continue
            state = _summary_feedback_state(
                task_feedback[task_key]["state"]
            )
            if state:
                states.append(state)
        combined = _combine_summary_states(states)
        if combined:
            group_states[group["key"]] = combined
    return group_states


def _comprehensive_summary_state(group_states):
    ordered = [
        group_states[group["key"]]
        for group in SUMMARY_TASK_GROUPS
        if group_states.get(group["key"])
    ]
    if not ordered:
        return None
    return next(
        (state for state in ordered if state != "success"),
        "success",
    )


def build_grouped_rpa_feedback_snapshot(
    rows: list[dict],
    now: datetime | None = None,
) -> list[dict]:
    current = now or datetime.now()
    groups = {}
    for row in rows:
        task_feedback = {
            task["key"]: build_rpa_task_feedback(row, task, current)
            for task in RPA_TASK_DEFINITIONS
        }
        enabled_task_count = sum(
            1
            for task in RPA_TASK_DEFINITIONS
            if rpa_task_enabled(row, task)
        )
        feedback_by_group = _summary_feedback_for_groups(
            row,
            task_feedback,
        )
        comprehensive_state = _comprehensive_summary_state(
            feedback_by_group
        )

        import_at = _parse_datetime(row.get("import_at"))
        raw_import_date = _text(row.get("date_time"))
        import_date = (
            raw_import_date[:10].replace("/", "-")
            if raw_import_date
            else (
                import_at.strftime("%Y-%m-%d")
                if import_at
                else current.strftime("%Y-%m-%d")
            )
        )
        owner_name = _text(row.get("owner_name")) or "未分配"
        key = (import_date, owner_name)
        group = groups.get(key)
        if not group:
            group = {
                "import_date": import_date,
                "owner_name": owner_name,
                "department": _text(row.get("department")) or "未分配",
                "group_name": _text(row.get("group_name")) or "未分配",
                "product_count": 0,
                "enabled_task_count": 0,
                "status_counts": {
                    state: 0 for state in SUMMARY_FEEDBACK_STATES
                },
                "task_waiting_counts": {
                    item["key"]: 0 for item in SUMMARY_TASK_GROUPS
                },
                "no_feedback_count": 0,
                "waiting_over_5d_count": 0,
                "manual_over_3d_count": 0,
            }
            groups[key] = group

        group["enabled_task_count"] += enabled_task_count
        if not comprehensive_state:
            continue
        group["product_count"] += 1
        group["status_counts"][comprehensive_state] += 1
        for task_key, state in feedback_by_group.items():
            if state == "waiting":
                group["task_waiting_counts"][task_key] += 1

        concrete_states = list(feedback_by_group.values())
        if concrete_states and all(
            state == "waiting" for state in concrete_states
        ):
            group["no_feedback_count"] += 1

        elapsed_hours = (
            (current - import_at).total_seconds() / 3600
            if import_at
            else 0
        )
        if (
            comprehensive_state == "waiting"
            and elapsed_hours > WAITING_RISK_HOURS
        ):
            group["waiting_over_5d_count"] += 1
        if (
            comprehensive_state == "manual"
            and elapsed_hours > MANUAL_RISK_HOURS
        ):
            group["manual_over_3d_count"] += 1

    return [
        group
        for _key, group in sorted(groups.items())
        if group["product_count"] > 0
    ]


def build_rpa_feedback_snapshot(
    rows: list[dict],
    now: datetime | None = None,
) -> dict:
    current = now or datetime.now()
    status_counts = {state: 0 for state in SUMMARY_FEEDBACK_STATES}
    task_counts = {
        task["key"]: {state: 0 for state in SUMMARY_FEEDBACK_STATES}
        for task in RPA_TASK_DEFINITIONS
    }
    enabled_task_count = 0

    for row in rows:
        feedbacks = {}
        for task in RPA_TASK_DEFINITIONS:
            feedback = build_rpa_task_feedback(row, task, current)
            feedbacks[task["key"]] = feedback
            if rpa_task_enabled(row, task):
                enabled_task_count += 1
                summary_state = _summary_feedback_state(feedback["state"])
                if summary_state:
                    task_counts[task["key"]][summary_state] += 1
        overall_state = _summarize_row_workflow(row, feedbacks)
        summary_state = _summary_feedback_state(overall_state)
        if summary_state:
            status_counts[summary_state] += 1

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


def rpa_summary_task_catalog() -> list[dict]:
    return [
        {
            "key": item["key"],
            "label": item["label"],
        }
        for item in SUMMARY_TASK_GROUPS
    ]
