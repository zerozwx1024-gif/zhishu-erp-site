const YES_NO_OPTIONS = ["是", "否"]
const SWITCH_OPTIONS = ["开", "关"]
const SAMPLE_SOURCE_OPTIONS = ["样本ASIN处抓取", "直接提供样本数据"]

const SWITCH_FIELDS = [
  "ai_listing",
  "upload_store",
  "restock_test",
  "sp_auto_fixed",
  "sp_auto_pick",
  "sp_manual_asin",
  "sp_manual_keyword",
  "sb_video",
  "sd_asin",
  "sd_audience",
]

const MANUAL_LISTING_FIELDS = [
  "manual_listing_title",
  "manual_listing_point_1",
  "manual_listing_point_2",
  "manual_listing_point_3",
  "manual_listing_point_4",
  "manual_listing_point_5",
  "manual_listing_keywords",
]

const PRODUCT_ATTRIBUTE_FIELDS = [
  "quantity",
  "color",
  "capacity",
  "size",
  "product_weight",
  "power",
  "other",
]

const FIXED_REQUIRED_FIELDS = new Set([
  "ai_listing",
  "upload_store",
  "restock_test",
  "sp_auto_fixed",
  "sp_auto_pick",
  "sp_manual_asin",
  "sp_manual_keyword",
  "sd_asin",
  "sd_audience",
  "msku",
  "owner_name",
  "department",
  "group_name",
  "store",
  "country",
  "site",
  "product_type",
])

const FIXED_OPTIONAL_FIELDS = new Set(PRODUCT_ATTRIBUTE_FIELDS)
const FIXED_DISABLED_FIELDS = new Set(["sb_video"])
const AD_SWITCH_FIELDS = [
  "sp_auto_fixed",
  "sp_auto_pick",
  "sp_manual_asin",
  "sp_manual_keyword",
  "sd_asin",
  "sd_audience",
]

export const RPA_SAMPLE_ASIN_SLOTS = Object.freeze([
  { index: 1, field: "sample_asin_1", marketplace: "com", label: "美国样本 1" },
  { index: 2, field: "sample_asin_2", marketplace: "com", label: "美国样本 2" },
  { index: 3, field: "sample_asin_3", marketplace: "com", label: "美国样本 3" },
  { index: 4, field: "sample_asin_4", marketplace: "sa", label: "沙特样本 1" },
  { index: 5, field: "sample_asin_5", marketplace: "sa", label: "沙特样本 2" },
  { index: 6, field: "sample_asin_6", marketplace: "ae", label: "阿联酋样本 1" },
  { index: 7, field: "sample_asin_7", marketplace: "ae", label: "阿联酋样本 2" },
])

