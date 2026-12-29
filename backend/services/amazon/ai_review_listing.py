from pathlib import Path
import re


REVIEW_STAGE_KEY = "review"
REVIEW_STAGE_META = (
    {
        "key": REVIEW_STAGE_KEY,
        "label": "Listing 风险审核",
        "role": "user",
    },
)
REVIEW_ROLE_BLOCK_ID = "review.role_guardrails"
REVIEW_PROHIBITED_SOURCE = "review.prohibited_content"
REVIEW_JUDGMENT_SOURCE = "review.judgment_rules"
REVIEW_PROMPT_SCHEMA_VERSION = 1
REVIEW_RULE_MAX_LENGTH = 100000
REVIEW_PROMPT_SCHEMA_STORAGE_KEY = "ai_review_prompt_schema"
REVIEW_PROHIBITED_CONTENT_STORAGE_KEY = "ai_review_prohibited_content"
REVIEW_JUDGMENT_RULES_STORAGE_KEY = "ai_review_judgment_rules"
REVIEW_PROHIBITED_CONTENT_KEY = "review_prohibited_content"
REVIEW_JUDGMENT_RULES_KEY = "review_judgment_rules"

REVIEW_ROLE_RULE_DEFAULT = (
    "你好。你现在是一名拥有 8 年经验的亚马逊中东站点（沙特、阿联酋）"
    "Listing 关键词风险安全检查员。你需要对产品信息进行风险筛查，"
    "包括标题，五点，搜索词，并为运营人员提供可核验的提醒，"
    "但不要给出任何建议。"
)

REVIEW_DATA_BLOCK_CATALOG = {
    REVIEW_PROHIBITED_SOURCE: {
        "label": "违禁内容清单",
        "group": "审核数据源",
        "editable_source": True,
    },
    REVIEW_JUDGMENT_SOURCE: {
        "label": "判定与输出规则",
        "group": "审核数据源",
        "editable_source": True,
    },
}


def _read_review_text(file_name: str) -> str:
    path = Path(__file__).with_name(file_name)
    return path.read_text(encoding="utf-8").replace("\r\n", "\n").strip()


REVIEW_PROHIBITED_CONTENT_DEFAULT = _read_review_text(
    "ai-review-prohibited-content.txt"
)
REVIEW_JUDGMENT_RULES_DEFAULT = _read_review_text(
    "ai-review-judgment-rules.txt"
)


def compact_review_text(value) -> str:
    text = str(value or "").replace("\r\n", "\n").replace("\r", "\n")
    text = re.sub(r"[ \t]+\n", "\n", text)
    text = re.sub(r"\n{4,}", "\n\n\n", text)
    return text.strip()


def build_default_review_prompt_schema() -> dict:
    return {
        "version": REVIEW_PROMPT_SCHEMA_VERSION,
        "stages": {
            REVIEW_STAGE_KEY: [
                {
                    "id": REVIEW_ROLE_BLOCK_ID,
                    "type": "rule",
                    "content": REVIEW_ROLE_RULE_DEFAULT,
                },
                {
                    "id": "review.prohibited_content",
                    "type": "data",
                    "source": REVIEW_PROHIBITED_SOURCE,
                },
                {
                    "id": "review.judgment_rules",
                    "type": "data",
                    "source": REVIEW_JUDGMENT_SOURCE,
                },
            ],
        },
    }


REVIEW_PROMPT_SCHEMA_DEFAULT = build_default_review_prompt_schema()


def normalize_review_prompt_schema(schema) -> dict:
    rule_content = REVIEW_ROLE_RULE_DEFAULT
    if isinstance(schema, dict):
        stages = schema.get("stages")
        blocks = (
            stages.get(REVIEW_STAGE_KEY)
            if isinstance(stages, dict)
            else None
        )
        if isinstance(blocks, list):
            role_block = next(
                (
                    block
                    for block in blocks
                    if isinstance(block, dict)
                    and block.get("id") == REVIEW_ROLE_BLOCK_ID
                    and block.get("type") == "rule"
                ),
                None,
            )
            if role_block is not None:
                candidate = compact_review_text(role_block.get("content"))
                if candidate:
                    rule_content = candidate
    normalized = build_default_review_prompt_schema()
    normalized["stages"][REVIEW_STAGE_KEY][0]["content"] = rule_content
    return normalized


