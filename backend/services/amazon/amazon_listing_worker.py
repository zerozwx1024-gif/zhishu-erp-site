from __future__ import annotations

import json
import os
import signal
import sys
import time
import traceback
from datetime import datetime, timedelta
from pathlib import Path

try:
    from .amazon_import_service import (
        ENV,
        connect_db,
        refresh_product_sample_stats,
        sync_upload_video_switch,
    )
    from .amazon_listing_scraper import (
        ScrapeBlocked,
        ScrapeError,
        ScrapeNetworkError,
        ScrapeNotFound,
        marketplace_for_country,
        scrape_listing,
    )
    from .amazon_rate_limiter import (
        RateLimiterUnavailable,
        get_rate_limiter,
    )
except ImportError:
    from amazon_import_service import (
        ENV,
        connect_db,
        refresh_product_sample_stats,
        sync_upload_video_switch,
    )
    from amazon_listing_scraper import (
        ScrapeBlocked,
        ScrapeError,
        ScrapeNetworkError,
        ScrapeNotFound,
        marketplace_for_country,
        scrape_listing,
    )
    from amazon_rate_limiter import (
        RateLimiterUnavailable,
        get_rate_limiter,
    )


CONFIGURED_PROXY_URL = os.getenv(
    "AMAZON_PROXY_URL", ENV.get("AMAZON_PROXY_URL", "")
).strip()
if CONFIGURED_PROXY_URL:
    os.environ["AMAZON_PROXY_URL"] = CONFIGURED_PROXY_URL

POLL_SECONDS = int(os.getenv("AMAZON_WORKER_POLL_SECONDS", "5"))
CACHE_TTL_HOURS = int(
    os.getenv("AMAZON_CACHE_TTL_HOURS", ENV.get("AMAZON_CACHE_TTL_HOURS", "24"))
)
BLOCKED_COOLDOWN_SECONDS = max(
    0,
    int(
        os.getenv("AMAZON_BLOCKED_COOLDOWN_SECONDS")
        or ENV.get("AMAZON_BLOCKED_COOLDOWN_SECONDS", "1800")
    ),
)
LOCK_FILE = Path(__file__).with_name(".amazon_listing_worker.lock")
RUNNING = True
WORKER_LOCK = None


def log(message: str) -> None:
    stamp = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
    print(f"[{stamp}] {message}", flush=True)


def handle_signal(_signum, _frame):
    global RUNNING
    RUNNING = False


def acquire_worker_lock():
    global WORKER_LOCK
    lock_file = LOCK_FILE.open("a+", encoding="utf-8")
    try:
        lock_file.seek(0, os.SEEK_END)
        if lock_file.tell() == 0:
            lock_file.write(" ")
            lock_file.flush()
        lock_file.seek(0)
        if os.name == "nt":
            import msvcrt

            msvcrt.locking(lock_file.fileno(), msvcrt.LK_NBLCK, 1)
        else:
            import fcntl

            fcntl.flock(lock_file.fileno(), fcntl.LOCK_EX | fcntl.LOCK_NB)
    except OSError:
        lock_file.close()
        return False
    lock_file.seek(0)
    lock_file.truncate()
    lock_file.write(str(os.getpid()))
    lock_file.flush()
    WORKER_LOCK = lock_file
    return True


def release_worker_lock() -> None:
    global WORKER_LOCK
    if WORKER_LOCK is None:
        return
    try:
        WORKER_LOCK.seek(0)
        if os.name == "nt":
            import msvcrt

            msvcrt.locking(WORKER_LOCK.fileno(), msvcrt.LK_UNLCK, 1)
        else:
            import fcntl

            fcntl.flock(WORKER_LOCK.fileno(), fcntl.LOCK_UN)
    finally:
        WORKER_LOCK.close()
        WORKER_LOCK = None