const FIELD_META = {
  msku: { label: "MSKU", required: true },
  owner_name: { label: "归属人", required: true, type: "owner" },
  department: {
    label: "部门",
    readonly: true,
    hint: "由归属人在配置表中的关系自动带出",
  },
  group_name: {
    label: "组名",
    readonly: true,
    hint: "由归属人在配置表中的关系自动带出",
  },
  store: { label: "店铺", required: true, type: "store" },
  country: {
    label: "国家",
    readonly: true,
    hint: "由店铺在配置表中的关系自动带出",
  },
  site: {
    label: "站点",
    readonly: true,
    hint: "由店铺在配置表中的关系自动带出",
  },
  product_type: {
    label: "新/老品",
    required: true,
    type: "select",
    options: ["新品", "老品"],
  },
  chinese_keyword: { label: "中文核心关键词" },
  english_keyword: { label: "英文核心关键词" },
  brand: { label: "品牌" },
  category_node: {
    label: "类目节点",
    requiredWhenStoreUpload: true,
  },
  price: {
    label: "售价",
    type: "number",
    min: 0,
    requiredWhenStoreUpload: true,
  },
  length_cm: {
    label: "长（cm）",
    type: "number",
    min: 0,
    requiredWhenStoreUpload: true,
  },
  width_cm: {
    label: "宽（cm）",
    type: "number",
    min: 0,
    requiredWhenStoreUpload: true,
  },
  height_cm: {
    label: "高（cm）",
    type: "number",
    min: 0,
    requiredWhenStoreUpload: true,
  },
  weight_g: {
    label: "重量（g）",
    type: "number",
    min: 0,
    requiredWhenStoreUpload: true,
  },
  quantity: { label: "数量", type: "number", integer: true, min: 0 },
  color: { label: "颜色" },
  capacity: { label: "容量" },
  size: { label: "尺寸" },
  product_weight: { label: "产品重量" },
  power: { label: "功率" },
  other: { label: "其他", multiline: true, wide: true },
  manual_listing: {
    label: "是否手动上传 Listing 数据",
    required: true,
    type: "select",
    options: YES_NO_OPTIONS,
  },
  manual_listing_title: {
    label: "手动 Listing 标题",
    multiline: true,
    wide: true,
  },
  manual_listing_point_1: { label: "手动 Listing 五点 1", multiline: true, wide: true },
  manual_listing_point_2: { label: "手动 Listing 五点 2", multiline: true, wide: true },
  manual_listing_point_3: { label: "手动 Listing 五点 3", multiline: true, wide: true },
  manual_listing_point_4: { label: "手动 Listing 五点 4", multiline: true, wide: true },
  manual_listing_point_5: { label: "手动 Listing 五点 5", multiline: true, wide: true },
  manual_listing_keywords: {
    label: "手动 Listing ST 词",
    multiline: true,
    wide: true,
  },
  sample_source: {
    label: "样本来源",
    type: "select",
    options: SAMPLE_SOURCE_OPTIONS,
  },
  sample_brand: { label: "样本品牌" },
  sample_title: { label: "样本标题", multiline: true, wide: true },
  sample_point_1: { label: "样本五点 1", multiline: true, wide: true },
  sample_point_2: { label: "样本五点 2", multiline: true, wide: true },
  sample_point_3: { label: "样本五点 3", multiline: true, wide: true },
  sample_point_4: { label: "样本五点 4", multiline: true, wide: true },
  sample_point_5: { label: "样本五点 5", multiline: true, wide: true },
  manual_upload_store: {
    label: "是否手动上传到店铺",
    required: true,
    type: "select",
    options: YES_NO_OPTIONS,
  },
  original_asin: { label: "老品原链接 ASIN" },
  original_country: {
    label: "老品原链接国家",
    type: "select",
    options: ["沙特", "阿联酋", "美国"],
  },
  restock_tested: {
    label: "是否已进行发补货测试",
    required: true,
    type: "select",
    options: YES_NO_OPTIONS,
  },
  restock_test_asin: { label: "发补货测试 ASIN" },
  restock_test_fnsku: { label: "FNSKU" },
  restock_test_storage_type: { label: "仓储类型" },
  ai_listing: { label: "AI 写 Listing", type: "select", options: SWITCH_OPTIONS },
  upload_store: {
    label: "上传店铺",
    type: "select",
    options: SWITCH_OPTIONS,
  },
  restock_test: {
    label: "发补货测试",
    type: "select",
    options: SWITCH_OPTIONS,
  },
  sp_auto_fixed: {
    label: "SP-自动-激-固定",
    type: "select",
    options: SWITCH_OPTIONS,
  },
  sp_auto_pick: {
    label: "SP-自动-捡",
    type: "select",
    options: SWITCH_OPTIONS,
  },
  sp_manual_asin: {
    label: "SP-手动-捡-ASIN 品类",
    type: "select",
    options: SWITCH_OPTIONS,
  },
  sp_manual_keyword: {
    label: "SP-手动-捡-词",
    type: "select",
    options: SWITCH_OPTIONS,
  },
  sb_video: {
    label: "SB-视频",
    type: "select",
    options: [],
    hint: "模板暂不允许填写，保存时保持空白",
  },
  sd_asin: {
    label: "SD-转化量-内容-ASIN 品类",
    type: "select",
    options: SWITCH_OPTIONS,
  },
  sd_audience: {
    label: "SD-转化量-受众",
    type: "select",
    options: SWITCH_OPTIONS,
  },
}

for (const slot of RPA_SAMPLE_ASIN_SLOTS) {
  FIELD_META[slot.field] = {
    label: slot.label,
    placeholder: "填写 10 位 ASIN",
  }
}

for (let index = 1; index <= 9; index += 1) {
  FIELD_META[`manual_image_link_${index}`] = {
    label: `手动图片 ${index}`,
    placeholder: "填写图片链接",
  }
  FIELD_META[`image_link_${index}`] = {
    label: `普通图片 ${index}`,
    placeholder: "填写图片链接",
  }
}

export const RPA_PRODUCT_EDIT_FIELD_META = Object.freeze(FIELD_META)

