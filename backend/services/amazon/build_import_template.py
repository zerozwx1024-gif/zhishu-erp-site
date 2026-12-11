from copy import copy
from pathlib import Path

from openpyxl import load_workbook
from openpyxl.cell.rich_text import CellRichText, TextBlock
from openpyxl.cell.text import InlineFont
from openpyxl.formatting.rule import FormulaRule
from openpyxl.styles import (
    Alignment,
    Border,
    Font,
    NamedStyle,
    PatternFill,
    Protection,
    Side,
)
from openpyxl.utils import column_index_from_string
from openpyxl.worksheet.datavalidation import DataValidation


TEMPLATE_PATH = (
    Path(__file__).resolve().parent
    / "private"
    / "zhishu_erp_amazon_full_automation_import_template.xlsm"
)

MAX_ROW = 1004
FIRST_ROW = 5
LAST_COL = "BZ"

COLUMNS = [
    ("A", "ai_listing", "AI写listing *", 13),
    ("B", "upload_store", "上传店铺 *", 13),
    ("C", "restock_test", "发补货测试 *", 13),
    ("D", "sp_auto_fixed", "SP-自动-激-固定 *", 18),
    ("E", "sp_auto_pick", "SP-自动-捡 *", 15),
    ("F", "sp_manual_asin", "SP-手动-捡-asin品类 *", 23),
    ("G", "sp_manual_keyword", "SP-手动-捡-词-广泛+词组+精准 *", 31),
    ("H", "sb_video", "SB-视频（暂不允许填写）", 20),
    ("I", "sd_asin", "SD-转化量-内容-asin品类 *", 25),
    ("J", "sd_audience", "SD-转化量-受众 *", 18),
    ("K", "sample_source", "样本来源", 19),
    ("L", "msku", "MSKU *", 24),
    ("M", "owner_name", "归属人 *", 13),
    ("N", "department", "部门 *", 14),
    ("O", "group_name", "组名 *", 11),
    ("P", "store", "店铺 *", 22),
    ("Q", "country", "国家 *", 12),
    ("R", "site", "站点 *", 10),
    ("S", "product_type", "新/老品 *", 12),
    ("T", "chinese_keyword", "中文核心关键词", 22),
    ("U", "english_keyword", "英文核心关键词", 26),
    ("V", "brand", "品牌", 15),
    ("W", "category_node", "类目节点", 28),
    ("X", "price", "售价", 11),
    ("Y", "length_cm", "长cm", 10),
    ("Z", "width_cm", "宽cm", 10),
    ("AA", "height_cm", "高cm", 10),
    ("AB", "weight_g", "重量g", 11),
    ("AC", "quantity", "数量", 10),
    ("AD", "color", "颜色", 12),
    ("AE", "capacity", "容量", 12),
    ("AF", "size", "尺寸", 12),
    ("AG", "product_weight", "产品重量", 14),
    ("AH", "power", "功率", 12),
    ("AI", "other", "其他", 20),
    ("AJ", "manual_listing_title", "手动 Listing 标题", 26),
    ("AK", "manual_listing_point_1", "手动 Listing 五点1", 24),
    ("AL", "manual_listing_point_2", "手动 Listing 五点2", 24),
    ("AM", "manual_listing_point_3", "手动 Listing 五点3", 24),
    ("AN", "manual_listing_point_4", "手动 Listing 五点4", 24),
    ("AO", "manual_listing_point_5", "手动 Listing 五点5", 24),
    ("AP", "manual_listing_keywords", "手动 Listing ST词（换行分隔）", 30),
    ("AQ", "sample_asin_1", "美国站第1个样本ASIN", 21),
    ("AR", "sample_asin_2", "美国站第2个样本ASIN", 21),
    ("AS", "sample_asin_3", "美国站第3个样本ASIN", 21),
    ("AT", "sample_asin_4", "沙特第1个竞品ASIN", 21),
    ("AU", "sample_asin_5", "沙特第2个竞品ASIN", 21),
    ("AV", "sample_asin_6", "阿联酋第1个竞品ASIN", 23),
    ("AW", "sample_asin_7", "阿联酋第2个竞品ASIN", 23),
    ("AX", "sample_brand", "样本品牌", 15),
    ("AY", "sample_title", "样本标题", 26),
    ("AZ", "sample_point_1", "样本五点1", 20),
    ("BA", "sample_point_2", "样本五点2", 20),
    ("BB", "sample_point_3", "样本五点3", 20),
    ("BC", "sample_point_4", "样本五点4", 20),
    ("BD", "sample_point_5", "样本五点5", 20),
    ("BE", "original_asin", "原链接的ASIN(老品)", 21),
    ("BF", "original_country", "原链接ASIN的国家(老品)", 24),
    ("BG", "image_1", "图片链接1(新品)", 23),
    ("BH", "image_2", "图片链接2(新品)", 23),
    ("BI", "image_3", "图片链接3(新品)", 23),
    ("BJ", "image_4", "图片链接4(新品)", 23),
    ("BK", "image_5", "图片链接5(新品)", 23),
    ("BL", "image_6", "图片链接6(新品)", 23),
    ("BM", "image_7", "图片链接7(新品)", 23),
    ("BN", "image_8", "图片链接8(新品)", 23),
    ("BO", "image_9", "图片链接9(新品)", 23),
    ("BP", "restock_test_asin", "ASIN", 15),
    ("BQ", "restock_test_fnsku", "FNSKU", 15),
    ("BR", "restock_test_storage_type", "仓储类型", 14),
    ("BS", "_unique_key", "唯一键", 24),
    ("BT", "_required_check", "必填检查", 24),
    ("BU", "_duplicate_check", "重复检查", 16),
    ("BV", "_dependency_check", "联动必填检查", 28),
    ("BW", "_format_check", "格式检查", 18),
    ("BX", "_exclusion_check", "互斥检查", 22),
    ("BY", "_import_status", "导入状态", 13),
    ("BZ", "_correction", "修正提示", 36),
]

