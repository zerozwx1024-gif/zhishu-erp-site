export const ONLINE_COLUMN_GROUP_ORDER = [
  "基础数据",
  "上传数据",
  "产品属性",
  "Listing数据",
  "图片链接",
  "流程开关",
  "运行反馈",
  "发补货测试数据",
  "商品基础",
  "物流尺寸",
  "手动 Listing 数据",
  "样本数据",
  "手动上传店铺图片",
  "图片数据",
  "创建条件",
  "创建反馈",
  "操作",
  "其他信息",
]

const IMPORT_TEMPLATE_DATA_GROUPS = [
  ["商品基础", "A", "M"],
  ["物流尺寸", "N", "Q"],
  ["产品属性", "R", "X"],
  ["手动 Listing 数据", "Y", "AF"],
  ["样本数据", "AG", "AU"],
  ["手动上传店铺图片", "AV", "BE"],
  ["图片数据", "BF", "BP"],
  ["发补货测试数据", "BQ", "BT"],
  ["流程开关", "BU", "CD"],
]

const PRODUCT_BASE_KEYS = new Set([
  "id",
  "date_time",
  "import_date",
  "msku",
  "owner_name",
  "department",
  "group_name",
  "store",
  "country",
  "product_type",
  "chinese_keyword",
  "english_keyword",
  "brand",
  "category_node",
  "price",
  "currency",
])

const LOGISTICS_KEYS = new Set([
  "length_cm",
  "width_cm",
  "height_cm",
  "weight_g",
])

const ATTRIBUTE_KEYS = new Set([
  "quantity",
  "color",
  "capacity",
  "size",
  "product_weight",
  "power",
  "other",
])

const RESTOCK_KEYS = new Set([
  "restock_asin",
  "restock_fnsku",
  "restock_storage",
  "restock_test_asin",
  "restock_test_fnsku",
  "restock_test_storage_type",
])

function normalizedKey(column) {
  return String(column?.key || "").trim()
}

function normalizedLabel(column) {
  return String(column?.label || "").trim()
}

function excelColumnIndex(letters) {
  return String(letters || "")
    .toUpperCase()
    .split("")
    .reduce(
      (index, letter) =>
        index * 26 + letter.charCodeAt(0) - "A".charCodeAt(0) + 1,
      0,
    )
}

function importTemplateGroup(dataLetter) {
  const columnIndex = excelColumnIndex(dataLetter)
  if (!columnIndex) return ""
  return (
    IMPORT_TEMPLATE_DATA_GROUPS.find(
      ([, start, end]) =>
        columnIndex >= excelColumnIndex(start) &&
        columnIndex <= excelColumnIndex(end),
    )?.[0] || "其他信息"
  )
}

export function onlineColumnGroup(column) {
  return onlineColumnGroups(column)[0] || "其他信息"
}

export function onlineColumnGroups(column) {
  if (Array.isArray(column?.groups)) {
    const groups = column.groups
      .map((group) => String(group || "").trim())
      .filter(Boolean)
    if (groups.length) return [...new Set(groups)]
  }
  if (column?.group) return [String(column.group).trim()]
  const key = normalizedKey(column)
  const label = normalizedLabel(column)
  const dataLetter = /^data:([A-Z]+)$/.exec(key)?.[1] || ""
  if (dataLetter) return [importTemplateGroup(dataLetter)]
  if (PRODUCT_BASE_KEYS.has(key)) return ["商品基础"]
  if (LOGISTICS_KEYS.has(key)) return ["物流尺寸"]
  if (ATTRIBUTE_KEYS.has(key)) return ["产品属性"]
  if (
    key.startsWith("attribute:") ||
    /^(quantity|color|capacity|size|product_weight|power|other)$/.test(
      key,
    )
  ) {
    return ["产品属性"]
  }
  if (
    key.startsWith("manual_image") ||
    /手动图片|手动上传店铺/.test(label)
  ) {
    return ["手动上传店铺图片"]
  }
  if (
    key.startsWith("sample_") ||
    /样本/.test(`${key} ${label}`)
  ) {
    return ["样本数据"]
  }
  if (RESTOCK_KEYS.has(key)) return ["发补货测试数据"]
  if (
    key === "ad_switch" ||
    key.endsWith("_switch") ||
    key.startsWith("switch:")
  ) {
    return ["流程开关"]
  }
  if (key.startsWith("condition:")) return ["创建条件"]
  if (key.startsWith("result:")) return ["创建反馈"]
  if (
    key === "overall_feedback" ||
    key.startsWith("feedback:") ||
    /feedback|result|condition|progress|status|反馈|结果|条件|进度|状态/.test(
      `${key} ${label}`,
    )
  ) {
    return ["运行反馈"]
  }
  if (
    key === "actions" ||
    /(^|[:_-])(action|actions|edit|delete|reset|retest|reupload)([:_-]|$)/.test(
      key,
    ) ||
    /操作|编辑|删除|重置|重新/.test(label)
  ) {
    return ["操作"]
  }
  if (
    key.startsWith("image:") ||
    /image|图片/.test(`${key} ${label}`)
  ) {
    return ["图片数据"]
  }
  if (
    key.startsWith("listing_") ||
    key.startsWith("manual_listing") ||
    key.startsWith("bullet:") ||
    key === "ai_listing" ||
    /listing|标题|五点|关键词|卖点|描述/.test(`${key} ${label}`)
  ) {
    return ["手动 Listing 数据"]
  }
  return ["其他信息"]
}

export function onlineColumnGroupRank(column, groupName = "") {
  const group = groupName || onlineColumnGroup(column)
  const configuredRank = column?.groupRanks?.[group]
  if (configuredRank !== undefined && configuredRank !== null) {
    const rank = Number(configuredRank)
    if (Number.isFinite(rank)) return rank
  }
  const explicitRank = column?.groupRank
  if (explicitRank !== undefined && explicitRank !== null) {
    const rank = Number(explicitRank)
    if (Number.isFinite(rank)) return rank
  }
  return ONLINE_COLUMN_GROUP_ORDER.indexOf(group)
}
