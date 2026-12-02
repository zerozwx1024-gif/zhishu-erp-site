from __future__ import annotations

import html
import json
import math
import os
import random
import re
from urllib.parse import quote

import requests
from lxml import etree, html as lxml_html

try:
    from .amazon_rate_limiter import (
        RateLimiterUnavailable,
        RateLimitReached,
        get_rate_limiter,
    )
except ImportError:
    from amazon_rate_limiter import (
        RateLimiterUnavailable,
        RateLimitReached,
        get_rate_limiter,
    )


MARKETPLACE_DOMAIN = {
    "com": "www.amazon.com",
    "sa": "www.amazon.sa",
    "ae": "www.amazon.ae",
}
MARKETPLACE_LANGUAGE = {
    "com": "en_US",
    "sa": "en_SA",
    "ae": "en_AE",
}
COUNTRY_MARKETPLACE = {
    "沙特": "sa",
    "阿联酋": "ae",
    "美国": "com",
}
USER_AGENTS = [
    "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/124.0.0.0 Safari/537.36",
    "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/123.0.0.0 Safari/537.36",
    "Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/124.0.0.0 Safari/537.36",
]
SESSIONS: dict[tuple[str, str], requests.Session] = {}
IMAGE_MEDIA_ITEMS_XPATH = (
    "//ul[contains(@class,'desktop-media-mainView')]"
    "/li[@data-csa-c-media-type='IMAGE']"
)
IMAGE_ITEM_ID_ATTRIBUTE = "data-csa-c-item-id"
EXCLUDED_IMAGE_ITEM_ID = "01RmK+J4pJL"
IMAGE_URL_TEMPLATE = "https://m.media-amazon.com/images/I/{item_id}.jpg"
COLOR_IMAGES_INITIAL_PATTERN = re.compile(
    r"colorImages['\"]?\s*:\s*\{\s*['\"]initial['\"]\s*:\s*"
    r"(?:A\.\$\.parseJSON\()?\s*'(?P<data>.*?)'\s*\)?",
    re.S,
)
M3U8_XPATH = (
    "//div[@id='ATFCriticalFeaturesDataContainer']"
    "//script[contains(text(),'.jobtemplate.hls.m3u8')]"
)
M3U8_URL_PATTERN = re.compile(r"""https://[^"']+\.m3u8""", re.I)


class ScrapeError(Exception):
    pass


class ScrapeBlocked(ScrapeError):
    pass


class ScrapeNetworkError(ScrapeError):
    pass


class ScrapeNotFound(ScrapeError):
    pass


def marketplace_for_country(country: str) -> str:
    return COUNTRY_MARKETPLACE.get(country.strip(), "")


def build_listing_url(asin: str, marketplace: str) -> str:
    domain = MARKETPLACE_DOMAIN.get(marketplace)
    if not domain:
        raise ScrapeError(f"不支持的站点：{marketplace}")
    language = MARKETPLACE_LANGUAGE.get(marketplace, "en_US")
    return f"https://{domain}/gp/aw/d/{quote(asin)}?language={language}"


def get_session(
    marketplace: str,
    proxy: str | None = None,
) -> requests.Session:
    session_key = (marketplace, proxy or "")
    session = SESSIONS.get(session_key)
    if session is None:
        session = requests.Session()
        session.headers.update(
            {
                "Accept": "text/html,application/xhtml+xml,application/xml;q=0.9,image/avif,image/webp,*/*;q=0.8",
                "Accept-Language": "en-US,en;q=0.9",
                "Cache-Control": "no-cache",
                "Pragma": "no-cache",
                "DNT": "1",
                "Upgrade-Insecure-Requests": "1",
                "Sec-Fetch-Dest": "document",
                "Sec-Fetch-Mode": "navigate",
                "Sec-Fetch-Site": "none",
                "Sec-Fetch-User": "?1",
            }
        )
        session.headers["User-Agent"] = random.choice(USER_AGENTS)
        SESSIONS[session_key] = session
    return session


def proxy_config(proxy: str | None):
    if not proxy:
        return None
    return {"http": proxy, "https": proxy}


def response_retry_after_seconds(response: requests.Response) -> int:
    raw = str(response.headers.get("Retry-After", "")).strip()
    if not raw.isdigit():
        return 0
    return min(86400, max(0, int(raw)))