GROUPS = [
    ("A3:J3", "流程开关（除SB-视频外均必填）"),
    ("K3", "样本来源"),
    ("L3:V3", "商品基础"),
    ("W3:AB3", "上传店铺资料"),
    ("AC3:AI3", "产品属性（选填）"),
    ("AJ3:AP3", "手动 Listing（AI关+上传开）"),
    ("AQ3:AW3", "样本ASIN（AI开+ASIN抓取）"),
    ("AX3:BD3", "样本内容（AI开+直接提供）"),
    ("BE3:BF3", "原链接（上传开+老品）"),
    ("BG3:BO3", "新品图片（上传开+新品）"),
    ("BP3:BR3", "广告/发补货资料"),
    ("BS3:BZ3", "自动校验（请勿修改）"),
]
GROUP_COLORS = [
    "1F4E5F",
    "5B4B3A",
    "344E67",
    "3F5F4A",
    "4B4F54",
    "4E3F64",
    "6B5A2E",
    "334A70",
    "663B3B",
    "2E5660",
    "5B4030",
    "3F3F3F",
]
REFERENCE_WIDTHS = {
    "A": 13.625,
    "T": 16.625,
    "V": 13.625,
    "AJ": 16.625,
    "AQ": 13.625,
    "AY": 16.625,
    "BE": 13.625,
    "BG": 16.625,
    "BP": 13.625,
    "BS": 22.625,
}
HEADER_FILL = PatternFill(
    fill_type="solid",
    fgColor="FF173B57",
    bgColor="FF173B57",
)
GROUP_FILL = PatternFill(
    fill_type="solid",
    fgColor="FF1F5F8B",
    bgColor="FF1F5F8B",
)
NOTE_FILL = PatternFill(
    fill_type="solid",
    fgColor="FFDDEBF7",
    bgColor="FFDDEBF7",
)
AUTO_FILL = PatternFill(
    fill_type="solid",
    fgColor="FFF3F4F6",
    bgColor="FFF3F4F6",
)
HELPER_FILL = copy(AUTO_FILL)
DISABLED_FILL = PatternFill(
    fill_type="solid",
    fgColor="FF202124",
    bgColor="FF202124",
)
WHITE_FONT = Font(name="Arial", color="FFFFFFFF", bold=True, size=9)
HEADER_FONT = Font(name="Arial", color="FFFFFFFF", bold=True, size=9)
ERROR_FONT = Font(name="Arial", color="FFFF0000", bold=True, size=9)
SUCCESS_FONT = Font(name="Arial", color="FF008000", bold=True, size=9)
SUCCESS_FILL = PatternFill(
    fill_type="solid",
    fgColor="FFE2F0D9",
    bgColor="FFE2F0D9",
)
WARNING_FILL = PatternFill(
    fill_type="solid",
    fgColor="FFFFF2CC",
    bgColor="FFFFF2CC",
)
RED_STAR_FONT = InlineFont(
    rFont="Arial",
    color="FFFF0000",
    b=True,
    sz=9,
)
THIN_SIDE = Side(style="thin", color="D0D7E2")
BORDER = Border(
    left=THIN_SIDE,
    right=THIN_SIDE,
    top=THIN_SIDE,
    bottom=THIN_SIDE,
)
CENTER = Alignment(horizontal="center", vertical="center", wrap_text=True)
LEFT = Alignment(horizontal="left", vertical="center", wrap_text=True)


def add_validation(
    sheet,
    validation_type,
    formula1,
    cell_range,
    message,
    *,
    operator=None,
):
    validation = DataValidation(
        type=validation_type,
        formula1=formula1,
        operator=operator,
        allow_blank=True,
        showErrorMessage=True,
        showInputMessage=True,
        errorStyle="stop",
        errorTitle="填写不符合规则",
        error=message,
    )
    sheet.add_data_validation(validation)
    validation.add(cell_range)


def add_conditional(
    sheet,
    cell_range,
    formula,
    fill,
    *,
    font=None,
    stop_if_true=False,
):
    priority = getattr(sheet, "_next_cf_priority", 1)
    sheet._next_cf_priority = priority + 1
    rule = FormulaRule(
        formula=[formula],
        fill=fill,
        font=font,
        stopIfTrue=stop_if_true,
    )
    rule.priority = priority
    sheet.conditional_formatting.add(
        cell_range,
        rule,
    )


def enabled_or_blank(cell, enabled):
    return f"OR({enabled},{cell}5=\"\")"