export const RPA_PRODUCT_EDIT_SECTIONS = [
  {
    key: "flows",
    title: "流程开关（除SB-视频外均必填）",
    range: "A-J",
    layout: "three",
    description: "AI、上传、发补货及广告开关位于最前面；SB-视频固定禁用，其余均为固定必填。",
    fields: SWITCH_FIELDS,
  },
  {
    key: "sample-source",
    title: "样本来源",
    range: "K",
    description: "AI写listing开启时必填，关闭时动态禁用并清空。",
    fields: ["sample_source"],
  },
  {
    key: "product-basic",
    title: "商品基础",
    range: "L-V",
    description: "MSKU 至新/老品为固定必填；中文关键词、英文关键词和品牌在 AI 或上传店铺开启时动态必填。",
    fields: [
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
    ],
  },
  {
    key: "upload-store",
    title: "上传店铺资料",
    range: "W-AB",
    description: "上传店铺开启时，类目节点、售价、长宽高和重量全部动态必填。",
    fields: [
      "category_node",
      "price",
      "length_cm",
      "width_cm",
      "height_cm",
      "weight_g",
    ],
  },
  {
    key: "attributes",
    title: "产品属性（选填）",
    range: "AC-AI",
    layout: "three",
    description: "七项产品属性始终是固定选填，不因流程开关变化而禁用。",
    fields: PRODUCT_ATTRIBUTE_FIELDS,
  },
  {
    key: "manual-listing",
    title: "手动 Listing（AI写listing关闭+上传店铺开启）",
    range: "AJ-AP",
    description: "仅 AI写listing关闭且上传店铺开启时启用，标题、5个五点和ST词全部动态必填。",
    fields: MANUAL_LISTING_FIELDS,
  },
  {
    key: "sample-asins",
    title: "样本ASIN（AI写listing开启+ASIN抓取）",
    range: "AQ-AW",
    layout: "three",
    description: "AI写listing开启且样本来源为“样本ASIN处抓取”时启用，至少填写1个。",
    fields: RPA_SAMPLE_ASIN_SLOTS.map((slot) => slot.field),
  },
  {
    key: "sample-content",
    title: "样本内容（AI写listing开启+直接提供）",
    range: "AX-BD",
    layout: "three",
    description: "AI写listing开启且样本来源为“直接提供样本数据”时启用，样本品牌、标题和5个五点全部动态必填。",
    fields: [
      "sample_brand",
      "sample_title",
      "sample_point_1",
      "sample_point_2",
      "sample_point_3",
      "sample_point_4",
      "sample_point_5",
    ],
  },
  {
    key: "original-link",
    title: "原链接（上传开+老品）",
    range: "BE-BF",
    description: "上传店铺开启且新/老品为“老品”时，原链接ASIN和国家动态必填。",
    fields: [
      "original_asin",
      "original_country",
    ],
  },
  {
    key: "new-images",
    title: "新品图片（上传开+新品）",
    range: "BG-BO",
    layout: "three",
    description: "上传店铺开启且为新品时启用；图片链接1为主图并动态必填。",
    fields: Array.from({ length: 9 }, (_, index) => `image_link_${index + 1}`),
  },
  {
    key: "ad-restock",
    title: "广告/发补货资料",
    range: "BP-BR",
    description: "仅 AI、上传店铺、发补货测试均为“关”且任一广告开关开启时启用；ASIN动态必填，FNSKU和仓储类型动态选填。",
    fields: [
      "restock_test_asin",
      "restock_test_fnsku",
      "restock_test_storage_type",
    ],
  },
  {
    key: "validation",
    title: "自动校验（只读）",
    range: "BS-BZ",
    readonly: true,
    description: "对应模板自动列：唯一键、必填检查、重复检查、联动必填、格式、互斥、导入状态和修正提示。",
    fields: [],
  },
].map((section) => ({
  ...section,
  fields: section.fields.map((field) => ({
    field,
    ...FIELD_META[field],
  })),
}))

const BASE_FIELDS = [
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
  "length_cm",
  "width_cm",
  "height_cm",
  "weight_g",
  "quantity",
  "color",
  "capacity",
  "size",
  "product_weight",
  "power",
  "other",
  "manual_listing",
  "sample_source",
  "sample_brand",
  "sample_title",
  "manual_upload_store",
  "original_asin",
  "original_country",
  "restock_tested",
  "restock_test_asin",
  "restock_test_fnsku",
  "restock_test_storage_type",
  ...SWITCH_FIELDS,
]

