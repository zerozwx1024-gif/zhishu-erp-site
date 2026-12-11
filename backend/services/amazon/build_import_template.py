from copy import copy
from math import ceil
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
from openpyxl.utils import column_index_from_string, get_column_letter
from openpyxl.worksheet.datavalidation import DataValidation


TEMPLATE_PATH = (
    Path(__file__).resolve().parent
    / "private"
    / "zhishu_erp_amazon_full_automation_import_template.xlsm"
)

MAX_ROW = 1004
FIRST_ROW = 5
LAST_COL = "BQ"
HELPER_FIRST_COL = "CA"
HELPER_LAST_COL = "CG"
HELPER_COLUMNS = ["CA", "CB", "CC", "CD", "CE", "CF", "CG"]

COLUMNS = [
    ("A", "msku", "MSKU *"),
    ("B", "owner_name", "归属人 *"),
    ("C", "department", "部门 *"),
    ("D", "group_name", "组名 *"),
    ("E", "store", "店铺 *"),
    ("F", "country", "国家 *"),
    ("G", "product_type", "新/老品 *"),
    ("H", "_import_status", "导入状态"),
    ("I", "_correction", "修改意见"),
    ("J", "ai_listing", "AI写listing *"),
    ("K", "upload_store", "上传店铺 *"),
    ("L", "restock_test", "发补货测试 *"),
    ("M", "sp_auto_fixed", "SP-自动-激-固定 *"),
    ("N", "sp_auto_pick", "SP-自动-捡 *"),
    ("O", "sp_manual_asin", "SP-手动-捡-asin品类 *"),
    ("P", "sp_manual_keyword", "SP-手动-捡-词-广泛+词组+精准 *"),
    ("Q", "sb_video", "SB-视频（暂不允许填写）"),
    ("R", "sd_asin", "SD-转化量-内容-asin品类 *"),
    ("S", "sd_audience", "SD-转化量-受众 *"),
    ("T", "sample_source", "样本来源"),
    ("U", "chinese_keyword", "中文核心关键词"),
    ("V", "english_keyword", "英文核心关键词"),
    ("W", "brand", "品牌"),
    ("X", "category_node", "类目节点"),
    ("Y", "price", "售价"),
    ("Z", "length_cm", "长cm"),
    ("AA", "width_cm", "宽cm"),
    ("AB", "height_cm", "高cm"),
    ("AC", "weight_g", "重量g"),
    ("AD", "quantity", "数量"),
    ("AE", "color", "颜色"),
    ("AF", "capacity", "容量"),
    ("AG", "size", "尺寸"),
    ("AH", "product_weight", "产品重量"),
    ("AI", "power", "功率"),
    ("AJ", "other", "其他"),
    ("AK", "manual_listing_title", "Listing数据标题"),
    ("AL", "manual_listing_point_1", "Listing数据五点1"),
    ("AM", "manual_listing_point_2", "Listing数据五点2"),
    ("AN", "manual_listing_point_3", "Listing数据五点3"),
    ("AO", "manual_listing_point_4", "Listing数据五点4"),
    ("AP", "manual_listing_point_5", "Listing数据五点5"),
    ("AQ", "manual_listing_keywords", "Listing数据ST词（换行分隔）"),
    ("AR", "sample_asin_1", "美国站第1个样本ASIN"),
    ("AS", "sample_asin_2", "美国站第2个样本ASIN"),
    ("AT", "sample_asin_3", "美国站第3个样本ASIN"),
    ("AU", "sample_asin_4", "沙特第1个竞品ASIN"),
    ("AV", "sample_asin_5", "沙特第2个竞品ASIN"),
    ("AW", "sample_asin_6", "阿联酋第1个竞品ASIN"),
    ("AX", "sample_asin_7", "阿联酋第2个竞品ASIN"),
    ("AY", "sample_brand", "样本品牌"),
    ("AZ", "sample_title", "样本标题"),
    ("BA", "sample_point_1", "样本五点1"),
    ("BB", "sample_point_2", "样本五点2"),
    ("BC", "sample_point_3", "样本五点3"),
    ("BD", "sample_point_4", "样本五点4"),
    ("BE", "sample_point_5", "样本五点5"),
    ("BF", "original_asin", "原链接的ASIN(老品)"),
    ("BG", "original_country", "原链接ASIN的国家(老品)"),
    ("BH", "image_1", "图片链接1(新品)"),
    ("BI", "image_2", "图片链接2(新品)"),
    ("BJ", "image_3", "图片链接3(新品)"),
    ("BK", "image_4", "图片链接4(新品)"),
    ("BL", "image_5", "图片链接5(新品)"),
    ("BM", "image_6", "图片链接6(新品)"),
    ("BN", "image_7", "图片链接7(新品)"),
    ("BO", "image_8", "图片链接8(新品)"),
    ("BP", "image_9", "图片链接9(新品)"),
    ("BQ", "restock_test_asin", "ASIN"),
]

