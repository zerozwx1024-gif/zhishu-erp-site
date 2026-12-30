import json
from datetime import datetime
from io import BytesIO
from pathlib import Path

from django.test import SimpleTestCase
from openpyxl import load_workbook
from openpyxl.cell.rich_text import CellRichText
from openpyxl.utils import column_index_from_string

from services.amazon import amazon_import_service as import_service
from services.amazon import build_import_template as template_builder


class ImportTemplateTests(SimpleTestCase):
    template_path = (
        Path(__file__).resolve().parents[1]
        / "services"
        / "amazon"
        / "private"
        / "zhishu_erp_amazon_full_automation_import_template.xlsm"
    )

    def test_template_columns_match_parser_and_deleted_fields_are_absent(self):
        workbook = load_workbook(self.template_path, keep_vba=True)
        sheet = workbook["填写数据"]
        headers = [
            sheet.cell(row=4, column=index).value
            for index in range(1, 70)
        ]

        for letter, _field, parser_header in import_service.DATA_COLUMNS:
            self.assertTrue(
                str(sheet[f"{letter}4"].value).startswith(parser_header)
            )
        self.assertEqual(sheet["A4"].value, "导入状态")
        self.assertEqual(sheet["B4"].value, "修改意见")
        self.assertEqual(sheet["C4"].value, "MSKU *")
        self.assertEqual(sheet["D4"].value, "归属人 *")
        self.assertEqual(sheet["G4"].value, "店铺 *")
        self.assertEqual(sheet["I4"].value, "新/老品 *")
        self.assertEqual(sheet["T4"].value, "样本来源")
        self.assertEqual(sheet["BQ4"].value, "ASIN")
        self.assertTrue(str(sheet["Q4"].value).startswith("SD-转化量-内容-asin品类"))
        self.assertTrue(str(sheet["R4"].value).startswith("SD-转化量-受众"))
        self.assertTrue(str(sheet["S4"].value).startswith("SB-视频"))
        self.assertTrue(str(sheet["A3"].value).startswith("辅助编写"))
        self.assertTrue(str(sheet["C3"].value).startswith("商品基础必填数据"))
        self.assertTrue(
            str(sheet["BQ3"].value).startswith("发补货测试完成数据")
        )
        self.assertEqual(
            sheet["A2"].value,
            "先填写C-I商品基础必填数据，再填写J-S流程开关；"
            "黑色单元格表示当前禁用；红色边框表示需要修正。",
        )
        self.assertEqual(
            sheet["BQ3"].value,
            "发补货测试完成数据\n填写测试完成后的ASIN，广告和视频流程使用。",
        )
        self.assertNotIn("站点 *", [str(value) for value in headers])
        self.assertNotIn("FNSKU", [str(value) for value in headers])
        self.assertNotIn("仓储类型", [str(value) for value in headers])
        self.assertIn("import_status", import_service.PRODUCT_FIELDS)
        self.assertNotIn("correction", import_service.PRODUCT_FIELDS)
        self.assertNotIn("_correction", import_service.PRODUCT_FIELDS)
        for deleted_header in [
            "是否手动上传listing数据 *",
            "是否手动上传到店铺 *",
            "是否已进行发补货测试 *",
            "图片链接1(手动上传)",
            "图片链接9(手动上传)",
        ]:
            self.assertNotIn(deleted_header, headers)
        self.assertEqual(
            len(import_service.PRODUCT_FIELDS),
            len(set(import_service.PRODUCT_FIELDS)),
        )
        for legacy_field in (
            "manual_listing",
            "manual_upload_store",
            "restock_tested",
        ):
            self.assertNotIn(legacy_field, import_service.PRODUCT_FIELDS)

    def test_template_contains_dynamic_disabled_validations(self):
        workbook = load_workbook(
            self.template_path,
            keep_vba=True,
            rich_text=True,
        )
        sheet = workbook["填写数据"]
        validation_formulas = {
            validation.formula1
            for validation in sheet.data_validations.dataValidation
        }

        self.assertEqual(sheet.freeze_panes, "C5")
        self.assertEqual(sheet["A1"].fill.fgColor.rgb, "FF173B57")
        self.assertEqual(sheet["A2"].fill.fgColor.rgb, "FFDDEBF7")
        self.assertEqual(sheet["C4"].fill.fgColor.rgb, "FF5C3A64")
        self.assertEqual(sheet.row_dimensions[1].height, 44)
        self.assertEqual(sheet.row_dimensions[2].height, 30)
        self.assertEqual(sheet.row_dimensions[3].height, 60)
        self.assertEqual(sheet.row_dimensions[4].height, 54)
        expected_widths = {
            "A": 20,
            "B": 20,
            "T": 32,
            "BQ": 26,
            "CA": 22,
            "CG": 22,
        }
        for column, width in expected_widths.items():
            self.assertEqual(sheet.column_dimensions[column].width, width)
        self.assertTrue(
            all(
                dimension.width is None or dimension.width <= 32
                for dimension in sheet.column_dimensions.values()
            )
        )
        group_fills = {
            sheet[cell].fill.fgColor.rgb
            for cell in ["A3", "C3", "J3", "T3", "U3", "X3", "AD3"]
        }
        self.assertGreaterEqual(len(group_fills), 7)
        for color in group_fills:
            components = [int(color[index : index + 2], 16) for index in (2, 4, 6)]
            self.assertLessEqual(max(components), 170)
            self.assertLessEqual(min(components), 110)
        self.assertIn('S5=""', validation_formulas)
        self.assertTrue(
            any(
                'INDIRECT(IF($J5="开"' in formula
                for formula in validation_formulas
            )
        )
        self.assertTrue(
            any(
                all(
                    f'${column}5="开"' in validation.formula1
                    for column in ("N", "O", "P", "Q", "R")
                )
                for validation in sheet.data_validations.dataValidation
                if "U5:U1004" in str(validation.sqref)
            )
        )
        english_validation = next(
            validation
            for validation in sheet.data_validations.dataValidation
            if "V5:V1004" in str(validation.sqref)
        )
        self.assertIn('$J5="开"', english_validation.formula1)
        self.assertIn('$K5="开"', english_validation.formula1)
        self.assertIn("上传店铺", str(sheet["U3"].value))
        guide = workbook["说明"]
        upload_note = next(
            guide[f"C{row}"].value
            for row in range(4, guide.max_row + 1)
            if guide[f"B{row}"].value == "上传店铺=开"
        )
        self.assertIn("英文核心关键词", str(upload_note))
        black_rules = [
            rule
            for rules in sheet.conditional_formatting._cf_rules.values()
            for rule in rules
            if (
                rule.dxf
                and rule.dxf.fill
                and rule.dxf.fill.fgColor.rgb == "FF202124"
                and rule.dxf.fill.bgColor.rgb == "FF202124"
            )
        ]
        self.assertGreaterEqual(len(black_rules), 10)
        self.assertTrue(any(rule.stopIfTrue for rule in black_rules))
        self.assertTrue(
            all(
                isinstance(rule.priority, int) and rule.priority >= 1
                for rule in black_rules
            )
        )
        red_font_rules = [
            rule
            for rules in sheet.conditional_formatting._cf_rules.values()
            for rule in rules
            if (
                rule.dxf
                and rule.dxf.font
                and rule.dxf.font.color
                and rule.dxf.font.color.rgb == "FFFF0000"
            )
        ]
        self.assertGreater(len(red_font_rules), 0)
        pink_rules = [
            rule
            for rules in sheet.conditional_formatting._cf_rules.values()
            for rule in rules
            if rule.dxf and rule.dxf.fill and rule.dxf.fill.fgColor.rgb == "FFFDE2E2"
        ]
        self.assertEqual(pink_rules, [])

        self.assertIsInstance(sheet["C4"].value, CellRichText)
        red_stars = [
            block
            for block in sheet["C4"].value
            if hasattr(block, "font")
            and block.font.color
            and block.font.color.rgb == "FFFF0000"
            and str(block) == " *"
        ]
        self.assertEqual(len(red_stars), 1)
        self.assertIn(
            "LEN(TRIM($C5&$D5&$E5&$F5&$G5&$H5&$I5))>0",
            sheet["A5"].value,
        )
        self.assertIn(
            "LEN(TRIM($C9&$D9&$E9&$F9&$G9&$H9&$I9))>0",
            sheet["A9"].value,
        )
        self.assertIn("U列 中文核心关键词", sheet["CD5"].value)
        self.assertEqual(sheet["B5"].value, "=$CG5")
        self.assertNotIn("第20列", sheet["CD5"].value)
        self.assertNotIn(
            "(第",
            "".join(str(sheet[f"{column}5"].value) for column in [
                "CA", "CB", "CC", "CD", "CE", "CF", "CG"
            ]),
        )
        for column in ["CA", "CB", "CC", "CD", "CE", "CF", "CG"]:
            self.assertEqual(sheet[f"{column}5"].font.name, "Arial")
            self.assertEqual(sheet[f"{column}5"].font.sz, 9)
            self.assertTrue(sheet.column_dimensions[column].hidden)
        for column in ["A", "B", "E", "F", "H", "CA", "CB", "CC", "CD", "CE", "CF", "CG"]:
            self.assertEqual(
                sheet[f"{column}5"].fill.fgColor.rgb,
                "FFF3F4F6",
            )
            self.assertTrue(sheet[f"{column}5"].protection.locked)
        self.assertFalse(sheet.protection.sheet)
        duplicate_sample_asin_rules = [
            rule
            for rules in sheet.conditional_formatting._cf_rules.values()
            for rule in rules
            if rule.formula
            and "COUNTIF($AR5:$AX5" in str(rule.formula[0])
        ]
        self.assertEqual(duplicate_sample_asin_rules, [])
        self.assertEqual(sheet["S5"].fill.fgColor.rgb, "FF202124")
        self.assertTrue(sheet["S5"].protection.locked)
        self.assertEqual(sheet["S5"].font.color.rgb, "FFFFFFFF")
        self.assertIn('$J5="开"', sheet["CD5"].value)
        self.assertIn('$K5="开"', sheet["CD5"].value)
        self.assertIn(
            'AND(OR($J5="开",$K5="开"),$V5="")',
            sheet["CD5"].value,
        )
        self.assertIn("V列 英文核心关键词不能为空", sheet["CD5"].value)
        for column in ("N", "O", "P", "Q", "R"):
            self.assertIn(f'${column}5="开"', sheet["CD5"].value)
        self.assertNotIn('$M5="开"', sheet["CD5"].value)

        disabled_empty_rules = [
            rule
            for rules in sheet.conditional_formatting._cf_rules.values()
            for rule in rules
            if rule.dxf
            and rule.dxf.fill
            and rule.dxf.fill.fgColor.rgb == "FF202124"
            and rule.formula
            and "=0)" in str(rule.formula[0])
        ]
        self.assertTrue(disabled_empty_rules)
        self.assertTrue(
            all(
                not rule.dxf.border
                for rule in disabled_empty_rules
            )
        )
        self.assertEqual(workbook["配置表"]["A4"].font.name, "Arial")
        self.assertEqual(workbook["配置表"]["A4"].font.sz, 9)
        self.assertEqual(workbook["说明"]["B2"].font.name, "Arial")
        self.assertEqual(workbook["说明"]["B2"].font.sz, 9)

        status_rules = [
            rule
            for rules in sheet.conditional_formatting._cf_rules.values()
            for rule in rules
            if rule.formula
            and any(
                'A5="可导入"' in str(formula)
                or 'A5="需修正"' in str(formula)
                for formula in rule.formula
            )
        ]
        status_font_colors = {
            rule.dxf.font.color.rgb
            for rule in status_rules
            if rule.dxf and rule.dxf.font and rule.dxf.font.color
        }
        self.assertIn("FF008000", status_font_colors)
        self.assertIn("FFFF0000", status_font_colors)
        status_fill_colors = {
            rule.dxf.fill.bgColor.rgb
            for rule in status_rules
            if rule.dxf and rule.dxf.fill and rule.dxf.fill.patternType
        }
        self.assertIn("FFE2F0D9", status_fill_colors)
        self.assertIn("FFFFF2CC", status_fill_colors)

        for cell_range, title, _color, description in template_builder.GROUPS:
            start, _, end = cell_range.replace("3", "").partition(":")
            end = end or start
            columns = [
                template_builder.get_column_letter(index)
                for index in range(
                    column_index_from_string(start),
                    column_index_from_string(end) + 1,
                )
            ]
            widths = {
                sheet.column_dimensions[column].width
                for column in columns
            }
            self.assertEqual(len(widths), 1)
            units = sum(
                2 if ord(character) > 127 else 1
                for character in f"{title}{description}"
            )
            self.assertLessEqual(
                units,
                len(columns) * next(iter(widths)) * 3 * 1.02,
            )

    def test_ad_only_flow_requires_asin_and_chinese_keyword(self):
        row = self.base_row(
            sp_auto_pick="开",
        )

        errors = import_service.validate_row(row)
        self.assertIn(
            "ASIN",
            [field for field, _message in errors],
        )
        self.assertIn(
            "中文核心关键词",
            [field for field, _message in errors],
        )

        row["restock_test_asin"] = "B012345678"
        errors = import_service.validate_row(row)
        self.assertNotIn("ASIN", [field for field, _message in errors])
        self.assertIn(
            "中文核心关键词",
            [field for field, _message in errors],
        )
        row["chinese_keyword"] = "风扇"
        self.assertEqual(import_service.validate_row(row), [])

    def test_upload_store_requires_english_core_keyword(self):
        row = self.base_row(
            upload_store="开",
            english_keyword="",
        )
        errors = import_service.validate_row(row)
        self.assertIn(
            "英文核心关键词",
            [field for field, _message in errors],
        )

        row["english_keyword"] = "cup"
        errors = import_service.validate_row(row)
        self.assertNotIn(
            "英文核心关键词",
            [field for field, _message in errors],
        )

    def test_summary_edit_keeps_extra_data_without_template_exclusivity(self):
        row = self.base_row(
            ai_listing="关",
            upload_store="关",
            restock_test="关",
            product_type="老品",
            sample_source="样本ASIN处抓取",
            sample_brand="历史样本品牌",
            manual_listing_title="历史 Listing 标题",
            original_asin="B012345678",
            original_country="沙特",
            restock_test_asin="worker-note",
            restock_test_fnsku="X001234567",
            restock_test_storage_type="标准仓储",
            sb_video="开",
        )
        row["image_links"] = ["https://example.com/worker-image.jpg"]

        self.assertEqual(
            import_service.validate_row(
                row,
                allow_external_restock_data=True,
                summary_mode=True,
            ),
            [],
        )

    def test_summary_edit_accepts_worker_images_for_an_old_product(self):
        row = self.base_row(
            ai_listing="关",
            upload_store="开",
            restock_test="关",
            product_type="老品",
            english_keyword="cup",
            brand="X spring",
            category_node="Home",
            price="10",
            length_cm="1",
            width_cm="1",
            height_cm="1",
            weight_g="100",
            manual_listing_title="Manual title",
            manual_listing_point_1="1",
            manual_listing_point_2="2",
            manual_listing_point_3="3",
            manual_listing_point_4="4",
            manual_listing_point_5="5",
            manual_listing_keywords="keyword",
            original_asin="B012345678",
            original_country="沙特",
        )
        row["image_links"] = ["https://example.com/worker-image.jpg"]

        self.assertIn(
            "图片链接",
            [field for field, _message in import_service.validate_row(row)],
        )
        self.assertEqual(
            import_service.validate_row(row, summary_mode=True),
            [],
        )

    def test_ai_listing_asin_source_and_direct_source_rules(self):
        row = self.base_row(
            ai_listing="开",
            sample_source="样本ASIN处抓取",
            chinese_keyword="中文",
            english_keyword="keyword",
            brand="X spring",
        )
        row["sample_asin_slots"] = [
            {"sample_index": 1, "asin": "B012345678", "marketplace": "com"}
        ]
        self.assertEqual(import_service.validate_row(row), [])

        row["sample_source"] = "直接提供样本数据"
        row["sample_asin_slots"] = []
        errors = import_service.validate_row(row)
        self.assertIn("样本品牌", [field for field, _message in errors])

        for field in [
            "sample_brand",
            "sample_title",
            "sample_point_1",
            "sample_point_2",
            "sample_point_3",
            "sample_point_4",
            "sample_point_5",
        ]:
            row[field] = "填写内容"
        self.assertEqual(import_service.validate_row(row), [])

    def test_duplicate_sample_asins_are_allowed(self):
        sample_asins = [
            {"sample_index": 1, "asin": "B012345678", "marketplace": "com"},
            {"sample_index": 2, "asin": "B012345678", "marketplace": "com"},
            {"sample_index": 4, "asin": "B012345678", "marketplace": "sa"},
        ]
        row = self.base_row(
            ai_listing="开",
            sample_source="样本ASIN处抓取",
            chinese_keyword="中文",
            english_keyword="keyword",
            brand="X spring",
        )
        row["sample_asin_slots"] = sample_asins
        self.assertEqual(import_service.validate_row(row), [])

        edit_row = import_service.build_product_edit_row(
            {},
            {
                "ai_listing": "开",
                "sample_source": "样本ASIN处抓取",
                "sample_asins": sample_asins,
            },
        )
        self.assertEqual(edit_row["sample_asins"], sample_asins)
        self.assertEqual(edit_row["sample_asin_slots"], sample_asins)

    def test_refresh_sample_stats_preserves_duplicate_slot_indexes(self):
        sample_asins = [
            {"sample_index": 1, "asin": "B012345678", "marketplace": "com"},
            {"sample_index": 2, "asin": "B012345678", "marketplace": "com"},
            {"sample_index": 4, "asin": "B012345678", "marketplace": "sa"},
        ]

        class FakeCursor:
            def __init__(self):
                self.calls = []

            def execute(self, sql, params=None):
                self.calls.append((sql, params))

            def fetchone(self):
                sql = self.calls[-1][0]
                if "SELECT COUNT(*) AS total" in sql:
                    return {"total": 2, "success_count": 2}
                if "SELECT sample_asins_json" in sql:
                    return {"sample_asins_json": json.dumps(sample_asins)}
                if "SELECT SUM(status='pending')" in sql:
                    return {"pending_count": 0, "running_count": 0}
                if "SELECT error_message" in sql:
                    return None
                raise AssertionError(sql)

            def fetchall(self):
                return [
                    {
                        "sample_index": 2,
                        "source_type": "asin",
                        "capture_source": "worker",
                        "marketplace": "com",
                        "asin": "B012345678",
                        "brand": "Brand",
                        "title": "Title",
                        "bullets_json": "[]",
                        "status": "success",
                        "error_message": "",
                    },
                    {
                        "sample_index": 4,
                        "source_type": "asin",
                        "capture_source": "worker",
                        "marketplace": "sa",
                        "asin": "B012345678",
                        "brand": "Brand",
                        "title": "Title",
                        "bullets_json": "[]",
                        "status": "success",
                        "error_message": "",
                    },
                ]

        cursor = FakeCursor()
        import_service.refresh_product_sample_stats(
            cursor,
            1,
            datetime(2026, 12, 28, 20, 0, 0),
        )

        update_sql, update_params = cursor.calls[-1]
        self.assertIn("UPDATE erp_amazon_product", update_sql)
        self.assertEqual(json.loads(update_params[5]), sample_asins)

    def test_manual_listing_requires_ai_off_and_upload_on(self):
        row = self.base_row(
            ai_listing="关",
            upload_store="开",
            product_type="新品",
            chinese_keyword="中文",
            english_keyword="keyword",
            brand="X spring",
            category_node="Category",
            price="10",
            length_cm="1",
            width_cm="1",
            height_cm="1",
            weight_g="1",
        )
        row["image_links"] = ["https://example.com/main.jpg"]

        errors = import_service.validate_row(row)
        self.assertIn("Listing数据标题", [field for field, _message in errors])

        for field, value in {
            "manual_listing_title": "Title",
            "manual_listing_point_1": "1",
            "manual_listing_point_2": "2",
            "manual_listing_point_3": "3",
            "manual_listing_point_4": "4",
            "manual_listing_point_5": "5",
            "manual_listing_keywords": "keyword",
        }.items():
            row[field] = value
        self.assertEqual(import_service.validate_row(row), [])

    def test_upload_store_old_and_new_product_rules(self):
        row = self.base_row(
            upload_store="开",
            product_type="老品",
            chinese_keyword="中文",
            english_keyword="keyword",
            brand="X spring",
            category_node="Category",
            price="10",
            length_cm="1",
            width_cm="1",
            height_cm="1",
            weight_g="1",
            manual_listing_title="Title",
            manual_listing_point_1="1",
            manual_listing_point_2="2",
            manual_listing_point_3="3",
            manual_listing_point_4="4",
            manual_listing_point_5="5",
            manual_listing_keywords="keyword",
        )
        errors = import_service.validate_row(row)
        self.assertIn("原链接的ASIN", [field for field, _message in errors])

        row["original_asin"] = "B012345678"
        row["original_country"] = "沙特"
        self.assertEqual(import_service.validate_row(row), [])

        row["product_type"] = "新品"
        row["original_asin"] = ""
        row["original_country"] = ""
        errors = import_service.validate_row(row)
        self.assertIn("图片链接1", [field for field, _message in errors])

    def test_disabled_source_fields_are_cleared(self):
        row = self.base_row(
            ai_listing="开",
            sample_source="样本ASIN处抓取",
            sample_brand="应被清除",
            sample_title="应被清除",
        )
        row["sample_points"] = ["应被清除"]
        raw_data = {}

        import_service.apply_field_exclusions(row, raw_data)

        self.assertEqual(row["sample_brand"], "")
        self.assertEqual(row["sample_title"], "")
        self.assertEqual(row["sample_points"], [])

    def test_rebuilt_template_row_can_be_parsed_by_import_service(self):
        workbook = load_workbook(self.template_path, keep_vba=True)
        sheet = workbook["填写数据"]
        values = {
            "C": "MSKU-INTEGRATION",
            "D": "刘琛",
            "G": "lumix",
            "I": "新品",
            "J": "关",
            "K": "开",
            "L": "关",
            "M": "关",
            "N": "关",
            "O": "关",
            "P": "关",
            "Q": "关",
            "R": "关",
            "V": "cup",
            "W": "X spring",
            "X": "Category",
            "Y": 10,
            "Z": 1,
            "AA": 1,
            "AB": 1,
            "AC": 100,
            "AK": "Title",
            "AL": "1",
            "AM": "2",
            "AN": "3",
            "AO": "4",
            "AP": "5",
            "AQ": "keyword",
            "BH": "https://example.com/main.jpg",
        }
        for column, value in values.items():
            sheet[f"{column}5"] = value
        buffer = BytesIO()
        workbook.save(buffer)

        rows, config = import_service.read_workbook_rows(buffer.getvalue())
        row = import_service.build_row(rows[0][0], rows[0][1], config)

        self.assertEqual(row["msku"], "MSKU-INTEGRATION")
        self.assertEqual(import_service.validate_row(row), [])
        fields, values = import_service.product_insert_values(
            row,
            batch_id=1,
            now=import_service.datetime.now(),
        )
        self.assertEqual(len(fields), len(values))

    @staticmethod
    def base_row(**overrides):
        row = {
            "msku": "MSKU-001",
            "owner_name": "刘琛",
            "department": "运营一部",
            "group_name": "1.1",
            "store": "lumix",
            "country": "沙特",
            "product_type": "新品",
            "ai_listing": "关",
            "upload_store": "关",
            "restock_test": "关",
            "sp_auto_pick": "关",
            "sp_manual_asin": "关",
            "sp_manual_keyword": "关",
            "sb_video": "",
            "sd_asin": "关",
            "sd_audience": "关",
            "sample_source": "",
            "image_links": [],
            "sample_asin_slots": [],
            "sample_points": [],
            "owner_config_found": True,
            "store_config_found": True,
        }
        row.update(overrides)
        return row