export const RPA_PRODUCT_EDIT_FIELDS = Object.freeze([
  ...BASE_FIELDS,
  ...MANUAL_LISTING_FIELDS,
  ...RPA_SAMPLE_ASIN_SLOTS.map((slot) => slot.field),
  ...Array.from({ length: 5 }, (_, index) => `sample_point_${index + 1}`),
  ...Array.from({ length: 9 }, (_, index) => `manual_image_link_${index + 1}`),
  ...Array.from({ length: 9 }, (_, index) => `image_link_${index + 1}`),
])

const NUMERIC_FIELDS = new Set([
  "price",
  "length_cm",
  "width_cm",
  "height_cm",
  "weight_g",
  "quantity",
])

const IMAGE_FIELDS = Array.from(
  { length: 9 },
  (_, index) => `image_link_${index + 1}`,
)
const MANUAL_IMAGE_FIELDS = Array.from(
  { length: 9 },
  (_, index) => `manual_image_link_${index + 1}`,
)
const SAMPLE_POINT_FIELDS = Array.from(
  { length: 5 },
  (_, index) => `sample_point_${index + 1}`,
)

function text(value) {
  return value === null || value === undefined
    ? ""
    : String(value).trim()
}

function normalizedList(value, length) {
  const source = Array.isArray(value) ? value : []
  return Array.from({ length }, (_, index) => text(source[index]))
}

function listingPoints(listing) {
  const points = Array.isArray(listing?.bullets)
    ? listing.bullets
    : Array.isArray(listing?.points)
      ? listing.points
      : []
  return normalizedList(points, 5)
}

function listingKeywords(listing) {
  if (Array.isArray(listing?.keywords)) {
    return listing.keywords.map(text).filter(Boolean).join("\n")
  }
  return text(listing?.keywords)
}

function manualSample(row) {
  const samples = Array.isArray(row?.sample_data) ? row.sample_data : []
  return (
    samples.find(
      (sample) =>
        sample?.source_type === "manual" &&
        (sample.brand || sample.title || sample.points?.length),
    ) || null
  )
}

function addMappedValue(map, key, value) {
  const normalizedKey = text(key)
  const normalizedValue = text(value)
  if (!normalizedKey || !normalizedValue) return
  if (!map.has(normalizedKey)) map.set(normalizedKey, new Set())
  map.get(normalizedKey).add(normalizedValue)
}

function uniqueValue(set) {
  return set?.size === 1 ? [...set][0] : ""
}

function selectValue(value, fallback = "") {
  const normalized = text(value)
  return normalized || fallback
}

export function createProductEditForm(row = {}) {
  const manualListing = row.manual_listing_data || {}
  const manualListingPoints = listingPoints(manualListing)
  const manualSamples = manualSample(row)
  const samplePoints = Array.isArray(manualSamples?.points)
    ? manualSamples.points
    : []
  const imageLinks = normalizedList(row.image_links, 9)
  const manualImageLinks = normalizedList(row.manual_image_links, 9)
  const sampleAsins = Array.isArray(row.sample_asins) ? row.sample_asins : []

  const form = {}
  for (const field of BASE_FIELDS) {
    const fallback =
      SWITCH_FIELDS.includes(field) && field !== "sb_video" ? "关" : ""
    let value = row[field]
    if (field === "sample_brand") value = row.sample_brand ?? manualSamples?.brand
    if (field === "sample_title") value = row.sample_title ?? manualSamples?.title
    if (NUMERIC_FIELDS.has(field)) {
      form[field] =
        value === null || value === undefined || text(value) === ""
          ? null
          : Number(value)
    } else {
      form[field] = selectValue(value, fallback)
    }
  }

  MANUAL_LISTING_FIELDS.forEach((field, index) => {
    if (field === "manual_listing_title") {
      form[field] = text(row[field] ?? manualListing.title)
    } else if (field === "manual_listing_keywords") {
      form[field] = text(row[field] ?? listingKeywords(manualListing))
    } else {
      form[field] = text(row[field] ?? manualListingPoints[index - 1])
    }
  })

  for (const slot of RPA_SAMPLE_ASIN_SLOTS) {
    form[slot.field] = ""
  }
  for (const item of sampleAsins) {
    const index = Number(item?.sample_index)
    const slot = RPA_SAMPLE_ASIN_SLOTS.find((item) => item.index === index)
    if (slot) form[slot.field] = text(item.asin).toUpperCase()
  }

  SAMPLE_POINT_FIELDS.forEach((field, index) => {
    form[field] = text(samplePoints[index])
  })
  IMAGE_FIELDS.forEach((field, index) => {
    form[field] = imageLinks[index]
  })
  MANUAL_IMAGE_FIELDS.forEach((field, index) => {
    form[field] = manualImageLinks[index]
  })

  applyProductEditCausality(form)
  return form
}

