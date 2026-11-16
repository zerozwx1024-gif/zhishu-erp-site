import json
from urllib import error as urllib_error
from urllib import request as urllib_request


class AIProviderError(Exception):
    pass


def call_ai_chat(
    messages: list[dict],
    *,
    api_base: str,
    api_key: str,
    model: str,
    proxy_url: str,
    timeout: int,
    usage_sink: list[dict] | None = None,
) -> str:
    endpoint = (
        api_base
        if api_base.endswith("/chat/completions")
        else f"{api_base}/chat/completions"
    )
    payload = {
        "model": model,
        "messages": messages,
        "temperature": 0.7,
        "max_tokens": 2500,
    }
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
    proxy_url: str,
    timeout: int,
    usage_sink: list[dict] | None = None,
) -> dict:
    if not api_key and "api.openai.com" in api_base:
        raise AIProviderError("请先在 backend/.env 配置 AI_API_KEY")

    conversation = []
    system_prompt = str(prompts.get("system") or "").strip()
    if system_prompt:
        conversation.append({"role": "system", "content": system_prompt})
    results = {}
    for key in prompt_order:
        prompt = str(prompts.get(key) or "").strip()
        if not prompt:
            raise ValueError(f"缺少 Prompt：{key}")
        conversation.append({"role": "user", "content": prompt})
        answer = call_ai_chat(
            conversation,
            api_base=api_base,
            api_key=api_key,
            model=model,
            proxy_url=proxy_url,
            timeout=timeout,
            usage_sink=usage_sink,
        )
        conversation.append({"role": "assistant", "content": answer})
        results[key] = answer
    return results