def decode_json_array(raw) -> list:
    if isinstance(raw, list):
        return raw
    try:
        value = json.loads(raw or "[]")
    except (TypeError, ValueError):
        return []
    return value if isinstance(value, list) else []


def load_listing_cache(asin: str, marketplace: str) -> dict | None:
    connection = connect_db()
    try:
        with connection.cursor() as cursor:
            cursor.execute(
                """
                SELECT *
                FROM erp_amazon_listing_cache
                WHERE asin=%s AND marketplace=%s
                """,
                (asin, marketplace),
            )
            row = cursor.fetchone()
    finally:
        connection.close()

    if not row or not row.get("captured_at"):
        return None
    if datetime.now() - row["captured_at"] > timedelta(hours=CACHE_TTL_HOURS):
        return None
    return {
        "status": row.get("status") or "success",
        "last_error": row.get("last_error") or "",
        "brand": row.get("brand") or "",
        "title": row.get("title") or "",
        "bullets": decode_json_array(row.get("bullets_json")),
        "images": decode_json_array(row.get("images_json")),
        "m3u8_url": row.get("m3u8_url") or "",
        "language_mismatch": bool(row.get("language_mismatch")),
        "cache_hit": True,
    }


def has_sample_content(parsed: dict) -> bool:
    return bool(parsed.get("brand") or parsed.get("title") or parsed.get("bullets"))


def save_listing_cache(asin: str, marketplace: str, parsed: dict) -> None:
    bullets = parsed.get("bullets") or []
    images = parsed.get("images") or []
    m3u8_url = parsed.get("m3u8_url") or ""
    brand = parsed.get("brand") or ""
    title = parsed.get("title") or ""
    if not (brand or title or bullets or images or m3u8_url):
        return

    now = datetime.now()
    connection = connect_db()
    try:
        with connection.cursor() as cursor:
            cursor.execute(
                """
                INSERT INTO erp_amazon_listing_cache
                    (asin, marketplace, status, last_error, brand, title,
                     bullets_json, images_json, m3u8_url, language_mismatch,
                     captured_at, created_at, updated_at)
                VALUES (%s, %s, 'success', '', %s, %s, %s, %s, %s, %s, %s, %s, %s)
                ON DUPLICATE KEY UPDATE
                    status='success',
                    last_error='',
                    brand=IF(VALUES(brand)<>'', VALUES(brand), brand),
                    title=IF(VALUES(title)<>'', VALUES(title), title),
                    bullets_json=IF(VALUES(bullets_json)<>'[]', VALUES(bullets_json), bullets_json),
                    images_json=IF(VALUES(images_json)<>'[]', VALUES(images_json), images_json),
                    m3u8_url=IF(VALUES(m3u8_url)<>'', VALUES(m3u8_url), m3u8_url),
                    language_mismatch=IF(
                        VALUES(title)<>'' OR VALUES(bullets_json)<>'[]',
                        VALUES(language_mismatch), language_mismatch
                    ),
                    captured_at=IF(
                        VALUES(title)<>'' OR VALUES(bullets_json)<>'[]'
                        OR VALUES(images_json)<>'[]' OR VALUES(m3u8_url)<>'',
                        VALUES(captured_at), captured_at
                    ),
                    updated_at=VALUES(updated_at)
                """,
                (
                    asin,
                    marketplace,
                    brand,
                    title,
                    json.dumps(bullets, ensure_ascii=False),
                    json.dumps(images, ensure_ascii=False),
                    m3u8_url,
                    1 if parsed.get("language_mismatch") else 0,
                    now,
                    now,
                    now,
                ),
            )
        connection.commit()
    except Exception:
        connection.rollback()
        raise
    finally:
        connection.close()