export function buildProductEditOptions(rows = [], currentRow = null) {
  const ownerDepartments = new Map()
  const ownerGroups = new Map()
  const storeCountries = new Map()
  const storeSites = new Map()
  const owners = new Set()
  const stores = new Set()
  const sourceRows = currentRow ? [...rows, currentRow] : rows

  for (const row of sourceRows) {
    const owner = text(row?.owner_name)
    const store = text(row?.store)
    if (owner) {
      owners.add(owner)
      addMappedValue(ownerDepartments, owner, row.department)
      addMappedValue(ownerGroups, owner, row.group_name)
    }
    if (store) {
      stores.add(store)
      addMappedValue(storeCountries, store, row.country)
      addMappedValue(storeSites, store, row.site)
    }
  }

  return {
    owners: [...owners].sort((left, right) =>
      left.localeCompare(right, "zh-CN", { numeric: true }),
    ),
    stores: [...stores].sort((left, right) =>
      left.localeCompare(right, "zh-CN", { numeric: true }),
    ),
    ownerDepartments,
    ownerGroups,
    storeCountries,
    storeSites,
  }
}

export function applyOwnerRelation(form, options, ownerName) {
  const owner = text(ownerName)
  form.owner_name = owner
  form.department = uniqueValue(options.ownerDepartments.get(owner))
  form.group_name = uniqueValue(options.ownerGroups.get(owner))
}

export function applyStoreRelation(form, options, storeName) {
  const store = text(storeName)
  form.store = store
  form.country = uniqueValue(options.storeCountries.get(store))
  form.site = uniqueValue(options.storeSites.get(store))
}

function manualListingEnabled(form = {}) {
  return text(form.ai_listing) === "关" && text(form.upload_store) === "开"
}

function adDataEnabled(form = {}) {
  return (
    text(form.ai_listing) === "关" &&
    text(form.upload_store) === "关" &&
    text(form.restock_test) === "关" &&
    AD_SWITCH_FIELDS.some((field) => text(form[field]) === "开")
  )
}

export function productEditFieldState(field, form = {}) {
  const aiEnabled = text(form.ai_listing) === "开"
  const uploadEnabled = text(form.upload_store) === "开"
  const sampleSource = text(form.sample_source)
  const productType = text(form.product_type)
  const manualEnabled = manualListingEnabled(form)
  const adsEnabled = adDataEnabled(form)

  if (["department", "group_name", "country", "site"].includes(field)) {
    return { disabled: true, reason: "由配置关系自动带出" }
  }
  if (field === "sb_video") {
    return { disabled: true, reason: "模板固定禁用，保持空白" }
  }
  if (field === "sample_source" && !aiEnabled) {
    return { disabled: true, reason: "AI写listing开启时启用" }
  }
  if (RPA_SAMPLE_ASIN_SLOTS.some((slot) => slot.field === field)) {
    if (!aiEnabled || sampleSource !== "样本ASIN处抓取") {
      return {
        disabled: true,
        reason: "AI写listing开启且样本来源为 ASIN 抓取时启用",
      }
    }
  }
  if (
    ["sample_brand", "sample_title", ...SAMPLE_POINT_FIELDS].includes(field) &&
    (!aiEnabled || sampleSource !== "直接提供样本数据")
  ) {
    return {
      disabled: true,
      reason: "AI写listing开启且直接提供样本数据时启用",
    }
  }
  if (["chinese_keyword", "english_keyword", "brand"].includes(field)) {
    if (!aiEnabled && !uploadEnabled) {
      return { disabled: true, reason: "仅 AI 或上传店铺开启时启用" }
    }
  }
  if (
    [
      "category_node",
      "price",
      "length_cm",
      "width_cm",
      "height_cm",
      "weight_g",
    ].includes(field) &&
    !uploadEnabled
  ) {
    return { disabled: true, reason: "仅上传店铺开启时启用" }
  }
  if (MANUAL_LISTING_FIELDS.includes(field) && !manualEnabled) {
    return {
      disabled: true,
      reason: "仅 AI关闭且上传店铺开启时启用",
    }
  }
  if (["original_asin", "original_country"].includes(field)) {
    if (!uploadEnabled) {
      return { disabled: true, reason: "仅上传店铺开启时启用" }
    }
    if (productType !== "老品") {
      return { disabled: true, reason: "仅新/老品选择老品时启用" }
    }
  }
  if (IMAGE_FIELDS.includes(field)) {
    if (!uploadEnabled) {
      return { disabled: true, reason: "仅上传店铺开启时启用" }
    }
    if (productType !== "新品") {
      return { disabled: true, reason: "仅新/老品选择新品时启用" }
    }
  }
  if (
    [
      "restock_test_asin",
      "restock_test_fnsku",
      "restock_test_storage_type",
    ].includes(field) &&
    !adsEnabled
  ) {
    return {
      disabled: true,
      reason: "仅 AI、上传、发补货均关闭且广告开启时启用",
    }
  }
  return { disabled: false, reason: "" }
}