def asin_enabled_formula(cell, enabled):
    return (
        f"OR("
        f"AND({enabled},OR({cell}5=\"\","
        f"AND(LEN(TRIM({cell}5))=10,LEFT({cell}5,1)=\"B\"))),"
        f"AND(NOT({enabled}),{cell}5=\"\")"
        f")"
    )


def apply_disabled_range(
    sheet,
    cell_range,
    enabled_formula,
    first_cell,
    *,
    required=False,
):
    add_conditional(
        sheet,
        cell_range,
        f"AND(NOT({enabled_formula}),LEN(TRIM({first_cell}5))=0)",
        DISABLED_FILL,
        font=WHITE_FONT,
        stop_if_true=True,
    )
    add_conditional(
        sheet,
        cell_range,
        f"AND(NOT({enabled_formula}),LEN(TRIM({first_cell}5))>0)",
        None,
        font=ERROR_FONT,
    )
    if required:
        add_conditional(
            sheet,
            cell_range,
            f"AND({enabled_formula},LEN(TRIM({first_cell}5))=0)",
            None,
            font=ERROR_FONT,
        )


def field_ref(column, label):
    return f"{column}列 {label}"


def range_ref(start, end, label):
    return f"{start}:{end}列 {label}"


def template_column_width(column):
    return REFERENCE_WIDTHS.get(column, 9)


def apply_arial_9(workbook):
    if "Normal" in workbook._named_styles.names:
        normal_style = workbook._named_styles["Normal"]
        normal_font = copy(normal_style.font)
        normal_font.name = "Arial"
        normal_font.sz = 9
        normal_style.font = normal_font
    else:
        workbook.add_named_style(
            NamedStyle(
                name="Normal",
                font=Font(name="Arial", size=9),
            )
        )

    for sheet in workbook.worksheets:
        for cell in sheet._cells.values():
            if isinstance(cell.value, CellRichText):
                for block in cell.value:
                    if isinstance(block, TextBlock):
                        font = block.font
                        block.font = InlineFont(
                            rFont="Arial",
                            charset=font.charset,
                            family=font.family,
                            b=font.b,
                            i=font.i,
                            strike=font.strike,
                            outline=font.outline,
                            shadow=font.shadow,
                            condense=font.condense,
                            extend=font.extend,
                            color=font.color,
                            sz=9,
                            u=font.u,
                            vertAlign=font.vertAlign,
                            scheme=font.scheme,
                        )
            font = copy(cell.font)
            font.name = "Arial"
            font.sz = 9
            cell.font = font


def header_value(label):
    if not label.endswith(" *"):
        return label
    return CellRichText(
        [
            TextBlock(
                InlineFont(
                    rFont="Arial",
                    color="FFFFFFFF",
                    b=True,
                    sz=10,
                ),
                label[:-2],
            ),
            TextBlock(RED_STAR_FONT, " *"),
        ]
    )