def save_negative_listing_cache(asin: str, marketplace: str, error: str) -> None:
    now = datetime.now()
    connection = connect_db()
    try:
        with connection.cursor() as cursor:
            cursor.execute(
                """
                INSERT INTO erp_amazon_listing_cache
                    (asin, marketplace, status, last_error, brand, title,
                     bullets_json, images_json, language_mismatch,
                     captured_at, created_at, updated_at)
                VALUES (%s, %s, 'not_found', %s, '', '', '[]', '[]', 0, %s, %s, %s)
                ON DUPLICATE KEY UPDATE
                    status=VALUES(status),
                    last_error=VALUES(last_error),
                    brand='',
                    title='',
                    bullets_json='[]',
                    images_json='[]',
                    m3u8_url='',
                    language_mismatch=0,
                    captured_at=VALUES(captured_at),
                    updated_at=VALUES(updated_at)
                """,
                (asin, marketplace, error[:500], now, now, now),
            )
        connection.commit()
    except Exception:
        connection.rollback()
        raise
    finally:
        connection.close()


def claim_job():
    connection = connect_db()
    try:
        with connection.cursor() as cursor:
            cursor.execute(
                """
                SELECT *
                FROM erp_amazon_listing_job
                WHERE status='pending' AND scheduled_at<=%s
                ORDER BY priority ASC, id ASC
                LIMIT 1
                FOR UPDATE SKIP LOCKED
                """,
                (datetime.now(),),
            )
            job = cursor.fetchone()
            if not job:
                connection.rollback()
                return None
            cursor.execute(
                """
                UPDATE erp_amazon_listing_job
                SET status='running', attempts=attempts+1, started_at=%s,
                    last_error='', updated_at=%s
                WHERE id=%s
                """,
                (datetime.now(), datetime.now(), job["id"]),
            )
            job["attempts"] = int(job["attempts"]) + 1
        connection.commit()
        return job
    except Exception:
        connection.rollback()
        raise
    finally:
        connection.close()


def finish_job(
    job: dict,
    status: str,
    result: dict | None = None,
    error: str = "",
    retry: bool = False,
    retry_delay_seconds: float | None = None,
) -> None:
    now = datetime.now()
    connection = connect_db()
    try:
        with connection.cursor() as cursor:
            if retry:
                delay_seconds = (
                    max(1.0, retry_delay_seconds)
                    if retry_delay_seconds is not None
                    else min(
                        3600,
                        60 * (2 ** max(1, int(job["attempts"]))),
                    )
                )
                cursor.execute(
                    """
                    UPDATE erp_amazon_listing_job
                    SET status='pending', scheduled_at=%s, last_error=%s, updated_at=%s
                    WHERE id=%s
                    """,
                    (now + timedelta(seconds=delay_seconds), error[:1000], now, job["id"]),
                )
            else:
                cursor.execute(
                    """
                    UPDATE erp_amazon_listing_job
                    SET status=%s, finished_at=%s, last_error=%s,
                        result_json=%s, updated_at=%s
                    WHERE id=%s
                    """,
                    (
                        status,
                        now,
                        error[:1000],
                        json.dumps(result or {}, ensure_ascii=False),
                        now,
                        job["id"],
                    ),
                )
            if job["job_type"] == "sample_content":
                refresh_product_sample_stats(cursor, job["product_id"], now)
        connection.commit()
    finally:
        connection.close()


def set_sample_running(sample_listing_id: int) -> bool:
    now = datetime.now()
    connection = connect_db()
    try:
        with connection.cursor() as cursor:
            cursor.execute(
                "SELECT * FROM erp_amazon_sample_listing WHERE id=%s",
                (sample_listing_id,),
            )
            row = cursor.fetchone()
            if not row or not row["is_active"]:
                connection.rollback()
                return False
            cursor.execute(
                "UPDATE erp_amazon_sample_listing SET status='running', updated_at=%s WHERE id=%s",
                (now, sample_listing_id),
            )
            refresh_product_sample_stats(cursor, row["product_id"], now)
        connection.commit()
        return True
    except Exception:
        connection.rollback()
        raise
    finally:
        connection.close()


