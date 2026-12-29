from __future__ import annotations

import json
from datetime import datetime, timedelta
from typing import Any, Callable

try:
    from .amazon_ai_coordinator import get_ai_task_coordinator
except ImportError:
    from amazon_ai_coordinator import get_ai_task_coordinator


ConnectionFactory = Callable[..., Any]


def create_pending_ai_listing_tasks(
    connect_db: ConnectionFactory,
    running_stale_minutes: int,
) -> int:
    now = datetime.now()
    connection = connect_db()
    created = 0
    created_task_ids: list[int] = []
    try:
        with connection.cursor() as cursor:
            cursor.execute(
                """
                UPDATE erp_amazon_listing_generation
                SET status='pending', started_at=NULL,
                    scheduled_at=%s, updated_at=%s
                WHERE status='running'
                  AND started_at < %s
                """,
                (
                    now,
                    now,
                    now - timedelta(minutes=running_stale_minutes),
                ),
            )
            cursor.execute(
                """
                SELECT p.id, p.updated_at, p.ai_listing_requested_by_id,
                       p.ai_listing_requested_by_name
                FROM erp_amazon_product p
                WHERE p.import_status='可导入'
                  AND p.ai_listing='开'
                  AND p.ai_listing_candidates_json IS NULL
                  AND p.ai_listing_selected_json IS NULL
                  AND p.sample_scrape_status IN ('success', 'partial')
                  AND (
                      EXISTS (
                          SELECT 1
                          FROM erp_amazon_sample_listing s
                          WHERE s.product_id=p.id
                            AND s.is_active=1
                            AND s.source_type='manual'
                            AND (
                                TRIM(COALESCE(s.brand, '')) <> ''
                                OR TRIM(COALESCE(s.title, '')) <> ''
                                OR (
                                    COALESCE(s.bullets_json, '') <> ''
                                    AND s.bullets_json <> '[]'
                                )
                            )
                      )
                      OR EXISTS (
                          SELECT 1
                          FROM erp_amazon_sample_listing s
                          WHERE s.product_id=p.id
                            AND s.is_active=1
                            AND s.source_type='asin'
                            AND s.status IN ('success', 'partial')
                      )
                  )
                  AND NOT EXISTS (
                      SELECT 1
                      FROM erp_amazon_listing_generation g
                      WHERE g.product_id=p.id
                        AND g.status IN ('pending', 'running')
                  )
                  AND NOT EXISTS (
                      SELECT 1
                      FROM erp_amazon_listing_generation g
                      WHERE g.product_id=p.id
                        AND g.source_updated_at >= p.updated_at
                  )
                ORDER BY p.id DESC
                """
            )
            products = cursor.fetchall()
            for product in products:
                cursor.execute(
                    """
                    INSERT IGNORE INTO erp_amazon_listing_generation
                        (product_id, status, attempts, max_attempts,
                         source_updated_at, scheduled_at, requested_by_id,
                         requested_by_name, created_at, updated_at)
                    VALUES (%s, 'pending', 0, 3, %s, %s, %s, %s, %s, %s)
                    """,
                    (
                        product["id"],
                        product["updated_at"],
                        now,
                        product["ai_listing_requested_by_id"],
                        product["ai_listing_requested_by_name"] or "",
                        now,
                        now,
                    ),
                )
                inserted = max(cursor.rowcount, 0)
                if inserted:
                    created += inserted
                    if cursor.lastrowid:
                        created_task_ids.append(int(cursor.lastrowid))
        connection.commit()
    except Exception:
        connection.rollback()
        raise
    finally:
        connection.close()

    coordinator = get_ai_task_coordinator()
    for task_id in created_task_ids:
        if not coordinator.publish_task(task_id):
            break
    return created


def claim_ai_listing_task(
    connect_db: ConnectionFactory,
    task_id: int | None = None,
):
    now = datetime.now()
    connection = connect_db()
    try:
        with connection.cursor() as cursor:
            task_filter = ""
            params: list = [now]
            if task_id is not None:
                task_filter = "AND generation.id=%s"
                params.append(int(task_id))
            cursor.execute(
                f"""
                SELECT generation.id
                FROM erp_amazon_listing_generation generation
                INNER JOIN erp_amazon_product product
                    ON product.id=generation.product_id
                WHERE generation.status='pending'
                  AND generation.scheduled_at<=%s
                  {task_filter}
                ORDER BY product.id DESC, generation.id ASC
                LIMIT 1
                FOR UPDATE SKIP LOCKED
                """,
                tuple(params),
            )
            row = cursor.fetchone()
            if not row:
                connection.rollback()
                return None
            cursor.execute(
                """
                UPDATE erp_amazon_listing_generation
                SET status='running', attempts=attempts+1,
                    started_at=%s, last_error='', updated_at=%s
                WHERE id=%s AND status='pending'
                """,
                (now, now, row["id"]),
            )
            if cursor.rowcount != 1:
                connection.rollback()
                return None
            cursor.execute(
                "SELECT * FROM erp_amazon_listing_generation WHERE id=%s",
                (row["id"],),
            )
            task = cursor.fetchone()
        connection.commit()
        return task
    finally:
        connection.close()