def raise_blocked(
    reason: str,
    marketplace: str,
    proxy: str | None,
    retry_after_seconds: int = 0,
) -> None:
    try:
        cooldown = get_rate_limiter().record_block(
            marketplace,
            proxy,
            reason,
            minimum_cooldown_seconds=retry_after_seconds,
        )
    except RateLimiterUnavailable:
        cooldown = float(
            os.getenv("AMAZON_BLOCKED_COOLDOWN_SECONDS", "1800")
        )
    raise ScrapeBlocked(
        f"{reason}；已暂停 Amazon 抓取约 {math.ceil(cooldown)} 秒"
    )


def fetch_listing_html(asin: str, marketplace: str) -> str:
    url = build_listing_url(asin, marketplace)
    try:
        permit = get_rate_limiter().acquire_request(marketplace)
    except RateLimitReached as exc:
        raise ScrapeBlocked(str(exc)) from exc
    except RateLimiterUnavailable as exc:
        raise ScrapeBlocked(str(exc)) from exc

    proxy = permit.proxy
    session = get_session(marketplace, proxy)
    try:
        response = session.get(
            url,
            timeout=25,
            allow_redirects=True,
            proxies=proxy_config(proxy),
        )
    except requests.RequestException as exc:
        raise ScrapeNetworkError(f"请求失败：{exc}") from exc
    finally:
        try:
            get_rate_limiter().release_lease(permit.lease_token)
        except RateLimiterUnavailable:
            pass

    if response.status_code in {403, 429, 503}:
        raise_blocked(
            f"站点返回 HTTP {response.status_code}，可能触发访问限制",
            marketplace,
            proxy,
            response_retry_after_seconds(response),
        )
    if response.status_code in {404, 410}:
        raise ScrapeNotFound(f"站点返回 HTTP {response.status_code}，商品可能不存在或已下架")
    if response.status_code >= 400:
        raise ScrapeError(f"站点返回 HTTP {response.status_code}")

    text = response.text
    lowered = text.lower()
    if len(text) < 5000:
        raise_blocked("返回页面过短，可能被拦截", marketplace, proxy)
    blocked_markers = (
        "api-services-support@amazon.com",
        "enter the characters you see below",
        "type the characters you see",
        "robot check",
        "captcha",
        "validatecaptcha",
        "automated access",
        "to discuss automated access",
        "sorry, we just need to make sure",
    )
    if any(marker in lowered for marker in blocked_markers):
        raise_blocked(
            "页面出现验证码或机器人校验",
            marketplace,
            proxy,
        )
    return text


def clean_text(value: str) -> str:
    value = re.sub(r"<script\b.*?</script>", " ", value, flags=re.I | re.S)
    value = re.sub(r"<style\b.*?</style>", " ", value, flags=re.I | re.S)
    value = re.sub(r"<[^>]+>", " ", value)
    value = html.unescape(value)
    return re.sub(r"\s+", " ", value).strip()


def normalize_image_url(url: str) -> str:
    url = html.unescape(url).replace("\\/", "/").strip()
    url = re.sub(
        r"\._[A-Z0-9_,]+_\.(jpg|jpeg|png|webp)$",
        r".\1",
        url,
        flags=re.I,
    )
    return url


def unique_images(urls: list[str]) -> list[str]:
    result: list[str] = []
    seen: set[str] = set()
    for url in urls:
        normalized = normalize_image_url(url)
        if not normalized or normalized in seen:
            continue
        if "media-amazon.com/images/I/" not in normalized:
            continue
        seen.add(normalized)
        result.append(normalized)
        if len(result) >= 9:
            break
    return result


def extract_title(source: str) -> str:
    match = re.search(
        r'<span[^>]*id=["\']productTitle["\'][^>]*>(.*?)</span>',
        source,
        re.I | re.S,
    )
    return clean_text(match.group(1)) if match else ""


def clean_brand(value: str) -> str:
    value = clean_text(value)
    value = re.sub(r"^Brand:\s*", "", value, flags=re.I)
    value = re.sub(r"^Visit the\s+", "", value, flags=re.I)
    value = re.sub(r"\s+Store$", "", value, flags=re.I)
    return value.strip()


