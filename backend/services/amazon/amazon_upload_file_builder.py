#!/usr/bin/env python
# -*- coding: utf-8 -*-
"""Build Amazon upload workbooks from erp_amazon_product records.

This script only prepares the local .xlsm file. It never uploads anything and
never changes upload_result or upload_time. The ShadowBot flow remains
responsible for uploading through Ziniao and writing the result back to MySQL.
"""

from __future__ import annotations

import argparse
import json
import shutil
import sys
from collections import defaultdict, deque
from copy import copy
from dataclasses import dataclass
from datetime import date, datetime, time
from decimal import Decimal
from pathlib import Path
from typing import Any, Callable, Iterable, Sequence

import pymysql
from openpyxl import load_workbook


TEMPLATE_SHEET = "Template"
HEADER_ROW = 4
FIRST_DATA_ROW = 8
IMAGE_COUNT = 9
MAX_ROWS_PER_UPLOAD_FILE = 900
LISTING_ACTION = "Create or Replace (Full Update)"

DEFAULT_ENV_FILE = Path(__file__).resolve().parents[4] / "backend" / ".env"
DEFAULT_TEMPLATE_DIR = Path(r"D:\temp")
DEFAULT_OUTPUT_DIR = Path(r"D:\temp\upload_files")

CURRENCY_BY_COUNTRY = {
    "沙特": "SAR",
    "沙特阿拉伯": "SAR",
    "sa": "SAR",
    "sau": "SAR",
    "saudi": "SAR",
    "saudi arabia": "SAR",
    "阿联酋": "AED",
    "阿拉伯联合酋长国": "AED",
    "ae": "AED",
    "are": "AED",
    "uae": "AED",
    "united arab emirates": "AED",
}

FULFILLMENT_BY_CURRENCY = {
    "SAR": "Fulfillment by Amazon (EU)",
    "AED": "AMAZON_AE2SA_RAFN",
}


@dataclass
class ProductRow:
    raw: dict[str, Any]
    listing: dict[str, Any] | None
    title: str
    bullets: list[str]
    keywords: list[str]
    images: list[str]
    currency: str
    price: float | None


def text(value: Any) -> str:
    if value is None:
        return ""
    if isinstance(value, str):
        return value.strip()
    if isinstance(value, (datetime, date, time)):
        return value.isoformat(sep=" ")
    return str(value).strip()


def write_cell_value(ws: Any, row: int, column: int, value: Any) -> None:
    """Write user-controlled strings without allowing formula execution."""

    cell = ws.cell(row, column, value)
    if isinstance(value, str):
        cell.data_type = "s"


def parse_json_value(value: Any, fallback: Any) -> Any:
    if value is None or value == "":
        return fallback
    if isinstance(value, (list, dict)):
        return value
    if isinstance(value, (bytes, bytearray)):
        value = value.decode("utf-8", errors="replace")
    if isinstance(value, str):
        try:
            return json.loads(value)
        except (TypeError, ValueError):
            return fallback
    return fallback


def read_env_file(path: Path) -> dict[str, str]:
    if not path.is_file():
        raise FileNotFoundError(f"数据库配置文件不存在: {path}")
    config: dict[str, str] = {}
    for raw_line in path.read_text(encoding="utf-8-sig").splitlines():
        line = raw_line.strip()
        if not line or line.startswith("#") or "=" not in line:
            continue
        key, value = line.split("=", 1)
        key = key.strip()
        if key.startswith("export "):
            key = key[7:].strip()
        config[key] = value.strip().strip('"').strip("'")
    return config


def connect_database(env_file: Path) -> pymysql.connections.Connection:
    config = read_env_file(env_file)
    required = ("DB_HOST", "DB_PORT", "DB_USER", "DB_PASSWORD", "DB_NAME")
    missing = [key for key in required if key not in config]
    if missing:
        raise ValueError("数据库配置缺少字段: " + ", ".join(missing))
    return pymysql.connect(
        host=config["DB_HOST"],
        port=int(config["DB_PORT"]),
        user=config["DB_USER"],
        password=config["DB_PASSWORD"],
        database=config["DB_NAME"],
        charset="utf8mb4",
        cursorclass=pymysql.cursors.DictCursor,
        connect_timeout=15,
        read_timeout=60,
        write_timeout=60,
    )


def normalize_country(value: Any) -> str:
    country = text(value).casefold()
    return CURRENCY_BY_COUNTRY.get(country, "")


