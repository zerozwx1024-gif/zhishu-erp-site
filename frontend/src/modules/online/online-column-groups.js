export const ONLINE_COLUMN_GROUP_ORDER = [
  "商品基础",
  "物流尺寸",
  "产品属性",
  "Listing 内容",
  "图片数据",
  "发补货测试",
  "流程开关",
  "运行反馈",
  "操作",
  "其他信息",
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
  "site",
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
])

function normalizedKey(column) {
  return String(column?.key || "").trim()
}

function normalizedLabel(column) {
  return String(column?.label || "").trim()
}

export function onlineColumnGroup(column) {
  const key = normalizedKey(column)
  const label = normalizedLabel(column)
  const dataLetter = /^data:([A-Z]+)$/.exec(key)?.[1] || ""
  if (/^[A-M]+$/.test(dataLetter)) return "商品基础"
  if (/^[N-Q]+$/.test(dataLetter)) return "物流尺寸"
  if (/^[R-X]+$/.test(dataLetter)) return "产品属性"
  if (PRODUCT_BASE_KEYS.has(key)) return "商品基础"
  if (LOGISTICS_KEYS.has(key)) return "物流尺寸"
  if (ATTRIBUTE_KEYS.has(key)) return "产品属性"
  if (RESTOCK_KEYS.has(key)) return "发补货测试"
  if (key === "ad_switch" || key.startsWith("switch:")) {
    return "流程开关"
  }
  if (
    key === "overall_feedback" ||
    key.startsWith("feedback:") ||
    /feedback|result|condition|progress|status|反馈|结果|条件|进度|状态/.test(
      `${key} ${label}`,
    )
  ) {
    return "运行反馈"
  }
  if (
    key === "actions" ||
    /(^|[:_-])(action|actions|edit|delete|reset|retest|reupload)([:_-]|$)/.test(
      key,
    ) ||
    /操作|编辑|删除|重置|重新/.test(label)
  ) {
    return "操作"
  }
  if (key.startsWith("image:") || /image|图片/.test(`${key} ${label}`)) {
    return "图片数据"
  }
  if (
    key.startsWith("listing_") ||
    /listing|标题|五点|关键词|卖点|描述/.test(`${key} ${label}`)
  ) {
    return "Listing 内容"
  }
  return "其他信息"
}

export function onlineColumnGroupRank(column) {
  return ONLINE_COLUMN_GROUP_ORDER.indexOf(onlineColumnGroup(column))
}