export function applyProductEditCausality(form = {}) {
  const aiEnabled = text(form.ai_listing) === "开"
  const uploadEnabled = text(form.upload_store) === "开"
  const manualEnabled = manualListingEnabled(form)
  const adsEnabled = adDataEnabled(form)
  const productType = text(form.product_type)
  const sampleSource = text(form.sample_source)

  form.manual_listing = manualEnabled ? "是" : "否"
  form.manual_upload_store = "否"
  form.restock_tested = text(form.restock_test_asin) ? "是" : "否"
  form.sb_video = ""

  for (const field of MANUAL_IMAGE_FIELDS) form[field] = ""
  if (!manualEnabled) {
    for (const field of MANUAL_LISTING_FIELDS) form[field] = ""
  }

  if (!aiEnabled) {
    form.sample_source = ""
    form.sample_brand = ""
    form.sample_title = ""
    for (const slot of RPA_SAMPLE_ASIN_SLOTS) form[slot.field] = ""
    for (const field of SAMPLE_POINT_FIELDS) form[field] = ""
  } else if (sampleSource === "样本ASIN处抓取") {
    form.sample_brand = ""
    form.sample_title = ""
    for (const field of SAMPLE_POINT_FIELDS) form[field] = ""
  } else if (sampleSource === "直接提供样本数据") {
    for (const slot of RPA_SAMPLE_ASIN_SLOTS) form[slot.field] = ""
  }

  if (!aiEnabled && !uploadEnabled) {
    form.chinese_keyword = ""
    form.english_keyword = ""
    form.brand = ""
  }

  if (!uploadEnabled) {
    for (const field of [
      "category_node",
      "price",
      "length_cm",
      "width_cm",
      "height_cm",
      "weight_g",
    ]) {
      form[field] = ""
    }
  }

  if (!uploadEnabled) {
    form.original_asin = ""
    form.original_country = ""
    for (const field of IMAGE_FIELDS) form[field] = ""
  } else if (productType === "新品") {
    form.original_asin = ""
    form.original_country = ""
  } else if (productType === "老品") {
    for (const field of IMAGE_FIELDS) form[field] = ""
  } else {
    form.original_asin = ""
    form.original_country = ""
    for (const field of IMAGE_FIELDS) form[field] = ""
  }

  if (!adsEnabled) {
    form.restock_test_asin = ""
    form.restock_test_fnsku = ""
    form.restock_test_storage_type = ""
  }
  return form
}

export function buildProductEditPayload(form = {}) {
  const normalized = applyProductEditCausality({ ...form })
  const payload = {}
  for (const field of RPA_PRODUCT_EDIT_FIELDS) {
    if (
      IMAGE_FIELDS.includes(field) ||
      MANUAL_IMAGE_FIELDS.includes(field) ||
      SAMPLE_POINT_FIELDS.includes(field) ||
      RPA_SAMPLE_ASIN_SLOTS.some((slot) => slot.field === field)
    ) {
      continue
    }
    const value = normalized[field]
    if (NUMERIC_FIELDS.has(field)) {
      payload[field] =
        value === null || value === undefined || text(value) === ""
          ? null
          : Number(value)
    } else {
      payload[field] = text(value)
    }
  }
  payload.image_links = IMAGE_FIELDS.map((field) => text(normalized[field]))
  payload.manual_image_links = MANUAL_IMAGE_FIELDS.map((field) =>
    text(normalized[field]),
  )
  payload.sample_points = SAMPLE_POINT_FIELDS.map((field) =>
    text(normalized[field]),
  ).filter(Boolean)
  payload.sample_asins = RPA_SAMPLE_ASIN_SLOTS.flatMap((slot) => {
    const asin = text(normalized[slot.field]).toUpperCase()
    return asin
      ? [{ sample_index: slot.index, asin, marketplace: slot.marketplace }]
      : []
  })
  return payload
}