def build_formulas(row):
    row_active = (
        f'OR(COUNTA($A{row}:$G{row})>0,'
        f'COUNTA($I{row}:$J{row})>0)'
    )
    switch_required = "&".join(
        f'IF(${column}{row}="","{field_ref(column, label)}不能为空 ","")'
        for column, label in [
            ("A", "AI写listing"),
            ("B", "上传店铺"),
            ("C", "发补货测试"),
            ("D", "SP-自动-激-固定"),
            ("E", "SP-自动-捡"),
            ("F", "SP-手动-捡-asin品类"),
            ("G", "SP-手动-捡-词-广泛+词组+精准"),
            ("I", "SD-转化量-内容-asin品类"),
            ("J", "SD-转化量-受众"),
        ]
    )
    fixed_required = "&".join(
        f'IF(${column}{row}="","{field_ref(column, label)}不能为空 ","")'
        for column, label in [
            ("L", "MSKU"),
            ("M", "归属人"),
            ("N", "部门"),
            ("O", "组名"),
            ("P", "店铺"),
            ("Q", "国家"),
            ("R", "站点"),
            ("S", "新/老品"),
        ]
    )
    listing_required = "&".join(
        f'IF(${column}{row}="","{field_ref(column, label)}不能为空 ","")'
        for column, label in [
            ("T", "中文核心关键词"),
            ("U", "英文核心关键词"),
            ("V", "品牌"),
        ]
    )
    upload_required = "&".join(
        f'IF(${column}{row}="","{field_ref(column, label)}不能为空 ","")'
        for column, label in [
            ("W", "类目节点"),
            ("X", "售价"),
            ("Y", "长cm"),
            ("Z", "宽cm"),
            ("AA", "高cm"),
            ("AB", "重量g"),
        ]
    )
    manual_required = "&".join(
        f'IF(${column}{row}="","{field_ref(column, label)}不能为空 ","")'
        for column, label in [
            ("AJ", "手动Listing标题"),
            ("AK", "手动Listing五点1"),
            ("AL", "手动Listing五点2"),
            ("AM", "手动Listing五点3"),
            ("AN", "手动Listing五点4"),
            ("AO", "手动Listing五点5"),
            ("AP", "手动Listing ST词"),
        ]
    )
    sample_content_required = "&".join(
        f'IF(${column}{row}="","{field_ref(column, label)}不能为空 ","")'
        for column, label in [
            ("AX", "样本品牌"),
            ("AY", "样本标题"),
            ("AZ", "样本五点1"),
            ("BA", "样本五点2"),
            ("BB", "样本五点3"),
            ("BC", "样本五点4"),
            ("BD", "样本五点5"),
        ]
    )
    ad_active = (
        f'AND($A{row}="关",$B{row}="关",$C{row}="关",'
        f'OR($D{row}="开",$E{row}="开",$F{row}="开",'
        f'$G{row}="开",$I{row}="开",$J{row}="开"))'
    )

    return {
        "BS": f'=IF(OR($L{row}="",$P{row}=""),"",$L{row}&"|"&$P{row})',
        "BT": (
            f'=IF({row_active},TRIM('
            f'{switch_required}&{fixed_required}&'
            f'IF(OR($A{row}="开",$B{row}="开"),{listing_required},"")'
            f'),"")'
        ),
        "BU": (
            f'=IF($BS{row}="","",'
            f'IF(COUNTIF($BS$5:$BS${MAX_ROW},$BS{row})>1,'
            f'"{field_ref("L", "MSKU")} + {field_ref("P", "店铺")}重复",""))'
        ),
        "BV": (
            f'=IF({row_active},TRIM('
            f'IF($A{row}="开",TRIM('
            f'IF($K{row}="","{field_ref("K", "样本来源")}不能为空 ","")&'
            f'IF(AND($K{row}="样本ASIN处抓取",COUNTA($AQ{row}:$AW{row})=0),'
            f'"{range_ref("AQ", "AW", "样本ASIN")}至少填写1个 ","")&'
            f'IF(AND($K{row}="直接提供样本数据",COUNTA($AX{row}:$BD{row})<>7),'
            f'{sample_content_required},"")'
            f'),"")&'
            f'IF(AND($A{row}="关",$B{row}="开"),{manual_required},"")&'
            f'IF($B{row}="开",TRIM({upload_required}&'
            f'IF(AND($S{row}="老品",$BE{row}=""),"{field_ref("BE", "原链接ASIN")}不能为空 ","")&'
            f'IF(AND($S{row}="老品",$BF{row}=""),"{field_ref("BF", "原链接国家")}不能为空 ","")&'
            f'IF(AND($S{row}="新品",$BG{row}=""),"{field_ref("BG", "新品第1个图片链接")}不能为空 ","")'
            f'),"")&'
            f'IF({ad_active},IF($BP{row}="","{field_ref("BP", "ASIN")}不能为空 ",""),"")'
            f'),"")'
        ),
        "BW": (
            f'=IF({row_active},TRIM('
            f'IF(AND($BE{row}<>"",NOT(AND(LEN($BE{row})=10,LEFT($BE{row},1)="B"))),'
            f'"{field_ref("BE", "原链接ASIN")}应为10位且以B开头 ","")&'
            f'IF(AND($BP{row}<>"",NOT(AND(LEN($BP{row})=10,LEFT($BP{row},1)="B"))),'
            f'"{field_ref("BP", "ASIN")}应为10位且以B开头 ","")&'
            f'IF(OR('
            + ",".join(
                f'AND(${column}{row}<>"",NOT(AND(LEN(${column}{row})=10,LEFT(${column}{row},1)="B")))'
                for column in ["AQ", "AR", "AS", "AT", "AU", "AV", "AW"]
            )
            + f'),"{range_ref("AQ", "AW", "样本ASIN")}格式不正确","")'
            f'),"")'
        ),
        "BX": (
            f'=IF({row_active},TRIM('
            f'IF($H{row}<>"","{field_ref("H", "SB-视频")}必须留空 ","")&'
            f'IF(AND($A{row}="开",$K{row}="样本ASIN处抓取",COUNTA($AX{row}:$BD{row})>0),'
            f'"{range_ref("AX", "BD", "样本内容")}必须留空 ","")&'
            f'IF(AND($A{row}="开",$K{row}="直接提供样本数据",COUNTA($AQ{row}:$AW{row})>0),'
            f'"{range_ref("AQ", "AW", "样本ASIN")}必须留空 ","")&'
            f'IF(AND($B{row}="开",$S{row}="老品",COUNTA($BG{row}:$BO{row})>0),'
            f'"{range_ref("BG", "BO", "新品图片")}必须留空 ","")&'
            f'IF(AND($B{row}="开",$S{row}="新品",COUNTA($BE{row}:$BF{row})>0),'
            f'"{range_ref("BE", "BF", "原链接")}必须留空 ","")'
            f'),"")'
        ),
        "BY": (
            f'=IF({row_active},IF(AND($BT{row}="",$BU{row}="",'
            f'$BV{row}="",$BW{row}="",$BX{row}=""),"可导入","需修正"))'
        ),
        "BZ": (
            f'=IF({row_active},IF($BY{row}="可导入","",'
            f'TRIM($BT{row}&" "&$BU{row}&" "&$BV{row}&" "&'
            f'$BW{row}&" "&$BX{row})),"")'
        ),
    }