def normalize_listing_points(value: Any) -> list[str]:
    if not isinstance(value, list):
        return []
    points: list[str] = []
    for item in value:
        if isinstance(item, str):
            point = text(item)
        elif isinstance(item, dict):
            point = text(
                item.get("text")
                or item.get("content")
                or item.get("value")
                or item.get("point")
            )
        else:
            point = text(item)
        points.append(point)
    return points


def manual_listing(sample_data: Any) -> dict[str, Any] | None:
    samples = sample_data if isinstance(sample_data, list) else []
    for sample in samples:
        if not isinstance(sample, dict) or sample.get("source_type") != "manual":
            continue
        has_content = bool(
            text(sample.get("brand"))
            or text(sample.get("title"))
            or normalize_listing_points(sample.get("points"))
        )
        if has_content:
            return sample
    return None


def upload_listing(product: dict[str, Any]) -> dict[str, Any] | None:
    unified = parse_json_value(product.get("upload_listing_json"), None)
    if isinstance(unified, dict):
        return unified
    imported = parse_json_value(product.get("manual_listing_json"), None)
    if isinstance(imported, dict):
        return imported
    sample_data = parse_json_value(product.get("sample_data_json"), [])
    manual = manual_listing(sample_data)
    if manual:
        return manual
    selected = parse_json_value(product.get("ai_listing_selected_json"), None)
    return selected if isinstance(selected, dict) else None


def listing_bullets(listing: dict[str, Any] | None) -> list[str]:
    if not listing:
        return []
    if isinstance(listing.get("points"), list):
        return normalize_listing_points(listing["points"])
    if isinstance(listing.get("bullets"), list):
        return [text(item) for item in listing["bullets"]]
    return []


def listing_keywords(listing: dict[str, Any] | None) -> list[str]:
    if not listing:
        return []
    raw = listing.get("keywords")
    if isinstance(raw, list):
        return [text(item) for item in raw if text(item)]
    if isinstance(raw, str):
        result: list[str] = []
        for part in raw.replace("\r", "\n").replace("，", "\n").replace(",", "\n").split(
            "\n"
        ):
            result.extend(text(piece) for piece in part.split("、") if text(piece))
        return result
    return []


def parse_images(value: Any) -> list[str]:
    images = parse_json_value(value, [])
    if not isinstance(images, list):
        return []
    return [text(item) for item in images]


def parse_price(value: Any) -> float | None:
    if value is None or value == "":
        return None
    try:
        number = Decimal(str(value))
    except (ArithmeticError, ValueError):
        return None
    if not number.is_finite():
        return None
    return float(number.quantize(Decimal("0.01")))


def parse_number(value: Any) -> float | None:
    if value is None or value == "":
        return None
    try:
        return float(Decimal(str(value)))
    except (ArithmeticError, ValueError):
        return None


def product_from_db_row(row: dict[str, Any]) -> ProductRow:
    listing = upload_listing(row)
    return ProductRow(
        raw=row,
        listing=listing,
        title=text(listing.get("title")) if listing else "",
        bullets=listing_bullets(listing),
        keywords=listing_keywords(listing),
        images=parse_images(row.get("image_links_json")),
        currency=normalize_country(row.get("country")),
        price=parse_price(row.get("price")),
    )


def eligibility_errors(product: ProductRow) -> list[str]:
    reasons: list[str] = []
    listing = product.listing
    missing_listing: list[str] = []

    if not listing:
        missing_listing.append("Listing 数据")
    else:
        if not product.title:
            missing_listing.append("标题")
        for index in range(5):
            if index >= len(product.bullets) or not product.bullets[index]:
                missing_listing.append(f"五点{index + 1}")
        if not product.keywords:
            missing_listing.append("ST 词")

    if missing_listing:
        if missing_listing[0] == "Listing 数据":
            other_fields = [item for item in missing_listing if item != "Listing 数据"]
            if other_fields:
                reasons.append(
                    "没有 Listing 数据（另缺少" + "、".join(other_fields) + "）"
                )
            else:
                reasons.append("没有 Listing 数据")
        else:
            reasons.append("Listing 数据不完整（缺少" + "、".join(missing_listing) + "）")

    missing_images = [
        str(index + 1)
        for index in range(IMAGE_COUNT)
        if index >= len(product.images) or not product.images[index]
    ]
    if len(missing_images) == IMAGE_COUNT:
        reasons.append("没有图片链接")
    elif missing_images:
        reasons.append("图片链接不完整（缺少第" + "、".join(missing_images) + "张）")

    raw = product.raw
    required_fields = (
        (raw.get("date_time"), "日期时间"),
        (raw.get("msku"), "MSKU"),
        (raw.get("owner_name"), "归属人"),
        (raw.get("store"), "店铺"),
        (raw.get("category_node"), "类目节点"),
        (product.currency, "货币"),
        (product.price, "售价"),
        (raw.get("brand"), "品牌"),
        (raw.get("length_cm"), "长(cm)"),
        (raw.get("width_cm"), "宽(cm)"),
        (raw.get("height_cm"), "高(cm)"),
        (raw.get("weight_g"), "重量(g)"),
    )
    missing_fields = [label for value, label in required_fields if not text(value)]
    if missing_fields:
        reasons.append("基础字段不完整（缺少" + "、".join(missing_fields) + "）")
    return reasons