def publish_pending_ai_listing_tasks(
    connect_db: ConnectionFactory,
    limit: int = 500,
) -> int:
    coordinator = get_ai_task_coordinator()
    if not coordinator.enabled:
        return 0
    now = datetime.now()
    safe_limit = min(1000, max(1, int(limit)))
    connection = connect_db()
    try:
        with connection.cursor() as cursor:
            cursor.execute(
                """
                SELECT id
                FROM erp_amazon_listing_generation
                WHERE status='pending'
                  AND scheduled_at<=%s
                ORDER BY scheduled_at ASC, id ASC
                LIMIT %s
                """,
                (now, safe_limit),
            )
            task_ids = [int(row["id"]) for row in cursor.fetchall()]
    finally:
        connection.close()
    for task_id in task_ids:
        if not coordinator.publish_task(task_id):
            break
    return len(task_ids)


def claim_ai_listing_review_task(
    connect_db: ConnectionFactory,
):
    now = datetime.now()
    connection = connect_db()
    try:
        with connection.cursor() as cursor:
            cursor.execute(
                """
                UPDATE erp_amazon_listing_generation generation
                INNER JOIN erp_amazon_product product
                    ON product.id=generation.product_id
                SET generation.review_status='pending',
                    generation.review_scheduled_at=%s,
                    generation.review_started_at=NULL,
                    generation.review_error='审核 Worker 中断，已自动恢复',
                    generation.updated_at=%s,
                    product.ai_listing_review_status='pending',
                    product.ai_listing_review_updated_at=%s
                WHERE generation.review_status='running'
                  AND generation.review_started_at < %s
                """,
                (
                    now,
                    now,
                    now,
                    now - timedelta(minutes=15),
                ),
            )
            cursor.execute(
                """
                SELECT generation.id
                FROM erp_amazon_listing_generation generation
                INNER JOIN erp_amazon_product product
                    ON product.id=generation.product_id
                WHERE generation.status='success'
                  AND generation.review_status='pending'
                  AND generation.review_scheduled_at<=%s
                  AND generation.candidates_json IS NOT NULL
                ORDER BY product.id DESC, generation.id ASC
                LIMIT 1
                FOR UPDATE SKIP LOCKED
                """,
                (now,),
            )
            row = cursor.fetchone()
            if not row:
                connection.rollback()
                return None
            cursor.execute(
                """
                UPDATE erp_amazon_listing_generation
                SET review_status='running',
                    review_attempts=review_attempts+1,
                    review_started_at=%s,
                    review_finished_at=NULL,
                    review_error='',
                    updated_at=%s
                WHERE id=%s AND review_status='pending'
                """,
                (now, now, row["id"]),
            )
            if cursor.rowcount != 1:
                connection.rollback()
                return None
            cursor.execute(
                """
                SELECT generation.*, product.msku
                FROM erp_amazon_listing_generation generation
                INNER JOIN erp_amazon_product product
                    ON product.id=generation.product_id
                WHERE generation.id=%s
                """,
                (row["id"],),
            )
            task = cursor.fetchone()
            if task:
                cursor.execute(
                    """
                    UPDATE erp_amazon_product
                    SET ai_listing_review_status='running',
                        ai_listing_review_updated_at=%s
                    WHERE id=%s
                    """,
                    (now, task["product_id"]),
                )
        connection.commit()
        return task
    finally:
        connection.close()


def finish_ai_listing_review_task(
    connect_db: ConnectionFactory,
    task_id: int,
    result: dict,
) -> None:
    now = datetime.now()
    serialized = json.dumps(result, ensure_ascii=False)
    connection = connect_db()
    try:
        with connection.cursor() as cursor:
            cursor.execute(
                """
                UPDATE erp_amazon_listing_generation
                SET review_status='success',
                    review_finished_at=%s,
                    review_error='',
                    review_result_json=%s,
                    updated_at=%s
                WHERE id=%s AND review_status='running'
                """,
                (now, serialized, now, task_id),
            )
            if cursor.rowcount != 1:
                connection.rollback()
                return
            cursor.execute(
                """
                SELECT product_id
                FROM erp_amazon_listing_generation
                WHERE id=%s
                """,
                (task_id,),
            )
            task = cursor.fetchone()
            if task:
                cursor.execute(
                    """
                    UPDATE erp_amazon_product
                    SET ai_listing_review_status='success',
                        ai_listing_review_json=%s,
                        ai_listing_review_updated_at=%s
                    WHERE id=%s
                    """,
                    (serialized, now, task["product_id"]),
                )
        connection.commit()
    finally:
        connection.close()