def rebuild_data_sheet(workbook):
    sheet = workbook.create_sheet("填写数据", 0)
    sheet.sheet_view.showGridLines = False
    sheet.auto_filter.ref = f"A4:{LAST_COL}{MAX_ROW}"
    sheet.merge_cells(f"A1:{LAST_COL}1")
    sheet.merge_cells(f"A2:{LAST_COL}2")
    sheet["A1"] = "指数 ERP｜亚马逊全自动化商品批量导入模板"
    sheet["A1"].fill = HEADER_FILL
    sheet["A1"].font = Font(color="FFFFFF", bold=True, size=22)
    sheet["A1"].alignment = LEFT
    sheet.row_dimensions[1].height = 44

    sheet["A2"] = (
        "先填写A-J流程开关；黑色单元格表示当前禁用；"
        "SB-视频暂不允许填写；红色字体表示校验未通过。"
    )
    sheet["A2"].fill = NOTE_FILL
    sheet["A2"].font = Font(color="1F2937", size=10)
    sheet["A2"].alignment = LEFT
    sheet.row_dimensions[2].height = 30

    for index, (cell_range, title) in enumerate(GROUPS):
        if ":" in cell_range:
            sheet.merge_cells(cell_range)
        start = cell_range.split(":", 1)[0]
        sheet[start] = title
        color = GROUP_COLORS[index % len(GROUP_COLORS)]
        sheet[start].fill = PatternFill(
            fill_type="solid",
            fgColor=f"FF{color}",
            bgColor=f"FF{color}",
        )
        sheet[start].font = Font(color="FFFFFF", bold=True, size=10)
        sheet[start].alignment = CENTER
        sheet[start].border = BORDER
    sheet.row_dimensions[3].height = 25

    for column, _field, label, _width in COLUMNS:
        cell = sheet[f"{column}4"]
        cell.value = header_value(label)
        cell.fill = HEADER_FILL
        cell.font = HEADER_FONT
        cell.alignment = CENTER
        cell.border = BORDER
        sheet.column_dimensions[column].width = (
            template_column_width(column)
        )
    sheet.row_dimensions[4].height = 54

    for row in range(FIRST_ROW, MAX_ROW + 1):
        sheet[f"N{row}"] = (
            f'=IF($M{row}="","",IFERROR('
            f'INDEX(OwnerDepartmentList,MATCH($M{row},OwnerNameList,0)),""))'
        )
        sheet[f"O{row}"] = (
            f'=IF($M{row}="","",IFERROR('
            f'INDEX(OwnerGroupList,MATCH($M{row},OwnerNameList,0)),""))'
        )
        sheet[f"Q{row}"] = (
            f'=IF($P{row}="","",IFERROR('
            f'INDEX(StoreCountryList,MATCH($P{row},StoreNameList,0)),""))'
        )
        sheet[f"R{row}"] = (
            f'=IF($P{row}="","",IFERROR('
            f'INDEX(StoreSiteList,MATCH($P{row},StoreNameList,0)),""))'
        )
        for column, value in build_formulas(row).items():
            sheet[f"{column}{row}"] = value

    for row in sheet.iter_rows(
        min_row=FIRST_ROW,
        max_row=MAX_ROW,
        min_col=1,
        max_col=78,
    ):
        for cell in row:
            cell.border = BORDER
            cell.alignment = LEFT
            cell.protection = Protection(locked=False)
        sheet.row_dimensions[row[0].row].height = 24

    for column in ["N", "O", "Q", "R"]:
        for cell in sheet[column][FIRST_ROW - 1 : MAX_ROW]:
            cell.fill = AUTO_FILL
            cell.protection = Protection(locked=True)
    for cell in sheet["H"][FIRST_ROW - 1 : MAX_ROW]:
        cell.fill = copy(DISABLED_FILL)
        cell.font = copy(WHITE_FONT)
        cell.protection = Protection(locked=True)
    for column in ["BS", "BT", "BU", "BV", "BW", "BX", "BY", "BZ"]:
        for cell in sheet[column][FIRST_ROW - 1 : MAX_ROW]:
            cell.fill = HELPER_FILL
            cell.protection = Protection(locked=True)
    for column in ["BT", "BU", "BV", "BW", "BX", "BZ"]:
        for cell in sheet[column][FIRST_ROW - 1 : MAX_ROW]:
            cell.font = copy(ERROR_FONT)

    sheet.protection.sheet = True

    for column in ["A", "B", "C", "D", "E", "F", "G", "I", "J"]:
        add_validation(
            sheet,
            "list",
            "OnOffList",
            f"{column}{FIRST_ROW}:{column}{MAX_ROW}",
            "请选择“开”或“关”",
        )
    add_validation(
        sheet,
        "custom",
        f'H{FIRST_ROW}=""',
        f"H{FIRST_ROW}:H{MAX_ROW}",
        "SB-视频暂不允许填写",
    )
    add_validation(
        sheet,
        "list",
        f'INDIRECT(IF($A{FIRST_ROW}="开","SampleSourceList","BlankList"))',
        f"K{FIRST_ROW}:K{MAX_ROW}",
        "AI写listing开启时请选择样本来源",
    )
    add_validation(
        sheet,
        "list",
        "OwnerList",
        f"M{FIRST_ROW}:M{MAX_ROW}",
        "请从归属人下拉框选择",
    )
    add_validation(
        sheet,
        "list",
        "StoreList",
        f"P{FIRST_ROW}:P{MAX_ROW}",
        "请从店铺下拉框选择",
    )
    add_validation(
        sheet,
        "list",
        "NewOldList",
        f"S{FIRST_ROW}:S{MAX_ROW}",
        "请选择“新品”或“老品”",
    )
    add_validation(
        sheet,
        "list",
        "BrandList",
        f"V{FIRST_ROW}:V{MAX_ROW}",
        "请从品牌下拉框选择",
    )
    add_validation(
        sheet,
        "decimal",
        "0",
        f"X{FIRST_ROW}:AB{MAX_ROW}",
        "请填写不小于0的数字",
        operator="greaterThanOrEqual",
    )
    add_validation(
        sheet,
        "whole",
        "0",
        f"AC{FIRST_ROW}:AC{MAX_ROW}",
        "请填写不小于0的整数",
        operator="greaterThanOrEqual",
    )

    listing_enabled = f'OR($A{FIRST_ROW}="开",$B{FIRST_ROW}="开")'
    upload_enabled = f'$B{FIRST_ROW}="开"'
    manual_enabled = (
        f'AND($A{FIRST_ROW}="关",$B{FIRST_ROW}="开")'
    )
    sample_asin_enabled = (
        f'AND($A{FIRST_ROW}="开",'
        f'$K{FIRST_ROW}="样本ASIN处抓取")'
    )
    sample_content_enabled = (
        f'AND($A{FIRST_ROW}="开",'
        f'$K{FIRST_ROW}="直接提供样本数据")'
    )
    original_enabled = (
        f'AND($B{FIRST_ROW}="开",$S{FIRST_ROW}="老品")'
    )
    images_enabled = (
        f'AND($B{FIRST_ROW}="开",$S{FIRST_ROW}="新品")'
    )
    ad_data_enabled = (
        f'AND($A{FIRST_ROW}="关",$B{FIRST_ROW}="关",'
        f'$C{FIRST_ROW}="关",OR('
        f'$D{FIRST_ROW}="开",$E{FIRST_ROW}="开",'
        f'$F{FIRST_ROW}="开",$G{FIRST_ROW}="开",'
        f'$I{FIRST_ROW}="开",$J{FIRST_ROW}="开"))'
    )

    for column in ["T", "U", "V"]:
        add_validation(
            sheet,
            "custom",
            enabled_or_blank(column, listing_enabled),
            f"{column}{FIRST_ROW}:{column}{MAX_ROW}",
            "只有AI或上传店铺开启时才能填写该字段",
        )
    for column in ["W", "X", "Y", "Z", "AA", "AB"]:
        add_validation(
            sheet,
            "custom",
            enabled_or_blank(column, upload_enabled),
            f"{column}{FIRST_ROW}:{column}{MAX_ROW}",
            "只有上传店铺开启时才能填写该字段",
        )
    for column in ["AJ", "AK", "AL", "AM", "AN", "AO", "AP"]:
        add_validation(
            sheet,
            "custom",
            enabled_or_blank(column, manual_enabled),
            f"{column}{FIRST_ROW}:{column}{MAX_ROW}",
            "只有AI关闭且上传店铺开启时才能填写",
        )
    for column in ["AQ", "AR", "AS", "AT", "AU", "AV", "AW"]:
        add_validation(
            sheet,
            "custom",
            asin_enabled_formula(column, sample_asin_enabled),
            f"{column}{FIRST_ROW}:{column}{MAX_ROW}",
            "当前模式下该样本ASIN禁用，或ASIN格式不正确",
        )
    add_validation(
        sheet,
        "custom",
        enabled_or_blank("AX", sample_content_enabled),
        f"AX{FIRST_ROW}:AX{MAX_ROW}",
        "只有直接提供样本数据时才能填写",
    )
    for column in ["AY", "AZ", "BA", "BB", "BC", "BD"]:
        add_validation(
            sheet,
            "custom",
            enabled_or_blank(column, sample_content_enabled),
            f"{column}{FIRST_ROW}:{column}{MAX_ROW}",
            "只有直接提供样本数据时才能填写",
        )
    add_validation(
        sheet,
        "custom",
        asin_enabled_formula("BE", original_enabled),
        f"BE{FIRST_ROW}:BE{MAX_ROW}",
        "只有上传店铺开启且为老品时才能填写，ASIN应为10位且以B开头",
    )
    add_validation(
        sheet,
        "list",
        f'INDIRECT(IF({original_enabled},"SourceCountryList","BlankList"))',
        f"BF{FIRST_ROW}:BF{MAX_ROW}",
        "只有上传店铺开启且为老品时才能选择原链接国家",
    )
    for column in ["BG", "BH", "BI", "BJ", "BK", "BL", "BM", "BN", "BO"]:
        add_validation(
            sheet,
            "custom",
            enabled_or_blank(column, images_enabled),
            f"{column}{FIRST_ROW}:{column}{MAX_ROW}",
            "只有上传店铺开启且为新品时才能填写图片链接",
        )
    add_validation(
        sheet,
        "custom",
        asin_enabled_formula("BP", ad_data_enabled),
        f"BP{FIRST_ROW}:BP{MAX_ROW}",
        "只有广告流程单独开启时才能填写，ASIN应为10位且以B开头",
    )
    for column in ["BQ", "BR"]:
        add_validation(
            sheet,
            "custom",
            enabled_or_blank(column, ad_data_enabled),
            f"{column}{FIRST_ROW}:{column}{MAX_ROW}",
            "只有广告流程单独开启时才能填写",
        )

    row_started = (
        f"OR(COUNTA($A{FIRST_ROW}:$G{FIRST_ROW})>0,"
        f"COUNTA($I{FIRST_ROW}:$J{FIRST_ROW})>0)"
    )
    for column in ["A", "B", "C", "D", "E", "F", "G", "I", "J", "L", "M", "N", "O", "P", "Q", "R", "S"]:
        add_conditional(
            sheet,
            f"{column}{FIRST_ROW}:{column}{MAX_ROW}",
            f"AND({row_started},LEN(TRIM({column}{FIRST_ROW}))=0)",
            None,
            font=ERROR_FONT,
        )

    apply_disabled_range(sheet, f"K{FIRST_ROW}:K{MAX_ROW}", f'$A{FIRST_ROW}="开"', "K", required=True)
    apply_disabled_range(
        sheet,
        f"T{FIRST_ROW}:V{MAX_ROW}",
        listing_enabled,
        "T",
        required=True,
    )
    apply_disabled_range(
        sheet,
        f"W{FIRST_ROW}:AB{MAX_ROW}",
        upload_enabled,
        "W",
        required=True,
    )
    apply_disabled_range(
        sheet,
        f"AJ{FIRST_ROW}:AP{MAX_ROW}",
        manual_enabled,
        "AJ",
        required=True,
    )
    apply_disabled_range(
        sheet,
        f"AQ{FIRST_ROW}:AW{MAX_ROW}",
        sample_asin_enabled,
        "AQ",
    )
    apply_disabled_range(
        sheet,
        f"AX{FIRST_ROW}:BD{MAX_ROW}",
        sample_content_enabled,
        "AX",
        required=True,
    )
    apply_disabled_range(
        sheet,
        f"BE{FIRST_ROW}:BF{MAX_ROW}",
        original_enabled,
        "BE",
        required=True,
    )
    apply_disabled_range(
        sheet,
        f"BG{FIRST_ROW}:BO{MAX_ROW}",
        images_enabled,
        "BG",
    )
    add_conditional(
        sheet,
        f"BG{FIRST_ROW}:BG{MAX_ROW}",
        f"AND({images_enabled},LEN(TRIM(BG{FIRST_ROW}))=0)",
        None,
        font=ERROR_FONT,
    )
    apply_disabled_range(
        sheet,
        f"BP{FIRST_ROW}:BR{MAX_ROW}",
        ad_data_enabled,
        "BP",
    )
    add_conditional(
        sheet,
        f"BP{FIRST_ROW}:BP{MAX_ROW}",
        f"AND({ad_data_enabled},LEN(TRIM(BP{FIRST_ROW}))=0)",
        None,
        font=ERROR_FONT,
    )
    add_conditional(
        sheet,
        f"H{FIRST_ROW}:H{MAX_ROW}",
        "TRUE",
        DISABLED_FILL,
        font=WHITE_FONT,
        stop_if_true=True,
    )
    add_conditional(
        sheet,
        f"H{FIRST_ROW}:H{MAX_ROW}",
        f"LEN(TRIM(H{FIRST_ROW}))>0",
        None,
        font=ERROR_FONT,
    )
    add_conditional(
        sheet,
        f"BY{FIRST_ROW}:BY{MAX_ROW}",
        f'BY{FIRST_ROW}="可导入"',
        SUCCESS_FILL,
        font=SUCCESS_FONT,
        stop_if_true=True,
    )
    add_conditional(
        sheet,
        f"BY{FIRST_ROW}:BY{MAX_ROW}",
        f'BY{FIRST_ROW}="需修正"',
        WARNING_FILL,
        font=ERROR_FONT,
        stop_if_true=True,
    )
    for column in ["BT", "BU", "BV", "BW", "BX"]:
        add_conditional(
            sheet,
            f"{column}{FIRST_ROW}:{column}{MAX_ROW}",
            f"LEN({column}{FIRST_ROW})>0",
            None,
            font=ERROR_FONT,
        )

    return sheet


