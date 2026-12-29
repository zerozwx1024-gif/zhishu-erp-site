import json
import os
import time
from collections.abc import Callable
from urllib import error as urllib_error
from urllib import request as urllib_request


class AIProviderError(Exception):
    pass


AI_MAX_TOKENS = max(1024, int(os.getenv("AI_MAX_TOKENS", "40000")))


def token_limit_field(provider: str) -> str:
    return (
        "max_completion_tokens"
        if str(provider or "").strip().lower() == "chatgpt"
        else "max_tokens"
    )


def provider_reasoning_effort(provider: str, value: str) -> str:
    normalized = str(value or "").strip().lower()
    if str(provider or "").strip().lower() != "chatgpt":
        return normalized
    if normalized == "max":
        return "xhigh"
    if normalized in {"low", "medium", "high", "xhigh"}:
        return normalized
    return "high"


def _stage_validation_closeness(validation: dict) -> float:
    issues = validation.get("issues")
    details = validation.get("details")
    if not isinstance(details, dict):
        details = {}
    score = -1000 * (
        len(issues) if isinstance(issues, list) else int(bool(issues))
    )
    title_lengths = details.get("title_lengths")
    if isinstance(title_lengths, dict):
        score += 1000 * sum(
            1 for length in title_lengths.values() if int(length or 0) > 0
        )
        score += sum(int(length or 0) for length in title_lengths.values())
    bullet_counts = details.get("bullet_counts")
    if isinstance(bullet_counts, dict):
        for count in bullet_counts.values():
            distance = abs(5 - int(count or 0))
            score += max(0, 500 - distance * 100)
    keyword_count = details.get("keyword_count")
    if keyword_count is not None:
        score += min(200, int(keyword_count or 0) * 10)
    total_chars = details.get("total_chars")
    if total_chars is not None:
        chars = int(total_chars or 0)
        if 200 <= chars <= 500:
            score += 500 - abs(350 - chars) / 10
        else:
            score -= min(500, abs(chars - 350))
    return score


def call_ai_chat(
    messages: list[dict],
    *,
    api_base: str,
    api_key: str,
    model: str,
    provider: str = "deepseek",
    reasoning_effort: str = "",
    extra_body: dict | None = None,
    proxy_url: str,
    timeout: int,
    usage_sink: list[dict] | None = None,
) -> str:
    normalized_api_base = str(api_base or "").strip().rstrip("/")
    endpoint = (
        normalized_api_base
        if normalized_api_base.endswith("/chat/completions")
        else f"{normalized_api_base}/chat/completions"
    )
    payload = {
        "model": model,
        "messages": messages,
        "stream": False,
    }
    if str(provider or "").strip().lower() != "chatgpt":
        payload["temperature"] = 0.7
    payload[token_limit_field(provider)] = AI_MAX_TOKENS
    thinking_type = (
        extra_body.get("thinking", {}).get("type")
        if isinstance(extra_body, dict)
        else ""
    )
    if (
        reasoning_effort in {"low", "high", "max"}
        and thinking_type != "disabled"
    ):
        payload["reasoning_effort"] = provider_reasoning_effort(
            provider,
            reasoning_effort,
        )
    if isinstance(extra_body, dict):
        payload.update(extra_body)
    headers = {
        "Content-Type": "application/json",
        "Accept": "application/json",
    }
    if api_key:
        headers["Authorization"] = f"Bearer {api_key}"

    request = urllib_request.Request(
        endpoint,
        data=json.dumps(payload, ensure_ascii=False).encode("utf-8"),
        headers=headers,
        method="POST",
    )
    try:
        opener = (
            urllib_request.build_opener(
                urllib_request.ProxyHandler(
                    {"http": proxy_url, "https": proxy_url}
                )
            )
            if proxy_url
            else urllib_request.build_opener()
        )
        with opener.open(request, timeout=timeout) as response:
            data = json.loads(response.read().decode("utf-8"))
    except urllib_error.HTTPError as exc:
        body = exc.read().decode("utf-8", errors="replace")
        try:
            message = json.loads(body).get("error", {}).get("message", body)
        except (TypeError, ValueError):
            message = body
        raise AIProviderError(
            f"AI 接口返回错误（{exc.code}）：{str(message)[:500]}"
        ) from exc
    except urllib_error.URLError as exc:
        raise AIProviderError(f"无法连接 AI 接口：{exc.reason}") from exc

    choices = data.get("choices") or []
    if not choices:
        raise AIProviderError("AI 接口未返回生成结果")
    content = choices[0].get("message", {}).get("content", "")
    if not str(content).strip():
        raise AIProviderError("AI 返回了空内容")
    if usage_sink is not None and isinstance(data.get("usage"), dict):
        usage_sink.append(data["usage"])
    return str(content).strip()