def detail_html(bullets: Sequence[str]) -> str:
    return "<p><br></p>".join(f"<p>{text(bullet)}</p>" for bullet in bullets[:5])


def ensure_xlsm_path(path: Path) -> None:
    if path.suffix.casefold() != ".xlsm":
        raise ValueError(f"上传文件必须保留 .xlsm 扩展名: {path}")


def build_output_path(
    shop: str, output_dir: Path | None, output_file: Path | None
) -> Path:
    if output_file:
        ensure_xlsm_path(output_file)
        return output_file
    directory = output_dir or DEFAULT_OUTPUT_DIR
    directory.mkdir(parents=True, exist_ok=True)
    timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
    candidate = directory / f"{shop}_{timestamp}.xlsm"
    counter = 1
    while candidate.exists():
        counter += 1
        candidate = directory / f"{shop}_{timestamp}_{counter}.xlsm"
    return candidate


def header_indexes(ws: Any) -> dict[str, deque[int]]:
    indexes: dict[str, deque[int]] = defaultdict(deque)
    for column in range(1, ws.max_column + 1):
        header = text(ws.cell(HEADER_ROW, column).value)
        if header:
            indexes[header].append(column)
    return indexes


def take_column(indexes: dict[str, deque[int]], header: str) -> int:
    queue = indexes.get(header)
    if not queue:
        raise ValueError(f"上传模板缺少列: {header}")
    return queue.popleft()


def take_one_of(
    indexes: dict[str, deque[int]], predicate: Callable[[str], bool], label: str
) -> int:
    for header, columns in indexes.items():
        if columns and predicate(header):
            return columns.popleft()
    raise ValueError(f"上传模板缺少列: {label}")


def resolve_columns(ws: Any, currency: str) -> dict[str, Any]:
    indexes = header_indexes(ws)
    columns: dict[str, int] = {}
    for header in (
        "SKU",
        "Product Type",
        "Listing Action",
        "Item Name",
        "Brand Name",
        "Product Id Type",
        "Recommended Browse Nodes",
        "Model Number",
        "Manufacturer",
        "Main Image URL",
        "Product Description",
        "Generic Keyword",
        "Number of Items",
        "Color",
        "Part Number",
        "Power Plug",
        "Item Condition",
        "List Price Currency",
        "List Price with Tax",
        "Maximum Order Quantity",
        "Item Package Length",
        "Package Length Unit",
        "Item Package Width",
        "Package Width Unit",
        "Item Package Height",
        "Package Height Unit",
        "Package Weight",
        "Package Weight Unit",
        "Number of Boxes",
        "Country of Origin",
        "Are batteries required?",
        "Dangerous Goods Regulations",
    ):
        columns[header] = take_column(indexes, header)

    columns["Other Image URL"] = [take_column(indexes, "Other Image URL") for _ in range(IMAGE_COUNT - 1)]
    columns["Bullet Point"] = [take_column(indexes, "Bullet Point") for _ in range(5)]
    country_suffix = {"SAR": "(SA)", "AED": "(AE)"}[currency]
    columns["Fulfillment Channel Code"] = take_one_of(
        indexes,
        lambda header: header.startswith("Fulfillment Channel Code (")
        and header.endswith(country_suffix),
        f"Fulfillment Channel Code {country_suffix}",
    )
    columns["Your Price"] = take_one_of(
        indexes,
        lambda header: header.startswith("Your Price ")
        and header.split(" ", 3)[2].upper() == currency,
        f"Your Price {currency}",
    )
    return columns


