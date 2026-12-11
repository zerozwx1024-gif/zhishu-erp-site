from io import BytesIO
from pathlib import Path

from django.test import SimpleTestCase
from openpyxl import load_workbook
from openpyxl.cell.rich_text import CellRichText

from services.amazon import amazon_import_service as import_service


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
            for index in range(1, 71)
        ]
        parser_headers = [
            label
            for _letter, _field, label in import_service.DATA_COLUMNS
        ]

        for header, parser_header in zip(headers, parser_headers):
            self.assertTrue(header.startswith(parser_header))
        self.assertEqual(headers[0], "AI写listing *")
        self.assertEqual(headers[10], "样本来源")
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

        self.assertIsNone(sheet.freeze_panes)
        self.assertEqual(sheet["A1"].fill.fgColor.rgb, "FF173B57")
        self.assertEqual(sheet["A2"].fill.fgColor.rgb, "FFDDEBF7")
        self.assertEqual(sheet["A4"].fill.fgColor.rgb, "FF173B57")
        self.assertEqual(sheet.row_dimensions[1].height, 44)
        self.assertEqual(sheet.row_dimensions[2].height, 30)
        self.assertEqual(sheet.row_dimensions[4].height, 54)
        expected_widths = {
            "A": 13,
            "BR": 13,
            "BS": 22,
            "BZ": 22,
        }
        for column, width in expected_widths.items():
            self.assertEqual(sheet.column_dimensions[column].width, width)
        self.assertTrue(
            all(
                dimension.width is None or dimension.width <= 30
                for dimension in sheet.column_dimensions.values()
            )
        )
        group_fills = {
            sheet[cell].fill.fgColor.rgb
            for cell in ["A3", "K3", "L3", "W3", "AC3", "AJ3", "AQ3"]
        }
        self.assertGreaterEqual(len(group_fills), 7)
        for color in group_fills:
            components = [int(color[index : index + 2], 16) for index in (2, 4, 6)]
            self.assertLessEqual(max(components), 110)
        self.assertIn('H5=""', validation_formulas)
        self.assertTrue(
            any(
                'INDIRECT(IF($A5="开"' in formula
                for formula in validation_formulas
            )
        )
        self.assertTrue(
            any(
                '$D5="开"' in validation.formula1
                for validation in sheet.data_validations.dataValidation
                if "T5:T1004" in str(validation.sqref)
            )
        )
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

        self.assertIsInstance(sheet["A4"].value, CellRichText)
        red_stars = [
            block
            for block in sheet["A4"].value
            if hasattr(block, "font")
            and block.font.color
            and block.font.color.rgb == "FFFF0000"
            and str(block) == " *"
        ]
        self.assertEqual(len(red_stars), 1)
        self.assertIn("COUNTA($A5:$G5)>0", sheet["BY5"].value)
        self.assertIn("COUNTA($I5:$J5)>0", sheet["BY5"].value)
        self.assertNotIn("COUNTA($L5:$S5)", sheet["BY5"].value)
        self.assertNotIn("COUNTA($AC5:$AI5)", sheet["BY5"].value)
        self.assertNotIn("$K5:$K5", sheet["BY5"].value)
        self.assertIn("COUNTA($A9:$G9)>0", sheet["BY9"].value)
        self.assertIn("COUNTA($I9:$J9)>0", sheet["BY9"].value)
        self.assertNotIn("COUNTA($L9:$S9)", sheet["BY9"].value)
        self.assertIn("T列 中文核心关键词", sheet["BT5"].value)
        self.assertNotIn("第20列", sheet["BT5"].value)
        self.assertNotIn(
            "(第",
            "".join(str(sheet[f"{column}5"].value) for column in [
                "BT", "BU", "BV", "BW", "BX", "BZ"
            ]),
        )
        for column in ["BT", "BU", "BV", "BW", "BX", "BZ"]:
            self.assertEqual(sheet[f"{column}5"].font.name, "Arial")
            self.assertEqual(sheet[f"{column}5"].font.sz, 9)
            self.assertEqual(sheet[f"{column}5"].font.color.rgb, "FFFF0000")
        for column in ["N", "O", "Q", "R", "BS", "BT", "BU", "BV", "BW", "BX", "BY", "BZ"]:
            self.assertEqual(
                sheet[f"{column}5"].fill.fgColor.rgb,
                "FFF3F4F6",
            )
            self.assertTrue(sheet[f"{column}5"].protection.locked)
        self.assertTrue(sheet.protection.sheet)
        self.assertFalse(sheet.protection.deleteRows)
        self.assertEqual(sheet["H5"].fill.fgColor.rgb, "FF202124")
        self.assertTrue(sheet["H5"].protection.locked)
        self.assertEqual(sheet["H5"].font.color.rgb, "FFFFFFFF")
        self.assertIn('$D5="开"', sheet["BT5"].value)
        self.assertIn('$A5="开"', sheet["BT5"].value)
        self.assertIn('$B5="开"', sheet["BT5"].value)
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
                'BY5="可导入"' in str(formula)
                or 'BY5="需修正"' in str(formula)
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

    def test_ad_only_flow_requires_asin(self):
        row = self.base_row(
            sp_auto_fixed="开",
        )

        errors = import_service.validate_row(row)
        self.assertIn(
            "ASIN",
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
        row["english_keyword"] = "fan"
        row["brand"] = "Aputue"
        self.assertEqual(import_service.validate_row(row), [])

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
        self.assertIn("手动 Listing 标题", [field for field, _message in errors])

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
            "A": "关",
            "B": "开",
            "C": "关",
            "D": "关",
            "E": "关",
            "F": "关",
            "G": "关",
            "I": "关",
            "J": "关",
            "L": "MSKU-INTEGRATION",
            "M": "刘琛",
            "P": "lumix",
            "S": "新品",
            "T": "中文",
            "U": "keyword",
            "V": "X spring",
            "W": "Category",
            "X": 10,
            "Y": 1,
            "Z": 1,
            "AA": 1,
            "AB": 100,
            "AJ": "Title",
            "AK": "1",
            "AL": "2",
            "AM": "3",
            "AN": "4",
            "AO": "5",
            "AP": "keyword",
            "BG": "https://example.com/main.jpg",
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
            "site": "sa",
            "product_type": "新品",
            "ai_listing": "关",
            "upload_store": "关",
            "restock_test": "关",
            "sp_auto_fixed": "关",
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