def save_sample_result(job: dict, parsed: dict, status: str, error: str = "") -> None:
    now = datetime.now()
    connection = connect_db()
    try:
        with connection.cursor() as cursor:
            cursor.execute(
                "SELECT * FROM erp_amazon_sample_listing WHERE id=%s",
                (job["sample_listing_id"],),
            )
            sample = cursor.fetchone()
            if not sample or not sample["is_active"]:
                cursor.execute(
                    "UPDATE erp_amazon_listing_job SET status='cancelled', finished_at=%s, updated_at=%s WHERE id=%s",
                    (now, now, job["id"]),
                )
                connection.commit()
                return False

            bullets = parsed.get("bullets") or []
            content_hash = sample["content_hash"] or ""
            if parsed.get("title") or bullets or parsed.get("brand"):
                import hashlib

                payload = json.dumps(
                    {
                        "brand": parsed.get("brand", ""),
                        "title": parsed.get("title", ""),
                        "bullets": bullets,
                    },
                    ensure_ascii=False,
                    sort_keys=True,
                    separators=(",", ":"),
                )
                content_hash = hashlib.sha256(payload.encode("utf-8")).hexdigest()

            cursor.execute(
                """
                UPDATE erp_amazon_sample_listing
                SET brand=%s, title=%s, bullets_json=%s, status=%s,
                    error_message=%s, content_hash=%s, language_mismatch=%s,
                    capture_source='worker', captured_at=%s, updated_at=%s
                WHERE id=%s
                """,
                (
                    parsed.get("brand", ""),
                    parsed.get("title", ""),
                    json.dumps(bullets, ensure_ascii=False),
                    status,
                    error[:500],
                    content_hash,
                    1 if parsed.get("language_mismatch") else 0,
                    now,
                    now,
                    job["sample_listing_id"],
                ),
            )
            refresh_product_sample_stats(cursor, sample["product_id"], now)
        connection.commit()
        return True
    except Exception:
        connection.rollback()
        raise
    finally:
        connection.close()


def mark_sample_failure(job: dict, error: str, final: bool) -> None:
    now = datetime.now()
    connection = connect_db()
    try:
        with connection.cursor() as cursor:
            cursor.execute(
                "SELECT * FROM erp_amazon_sample_listing WHERE id=%s",
                (job["sample_listing_id"],),
            )
            sample = cursor.fetchone()
            if sample:
                cursor.execute(
                    """
                    UPDATE erp_amazon_sample_listing
                    SET status=%s, error_message=%s, updated_at=%s
                    WHERE id=%s
                    """,
                    ("failed" if final else "pending", error[:500], now, sample["id"]),
                )
                refresh_product_sample_stats(cursor, sample["product_id"], now)
        connection.commit()
    finally:
        connection.close()


def process_sample_job(job: dict) -> None:
    if not job["sample_listing_id"] or not set_sample_running(job["sample_listing_id"]):
        finish_job(job, "cancelled", error="样本已失效或已替换")
        return
    parsed = load_listing_cache(job["asin"], job["marketplace"])
    if parsed and parsed.get("status") == "not_found":
        error = parsed.get("last_error") or "商品不存在或已下架"
        mark_sample_failure(job, error, True)
        finish_job(job, "failed", error=error)
        log(f"sample job {job['id']} {job['marketplace']}/{job['asin']} -> not found (cache)")
        return
    if not parsed or not has_sample_content(parsed):
        parsed = scrape_listing(job["asin"], job["marketplace"])
        save_listing_cache(job["asin"], job["marketplace"], parsed)
        parsed["cache_hit"] = False
    title = parsed.get("title", "")
    bullets = parsed.get("bullets") or []
    brand = parsed.get("brand", "")
    if title and bullets:
        status = "success"
    elif title or bullets or brand:
        status = "partial"
    else:
        status = "failed"
    if not save_sample_result(job, parsed, status):
        return
    finish_job(
        job,
        status,
        result={
            "brand": brand,
            "title": title,
            "bullets_count": len(bullets),
            "language_mismatch": parsed.get("language_mismatch", False),
            "marketplace": job["marketplace"],
            "cache_hit": bool(parsed.get("cache_hit")),
        },
    )
    log(
        f"sample job {job['id']} {job['marketplace']}/{job['asin']} -> {status}, "
        f"title={len(title)}, bullets={len(bullets)}, cache={bool(parsed.get('cache_hit'))}"
    )