function setRequiredError(errors, field, label) {
  errors[field] = errors[field] || `${label}不能为空`
}

function sameAsin(values) {
  const normalized = values.map(text).filter(Boolean)
  return new Set(normalized).size !== normalized.length
}

export function validateProductEditForm(form = {}) {
  const normalized = applyProductEditCausality({ ...form })
  const errors = {}
  const aiEnabled = normalized.ai_listing === "开"
  const uploadEnabled = normalized.upload_store === "开"
  const manualEnabled = manualListingEnabled(normalized)
  const adsEnabled = adDataEnabled(normalized)

  for (const field of FIXED_REQUIRED_FIELDS) {
    if (!text(normalized[field])) {
      setRequiredError(errors, field, FIELD_META[field]?.label || field)
    }
  }

  if (normalized.product_type && !["新品", "老品"].includes(normalized.product_type)) {
    errors.product_type = "新/老品只能选择新品或老品"
  }

  if (aiEnabled || uploadEnabled) {
    for (const field of ["chinese_keyword", "english_keyword", "brand"]) {
      if (!text(normalized[field])) {
        setRequiredError(errors, field, FIELD_META[field].label)
      }
    }
  }

  if (uploadEnabled) {
    for (const field of [
      "category_node",
      "price",
      "length_cm",
      "width_cm",
      "height_cm",
      "weight_g",
    ]) {
      if (!text(normalized[field])) {
        errors[field] =
          `上传店铺开启时，${FIELD_META[field].label}不能为空`
      }
    }

    if (normalized.product_type === "新品") {
      if (!text(normalized.image_link_1)) {
        errors.image_link_1 = "新品图片链接1为主图，不能为空"
      }
    } else if (normalized.product_type === "老品") {
      if (!text(normalized.original_asin)) {
        errors.original_asin = "老品必须填写原链接 ASIN"
      }
      if (!text(normalized.original_country)) {
        errors.original_country = "老品必须填写原链接国家"
      }
    }
  }

  if (manualEnabled) {
    for (const field of MANUAL_LISTING_FIELDS) {
      if (!text(normalized[field])) {
        setRequiredError(errors, field, FIELD_META[field].label)
      }
    }
  }

  if (aiEnabled) {
    if (!text(normalized.sample_source)) {
      errors.sample_source = "样本来源不能为空"
    } else if (normalized.sample_source === "样本ASIN处抓取") {
      const asins = RPA_SAMPLE_ASIN_SLOTS.map((slot) => normalized[slot.field])
      if (!asins.some((asin) => text(asin))) {
        errors.sample_source = "ASIN 抓取时至少填写 1 个样本 ASIN"
      } else if (sameAsin(asins)) {
        errors.sample_source = "样本 ASIN 不能重复"
      }
      for (const slot of RPA_SAMPLE_ASIN_SLOTS) {
        const asin = text(normalized[slot.field]).toUpperCase()
        if (asin && !/^B[0-9A-Z]{9}$/.test(asin)) {
          errors[slot.field] = "ASIN 应为 10 位且以 B 开头"
        }
      }
    } else if (normalized.sample_source === "直接提供样本数据") {
      for (const field of [
        "sample_brand",
        "sample_title",
        ...SAMPLE_POINT_FIELDS,
      ]) {
        if (!text(normalized[field])) {
          setRequiredError(errors, field, FIELD_META[field].label)
        }
      }
    } else if (normalized.sample_source) {
      errors.sample_source =
        "样本来源只能选择“样本ASIN处抓取”或“直接提供样本数据”"
    }
  }

  if (adsEnabled && !text(normalized.restock_test_asin)) {
    errors.restock_test_asin =
      "广告流程开启且AI、上传、发补货均关闭时，ASIN不能为空"
  }

  for (const field of SWITCH_FIELDS) {
    if (field === "sb_video") continue
    if (
      normalized[field] &&
      !["开", "关"].includes(normalized[field])
    ) {
      errors[field] = "流程开关只能选择“开”或“关”"
    }
  }

  for (const field of ["original_asin", "restock_test_asin"]) {
    const asin = text(normalized[field]).toUpperCase()
    if (asin && !/^B[0-9A-Z]{9}$/.test(asin)) {
      errors[field] = "ASIN 应为 10 位且以 B 开头"
    }
  }

  if (normalized.sb_video) {
    errors.sb_video = "SB-视频暂不允许填写"
  }

  for (const field of NUMERIC_FIELDS) {
    if (
      text(normalized[field]) !== "" &&
      (!Number.isFinite(Number(normalized[field])) || Number(normalized[field]) < 0)
    ) {
      errors[field] = `${FIELD_META[field].label}必须为大于或等于 0 的数字`
    }
    if (
      FIELD_META[field]?.integer &&
      text(normalized[field]) !== "" &&
      !Number.isInteger(Number(normalized[field]))
    ) {
      errors[field] = `${FIELD_META[field].label}必须为整数`
    }
  }

  return errors
}