GROUPS = [
    (
        "A3:G3",
        "商品基础必填数据",
        "5C3A64",
        "填写商品的基础必填信息。MSKU、归属人、店铺和新/老品必须填写；"
        "部门、组名、国家根据归属人与店铺配置自动带出，请勿手工修改。",
    ),
    (
        "H3:I3",
        "辅助编写",
        "8A4A22",
        "系统根据当前填写内容自动判断导入状态，并汇总所有校验错误。"
        "请根据修改意见调整对应单元格。",
    ),
    (
        "J3:S3",
        "流程开关",
        "3E6E43",
        "根据本次需要执行的流程选择“开”或“关”。AI写listing、上传店铺、"
        "发补货测试以及各广告类型均需明确选择；SB-视频目前仅保留占位，不允许填写。",
    ),
    (
        "T3",
        "样本来源",
        "8A3C63",
        "AI写listing开启时必填：抓取样本ASIN，或直接提供品牌、标题和五点；关闭时留空。",
    ),
    (
        "U3:W3",
        "商品基础选填数据",
        "7C5B24",
        "中文核心关键词在AI写listing开启时禁用，任一广告开关开启时必须填写；"
        "英文核心关键词仅在AI写listing开启、上传店铺关闭且未开启广告时填写；"
        "品牌在上传店铺或AI写listing开启且未开启广告时填写。",
    ),
    (
        "X3:AC3",
        "上传店铺资料",
        "536B2D",
        "上传店铺开启时填写类目节点、售价、长宽高和重量。这些资料用于生成店铺上传文件。",
    ),
    (
        "AD3:AJ3",
        "产品属性（选填）",
        "704735",
        "填写数量、颜色、容量、尺寸、产品重量、功率和其他补充属性。"
        "这些字段均为选填；AI写listing关闭时整组保持空白。",
    ),
    (
        "AK3:AQ3",
        "Listing数据（AI关+上传开）",
        "7A3558",
        "当已经自己编写好了listing数据，或从其他途径让AI生成好了listing数据，"
        "不再需要生成listing数据，但是需要帮忙上传到店铺时，需要直接提供listing数据。"
        "本组标题、5条五点和ST词全部必填。",
    ),
    (
        "AR3:AX3",
        "样本ASIN（AI开+ASIN抓取）",
        "2D5E78",
        "AI写listing开启且样本来源选择“样本ASIN处抓取”时填写。"
        "请按页面列出的站点位置填写竞品ASIN，至少填写一个有效ASIN。",
    ),
    (
        "AY3:BE3",
        "样本内容（AI开+直接提供）",
        "5E3A79",
        "AI写listing开启且样本来源选择“直接提供样本数据”时填写。"
        "样本品牌、样本标题和五条样本五点均为必填。",
    ),
    (
        "BF3:BG3",
        "原链接（上传开+老品）",
        "8A303B",
        "上传店铺开启且商品为老品时填写。提供原链接ASIN和对应国家，"
        "供系统抓取图片和视频来源。",
    ),
    (
        "BH3:BP3",
        "新品图片（上传开+新品）",
        "2F6950",
        "上传店铺开启且商品为新品时填写。第1张图片为主图，必须填写；"
        "其余图片可按需补充，最多9张。",
    ),
    (
        "BQ3",
        "发补货测试完成数据",
        "6D4F19",
        "填写测试完成后的ASIN，广告和视频流程使用；FNSKU与仓储由影刀回写。",
    ),
]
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
ERROR_SIDE = Side(style="thin", color="FFFF0000")
BORDER = Border(
    left=THIN_SIDE,
    right=THIN_SIDE,
    top=THIN_SIDE,
    bottom=THIN_SIDE,
)
ERROR_BORDER = Border(
    left=ERROR_SIDE,
    right=ERROR_SIDE,
    top=ERROR_SIDE,
    bottom=ERROR_SIDE,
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
    prompt="",
    show_error_message=True,
):
    validation = DataValidation(
        type=validation_type,
        formula1=formula1,
        operator=operator,
        allow_blank=True,
        showErrorMessage=show_error_message,
        showInputMessage=True,
        errorStyle="stop",
        errorTitle="填写不符合规则",
        error=message,
        promptTitle="填写提示",
        prompt=prompt,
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
    border=None,
    stop_if_true=False,
):
    priority = getattr(sheet, "_next_cf_priority", 1)
    sheet._next_cf_priority = priority + 1
    rule = FormulaRule(
        formula=[formula],
        fill=fill,
        font=font,
        border=border,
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
    error_border=True,
    row_active=None,
):
    add_conditional(
        sheet,
        cell_range,
        f"AND(NOT({enabled_formula}),LEN(TRIM({first_cell}5))=0)",
        DISABLED_FILL,
        font=WHITE_FONT,
        stop_if_true=True,
    )
    def conditional(*conditions):
        if row_active:
            conditions = (row_active, *conditions)
        return "AND(" + ",".join(conditions) + ")"

    add_conditional(
        sheet,
        cell_range,
        conditional(
            f"NOT({enabled_formula})",
            f"LEN(TRIM({first_cell}5))>0",
        ),
        DISABLED_FILL,
        font=WHITE_FONT,
        border=ERROR_BORDER if error_border else None,
        stop_if_true=True,
    )
    if required:
        add_conditional(
            sheet,
            cell_range,
            conditional(
                enabled_formula,
                f"LEN(TRIM({first_cell}5))=0",
            ),
            None,
            border=ERROR_BORDER if error_border else None,
        )


def field_ref(column, label):
    return f"{column}列 {label}"


def range_ref(start, end, label):
    return f"{start}:{end}列 {label}"


def template_column_width(column):
    return 22 if column_index_from_string(column) > column_index_from_string(LAST_COL) else 13


def add_prompt_validation(sheet, column, prompt):
    add_validation(
        sheet,
        "custom",
        "TRUE",
        f"{column}{FIRST_ROW}:{column}{MAX_ROW}",
        "",
        prompt=prompt,
        show_error_message=False,
    )


def group_color_for_column(column):
    index = column_index_from_string(column)
    for cell_range, _title, color, _description in GROUPS:
        start, _, end = cell_range.replace("3", "").partition(":")
        if not end:
            end = start
        if column_index_from_string(start) <= index <= column_index_from_string(end):
            return color
    return "3F3F3F"


def group_columns(cell_range):
    start, _, end = cell_range.replace("3", "").partition(":")
    if not end:
        end = start
    return [
        get_column_letter(index)
        for index in range(
            column_index_from_string(start),
            column_index_from_string(end) + 1,
        )
    ]