def clear_data_rows(ws: Any) -> None:
    if ws.max_row < FIRST_DATA_ROW:
        return
    for row in ws.iter_rows(
        min_row=FIRST_DATA_ROW,
        max_row=ws.max_row,
        min_col=1,
        max_col=ws.max_column,
    ):
        for cell in row:
            if cell.value is not None:
                cell.value = None


def copy_template_row_style(ws: Any, target_row: int, max_column: int) -> None:
    if target_row == FIRST_DATA_ROW:
        return
    source_height = ws.row_dimensions[FIRST_DATA_ROW].height
    if source_height is not None:
        ws.row_dimensions[target_row].height = source_height
    for column in range(1, max_column + 1):
        source = ws.cell(FIRST_DATA_ROW, column)
        target = ws.cell(target_row, column)
        if source.has_style:
            target._style = copy(source._style)


def write_product(
    ws: Any,
    excel_row: int,
    columns: dict[str, Any],
    product: ProductRow,
) -> None:
    raw = product.raw
    currency = product.currency
    price = product.price
    fulfillment = FULFILLMENT_BY_CURRENCY[currency]
    images = product.images
    bullets = product.bullets

    values: dict[str, Any] = {
        "SKU": text(raw.get("msku")),
        "Product Type": "HOME",
        "Listing Action": LISTING_ACTION,
        "Item Name": product.title,
        "Brand Name": text(raw.get("brand")),
        "Product Id Type": "GTIN Exempt",
        "Recommended Browse Nodes": text(raw.get("category_node")),
        "Model Number": text(raw.get("msku")),
        "Manufacturer": text(raw.get("brand")),
        "Main Image URL": images[0],
        "Product Description": detail_html(bullets),
        "Generic Keyword": "、".join(product.keywords),
        "Number of Items": 1,
        "Color": "Multicolor",
        "Part Number": text(raw.get("msku")),
        "Power Plug": "No Plug",
        "Item Condition": "New",
        "List Price Currency": currency,
        "List Price with Tax": price,
        "Maximum Order Quantity": 20,
        "Fulfillment Channel Code": fulfillment,
        "Your Price": price,
        "Item Package Length": parse_number(raw.get("length_cm")),
        "Package Length Unit": "Centimeters",
        "Item Package Width": parse_number(raw.get("width_cm")),
        "Package Width Unit": "Centimeters",
        "Item Package Height": parse_number(raw.get("height_cm")),
        "Package Height Unit": "Centimeters",
        "Package Weight": parse_number(raw.get("weight_g")),
        "Package Weight Unit": "Grams",
        "Number of Boxes": 1,
        "Country of Origin": "China",
        "Are batteries required?": "No",
        "Dangerous Goods Regulations": "Not Applicable",
    }
    for header, value in values.items():
        write_cell_value(ws, excel_row, columns[header], value)

    for index, column in enumerate(columns["Bullet Point"]):
        write_cell_value(ws, excel_row, column, bullets[index])
    for column, image in zip(columns["Other Image URL"], images[1:IMAGE_COUNT]):
        write_cell_value(ws, excel_row, column, image)


def fetch_products(
    connection: pymysql.connections.Connection,
    shop: str,
    product_ids: Sequence[int],
    include_uploaded: bool,
) -> list[dict[str, Any]]:
    select_columns = (
        "id,date_time,msku,owner_name,store,country,product_type,brand,"
        "category_node,price,length_cm,width_cm,height_cm,weight_g,"
        "image_links_json,manual_image_links_json,manual_upload_store,"
        "manual_listing,manual_listing_json,upload_listing_json,"
        "sample_data_json,"
        "ai_listing_selected_json,import_status,upload_store,"
        "upload_result,upload_time"
    )
    where = [
        "store=%s",
        "import_status=%s",
        "upload_store=%s",
    ]
    params: list[Any] = [shop, "可导入", "开"]
    if not include_uploaded:
        where.append("(upload_result IS NULL OR upload_result='' OR upload_result=%s)")
        params.append("未上传")
    if product_ids:
        where.append("id IN (" + ",".join(["%s"] * len(product_ids)) + ")")
        params.extend(product_ids)
    sql = (
        f"SELECT {select_columns} FROM erp_amazon_product "
        "WHERE " + " AND ".join(where) + " ORDER BY id"
    )
    with connection.cursor() as cursor:
        cursor.execute(sql, params)
        return list(cursor.fetchall())


