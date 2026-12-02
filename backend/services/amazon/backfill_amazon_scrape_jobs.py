from __future__ import annotations

import argparse
import json
import sys
from datetime import datetime

from amazon_import_service import (
    SAMPLE_ASIN_SLOTS,
    connect_db,
    is_valid_asin,
    normalize_cell,
    sync_product_scrape_jobs,
    verify_online_schema,
)


def load_json(value, default):
    try:
        return json.loads(value) if value else default
    except (TypeError, ValueError):
        return default


def build_sync_row(row: dict) -> dict:
    raw_data = load_json(row.get("raw_data_json"), {})
    sample_slots = []
    for sample_index, _column, marketplace in SAMPLE_ASIN_SLOTS:
        asin = normalize_cell(raw_data.get(f"样本ASIN{sample_index}", "")).upper()
        if not is_valid_asin(asin):
            continue
        sample_slots.append(
            {
                "sample_index": sample_index,
                "asin": asin,
                "marketplace": marketplace,
            }
        )

    result = dict(row)
    result["sample_asin_slots"] = sample_slots
    result["image_links"] = load_json(row.get("image_links_json"), [])
    return result


def main() -> int:
    parser = argparse.ArgumentParser(
        description="根据历史导入的原始数据重建亚马逊样本记录和抓取任务。"
    )
    parser.add_argument(
        "--dry-run",
        action="store_true",
        help="只输出将要处理的商品，不写入数据库。",
    )
    args = parser.parse_args()

    if not args.dry_run:
        verify_online_schema()

    connection = connect_db()
    now = datetime.now()
    total_jobs = 0
    totals = {"products": 0, "sample_slots": 0, "jobs_created": 0}
    try:
        with connection.cursor() as cursor:
            cursor.execute("SELECT * FROM erp_amazon_product ORDER BY id")
            products = cursor.fetchall()
            for product in products:
                if product["sample_source"] == "直接提供样本数据":
                    print(
                        json.dumps(
                            {
                                "product_id": product["id"],
                                "msku": product["msku"],
                                "skipped": "manual sample data",
                            },
                            ensure_ascii=False,
                        ),
                        flush=True,
                    )
                    continue
                sync_row = build_sync_row(product)
                slots = sync_row["sample_asin_slots"]
                if args.dry_run:
                    item = {
                        "product_id": product["id"],
                        "msku": product["msku"],
                        "sample_slots": slots,
                        "own_gallery": bool(
                            product["product_type"] == "老品"
                            and is_valid_asin(product["original_asin"])
                            and product["original_country"]
                        ),
                    }
                else:
                    result = sync_product_scrape_jobs(
                        cursor, product["id"], sync_row, product, now
                    )
                    item = {
                        "product_id": product["id"],
                        "msku": product["msku"],
                        "jobs_created": result["jobs_created"],
                    }
                    total_jobs += result["jobs_created"]
                print(json.dumps(item, ensure_ascii=False, default=str), flush=True)
                totals["products"] += 1
                totals["sample_slots"] += len(slots)
            if not args.dry_run:
                connection.commit()
            else:
                connection.rollback()
    except Exception:
        connection.rollback()
        raise
    finally:
        connection.close()

    totals["jobs_created"] = total_jobs
    print(json.dumps({"summary": totals}, ensure_ascii=False), flush=True)
    return 0


if __name__ == "__main__":
    sys.exit(main())