export function isProductEditFieldRequired(field, form = {}) {
  const normalized = applyProductEditCausality({ ...form })
  const aiEnabled = normalized.ai_listing === "开"
  const uploadEnabled = normalized.upload_store === "开"

  if (FIXED_REQUIRED_FIELDS.has(field)) return true
  if (
    (aiEnabled || uploadEnabled) &&
    ["chinese_keyword", "english_keyword", "brand"].includes(field)
  ) {
    return true
  }
  if (
    uploadEnabled &&
    [
      "category_node",
      "price",
      "length_cm",
      "width_cm",
      "height_cm",
      "weight_g",
    ].includes(field)
  ) {
    return true
  }
  if (aiEnabled && field === "sample_source") return true
  if (
    aiEnabled &&
    normalized.sample_source === "直接提供样本数据" &&
    ["sample_brand", "sample_title", ...SAMPLE_POINT_FIELDS].includes(field)
  ) {
    return true
  }
  if (manualListingEnabled(normalized) && MANUAL_LISTING_FIELDS.includes(field)) {
    return true
  }
  if (
    uploadEnabled &&
    normalized.product_type === "老品" &&
    ["original_asin", "original_country"].includes(field)
  ) {
    return true
  }
  if (
    uploadEnabled &&
    normalized.product_type === "新品" &&
    field === "image_link_1"
  ) {
    return true
  }
  if (adDataEnabled(normalized) && field === "restock_test_asin") {
    return true
  }
  return false
}

export function productEditRequirementKind(field, form = {}) {
  if (FIXED_REQUIRED_FIELDS.has(field)) return "fixed-required"
  if (FIXED_OPTIONAL_FIELDS.has(field)) return "fixed-optional"
  if (FIXED_DISABLED_FIELDS.has(field)) return "fixed-disabled"
  if (productEditFieldState(field, form).disabled) return "dynamic-disabled"
  if (isProductEditFieldRequired(field, form)) return "dynamic-required"
  return "dynamic-optional"
}

export function productEditFieldHint(field, form = {}) {
  const state = productEditFieldState(field, form)
  if (state.disabled) return state.reason
  return FIELD_META[field]?.hint || ""
}

export function productEditRelationWarnings(form, options) {
  const warnings = []
  const owner = text(form.owner_name)
  if (owner) {
    const department = uniqueValue(options.ownerDepartments.get(owner))
    const group = uniqueValue(options.ownerGroups.get(owner))
    if (!department || !group) {
      warnings.push("该归属人没有唯一匹配的部门和组名，请先检查配置表。")
    }
  }
  const store = text(form.store)
  if (store) {
    const country = uniqueValue(options.storeCountries.get(store))
    const site = uniqueValue(options.storeSites.get(store))
    if (!country || !site) {
      warnings.push("该店铺没有唯一匹配的国家和站点，请先检查店铺配置。")
    }
  }
  return warnings
}

export function productEditSectionErrors(section, errors = {}) {
  if (section.key === "validation") return Object.values(errors)
  const fieldNames = new Set(section.fields.map((field) => field.field))
  if (section.key === "new-images") fieldNames.add("image_links")
  return Object.entries(errors)
    .filter(([field]) => fieldNames.has(field))
    .map(([, message]) => message)
}