def write_template(
    template_path: Path,
    output_path: Path,
    products: Sequence[ProductRow],
    currency: str,
) -> None:
    if len(products) > MAX_ROWS_PER_UPLOAD_FILE:
        raise ValueError(
            f"单个上传文件最多写入 {MAX_ROWS_PER_UPLOAD_FILE} 条数据，当前 {len(products)} 条"
        )
    output_path.parent.mkdir(parents=True, exist_ok=True)
    if template_path.resolve() == output_path.resolve():
        raise ValueError("输出文件不能覆盖模板文件")
    shutil.copy2(template_path, output_path)

    workbook = load_workbook(output_path, keep_vba=True, data_only=False)
    try:
        if TEMPLATE_SHEET not in workbook.sheetnames:
            raise ValueError(f"上传模板缺少工作表: {TEMPLATE_SHEET}")
        worksheet = workbook[TEMPLATE_SHEET]
        columns = resolve_columns(worksheet, currency)
        clear_data_rows(worksheet)
        for offset, product in enumerate(products):
            excel_row = FIRST_DATA_ROW + offset
            copy_template_row_style(worksheet, excel_row, worksheet.max_column)
            write_product(worksheet, excel_row, columns, product)
        worksheet.freeze_panes = "A8"
        workbook.save(output_path)
    finally:
        workbook.close()


def build_result(
    *,
    success: bool,
    shop: str,
    compile_file_path: Path | None = None,
    output_rows: Sequence[dict[str, Any]] = (),
    skipped: Sequence[dict[str, Any]] = (),
    error: str = "",
    dry_run: bool = False,
) -> dict[str, Any]:
    output_list = [dict(item) for item in output_rows]
    return {
        "success": success,
        "error": error,
        "shop": shop,
        "compile_file_path": str(compile_file_path) if compile_file_path else "",
        "written_count": len(output_list),
        "skipped_count": len(skipped),
        "output_list": output_list,
        "skipped": [dict(item) for item in skipped],
        "dry_run": dry_run,
    }


def build_upload_file(
    *,
    shop: str,
    env_file: Path = DEFAULT_ENV_FILE,
    template_dir: Path = DEFAULT_TEMPLATE_DIR,
    output_dir: Path | None = None,
    output_file: Path | None = None,
    product_ids: Sequence[int] = (),
    limit: int | None = None,
    include_uploaded: bool = False,
    dry_run: bool = False,
) -> dict[str, Any]:
    shop = text(shop)
    if not shop:
        return build_result(success=False, shop=shop, error="店铺名称不能为空")

    template_path = template_dir / f"{shop}.xlsm"
    if not template_path.is_file():
        return build_result(
            success=False,
            shop=shop,
            error=f"找不到店铺上传模板: {template_path}",
        )

    connection: pymysql.connections.Connection | None = None
    try:
        connection = connect_database(env_file)
        rows = fetch_products(connection, shop, product_ids, include_uploaded)
    except Exception as exc:
        return build_result(
            success=False,
            shop=shop,
            error=f"读取数据库失败: {type(exc).__name__}: {exc}",
        )
    finally:
        if connection is not None:
            connection.close()

    if limit is not None:
        rows = rows[: max(limit, 0)]
    if not rows:
        return build_result(
            success=False,
            shop=shop,
            error=f"店铺 {shop} 没有待上传数据",
        )

    products: list[ProductRow] = []
    skipped: list[dict[str, Any]] = []
    currency = ""
    for raw in rows:
        product = product_from_db_row(raw)
        reasons = eligibility_errors(product)
        if not currency and product.currency:
            currency = product.currency
        if product.currency and currency and product.currency != currency:
            reasons.append(
                f"同一上传文件只能包含一种货币（当前 {product.currency}，文件 {currency}）"
            )
        if reasons:
            skipped.append(
                {
                    "id": raw.get("id"),
                    "msku": text(raw.get("msku")),
                    "store": text(raw.get("store")),
                    "reasons": reasons,
                }
            )
            continue
        products.append(product)

    if not products:
        return build_result(
            success=False,
            shop=shop,
            skipped=skipped,
            error="查询到数据，但没有符合上传条件的数据",
            dry_run=dry_run,
        )
    if not currency:
        return build_result(
            success=False,
            shop=shop,
            skipped=skipped,
            error="无法根据国家确定货币（仅支持沙特 SAR、阿联酋 AED）",
            dry_run=dry_run,
        )

    output_rows = [
        {
            "id": product.raw.get("id"),
            "msku": text(product.raw.get("msku")),
            "owner_name": text(product.raw.get("owner_name")),
            "store": text(product.raw.get("store")),
            "excel_row": FIRST_DATA_ROW + index,
        }
        for index, product in enumerate(products)
    ]

    if dry_run:
        return build_result(
            success=True,
            shop=shop,
            output_rows=output_rows,
            skipped=skipped,
            dry_run=True,
        )

    try:
        if output_file is None:
            output_path = build_output_path(shop, output_dir, None)
        else:
            output_path = build_output_path(shop, output_dir, output_file)
        write_template(template_path, output_path, products, currency)
    except Exception as exc:
        return build_result(
            success=False,
            shop=shop,
            skipped=skipped,
            error=f"生成上传文件失败: {type(exc).__name__}: {exc}",
        )

    return build_result(
        success=True,
        shop=shop,
        compile_file_path=output_path,
        output_rows=output_rows,
        skipped=skipped,
    )