def rebuild_check_sheet(workbook):
    sheet = workbook.create_sheet("校验", 1)
    sheet.sheet_view.showGridLines = False
    sheet.merge_cells("B2:D2")
    sheet["B2"] = "导入前校验"
    sheet["B2"].fill = HEADER_FILL
    sheet["B2"].font = Font(color="FFFFFF", bold=True, size=15)
    sheet["B2"].alignment = CENTER
    sheet.merge_cells("B3:D3")
    sheet["B3"] = "本页自动汇总「填写数据」页；最终以ERP上传后的服务端校验结果为准。"
    sheet["B3"].fill = NOTE_FILL
    sheet["B3"].alignment = LEFT
    for cell, value in zip(["B4", "C4", "D4"], ["指标", "数值", "说明"]):
        sheet[cell] = value
        sheet[cell].fill = HEADER_FILL
        sheet[cell].font = HEADER_FONT
        sheet[cell].alignment = CENTER
        sheet[cell].border = BORDER
    metrics = [
        ("总数据行", "=COUNTA('填写数据'!$L$5:$L$1004)", "已填写MSKU的行数"),
        (
            "可导入",
            "=COUNTIF('填写数据'!$BY$5:$BY$1004,\"可导入\")",
            "通过全部校验",
        ),
        (
            "需修正",
            "=COUNTIF('填写数据'!$BY$5:$BY$1004,\"需修正\")",
            "至少一项校验未通过",
        ),
        ("数据完整率", "=IF(C5=0,0,C6/C5)", "可导入 / 总数据行"),
    ]
    for row, (label, formula, note) in enumerate(metrics, start=5):
        sheet[f"B{row}"] = label
        sheet[f"C{row}"] = formula
        sheet[f"D{row}"] = note
        for column in ["B", "C", "D"]:
            sheet[f"{column}{row}"].border = BORDER
            sheet[f"{column}{row}"].alignment = LEFT if column != "C" else CENTER
    sheet["C8"].number_format = "0.00%"
    sheet.column_dimensions["A"].width = 3
    sheet.column_dimensions["B"].width = 16
    sheet.column_dimensions["C"].width = 14
    sheet.column_dimensions["D"].width = 48
    return sheet