def apply_group_widths(sheet):
    for cell_range, title, _color, description in GROUPS:
        columns = group_columns(cell_range)
        units = sum(
            2 if ord(character) > 127 else 1
            for character in f"{title}{description}"
        )
        required_total = ceil(units / 3 * 1.08)
        width = max(13, min(30, ceil(required_total / len(columns))))
        for column in columns:
            sheet.column_dimensions[column].width = width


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
        f'LEN(TRIM($A{row}&$B{row}&$C{row}&$D{row}&$E{row}&$F{row}&$G{row}))>0'
    )
    switch_required = "&".join(
        f'IF(${column}{row}="","{field_ref(column, label)}不能为空 ","")'
        for column, label in [
            ("J", "AI写listing"),
            ("K", "上传店铺"),
            ("L", "发补货测试"),
            ("M", "SP-自动-激-固定"),
            ("N", "SP-自动-捡"),
            ("O", "SP-手动-捡-asin品类"),
            ("P", "SP-手动-捡-词-广泛+词组+精准"),
            ("R", "SD-转化量-内容-asin品类"),
            ("S", "SD-转化量-受众"),
        ]
    )
    fixed_required = "&".join(
        f'IF(${column}{row}="","{field_ref(column, label)}不能为空 ","")'
        for column, label in [
            ("A", "MSKU"),
            ("B", "归属人"),
            ("C", "部门"),
            ("D", "组名"),
            ("E", "店铺"),
            ("F", "国家"),
            ("G", "新/老品"),
        ]
    )
    upload_required = "&".join(
        f'IF(${column}{row}="","{field_ref(column, label)}不能为空 ","")'
        for column, label in [
            ("X", "类目节点"),
            ("Y", "售价"),
            ("Z", "长cm"),
            ("AA", "宽cm"),
            ("AB", "高cm"),
            ("AC", "重量g"),
        ]
    )
    manual_required = "&".join(
        f'IF(${column}{row}="","{field_ref(column, label)}不能为空 ","")'
        for column, label in [
            ("AK", "Listing数据标题"),
            ("AL", "Listing数据五点1"),
            ("AM", "Listing数据五点2"),
            ("AN", "Listing数据五点3"),
            ("AO", "Listing数据五点4"),
            ("AP", "Listing数据五点5"),
            ("AQ", "Listing数据ST词"),
        ]
    )
    sample_content_required = "&".join(
        f'IF(${column}{row}="","{field_ref(column, label)}不能为空 ","")'
        for column, label in [
            ("AY", "样本品牌"),
            ("AZ", "样本标题"),
            ("BA", "样本五点1"),
            ("BB", "样本五点2"),
            ("BC", "样本五点3"),
            ("BD", "样本五点4"),
            ("BE", "样本五点5"),
        ]
    )
    any_ad_open = (
        f'OR($M{row}="开",$N{row}="开",$O{row}="开",$P{row}="开",'
        f'$R{row}="开",$S{row}="开")'
    )
    ad_active = (
        f'AND($J{row}="关",$K{row}="关",$L{row}="关",{any_ad_open})'
    )

    return {
        "CA": f'=IF(OR($A{row}="",$E{row}=""),"",$A{row}&"|"&$E{row})',
        "CB": (
            f'=IF({row_active},TRIM('
            f'{fixed_required}&{switch_required}'
            f'),"")'
        ),
        "CC": (
            f'=IF($CA{row}="","",'
            f'IF(COUNTIF($CA$5:$CA${MAX_ROW},$CA{row})>1,'
            f'"{field_ref("A", "MSKU")} + {field_ref("E", "店铺")}重复",""))'
        ),
        "CD": (
            f'=IF({row_active},TRIM('
            f'IF($J{row}="开",TRIM('
            f'IF($T{row}="","{field_ref("T", "样本来源")}不能为空 ","")&'
            f'IF(AND($T{row}="样本ASIN处抓取",COUNTA($AR{row}:$AX{row})=0),'
            f'"{range_ref("AR", "AX", "样本ASIN")}至少填写1个 ","")&'
            f'IF(AND($T{row}="直接提供样本数据",COUNTA($AY{row}:$BE{row})<>7),'
            f'{sample_content_required},"")'
            f'),"")&'
            f'IF(AND({any_ad_open},$U{row}=""),'
            f'"{field_ref("U", "中文核心关键词")}不能为空 ","")&'
            f'IF(AND($J{row}="开",$K{row}<>"开",NOT({any_ad_open}),$V{row}=""),'
            f'"{field_ref("V", "英文核心关键词")}不能为空 ","")&'
            f'IF(AND(OR($J{row}="开",$K{row}="开"),NOT({any_ad_open}),$W{row}=""),'
            f'"{field_ref("W", "品牌")}不能为空 ","")&'
            f'IF(AND($J{row}="关",$K{row}="开"),{manual_required},"")&'
            f'IF($K{row}="开",TRIM({upload_required}&'
            f'IF(AND($G{row}="老品",$BF{row}=""),"{field_ref("BF", "原链接ASIN")}不能为空 ","")&'
            f'IF(AND($G{row}="老品",$BG{row}=""),"{field_ref("BG", "原链接国家")}不能为空 ","")&'
            f'IF(AND($G{row}="新品",$BH{row}=""),"{field_ref("BH", "新品第1个图片链接")}不能为空 ","")'
            f'),"")&'
            f'IF({ad_active},IF($BQ{row}="","{field_ref("BQ", "ASIN")}不能为空 ",""),"")'
            f'),"")'
        ),
        "CE": (
            f'=IF({row_active},TRIM('
            f'IF(AND($BF{row}<>"",NOT(AND(LEN($BF{row})=10,LEFT($BF{row},1)="B"))),'
            f'"{field_ref("BF", "原链接ASIN")}应为10位且以B开头 ","")&'
            f'IF(AND($BQ{row}<>"",NOT(AND(LEN($BQ{row})=10,LEFT($BQ{row},1)="B"))),'
            f'"{field_ref("BQ", "ASIN")}应为10位且以B开头 ","")&'
            f'IF(OR('
            + ",".join(
                f'AND(${column}{row}<>"",NOT(AND(LEN(${column}{row})=10,LEFT(${column}{row},1)="B")))'
                for column in ["AR", "AS", "AT", "AU", "AV", "AW", "AX"]
            )
            + f'),"{range_ref("AR", "AX", "样本ASIN")}格式不正确","")'
            f'),"")'
        ),
        "CF": (
            f'=IF({row_active},TRIM('
            f'IF($Q{row}<>"","{field_ref("Q", "SB-视频")}必须留空 ","")&'
            f'IF(AND($J{row}="开",$T{row}="样本ASIN处抓取",COUNTA($AY{row}:$BE{row})>0),'
            f'"{range_ref("AY", "BE", "样本内容")}必须留空 ","")&'
            f'IF(AND($J{row}="开",$T{row}="直接提供样本数据",COUNTA($AR{row}:$AX{row})>0),'
            f'"{range_ref("AR", "AX", "样本ASIN")}必须留空 ","")&'
            f'IF(AND($K{row}="开",$G{row}="老品",COUNTA($BH{row}:$BP{row})>0),'
            f'"{range_ref("BH", "BP", "新品图片")}必须留空 ","")&'
            f'IF(AND($K{row}="开",$G{row}="新品",COUNTA($BF{row}:$BG{row})>0),'
            f'"{range_ref("BF", "BG", "原链接")}必须留空 ","")'
            f'),"")'
        ),
        "CG": (
            f'=IF({row_active},TRIM($CB{row}&" "&$CC{row}&" "&$CD{row}&" "&'
            f'$CE{row}&" "&$CF{row}),"")'
        ),
        "H": (
            f'=IF({row_active},IF(AND($CB{row}="",$CC{row}="",'
            f'$CD{row}="",$CE{row}="",$CF{row}=""),"可导入","需修正"),"")'
        ),
        "I": f'=$CG{row}',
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
        "先填写A-G商品基础必填数据，再填写J-S流程开关；"
        "黑色单元格表示当前禁用；红色边框表示需要修正；"
        "第5行以后支持整行删除。"
    )
    sheet["A2"].fill = NOTE_FILL
    sheet["A2"].font = Font(color="1F2937", size=10)
    sheet["A2"].alignment = LEFT
    sheet.row_dimensions[2].height = 30

    for cell_range, title, color, description in GROUPS:
        if ":" in cell_range:
            sheet.merge_cells(cell_range)
        start = cell_range.split(":", 1)[0]
        sheet[start] = f"{title}\n{description}"
        sheet[start].fill = PatternFill(
            fill_type="solid",
            fgColor=f"FF{color}",
            bgColor=f"FF{color}",
        )
        sheet[start].font = Font(color="FFFFFF", bold=True, size=9)
        sheet[start].alignment = LEFT
        sheet[start].border = BORDER
    sheet.row_dimensions[3].height = 60

    for column, _field, label in COLUMNS:
        cell = sheet[f"{column}4"]
        cell.value = header_value(label)
        color = group_color_for_column(column)
        cell.fill = PatternFill(
            fill_type="solid",
            fgColor=f"FF{color}",
            bgColor=f"FF{color}",
        )
        cell.font = HEADER_FONT
        cell.alignment = CENTER
        cell.border = BORDER
        sheet.column_dimensions[column].width = (
            template_column_width(column)
        )
    sheet.row_dimensions[4].height = 54
    apply_group_widths(sheet)

    for row in range(FIRST_ROW, MAX_ROW + 1):
        sheet[f"C{row}"] = (
            f'=IF($B{row}="","",IFERROR('
            f'INDEX(OwnerDepartmentList,MATCH($B{row},OwnerNameList,0)),""))'
        )
        sheet[f"D{row}"] = (
            f'=IF($B{row}="","",IFERROR('
            f'INDEX(OwnerGroupList,MATCH($B{row},OwnerNameList,0)),""))'
        )
        sheet[f"F{row}"] = (
            f'=IF($E{row}="","",IFERROR('
            f'INDEX(StoreCountryList,MATCH($E{row},StoreNameList,0)),""))'
        )
        for column, value in build_formulas(row).items():
            sheet[f"{column}{row}"] = value

    for row in sheet.iter_rows(
        min_row=FIRST_ROW,
        max_row=MAX_ROW,
        min_col=1,
        max_col=column_index_from_string(HELPER_LAST_COL),
    ):
        for cell in row:
            cell.border = BORDER
            cell.alignment = LEFT
            cell.protection = Protection(locked=False)
        sheet.row_dimensions[row[0].row].height = 24

    for column in ["C", "D", "F"]:
        for cell in sheet[column][FIRST_ROW - 1 : MAX_ROW]:
            cell.fill = AUTO_FILL
            cell.protection = Protection(locked=True)
    for cell in sheet["Q"][FIRST_ROW - 1 : MAX_ROW]:
        cell.fill = copy(DISABLED_FILL)
        cell.font = copy(WHITE_FONT)
        cell.protection = Protection(locked=True)
    for column in ["H", "I", *HELPER_COLUMNS]:
        for cell in sheet[column][FIRST_ROW - 1 : MAX_ROW]:
            cell.fill = HELPER_FILL
            cell.protection = Protection(locked=True)
            cell.alignment = LEFT
    for column in HELPER_COLUMNS:
        sheet.column_dimensions[column].width = 22
        sheet.column_dimensions[column].hidden = True

    sheet.protection.sheet = True
    sheet.protection.deleteRows = False

    for column in ["J", "K", "L", "M", "N", "O", "P", "R", "S"]:
        add_validation(
            sheet,
            "list",
            "OnOffList",
            f"{column}{FIRST_ROW}:{column}{MAX_ROW}",
            "请选择“开”或“关”",
            prompt="请选择“开”或“关”。任一流程开关填写后，其余流程开关也必须明确选择。",
        )
    add_validation(
        sheet,
        "custom",
        f'Q{FIRST_ROW}=""',
        f"Q{FIRST_ROW}:Q{MAX_ROW}",
        "SB-视频暂不允许填写",
        prompt="SB-视频目前不允许填写，请保持空白。",
    )
    add_validation(
        sheet,
        "list",
        f'INDIRECT(IF($J{FIRST_ROW}="开","SampleSourceList","BlankList"))',
        f"T{FIRST_ROW}:T{MAX_ROW}",
        "AI写listing开启时请选择样本来源",
        prompt="AI写listing开启时选择“样本ASIN处抓取”或“直接提供样本数据”；关闭时保持空白。",
    )
    add_validation(
        sheet,
        "list",
        "OwnerList",
        f"B{FIRST_ROW}:B{MAX_ROW}",
        "请从归属人下拉框选择",
        prompt="请从归属人下拉框选择；部门与组名会根据归属人自动带出。",
    )
    add_validation(
        sheet,
        "list",
        "StoreList",
        f"E{FIRST_ROW}:E{MAX_ROW}",
        "请从店铺下拉框选择",
        prompt="请从店铺下拉框选择；国家会根据店铺自动带出。",
    )
    add_validation(
        sheet,
        "list",
        "NewOldList",
        f"G{FIRST_ROW}:G{MAX_ROW}",
        "请选择“新品”或“老品”",
        prompt="请选择“新品”或“老品”。老品填写原链接，新品填写图片链接。",
    )
    add_validation(
        sheet,
        "list",
        "BrandList",
        f"W{FIRST_ROW}:W{MAX_ROW}",
        "请从品牌下拉框选择",
        prompt="选择品牌。若已开启任一广告开关，此单元格保持空白。",
    )
    add_validation(
        sheet,
        "decimal",
        "0",
        f"X{FIRST_ROW}:AC{MAX_ROW}",
        "请填写不小于0的数字",
        operator="greaterThanOrEqual",
        prompt="上传店铺开启时必填，填写不小于0的数字。",
    )
    add_validation(
        sheet,
        "whole",
        "0",
        f"AD{FIRST_ROW}:AD{MAX_ROW}",
        "请填写不小于0的整数",
        operator="greaterThanOrEqual",
        prompt="选填数量；AI写listing关闭时本单元格保持空白。",
    )

    ad_data_enabled = (
        f'AND($J{FIRST_ROW}="关",$K{FIRST_ROW}="关",'
        f'$L{FIRST_ROW}="关",OR('
        f'$M{FIRST_ROW}="开",$N{FIRST_ROW}="开",'
        f'$O{FIRST_ROW}="开",$P{FIRST_ROW}="开",'
        f'$R{FIRST_ROW}="开",$S{FIRST_ROW}="开"))'
    )
    any_ad_open = (
        f'OR($M{FIRST_ROW}="开",$N{FIRST_ROW}="开",'
        f'$O{FIRST_ROW}="开",$P{FIRST_ROW}="开",'
        f'$R{FIRST_ROW}="开",$S{FIRST_ROW}="开")'
    )
    ai_enabled = f'$J{FIRST_ROW}="开"'
    upload_enabled = f'$K{FIRST_ROW}="开"'
    chinese_enabled = any_ad_open
    english_enabled = (
        f'AND({ai_enabled},NOT({upload_enabled}),NOT({any_ad_open}))'
    )
    brand_enabled = (
        f'AND(OR({ai_enabled},{upload_enabled}),NOT({any_ad_open}))'
    )
    attributes_enabled = ai_enabled
    manual_enabled = (
        f'AND($J{FIRST_ROW}="关",$K{FIRST_ROW}="开")'
    )
    sample_asin_enabled = (
        f'AND($J{FIRST_ROW}="开",'
        f'$T{FIRST_ROW}="样本ASIN处抓取")'
    )
    sample_content_enabled = (
        f'AND($J{FIRST_ROW}="开",'
        f'$T{FIRST_ROW}="直接提供样本数据")'
    )
    original_enabled = (
        f'AND({upload_enabled},$G{FIRST_ROW}="老品")'
    )
    images_enabled = (
        f'AND({upload_enabled},$G{FIRST_ROW}="新品")'
    )

    add_validation(
        sheet,
        "custom",
        enabled_or_blank("U", chinese_enabled),
        f"U{FIRST_ROW}:U{MAX_ROW}",
        "任一广告开关开启时中文核心关键词必填，其他流程禁用",
        prompt="任一广告开关开启时填写；其他流程保持空白。",
    )
    add_validation(
        sheet,
        "custom",
        enabled_or_blank("V", english_enabled),
        f"V{FIRST_ROW}:V{MAX_ROW}",
        "上传店铺或任一广告开关开启时英文核心关键词禁用",
        prompt="仅在AI写listing开启、上传店铺关闭且未开启任一广告时填写。",
    )
    for column in ["X", "Y", "Z", "AA", "AB", "AC"]:
        add_validation(
            sheet,
            "custom",
            enabled_or_blank(column, upload_enabled),
            f"{column}{FIRST_ROW}:{column}{MAX_ROW}",
            "只有上传店铺开启时才能填写该字段",
            prompt="上传店铺开启时必填；上传店铺关闭时保持空白。",
        )
    for column in ["AD", "AE", "AF", "AG", "AH", "AI", "AJ"]:
        add_validation(
            sheet,
            "custom",
            enabled_or_blank(column, attributes_enabled),
            f"{column}{FIRST_ROW}:{column}{MAX_ROW}",
            "AI写listing关闭时产品属性禁用",
            prompt="产品属性均为选填；仅在AI写listing开启时填写，其他流程保持空白。",
        )
    for column in ["AK", "AL", "AM", "AN", "AO", "AP", "AQ"]:
        add_validation(
            sheet,
            "custom",
            enabled_or_blank(column, manual_enabled),
            f"{column}{FIRST_ROW}:{column}{MAX_ROW}",
            "只有AI关闭且上传店铺开启时才能填写",
            prompt="AI写listing关闭且上传店铺开启时必填；标题、五点和ST词均需提供。",
        )
    for column in ["AR", "AS", "AT", "AU", "AV", "AW", "AX"]:
        add_validation(
            sheet,
            "custom",
            asin_enabled_formula(column, sample_asin_enabled),
            f"{column}{FIRST_ROW}:{column}{MAX_ROW}",
            "当前模式下该样本ASIN禁用，或ASIN格式不正确",
            prompt="仅样本来源为“样本ASIN处抓取”时填写；ASIN应为10位且以B开头。",
        )
    add_validation(
        sheet,
        "custom",
        enabled_or_blank("AY", sample_content_enabled),
        f"AY{FIRST_ROW}:AY{MAX_ROW}",
        "只有直接提供样本数据时才能填写",
        prompt="样本来源为“直接提供样本数据”时，样本品牌、标题和五条五点均必填。",
    )
    for column in ["AY", "AZ", "BA", "BB", "BC", "BD", "BE"]:
        add_validation(
            sheet,
            "custom",
            enabled_or_blank(column, sample_content_enabled),
            f"{column}{FIRST_ROW}:{column}{MAX_ROW}",
            "只有直接提供样本数据时才能填写",
            prompt="仅样本来源为“直接提供样本数据”时填写，并保持七项内容完整。",
        )
    add_validation(
        sheet,
        "custom",
        asin_enabled_formula("BF", original_enabled),
        f"BF{FIRST_ROW}:BF{MAX_ROW}",
        "只有上传店铺开启且为老品时才能填写，ASIN应为10位且以B开头",
        prompt="上传店铺开启且为老品时必填；ASIN应为10位且以B开头。",
    )
    add_validation(
        sheet,
        "list",
        f'INDIRECT(IF({original_enabled},"SourceCountryList","BlankList"))',
        f"BG{FIRST_ROW}:BG{MAX_ROW}",
        "只有上传店铺开启且为老品时才能选择原链接国家",
        prompt="上传店铺开启且为老品时，选择原链接ASIN所在国家。",
    )
    for column in ["BH", "BI", "BJ", "BK", "BL", "BM", "BN", "BO", "BP"]:
        add_validation(
            sheet,
            "custom",
            enabled_or_blank(column, images_enabled),
            f"{column}{FIRST_ROW}:{column}{MAX_ROW}",
            "只有上传店铺开启且为新品时才能填写图片链接",
            prompt="上传店铺开启且为新品时填写；第1张为主图，必须填写，其余最多8张。",
        )
    add_validation(
        sheet,
        "custom",
        asin_enabled_formula("BQ", ad_data_enabled),
        f"BQ{FIRST_ROW}:BQ{MAX_ROW}",
        "只有广告流程单独开启时才能填写，ASIN应为10位且以B开头",
        prompt="广告流程单独开启时必填；填写发补货测试抓取到的10位有效ASIN。",
    )

    row_started = (
        f"LEN(TRIM($A{FIRST_ROW}&$B{FIRST_ROW}&$C{FIRST_ROW}&$D{FIRST_ROW}&"
        f"$E{FIRST_ROW}&$F{FIRST_ROW}&$G{FIRST_ROW}))>0"
    )
    for column in ["A", "B", "C", "D", "E", "F", "G", "J", "K", "L", "M", "N", "O", "P", "R", "S"]:
        add_conditional(
            sheet,
            f"{column}{FIRST_ROW}:{column}{MAX_ROW}",
            f"AND({row_started},LEN(TRIM({column}{FIRST_ROW}))=0)",
            None,
            border=ERROR_BORDER,
        )

    apply_disabled_range(
        sheet,
        f"T{FIRST_ROW}:T{MAX_ROW}",
        ai_enabled,
        "T",
        required=True,
        row_active=row_started,
    )
    apply_disabled_range(
        sheet,
        f"U{FIRST_ROW}:U{MAX_ROW}",
        chinese_enabled,
        "U",
        required=True,
        row_active=row_started,
    )
    apply_disabled_range(
        sheet,
        f"V{FIRST_ROW}:V{MAX_ROW}",
        english_enabled,
        "V",
        required=True,
        row_active=row_started,
    )
    apply_disabled_range(
        sheet,
        f"W{FIRST_ROW}:W{MAX_ROW}",
        brand_enabled,
        "W",
        required=True,
        row_active=row_started,
    )
    apply_disabled_range(
        sheet,
        f"X{FIRST_ROW}:AC{MAX_ROW}",
        upload_enabled,
        "X",
        required=True,
        row_active=row_started,
    )
    apply_disabled_range(
        sheet,
        f"AD{FIRST_ROW}:AJ{MAX_ROW}",
        attributes_enabled,
        "AD",
        row_active=row_started,
    )
    apply_disabled_range(
        sheet,
        f"AK{FIRST_ROW}:AQ{MAX_ROW}",
        manual_enabled,
        "AK",
        required=True,
        row_active=row_started,
    )
    apply_disabled_range(
        sheet,
        f"AR{FIRST_ROW}:AX{MAX_ROW}",
        sample_asin_enabled,
        "AR",
        row_active=row_started,
    )
    add_conditional(
        sheet,
        f"AR{FIRST_ROW}:AX{MAX_ROW}",
        f"AND({sample_asin_enabled},COUNTA($AR{FIRST_ROW}:$AX{FIRST_ROW})=0)",
        None,
        border=ERROR_BORDER,
    )
    apply_disabled_range(
        sheet,
        f"AY{FIRST_ROW}:BE{MAX_ROW}",
        sample_content_enabled,
        "AY",
        required=True,
        row_active=row_started,
    )
    apply_disabled_range(
        sheet,
        f"BF{FIRST_ROW}:BG{MAX_ROW}",
        original_enabled,
        "BF",
        required=True,
        row_active=row_started,
    )
    apply_disabled_range(
        sheet,
        f"BH{FIRST_ROW}:BP{MAX_ROW}",
        images_enabled,
        "BH",
        row_active=row_started,
    )
    add_conditional(
        sheet,
        f"BH{FIRST_ROW}:BH{MAX_ROW}",
        f"AND({images_enabled},LEN(TRIM(BH{FIRST_ROW}))=0)",
        None,
        border=ERROR_BORDER,
    )
    apply_disabled_range(
        sheet,
        f"BQ{FIRST_ROW}:BQ{MAX_ROW}",
        ad_data_enabled,
        "BQ",
        row_active=row_started,
    )
    add_conditional(
        sheet,
        f"BQ{FIRST_ROW}:BQ{MAX_ROW}",
        f"AND({ad_data_enabled},LEN(TRIM(BQ{FIRST_ROW}))=0)",
        None,
        border=ERROR_BORDER,
    )
    add_conditional(
        sheet,
        f"Q{FIRST_ROW}:Q{MAX_ROW}",
        "TRUE",
        DISABLED_FILL,
        font=WHITE_FONT,
    )
    add_conditional(
        sheet,
        f"Q{FIRST_ROW}:Q{MAX_ROW}",
        f"LEN(TRIM(Q{FIRST_ROW}))>0",
        None,
        border=ERROR_BORDER,
    )
    add_conditional(
        sheet,
        f"I{FIRST_ROW}:I{MAX_ROW}",
        f"LEN(I{FIRST_ROW})>0",
        None,
        font=ERROR_FONT,
    )
    add_conditional(
        sheet,
        f"H{FIRST_ROW}:H{MAX_ROW}",
        f'H{FIRST_ROW}="可导入"',
        SUCCESS_FILL,
        font=SUCCESS_FONT,
        stop_if_true=True,
    )
    add_conditional(
        sheet,
        f"H{FIRST_ROW}:H{MAX_ROW}",
        f'H{FIRST_ROW}="需修正"',
        WARNING_FILL,
        font=ERROR_FONT,
        stop_if_true=True,
    )
    for column in ["BF", "BQ", "AR", "AS", "AT", "AU", "AV", "AW", "AX"]:
        validation = (
            f"AND(LEN(TRIM({column}{FIRST_ROW}))>0,"
            f"NOT(AND(LEN(TRIM({column}{FIRST_ROW}))=10,"
            f'LEFT(TRIM({column}{FIRST_ROW}),1)="B")))'
        )
        add_conditional(
            sheet,
            f"{column}{FIRST_ROW}:{column}{MAX_ROW}",
            validation,
            None,
            border=ERROR_BORDER,
        )
    add_conditional(
        sheet,
        f"A{FIRST_ROW}:A{MAX_ROW}",
        f'AND($A{FIRST_ROW}<>"",$E{FIRST_ROW}<>"",'
        f'COUNTIFS($A$5:$A${MAX_ROW},$A{FIRST_ROW},'
        f'$E$5:$E${MAX_ROW},$E{FIRST_ROW})>1)',
        None,
        border=ERROR_BORDER,
    )
    add_conditional(
        sheet,
        f"E{FIRST_ROW}:E{MAX_ROW}",
        f'AND($A{FIRST_ROW}<>"",$E{FIRST_ROW}<>"",'
        f'COUNTIFS($A$5:$A${MAX_ROW},$A{FIRST_ROW},'
        f'$E$5:$E${MAX_ROW},$E{FIRST_ROW})>1)',
        None,
        border=ERROR_BORDER,
    )
    for column in ["J", "K", "L", "M", "N", "O", "P", "R", "S"]:
        add_conditional(
            sheet,
            f"{column}{FIRST_ROW}:{column}{MAX_ROW}",
            f'AND(LEN(TRIM({column}{FIRST_ROW}))>0,'
            f'{column}{FIRST_ROW}<>"开",{column}{FIRST_ROW}<>"关")',
            None,
            border=ERROR_BORDER,
        )
    add_conditional(
        sheet,
        f"G{FIRST_ROW}:G{MAX_ROW}",
        f'AND(LEN(TRIM(G{FIRST_ROW}))>0,'
        f'G{FIRST_ROW}<>"新品",G{FIRST_ROW}<>"老品")',
        None,
        border=ERROR_BORDER,
    )
    add_conditional(
        sheet,
        f"W{FIRST_ROW}:W{MAX_ROW}",
        f'AND(LEN(TRIM(W{FIRST_ROW}))>0,COUNTIF(BrandList,W{FIRST_ROW})=0)',
        None,
        border=ERROR_BORDER,
    )
    for column in ["X", "Y", "Z", "AA", "AB", "AC"]:
        add_conditional(
            sheet,
            f"{column}{FIRST_ROW}:{column}{MAX_ROW}",
            f"AND(LEN({column}{FIRST_ROW})>0,"
            f"OR(COUNT({column}{FIRST_ROW})=0,{column}{FIRST_ROW}<0))",
            None,
            border=ERROR_BORDER,
        )
    add_conditional(
        sheet,
        f"AD{FIRST_ROW}:AD{MAX_ROW}",
        f"AND(LEN(AD{FIRST_ROW})>0,"
        f"OR(COUNT(AD{FIRST_ROW})=0,AD{FIRST_ROW}<0,"
        f"INT(AD{FIRST_ROW})<>AD{FIRST_ROW}))",
        None,
        border=ERROR_BORDER,
    )
    for column in ["AR", "AS", "AT", "AU", "AV", "AW", "AX"]:
        add_conditional(
            sheet,
            f"{column}{FIRST_ROW}:{column}{MAX_ROW}",
            f'AND(LEN(TRIM({column}{FIRST_ROW}))>0,'
            f'COUNTIF($AR{FIRST_ROW}:$AX{FIRST_ROW},{column}{FIRST_ROW})>1)',
            None,
            border=ERROR_BORDER,
        )
    add_prompt_validation(
        sheet,
        "A",
        "填写商品 MSKU。MSKU 与店铺组合不能重复，流程开关填写后本列必须完整。",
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
        ("总数据行", "=COUNTA('填写数据'!$A$5:$A$1004)", "已填写MSKU的行数"),
        (
            "可导入",
            "=COUNTIF('填写数据'!$H$5:$H$1004,\"可导入\")",
            "通过全部校验",
        ),
        (
            "需修正",
            "=COUNTIF('填写数据'!$H$5:$H$1004,\"需修正\")",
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
        ("固定必填", "MSKU、归属人、部门、组名、店铺、国家、新/老品必须填写。部门和组名按归属人自动带出，国家按店铺自动带出。"),
        ("流程开关", "AI写listing、上传店铺、发补货测试以及6个广告开关必须选择“开”或“关”；SB-视频暂不允许填写。"),
        ("AI写listing=开", "中文核心关键词禁用；英文关键词和品牌在未开启广告时填写。样本来源必填，选择“样本ASIN处抓取”时至少填写1个样本ASIN；选择“直接提供样本数据”时，样本品牌、标题和5条五点必填。"),
        ("上传店铺=开", "必须填写类目节点、售价、长宽高和重量。中文、英文关键词禁用；品牌在不含广告流程时填写。新品第1张图片为主图；老品必须填写原链接ASIN和国家。"),
        ("AI关+上传开", "Listing数据标题、五点1-5和ST词全部必填。"),
        ("仅广告流程", "任一广告开关为“开”时，中文核心关键词和ASIN必填；英文关键词和品牌禁用。"),
        ("产品属性", "数量、颜色、容量、尺寸、产品重量、功率、其他仅在AI写listing开启时填写，均为选填。"),
        ("校验提示", "自动校验只保留“导入状态”和“修改意见”；存在错误的单元格显示红色边框，点击单元格可查看填写提示。"),
        ("自动带出", "部门、组名、国家为灰色公式列，不要手工修改。"),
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


def rebuild_config_sheet(workbook):
    old_sheet = workbook["配置表"]
    rows = []
    for row in old_sheet.iter_rows(
        min_row=4,
        max_row=1000,
        min_col=1,
        max_col=5,
        values_only=True,
    ):
        values = [copy(value) if value is not None else None for value in row]
        if any(value not in (None, "") for value in values):
            rows.append(values)
    sheet_index = workbook.sheetnames.index("配置表")
    workbook.remove(old_sheet)
    sheet = workbook.create_sheet("配置表", sheet_index)
    sheet.sheet_view.showGridLines = False
    sheet.freeze_panes = "D4"
    sheet.merge_cells("A1:E1")
    sheet.merge_cells("A2:E2")
    sheet["A1"] = "运营人员、店铺与国家配置"
    sheet["A1"].fill = HEADER_FILL
    sheet["A1"].font = Font(color="FFFFFF", bold=True, size=20)
    sheet["A1"].alignment = LEFT
    sheet["A2"] = (
        "左侧维护人员、部门、小组和店铺；国家根据店铺配置自动带出。"
        "填写页会自动匹配这里的归属人与店铺。"
    )
    sheet["A2"].fill = NOTE_FILL
    sheet["A2"].alignment = LEFT
    for column, title in zip(["A", "B", "C", "D", "E"], ["姓名", "部门", "小组名", "店铺", "国家"]):
        sheet[f"{column}3"] = title
        sheet[f"{column}3"].fill = HEADER_FILL
        sheet[f"{column}3"].font = HEADER_FONT
        sheet[f"{column}3"].alignment = CENTER
        sheet[f"{column}3"].border = BORDER
    for row_index, values in enumerate(rows, start=4):
        for column_index, value in enumerate(values, start=1):
            cell = sheet.cell(row_index, column_index, value)
            cell.alignment = LEFT
            cell.border = BORDER

    workbook.defined_names.pop("StoreSiteList", None)
    notes = [
        "维护说明",
        "1. 归属人、部门、小组名需要一一对应，小组名填写 1.1、2.1 等组名。",
        "2. 店铺与国家需要一一对应，国家填写沙特、阿联酋或土耳其。",
        "3. 运营人员变更时，由管理员在下方继续补充配置。",
    ]
    for row, value in enumerate(notes, start=28):
        sheet.merge_cells(
            start_row=row,
            start_column=column_index_from_string("G"),
            end_row=row,
            end_column=column_index_from_string("L"),
        )
        sheet[f"G{row}"] = value
        sheet[f"G{row}"].alignment = LEFT
        sheet[f"G{row}"].border = BORDER
        if row == 28:
            sheet[f"G{row}"].fill = GROUP_FILL
            sheet[f"G{row}"].font = Font(color="1F4E78", bold=True)

    sheet.column_dimensions["A"].width = 15
    sheet.column_dimensions["B"].width = 16
    sheet.column_dimensions["C"].width = 10
    sheet.column_dimensions["D"].width = 24
    sheet.column_dimensions["E"].width = 14
    return sheet


def main():
    workbook = load_workbook(TEMPLATE_PATH, keep_vba=True)
    for sheet_name in ["填写数据", "校验", "说明"]:
        if sheet_name in workbook.sheetnames:
            workbook.remove(workbook[sheet_name])

    data_sheet = rebuild_data_sheet(workbook)
    check_sheet = rebuild_check_sheet(workbook)
    guide_sheet = rebuild_guide_sheet(workbook)
    config_sheet = rebuild_config_sheet(workbook)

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