def extract_brand(source: str) -> str:
    patterns = [
        r'<a[^>]*id=["\']bylineInfo["\'][^>]*>(.*?)</a>',
        r'<tr[^>]*class=["\'][^"\']*po-brand[^"\']*["\'][^>]*>(.*?)</tr>',
        r'Brand:\s*</span>\s*<span[^>]*>(.*?)</span>',
        r'<span[^>]*class=["\'][^"\']*po-brand[^"\']*["\'][^>]*>(.*?)</span>',
    ]
    for pattern in patterns:
        match = re.search(pattern, source, re.I | re.S)
        if match:
            brand = clean_brand(match.group(1))
            if brand:
                return brand
    return ""


def extract_bullets(source: str) -> list[str]:
    marker = re.search(r'id=["\']feature-bullets["\']', source, re.I)
    section = source[marker.start(): marker.start() + 80000] if marker else source
    spans = re.findall(
        r'<span[^>]*class=["\'][^"\']*a-list-item[^"\']*["\'][^>]*>(.*?)</span>',
        section,
        re.I | re.S,
    )
    ignored = {
        "about this item",
        "show more",
        "see more",
        "product description",
    }
    bullets: list[str] = []
    seen: set[str] = set()
    for span in spans:
        text = clean_text(span)
        if not text:
            continue
        normalized = text.lower().strip(" :")
        if normalized in ignored or normalized in seen:
            continue
        if text in {"About this item", "Show more", "See more"}:
            continue
        seen.add(normalized)
        bullets.append(text)
        if len(bullets) >= 5:
            break
    return bullets


def extract_images(source: str) -> list[str]:
    try:
        document = lxml_html.fromstring(source)
    except (etree.ParserError, ValueError):
        return []

    image_item_ids = [
        item_id.strip()
        for item in document.xpath(IMAGE_MEDIA_ITEMS_XPATH)
        if (item_id := item.get(IMAGE_ITEM_ID_ATTRIBUTE))
    ]
    image_item_ids = [
        item_id
        for item_id in image_item_ids
        if item_id and item_id != EXCLUDED_IMAGE_ITEM_ID
    ]
    color_images_match = COLOR_IMAGES_INITIAL_PATTERN.search(source)
    if color_images_match:
        raw_images = color_images_match.group("data").replace(
            '\\"',
            '"',
        ).replace("\\/", "/")
        try:
            color_images = json.loads(raw_images)
        except (TypeError, ValueError):
            color_images = []
        if isinstance(color_images, list):
            for item in color_images:
                if not isinstance(item, dict):
                    continue
                if str(item.get("variant") or "").upper() == "VIDEO":
                    continue
                extension = str(item.get("extension") or "").lower()
                if extension not in {"", "jpg", "jpeg", "png"}:
                    continue
                item_id = str(
                    item.get("physicalIdForMedia") or ""
                ).strip()
                if (
                    item_id
                    and item_id != EXCLUDED_IMAGE_ITEM_ID
                    and item_id not in image_item_ids
                ):
                    image_item_ids.append(item_id)
    return [
        IMAGE_URL_TEMPLATE.format(item_id=item_id)
        for item_id in image_item_ids[:9]
    ]


def extract_m3u8_url(source: str) -> str:
    try:
        document = lxml_html.fromstring(source)
    except (etree.ParserError, ValueError):
        return ""
    for script in document.xpath(M3U8_XPATH):
        match = M3U8_URL_PATTERN.search(script.text_content() or "")
        if match:
            return html.unescape(match.group(0).replace("\\/", "/")).strip()
    return ""


def looks_arabic(text: str) -> bool:
    arabic = len(re.findall(r"[\u0600-\u06FF]", text))
    letters = len(re.findall(r"[A-Za-z\u0600-\u06FF]", text))
    return letters > 0 and arabic / letters > 0.5


def parse_listing_html(source: str) -> dict:
    title = extract_title(source)
    brand = extract_brand(source)
    bullets = extract_bullets(source)
    images = extract_images(source)
    m3u8_url = extract_m3u8_url(source)
    language_mismatch = looks_arabic(" ".join([title, *bullets])) if title or bullets else False
    return {
        "brand": brand,
        "title": title,
        "bullets": bullets,
        "images": images,
        "m3u8_url": m3u8_url,
        "language_mismatch": language_mismatch,
    }


def scrape_listing(asin: str, marketplace: str) -> dict:
    source = fetch_listing_html(asin, marketplace)
    result = parse_listing_html(source)
    if (
        not result["title"]
        and not result["bullets"]
        and not result["images"]
        and not result["m3u8_url"]
    ):
        raise ScrapeError("页面已返回，但未解析到标题、五点或图片")
    return result