def generate_listing_outputs(
    prompts: dict,
    *,
    prompt_order: tuple[str, ...],
    api_base: str,
    api_key: str,
    model: str,
    provider: str = "deepseek",
    reasoning_effort: str = "",
    extra_body: dict | None = None,
    proxy_url: str,
    timeout: int,
    usage_sink: list[dict] | None = None,
    api_key_provider: Callable[[], str] | None = None,
    stage_validator: Callable[[str, str], bool | dict] | None = None,
    max_stage_attempts: int = 2,
) -> dict:
    if not api_key and api_key_provider is None:
        raise AIProviderError("请先在“模型选择”中配置 API Key")

    attempts_limit = max(1, int(max_stage_attempts or 1))
    conversation = []
    results = {}
    request_number = 0
    for key in prompt_order:
        prompt = str(prompts.get(key) or "").strip()
        if not prompt:
            raise ValueError(f"缺少 Prompt：{key}")
        stage_history_length = len(conversation)
        last_error = None
        accepted = False
        closest_invalid = None
        for attempt in range(1, attempts_limit + 1):
            request_number += 1
            conversation.append({"role": "user", "content": prompt})
            current_api_key = (
                api_key_provider() if api_key_provider is not None else api_key
            )
            if not current_api_key:
                conversation.pop()
                raise AIProviderError("请先在“模型选择”中配置 API Key")
            try:
                started_at = time.perf_counter()
                answer = call_ai_chat(
                    conversation,
                    api_base=api_base,
                    api_key=current_api_key,
                    model=model,
                    provider=provider,
                    reasoning_effort=reasoning_effort,
                    extra_body=extra_body,
                    proxy_url=proxy_url,
                    timeout=timeout,
                    usage_sink=usage_sink,
                )
            except AIProviderError as exc:
                print(
                    json.dumps(
                        {
                            "event": "stage_request_failed",
                            "request": request_number,
                            "stage": key,
                            "attempt": attempt,
                            "max_attempts": attempts_limit,
                            "duration_ms": round(
                                (time.perf_counter() - started_at) * 1000
                            ),
                            "error": str(exc),
                        },
                        ensure_ascii=False,
                    ),
                    flush=True,
                )
                last_error = exc
                del conversation[stage_history_length:]
                if attempt < attempts_limit:
                    continue
                raise AIProviderError(
                    f"阶段 {key} 连续 {attempts_limit} 次请求失败：{exc}"
                ) from exc

            duration_ms = round((time.perf_counter() - started_at) * 1000)
            usage = usage_sink[-1] if usage_sink else None
            validation = (
                stage_validator(key, answer)
                if stage_validator is not None
                else {"valid": True, "issues": [], "details": {}}
            )
            if isinstance(validation, dict):
                valid = bool(validation.get("valid"))
                validation_details = validation
            else:
                valid = bool(validation)
                validation_details = {
                    "valid": valid,
                    "issues": [] if valid else ["阶段校验未通过"],
                    "details": {},
                }
            print(
                json.dumps(
                    {
                        "event": "stage_response",
                        "request": request_number,
                        "stage": key,
                        "attempt": attempt,
                        "max_attempts": attempts_limit,
                        "history_messages": len(conversation) - 1,
                        "duration_ms": duration_ms,
                        "answer_chars": len(answer),
                        "answer_preview": answer[:300].replace("\n", "\\n"),
                        "usage": usage,
                        "validation": validation_details,
                    },
                    ensure_ascii=False,
                    default=str,
                ),
                flush=True,
            )
            if valid:
                conversation.append({"role": "assistant", "content": answer})
                results[key] = answer
                accepted = True
                print(
                    json.dumps(
                        {
                            "event": "stage_accepted",
                            "request": request_number,
                            "stage": key,
                            "attempt": attempt,
                        },
                        ensure_ascii=False,
                    ),
                    flush=True,
                )
                break

            closeness = _stage_validation_closeness(validation_details)
            if closest_invalid is None or closeness >= closest_invalid["score"]:
                closest_invalid = {
                    "answer": answer,
                    "attempt": attempt,
                    "validation": validation_details,
                    "score": closeness,
                }
            last_error = AIProviderError(
                f"阶段 {key} 第 {attempt} 次返回内容未通过校验"
            )
            rolled_back_messages = len(conversation) - stage_history_length
            del conversation[stage_history_length:]
            print(
                json.dumps(
                    {
                        "event": "stage_retry",
                        "request": request_number,
                        "stage": key,
                        "attempt": attempt,
                        "next_attempt": attempt + 1
                        if attempt < attempts_limit
                        else None,
                        "issues": validation_details.get("issues", []),
                        "rollback_messages": rolled_back_messages,
                    },
                    ensure_ascii=False,
                ),
                flush=True,
            )
            if attempt >= attempts_limit:
                del conversation[stage_history_length:]
                break

        if not accepted:
            if closest_invalid is None:
                raise last_error or AIProviderError(f"阶段 {key} 未返回有效结果")
            results[key] = closest_invalid["answer"]
            fallback = results.setdefault("__validation_fallback__", {})
            fallback[key] = {
                "attempt": closest_invalid["attempt"],
                "issues": closest_invalid["validation"].get("issues") or [],
                "details": closest_invalid["validation"].get("details") or {},
            }
            conversation.append(
                {"role": "assistant", "content": closest_invalid["answer"]}
            )
            print(
                json.dumps(
                    {
                        "event": "stage_fallback",
                        "stage": key,
                        "attempt": closest_invalid["attempt"],
                        "issues": fallback[key]["issues"],
                    },
                    ensure_ascii=False,
                ),
                flush=True,
            )
    return results