def update_own_image_status(product_id: int, status: str, error: str = "", now: datetime | None = None) -> None:
    now = now or datetime.now()
    connection = connect_db()
    try:
        with connection.cursor() as cursor:
            cursor.execute(
                """
                UPDATE erp_amazon_product
                SET image_scrape_status=%s, image_scrape_error=%s,
                    image_scraped_at=COALESCE(%s, image_scraped_at)
                WHERE id=%s
                """,
                (
                    status,
                    error[:500],
                    now if status in {"success", "failed", "partial"} else None,
                    product_id,
                ),
            )
        connection.commit()
    finally:
        connection.close()


def process_own_gallery_job(job: dict) -> None:
    connection = connect_db()
    try:
        with connection.cursor() as cursor:
            cursor.execute(
                """
                SELECT id, product_type, original_asin, original_country
                FROM erp_amazon_product WHERE id=%s
                """,
                (job["product_id"],),
            )
            product = cursor.fetchone()
    finally:
        connection.close()

    if (
        not product
        or product["product_type"] != "老品"
        or product["original_asin"] != job["asin"]
        or marketplace_for_country(product["original_country"]) != job["marketplace"]
    ):
        finish_job(job, "cancelled", error="商品ASIN或原链接国家已变化")
        return

    update_own_image_status(product["id"], "running")
    parsed = load_listing_cache(job["asin"], job["marketplace"])
    if parsed and parsed.get("status") == "not_found":
        error = parsed.get("last_error") or "商品不存在或已下架"
        update_own_image_status(product["id"], "failed", error)
        finish_job(job, "failed", error=error)
        log(f"own gallery job {job['id']} {job['marketplace']}/{job['asin']} -> not found (cache)")
        return
    cached_images = (parsed.get("images") or []) if parsed else []
    if not parsed or not parsed.get("images"):
        parsed = scrape_listing(job["asin"], job["marketplace"])
        save_listing_cache(job["asin"], job["marketplace"], parsed)
        parsed["cache_hit"] = False
    images = parsed.get("images") or cached_images
    m3u8_url = parsed.get("m3u8_url") or ""
    if not images:
        error = "原链接没有图片，且没有可复用的历史图片链接"
        update_own_image_status(product["id"], "failed", error)
        finish_job(job, "failed", error=error)
        log(
            f"own gallery job {job['id']} {job['marketplace']}/{job['asin']} "
            f"-> {error}"
        )
        return

    now = datetime.now()
    connection = connect_db()
    try:
        with connection.cursor() as cursor:
            cursor.execute(
                """
                UPDATE erp_amazon_product
                SET image_links_json=%s, image_scrape_status='success',
                    image_scrape_error='', m3u8_url=%s,
                    image_scraped_at=%s, updated_at=%s
                WHERE id=%s
                """,
                (
                    json.dumps(images, ensure_ascii=False),
                    m3u8_url,
                    now,
                    now,
                    product["id"],
                ),
            )
            sync_upload_video_switch(cursor, product["id"], now)
        connection.commit()
    except Exception:
        connection.rollback()
        raise
    finally:
        connection.close()

    finish_job(
        job,
        "success",
        result={
            "images_count": len(images),
            "m3u8_url": m3u8_url,
            "marketplace": job["marketplace"],
            "cache_hit": bool(parsed.get("cache_hit")),
        },
    )
    log(
        f"own gallery job {job['id']} {job['marketplace']}/{job['asin']} -> "
        f"{len(images)} images, cache={bool(parsed.get('cache_hit'))}"
    )