def validate_review_prompt_schema(schema) -> dict:
    if not isinstance(schema, dict):
        raise ValueError("审核 Prompt 编排格式错误")
    stages = schema.get("stages")
    if not isinstance(stages, dict) or set(stages) != {REVIEW_STAGE_KEY}:
        raise ValueError("审核 Prompt 只能包含一个审核阶段")
    blocks = stages.get(REVIEW_STAGE_KEY)
    if not isinstance(blocks, list):
        raise ValueError("审核 Prompt 编排缺少阶段配置")
    role_block = next(
        (
            block
            for block in blocks
            if isinstance(block, dict)
            and block.get("id") == REVIEW_ROLE_BLOCK_ID
            and block.get("type") == "rule"
        ),
        None,
    )
    if role_block is None:
        raise ValueError("审核 Prompt 缺少角色与边界规则块")
    content = compact_review_text(role_block.get("content"))
    if not content:
        raise ValueError("审核角色与边界规则内容不能为空")
    if len(content) > REVIEW_RULE_MAX_LENGTH:
        raise ValueError("审核角色与边界规则内容过长")
    normalized = build_default_review_prompt_schema()
    normalized["stages"][REVIEW_STAGE_KEY][0]["content"] = content
    return normalized


def render_review_prompt(
    schema: dict,
    prohibited_content: str,
    judgment_rules: str,
) -> dict:
    normalized = validate_review_prompt_schema(schema)
    blocks = normalized["stages"][REVIEW_STAGE_KEY]
    text = "\n\n".join(
        part
        for part in (
            blocks[0]["content"],
            compact_review_text(prohibited_content),
            compact_review_text(judgment_rules),
        )
        if part
    )
    return {
        **REVIEW_STAGE_META[0],
        "text": text,
        "segments": [
            {
                "type": "rule",
                "id": REVIEW_ROLE_BLOCK_ID,
                "text": blocks[0]["content"],
            },
            {
                "type": "data",
                "id": "review.prohibited_content",
                "source": REVIEW_PROHIBITED_SOURCE,
                "editable_source": True,
                "text": compact_review_text(prohibited_content),
            },
            {
                "type": "data",
                "id": "review.judgment_rules",
                "source": REVIEW_JUDGMENT_SOURCE,
                "editable_source": True,
                "text": compact_review_text(judgment_rules),
            },
        ],
    }


def render_review_prompt_for_candidate(
    schema: dict,
    prohibited_content: str,
    judgment_rules: str,
    candidate: dict,
) -> dict:
    rendered = render_review_prompt(
        schema,
        prohibited_content,
        judgment_rules,
    )
    title = str((candidate or {}).get("title") or "").strip()
    bullets = [
        str(item or "").strip()
        for item in ((candidate or {}).get("bullets") or [])
        if str(item or "").strip()
    ]
    keywords = [
        str(item or "").strip()
        for item in ((candidate or {}).get("keywords") or [])
        if str(item or "").strip()
    ]
    product_info = "\n".join(
        (
            "标题：",
            title or "（未提供）",
            "五点：",
            "\n".join(
                f"{index}. {bullet}"
                for index, bullet in enumerate(bullets, start=1)
            )
            or "（未提供）",
            "搜索词：",
            "\n".join(keywords) or "（未提供）",
        )
    )
    placeholder_pattern = re.compile(
        r"标题：\s*\n\*{3}\s*\n五点：\s*\n\*{3}\s*\n搜索词：\s*\n\*{3}\s*$"
    )
    prompt_text = rendered["text"]
    if placeholder_pattern.search(prompt_text):
        prompt_text = placeholder_pattern.sub(product_info, prompt_text)
    else:
        prompt_text = f"{prompt_text}\n\n{product_info}"
    return {
        **rendered,
        "text": prompt_text,
        "candidate_index": int((candidate or {}).get("index") or 0),
    }