def write_result_file(path: Path, result: dict[str, Any]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    temporary = path.with_suffix(path.suffix + ".tmp")
    temporary.write_text(
        json.dumps(result, ensure_ascii=False, indent=2, default=str),
        encoding="utf-8",
    )
    temporary.replace(path)


def parse_product_ids(values: Iterable[str] | None) -> list[int]:
    result: list[int] = []
    for value in values or ():
        for part in value.replace("，", ",").split(","):
            part = part.strip()
            if not part:
                continue
            result.append(int(part))
    return result


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        description="从 erp_amazon_product 生成亚马逊上传用 .xlsm 文件"
    )
    parser.add_argument("--shop", required=True, help="店铺名，对应模板 D:\\temp\\{shop}.xlsm")
    parser.add_argument("--env-file", type=Path, default=DEFAULT_ENV_FILE)
    parser.add_argument("--template-dir", type=Path, default=DEFAULT_TEMPLATE_DIR)
    parser.add_argument("--output-dir", type=Path, default=None)
    parser.add_argument("--output-file", type=Path, default=None)
    parser.add_argument("--product-ids", nargs="*", default=None, help="只生成指定 id，逗号或空格分隔")
    parser.add_argument("--limit", type=int, default=None)
    parser.add_argument("--include-uploaded", action="store_true")
    parser.add_argument("--dry-run", action="store_true")
    parser.add_argument("--json", action="store_true", help="仅向标准输出写结果 JSON")
    parser.add_argument("--result-file", type=Path, default=None)
    return parser


def main(argv: Sequence[str] | None = None) -> int:
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8")
    if hasattr(sys.stderr, "reconfigure"):
        sys.stderr.reconfigure(encoding="utf-8")
    args = build_parser().parse_args(argv)
    try:
        ids = parse_product_ids(args.product_ids)
    except ValueError as exc:
        result = build_result(success=False, shop=args.shop, error=f"商品 id 无效: {exc}")
    else:
        result = build_upload_file(
            shop=args.shop,
            env_file=args.env_file,
            template_dir=args.template_dir,
            output_dir=args.output_dir,
            output_file=args.output_file,
            product_ids=ids,
            limit=args.limit,
            include_uploaded=args.include_uploaded,
            dry_run=args.dry_run,
        )

    if args.result_file:
        write_result_file(args.result_file, result)
    if args.json:
        print(json.dumps(result, ensure_ascii=False, indent=2, default=str))
    else:
        if result["success"]:
            action = "校验通过" if result["dry_run"] else "已生成"
            print(
                f"{action}: {result.get('compile_file_path') or ''} "
                f"({result['written_count']} 条, 跳过 {result['skipped_count']} 条)"
            )
        else:
            print(f"失败: {result['error']}", file=sys.stderr)
        for item in result["skipped"]:
            print(
                f"跳过 {item.get('msku') or item.get('id')}: "
                + "；".join(item.get("reasons") or []),
                file=sys.stderr,
            )
    return 0 if result["success"] else 2


if __name__ == "__main__":
    raise SystemExit(main())