def process_job(job: dict) -> None:
    try:
        if job["job_type"] == "sample_content":
            process_sample_job(job)
        elif job["job_type"] == "own_gallery":
            process_own_gallery_job(job)
        else:
            finish_job(job, "failed", error=f"未知任务类型：{job['job_type']}")
    except ScrapeNotFound as exc:
        save_negative_listing_cache(job["asin"], job["marketplace"], str(exc))
        if job["job_type"] == "sample_content":
            mark_sample_failure(job, str(exc), True)
        elif job["job_type"] == "own_gallery":
            update_own_image_status(job["product_id"], "failed", str(exc))
        finish_job(job, "failed", error=str(exc))
        log(f"job {job['id']} not found: {exc}")
    except ScrapeNetworkError as exc:
        if job["job_type"] == "sample_content":
            mark_sample_failure(job, str(exc), False)
        elif job["job_type"] == "own_gallery":
            update_own_image_status(job["product_id"], "pending", str(exc))
        finish_job(job, "pending", error=f"网络暂不可用：{exc}", retry=True)
        log(f"job {job['id']} network retry: {exc}")
    except ScrapeBlocked as exc:
        if job["job_type"] == "sample_content":
            mark_sample_failure(job, str(exc), False)
        elif job["job_type"] == "own_gallery":
            update_own_image_status(job["product_id"], "pending", str(exc))
        try:
            retry_after = get_rate_limiter().pause_remaining()
        except RateLimiterUnavailable:
            retry_after = float(BLOCKED_COOLDOWN_SECONDS)
        finish_job(
            job,
            "pending",
            error=f"抓取熔断：{exc}",
            retry=True,
            retry_delay_seconds=max(1.0, retry_after),
        )
        log(f"job {job['id']} blocked: {exc}")
    except Exception as exc:
        traceback.print_exc()
        can_retry = int(job["attempts"]) < int(job["max_attempts"])
        if job["job_type"] == "sample_content":
            mark_sample_failure(job, str(exc), not can_retry)
        elif job["job_type"] == "own_gallery":
            update_own_image_status(
                job["product_id"],
                "pending" if can_retry else "failed",
                str(exc),
            )
        finish_job(job, "failed" if not can_retry else "pending", error=str(exc), retry=can_retry)
        log(f"job {job['id']} error: {exc} (retry={can_retry})")


def main():
    global RUNNING
    if not acquire_worker_lock():
        log("Amazon listing worker is already running; exiting")
        return
    signal.signal(signal.SIGINT, handle_signal)
    signal.signal(signal.SIGTERM, handle_signal)
    log("Amazon listing worker started")
    try:
        pause_logged_until = 0.0
        while RUNNING:
            try:
                try:
                    pause_seconds = get_rate_limiter().pause_remaining()
                except RateLimiterUnavailable as exc:
                    if time.monotonic() >= pause_logged_until:
                        log(str(exc))
                        pause_logged_until = time.monotonic() + 60
                    time.sleep(POLL_SECONDS)
                    continue
                if pause_seconds > 0:
                    if time.monotonic() >= pause_logged_until:
                        log(
                            "Amazon scrape circuit active; "
                            f"resume in about {int(pause_seconds)}s"
                        )
                        pause_logged_until = time.monotonic() + 60
                    time.sleep(min(30.0, max(1.0, pause_seconds)))
                    continue
                job = claim_job()
                if not job:
                    time.sleep(POLL_SECONDS)
                    continue
                process_job(job)
            except Exception as exc:
                traceback.print_exc()
                log(f"worker loop error: {exc}")
                time.sleep(POLL_SECONDS)
        log("Amazon listing worker stopped")
    finally:
        release_worker_lock()


if __name__ == "__main__":
    main()