def rebuild_guide_sheet(workbook):
    sheet = workbook.create_sheet("说明")
    sheet.sheet_view.showGridLines = False
    sheet.merge_cells("B2:F2")
    sheet["B2"] = "商品导入模板 · 填写说明"
    sheet["B2"].fill = HEADER_FILL
    sheet["B2"].font = Font(color="FFFFFF", bold=True, size=16)
    sheet["B2"].alignment = CENTER

    notes = [
        ("填写方式", "只填写默认白色单元格；黑色单元格表示当前禁用；红色字体表示填写了禁用内容或缺少必填项。"),
        ("固定必填", "MSKU、归属人、部门、组名、店铺、国家、站点、新/老品必须填写。部门和组名按归属人自动带出，国家和站点按店铺自动带出。"),
        ("流程开关", "AI写listing、上传店铺、发补货测试以及6个广告开关必须选择“开”或“关”；SB-视频暂不允许填写。"),
        ("AI写listing=开", "样本来源必填。选择“样本ASIN处抓取”时，至少填写1个样本ASIN；选择“直接提供样本数据”时，样本品牌、标题和5条五点必填。"),
        ("上传店铺=开", "必须填写中文关键词、英文关键词、品牌、类目节点、售价、长宽高和重量。新品至少填写1个图片链接且第1个必须是主图；老品必须填写原链接ASIN和国家。"),
        ("AI关+上传开", "手动Listing标题、五点1-5和ST词全部必填。"),
        ("仅广告流程", "当AI、上传店铺、发补货测试均为“关”，且任一广告开关为“开”时，ASIN必填，FNSKU和仓储类型选填。"),
        ("产品属性", "数量、颜色、容量、尺寸、产品重量、功率、其他始终可填写，也允许留空。"),
        ("自动带出", "部门、组名、国家、站点为灰色公式列，不要手工修改。"),
    ]
    row = 4
    for title, text in notes:
        sheet[f"B{row}"] = title
        sheet[f"B{row}"].fill = GROUP_FILL
        sheet[f"B{row}"].font = Font(color="1F4E78", bold=True)
        sheet[f"B{row}"].alignment = LEFT
        sheet[f"B{row}"].border = BORDER
        sheet.merge_cells(f"C{row}:F{row}")
        sheet[f"C{row}"] = text
        sheet[f"C{row}"].alignment = LEFT
        sheet[f"C{row}"].border = BORDER
        sheet.row_dimensions[row].height = 34
        row += 1

    sheet.column_dimensions["A"].width = 3
    sheet.column_dimensions["B"].width = 21
    for column in ["C", "D", "E", "F"]:
        sheet.column_dimensions[column].width = 22
    return sheet


def main():
    workbook = load_workbook(TEMPLATE_PATH, keep_vba=True)
    for sheet_name in ["填写数据", "校验", "说明"]:
        if sheet_name in workbook.sheetnames:
            workbook.remove(workbook[sheet_name])

    data_sheet = rebuild_data_sheet(workbook)
    check_sheet = rebuild_check_sheet(workbook)
    guide_sheet = rebuild_guide_sheet(workbook)

    order = ["填写数据", "校验", "下拉选项", "配置表", "说明"]
    workbook._sheets = [workbook[name] for name in order]
    workbook.active = workbook.sheetnames.index("填写数据")
    data_sheet.sheet_properties.pageSetUpPr.fitToPage = True
    data_sheet.page_setup.fitToWidth = 1
    data_sheet.page_setup.fitToHeight = 0
    check_sheet.sheet_properties.pageSetUpPr.fitToPage = True
    guide_sheet.sheet_properties.pageSetUpPr.fitToPage = True

    apply_arial_9(workbook)
    workbook.save(TEMPLATE_PATH)
    print(f"Template rebuilt: {TEMPLATE_PATH}")


if __name__ == "__main__":
    main()