def fail_ai_listing_review_task(
    connect_db: ConnectionFactory,
    task_id: int,
    message: str,
    *,
    allow_retry: bool = True,
) -> None:
    now = datetime.now()
    connection = connect_db()
    try:
        with connection.cursor() as cursor:
            cursor.execute(
                """
                SELECT product_id, review_attempts, review_max_attempts,
                       review_status
                FROM erp_amazon_listing_generation
                WHERE id=%s
                """,
                (task_id,),
            )
            task = cursor.fetchone()
            if not task or task["review_status"] not in {"pending", "running"}:
                connection.rollback()
                return
            attempts = int(task["review_attempts"] or 0)
            can_retry = (
                allow_retry
                and attempts < int(task["review_max_attempts"] or 3)
            )
            if can_retry:
                delay_seconds = min(300, 30 * (2 ** max(1, attempts)))
                review_status = "pending"
                cursor.execute(
                    """
                    UPDATE erp_amazon_listing_generation
                    SET review_status='pending',
                        review_scheduled_at=%s,
                        review_started_at=NULL,
                        review_error=%s,
                        updated_at=%s
                    WHERE id=%s
                    """,
                    (
                        now + timedelta(seconds=delay_seconds),
                        message[:1000],
                        now,
                        task_id,
                    ),
                )
            else:
                review_status = "failed"
                cursor.execute(
                    """
                    UPDATE erp_amazon_listing_generation
                    SET review_status='failed',
                        review_finished_at=%s,
                        review_error=%s,
                        updated_at=%s
                    WHERE id=%s
                    """,
                    (now, message[:1000], now, task_id),
                )
            cursor.execute(
                """
                UPDATE erp_amazon_product
                SET ai_listing_review_status=%s,
                    ai_listing_review_updated_at=%s
                WHERE id=%s
                """,
                (review_status, now, task["product_id"]),
            )
        connection.commit()
    finally:
        connection.close()


def finish_ai_listing_task(
    connect_db: ConnectionFactory,
    task_id: int,
    result: dict,
    candidates: list[dict],
    audit_callback=None,
) -> None:
    now = datetime.now()
    connection = connect_db()
    try:
        with connection.cursor() as cursor:
            cursor.execute(
                """
                UPDATE erp_amazon_listing_generation
                SET status='success', finished_at=%s, last_error='',
                    result_json=%s, candidates_json=%s,
                    review_status='pending', review_attempts=0,
                    review_scheduled_at=%s, review_started_at=NULL,
                    review_finished_at=NULL, review_error='',
                    review_result_json=NULL, updated_at=%s
                WHERE id=%s AND status='running'
                """,
                (
                    now,
                    json.dumps(result, ensure_ascii=False),
                    json.dumps(candidates, ensure_ascii=False),
                    now,
                    now,
                    task_id,
                ),
            )
            if cursor.rowcount != 1:
                connection.rollback()
                return
            cursor.execute(
                """
                SELECT product_id
                FROM erp_amazon_listing_generation
                WHERE id=%s
                """,
                (task_id,),
            )
            task = cursor.fetchone()
            if task:
                cursor.execute(
                    """
                    UPDATE erp_amazon_product
                    SET ai_listing_candidates_json=%s,
                        ai_listing_generated_at=%s,
                        ai_listing_review_status='pending',
                        ai_listing_review_json=NULL,
                        ai_listing_review_updated_at=%s
                    WHERE id=%s
                    """,
                    (
                        json.dumps(candidates, ensure_ascii=False),
                        now,
                        now,
                        task["product_id"],
                    ),
                )
            if audit_callback:
                audit_callback(cursor)
        connection.commit()
    finally:
        connection.close()


def fail_ai_listing_task(
    connect_db: ConnectionFactory,
    task_id: int,
    message: str,
    *,
    allow_retry: bool = True,
) -> None:
    now = datetime.now()
    connection = connect_db()
    try:
        with connection.cursor() as cursor:
            cursor.execute(
                """
                SELECT attempts, max_attempts, status
                FROM erp_amazon_listing_generation
                WHERE id=%s
                """,
                (task_id,),
            )
            task = cursor.fetchone()
            if not task:
                return
            if task["status"] not in {"pending", "running"}:
                connection.rollback()
                return
            attempts = int(task["attempts"] or 0)
            can_retry = (
                allow_retry
                and attempts < int(task["max_attempts"] or 3)
            )
            if can_retry:
                delay_seconds = min(300, 30 * (2 ** max(1, attempts)))
                cursor.execute(
                    """
                    UPDATE erp_amazon_listing_generation
                    SET status='pending', scheduled_at=%s,
                        started_at=NULL, last_error=%s, updated_at=%s
                    WHERE id=%s
                    """,
                    (
                        now + timedelta(seconds=delay_seconds),
                        message[:1000],
                        now,
                        task_id,
                    ),
                )
            else:
                cursor.execute(
                    """
                    UPDATE erp_amazon_listing_generation
                    SET status='failed', finished_at=%s,
                        last_error=%s, updated_at=%s
                    WHERE id=%s
                    """,
                    (now, message[:1000], now, task_id),
                )
        connection.commit()
    finally:
        connection.close()
