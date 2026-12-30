import { manualListingEnabled } from "./product-flow-rules"

const SWITCH_OPTIONS = ["开", "关"]
const SAMPLE_SOURCE_OPTIONS = ["样本ASIN处抓取", "直接提供样本数据"]
const PRODUCT_TYPE_OPTIONS = ["新品", "老品"]
const SOURCE_COUNTRY_OPTIONS = ["美国", "沙特", "阿联酋", "土耳其"]
const DEFAULT_BRAND_OPTIONS = [
  "Bolivia's",
  "X spring",
  "Arabest",
  "Joyzzz",
  "Aputue",
]

const SWITCH_FIELDS = [
  "ai_listing",
  "upload_store",
  "restock_test",
  "sp_auto_pick",
  "sp_manual_asin",
  "sp_manual_keyword",
  "sd_asin",
  "sd_audience",
  "sb_video",
]

const AD_SWITCH_FIELDS = [
  "sp_auto_pick",
  "sp_manual_asin",
  "sp_manual_keyword",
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
  "product_type",
])

const FIXED_OPTIONAL_FIELDS = new Set(PRODUCT_ATTRIBUTE_FIELDS)
const FIXED_DISABLED_FIELDS = new Set(["sb_video"])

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
  product_type: {
    label: "新/老品",
    required: true,
    type: "select",
    options: PRODUCT_TYPE_OPTIONS,
  },
  chinese_keyword: { label: "中文核心关键词" },
  english_keyword: { label: "英文核心关键词" },
  brand: { label: "品牌", type: "select", options: DEFAULT_BRAND_OPTIONS },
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
  other: { label: "其他" },
  manual_listing_title: {
    label: "Listing数据标题",
    multiline: true,
    wide: true,
  },
  manual_listing_point_1: { label: "Listing数据五点 1", multiline: true, wide: true },
  manual_listing_point_2: { label: "Listing数据五点 2", multiline: true, wide: true },
  manual_listing_point_3: { label: "Listing数据五点 3", multiline: true, wide: true },
  manual_listing_point_4: { label: "Listing数据五点 4", multiline: true, wide: true },
  manual_listing_point_5: { label: "Listing数据五点 5", multiline: true, wide: true },
  manual_listing_keywords: {
    label: "Listing数据ST词",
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
  original_asin: { label: "老品原链接 ASIN" },
  original_country: {
    label: "老品原链接国家",
    type: "select",
    options: SOURCE_COUNTRY_OPTIONS,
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
  upload_video: {
    label: "上传视频",
    hint: "根据发补货 ASIN 和 Worker 抓取到的 m3u8_url 自动开启",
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
    key: "product-basic-required",
    title: "商品基础必填数据",
    range: "C-I",
    description: "MSKU、归属人、店铺和新/老品固定必填；部门、组名、国家由配置自动带出。",
    fields: [
      "msku",
      "owner_name",
      "department",
      "group_name",
      "store",
      "country",
      "product_type",
    ],
  },
  {
    key: "flows",
    title: "流程开关",
    range: "J-S",
    layout: "three",
    description: "AI、上传、发补货及广告开关均需明确选择；SB-视频固定禁用。",
    fields: SWITCH_FIELDS,
  },
  {
    key: "sample-source",
    title: "样本来源",
    range: "T",
    description: "AI写listing开启时当前必填；关闭时仅提示当前不需要，已有值继续保留。",
    fields: ["sample_source"],
  },
  {
    key: "product-basic-optional",
    title: "商品基础选填数据",
    range: "U-W",
    description: "中文关键词、英文关键词和品牌按 AI、上传店铺、上传视频和广告开关动态显示为必填或选填。",
    fields: [
      "chinese_keyword",
      "english_keyword",
      "brand",
    ],
  },
  {
    key: "upload-store",
    title: "上传店铺资料",
    range: "X-AC",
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
    range: "AD-AJ",
    layout: "three",
    description: "七项产品属性在编辑弹窗中始终固定选填。",
    fields: PRODUCT_ATTRIBUTE_FIELDS,
  },
  {
    key: "manual-listing",
    title: "Listing数据（AI写listing关闭+上传店铺开启）",
    range: "AK-AQ",
    description: "仅 AI写listing关闭且上传店铺开启时启用；标题、5个五点和ST词全部动态必填。",
    fields: MANUAL_LISTING_FIELDS,
  },
  {
    key: "sample-asins",
    title: "样本ASIN（AI写listing开启+ASIN抓取）",
    range: "AR-AX",
    layout: "three",
    description: "AI写listing开启且样本来源为“样本ASIN处抓取”时启用，至少填写1个。",
    fields: RPA_SAMPLE_ASIN_SLOTS.map((slot) => slot.field),
  },
  {
    key: "sample-content",
    title: "样本内容（AI写listing开启+直接提供）",
    range: "AY-BE",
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
    range: "BF-BG",
    description: "上传店铺开启且新/老品为“老品”时，原链接ASIN和国家动态必填。",
    fields: [
      "original_asin",
      "original_country",
    ],
  },
  {
    key: "new-images",
    title: "新品图片（上传开+新品）",
    range: "BH-BP",
    layout: "three",
    description: "上传店铺开启且为新品时图片链接1当前必填；其他情况下已有图片链接继续保留。",
    fields: Array.from({ length: 9 }, (_, index) => `image_link_${index + 1}`),
  },
  {
    key: "ad-restock",
    title: "发补货测试完成数据",
    range: "BQ",
    description: "发补货测试开启时由流程回写；仅发补货测试关闭且广告开启时 ASIN 当前必填，其余已有值继续保留。",
    fields: [
      "restock_test_asin",
      "restock_test_fnsku",
      "restock_test_storage_type",
    ],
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
  "sample_source",
  "sample_brand",
  "sample_title",
  "original_asin",
  "original_country",
  "restock_test_asin",
  "restock_test_fnsku",
  "restock_test_storage_type",
  ...SWITCH_FIELDS,
  "upload_video",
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
const SAMPLE_CONTENT_FIELDS = [
  "sample_brand",
  "sample_title",
  ...SAMPLE_POINT_FIELDS,
]
const LISTING_POINT_EDITOR_FIELDS = Array.from(
  { length: 5 },
  (_, index) => `manual_listing_point_${index + 1}`,
)
const RESTOCK_DATA_FIELDS = [
  "restock_test_asin",
  "restock_test_fnsku",
  "restock_test_storage_type",
]

function text(value) {
  return value === null || value === undefined
    ? ""
    : String(value).trim()
}

function anyAdSwitchOpen(form = {}) {
  return AD_SWITCH_FIELDS.some((field) => text(form[field]) === "开")
}

function adReadyWithAsin(form = {}) {
  const asin = text(form.restock_test_asin).toUpperCase()
  return (
    anyAdSwitchOpen(form) &&
    /^B[0-9A-Z]{9}$/.test(asin)
  )
}

export function listingBasicRequired(form = {}) {
  const aiEnabled = text(form.ai_listing) === "开"
  const uploadEnabled = text(form.upload_store) === "开"
  const uploadVideoEnabled = text(form.upload_video) === "开"
  const adOpen = anyAdSwitchOpen(form)
  return {
    chinese_keyword: adOpen,
    english_keyword: aiEnabled || uploadVideoEnabled,
    brand: aiEnabled || uploadEnabled || uploadVideoEnabled,
  }
}

function lineEditorText(fields, form) {
  return fields.map((field) => text(form[field])).join("\n")
}

function applyLineEditorText(fields, form, value) {
  const lines = String(value ?? "")
    .replace(/\r\n?/g, "\n")
    .split("\n")
  fields.forEach((field, index) => {
    form[field] = text(lines[index])
  })
  return form
}

export function listingPointsEditorText(form = {}) {
  return lineEditorText(LISTING_POINT_EDITOR_FIELDS, form)
}

export function applyListingPointsEditorText(form = {}, value = "") {
  return applyLineEditorText(LISTING_POINT_EDITOR_FIELDS, form, value)
}

export function samplePointsEditorText(form = {}) {
  return lineEditorText(SAMPLE_POINT_FIELDS, form)
}

export function applySamplePointsEditorText(form = {}, value = "") {
  return applyLineEditorText(SAMPLE_POINT_FIELDS, form, value)
}

export function imageLinksEditorText(form = {}) {
  return lineEditorText(IMAGE_FIELDS, form)
}

export function applyImageLinksEditorText(form = {}, value = "") {
  return applyLineEditorText(IMAGE_FIELDS, form, value)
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

function hasSampleContent(sample) {
  return Boolean(
    text(sample?.brand) ||
      text(sample?.title) ||
      (Array.isArray(sample?.points) &&
        sample.points.some((point) => text(point))),
  )
}

function displaySample(row) {
  const samples = Array.isArray(row?.sample_data) ? row.sample_data : []
  const expectedSource =
    text(row?.sample_source) === "样本ASIN处抓取" ? "asin" : "manual"
  return (
    samples.find(
      (sample) =>
        sample?.source_type === expectedSource &&
        hasSampleContent(sample),
    ) || null
  )
}

function displayListing(row = {}) {
  const aiSelected =
    row?.ai_listing_selected &&
    typeof row.ai_listing_selected === "object"
      ? row.ai_listing_selected
      : null
  const manual =
    row?.manual_listing_data &&
    typeof row.manual_listing_data === "object"
      ? row.manual_listing_data
      : null
  const upload =
    row?.upload_listing && typeof row.upload_listing === "object"
      ? row.upload_listing
      : null
  if (text(row?.ai_listing) === "开") {
    return aiSelected || upload || manual || {}
  }
  return manual || upload || aiSelected || {}
}

function hasRpaSampleCapture(row = {}) {
  const samples = Array.isArray(row?.sample_data) ? row.sample_data : []
  return samples.some((sample) => {
    if (sample?.source_type !== "asin") return false
    const source = text(
      sample.capture_source || sample.origin,
    ).toLowerCase()
    return source === "rpa" || source === "shadowbot-rpa"
  })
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
  const listingForDisplay = displayListing(row)
  const manualListingPoints = listingPoints(listingForDisplay)
  const sampleForDisplay = displaySample(row)
  const samplePoints = Array.isArray(sampleForDisplay?.points)
    ? sampleForDisplay.points
    : []
  const imageLinks = normalizedList(row.image_links, 9)
  const manualImageLinks = normalizedList(row.manual_image_links, 9)
  const sampleAsins = Array.isArray(row.sample_asins) ? row.sample_asins : []

  const form = {}
  for (const field of BASE_FIELDS) {
    const fallback =
      (SWITCH_FIELDS.includes(field) || field === "upload_video") &&
      field !== "sb_video"
        ? "关"
        : ""
    let value = row[field]
    if (field === "sample_brand") {
      value = text(row.sample_brand) || text(sampleForDisplay?.brand)
    }
    if (field === "sample_title") {
      value = text(row.sample_title) || text(sampleForDisplay?.title)
    }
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
      form[field] = text(row[field]) || text(listingForDisplay.title)
    } else if (field === "manual_listing_keywords") {
      form[field] =
        text(row[field]) || listingKeywords(listingForDisplay)
    } else {
      form[field] =
        text(row[field]) || text(manualListingPoints[index - 1])
    }
  })

  for (const slot of RPA_SAMPLE_ASIN_SLOTS) {
    form[slot.field] = ""
  }
  const sampleAsinRows = sampleAsins.length
    ? sampleAsins
    : (Array.isArray(row.sample_data) ? row.sample_data : []).filter(
        (sample) => sample?.source_type === "asin",
      )
  for (const item of sampleAsinRows) {
    const index = Number(item?.sample_index)
    const slot = RPA_SAMPLE_ASIN_SLOTS.find((item) => item.index === index)
    if (slot && text(item.asin)) {
      form[slot.field] = text(item.asin).toUpperCase()
    }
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

export function productEditFieldOrigin(field, form = {}, row = {}) {
  const aiEnabled = text(form.ai_listing) === "开"
  const uploadEnabled = text(form.upload_store) === "开"
  const sampleSource = text(form.sample_source)
  const productType = text(form.product_type || row?.product_type)

  if (
    aiEnabled &&
    sampleSource === "样本ASIN处抓取" &&
    SAMPLE_CONTENT_FIELDS.includes(field)
  ) {
    return hasRpaSampleCapture(row)
      ? "rpa-uploaded"
      : "worker-generated"
  }
  if (MANUAL_LISTING_FIELDS.includes(field) && aiEnabled) {
    return "worker-generated"
  }
  if (
    IMAGE_FIELDS.includes(field) &&
    uploadEnabled &&
    productType === "老品"
  ) {
    return "worker-generated"
  }
  if (
    RESTOCK_DATA_FIELDS.includes(field) &&
    text(form.restock_test) === "开"
  ) {
    return "rpa-uploaded"
  }
  return ""
}

export function uploadVideoAutoValue(form = {}, row = {}) {
  const productType = text(form.product_type || row?.product_type)
  const hasOwnAsin = Object.prototype.hasOwnProperty.call(
    form,
    "restock_test_asin",
  )
  const asin = text(
    hasOwnAsin ? form.restock_test_asin : row?.restock_test_asin,
  ).toUpperCase()
  const hasAsin = /^B[0-9A-Z]{9}$/.test(asin)
  const hasVideo = Boolean(text(row?.m3u8_url))
  return productType === "老品" && hasAsin && hasVideo ? "开" : "关"
}

function optionList(value, fallback = []) {
  const list = Array.isArray(value)
    ? value.map(text).filter(Boolean)
    : []
  return list.length ? list : [...fallback]
}

function addMappedValues(map, source) {
  if (!source || typeof source !== "object") return
  for (const [key, value] of Object.entries(source)) {
    addMappedValue(map, key, value)
  }
}

export function buildProductEditOptions(
  rows = [],
  currentRow = null,
  templateOptions = null,
) {
  const ownerDepartments = new Map()
  const ownerGroups = new Map()
  const storeCountries = new Map()
  const owners = new Set()
  const stores = new Set()
  const template =
    templateOptions && typeof templateOptions === "object"
      ? templateOptions
      : null
  const brands = new Set(
    template &&
      Array.isArray(template.brands) &&
      template.brands.length
      ? template.brands.map(text).filter(Boolean)
      : DEFAULT_BRAND_OPTIONS,
  )
  const hasTemplateOwners = Boolean(
    template &&
      Array.isArray(template.owners) &&
      template.owners.length,
  )
  const hasTemplateStores = Boolean(
    template &&
      Array.isArray(template.stores) &&
      template.stores.length,
  )
  const sourceRows = currentRow ? [...rows, currentRow] : rows

  if (template) {
    for (const owner of optionList(template.owners)) owners.add(owner)
    for (const store of optionList(template.stores)) stores.add(store)
    addMappedValues(ownerDepartments, template.owner_departments)
    addMappedValues(ownerGroups, template.owner_groups)
    addMappedValues(storeCountries, template.store_countries)
  }

  const relationRows =
    hasTemplateOwners && hasTemplateStores
      ? currentRow
        ? [currentRow]
        : []
      : sourceRows
  for (const row of relationRows) {
    const owner = text(row?.owner_name)
    const store = text(row?.store)
    const brand = text(row?.brand)
    if (owner) {
      owners.add(owner)
      if (!hasTemplateOwners || !ownerDepartments.has(owner)) {
        addMappedValue(ownerDepartments, owner, row.department)
      }
      if (!hasTemplateOwners || !ownerGroups.has(owner)) {
        addMappedValue(ownerGroups, owner, row.group_name)
      }
    }
    if (store) {
      stores.add(store)
      if (!hasTemplateStores || !storeCountries.has(store)) {
        addMappedValue(storeCountries, store, row.country)
      }
    }
    if (brand) brands.add(brand)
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
    productTypes: optionList(
      template?.product_types,
      PRODUCT_TYPE_OPTIONS,
    ),
    switchOptions: optionList(
      template?.switch_options,
      SWITCH_OPTIONS,
    ),
    sourceCountries: optionList(
      template?.source_countries,
      SOURCE_COUNTRY_OPTIONS,
    ),
    sampleSources: optionList(
      template?.sample_sources,
      SAMPLE_SOURCE_OPTIONS,
    ),
    brands: [...brands],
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
}

export function productEditFieldState(field, form = {}) {
  const aiEnabled = text(form.ai_listing) === "开"
  const uploadEnabled = text(form.upload_store) === "开"
  const sampleSource = text(form.sample_source)
  const productType = text(form.product_type)
  const restockTest = text(form.restock_test)
  const manualEnabled = manualListingEnabled(form)

  if (["department", "group_name", "country"].includes(field)) {
    return { disabled: true, reason: "由配置关系自动带出" }
  }
  if (field === "sb_video") {
    return { disabled: true, reason: "模板固定禁用，保持空白" }
  }
  if (field === "upload_video") {
    return {
      disabled: true,
      reason: "根据发补货 ASIN 和原链接视频链接自动带出",
    }
  }
  if (field === "sample_source" && !aiEnabled) {
    return { disabled: true, reason: "当前流程不需要；已有值会保留" }
  }
  if (RPA_SAMPLE_ASIN_SLOTS.some((slot) => slot.field === field)) {
    if (!aiEnabled || sampleSource !== "样本ASIN处抓取") {
      return {
        disabled: true,
        reason: "当前流程不需要；已有值会保留",
      }
    }
  }
  if (SAMPLE_CONTENT_FIELDS.includes(field) && !aiEnabled) {
    return {
      disabled: true,
      reason: "当前流程不需要；已有值会保留",
    }
  }
  if (
    SAMPLE_CONTENT_FIELDS.includes(field) &&
    sampleSource === "样本ASIN处抓取"
  ) {
    return {
      disabled: true,
      reason: "由样本抓取流程回传；已有值会保留",
    }
  }
  if (
    SAMPLE_CONTENT_FIELDS.includes(field) &&
    sampleSource !== "直接提供样本数据"
  ) {
    return {
      disabled: true,
      reason: "当前流程不需要；已有值会保留",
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
    return { disabled: true, reason: "当前流程不需要；已有值会保留" }
  }
  if (MANUAL_LISTING_FIELDS.includes(field) && !manualEnabled) {
    return {
      disabled: true,
      reason: "当前流程不需要；已有值会保留",
    }
  }
  if (["original_asin", "original_country"].includes(field)) {
    if (!uploadEnabled) {
      return { disabled: true, reason: "当前流程不需要；已有值会保留" }
    }
    if (productType !== "老品") {
      return { disabled: true, reason: "当前流程不需要；已有值会保留" }
    }
  }
  if (IMAGE_FIELDS.includes(field)) {
    if (!uploadEnabled) {
      return { disabled: true, reason: "当前流程不需要；已有值会保留" }
    }
    if (productType !== "新品") {
      return { disabled: true, reason: "当前流程不需要；已有值会保留" }
    }
  }
  if (
    [
      "restock_test_asin",
      "restock_test_fnsku",
      "restock_test_storage_type",
    ].includes(field)
  ) {
    if (restockTest === "开") {
      return {
        disabled: true,
        reason: "发补货测试开启时由流程回写；已有值会保留",
      }
    }
    if (!anyAdSwitchOpen(form)) {
      return {
        disabled: true,
        reason: "当前流程不需要；已有值会保留",
      }
    }
  }
  return { disabled: false, reason: "" }
}

export function isProductEditFieldVisible(field, form = {}) {
  if (["department", "group_name", "country"].includes(field)) return true
  if (field === "chinese_keyword") return anyAdSwitchOpen(form)
  if (field === "english_keyword") {
    return (
      text(form.ai_listing) === "开" ||
      text(form.upload_video) === "开"
    )
  }
  if (field === "brand") {
    return (
      text(form.ai_listing) === "开" ||
      text(form.upload_store) === "开" ||
      text(form.upload_video) === "开"
    )
  }
  if (PRODUCT_ATTRIBUTE_FIELDS.includes(field)) {
    return text(form.ai_listing) === "开"
  }
  if (field === "sb_video") return false
  return !productEditFieldState(field, form).disabled
}

export function applyProductEditCausality(form = {}) {
  // 开关只决定当前流程需要校验什么，不修改已经存在的字段。
  return form
}

export function buildProductEditPayload(form = {}) {
  const normalized = applyProductEditCausality({ ...form })
  const adReady = adReadyWithAsin(normalized)
  const payload = {}
  for (const field of RPA_PRODUCT_EDIT_FIELDS) {
    if (
      field === "upload_video" ||
      IMAGE_FIELDS.includes(field) ||
      MANUAL_IMAGE_FIELDS.includes(field) ||
      SAMPLE_POINT_FIELDS.includes(field) ||
      RPA_SAMPLE_ASIN_SLOTS.some((slot) => slot.field === field)
    ) {
      continue
    }
    const value = normalized[field]
    if (
      adReady &&
      ["sample_brand", "sample_title"].includes(field) &&
      !text(value)
    ) {
      continue
    }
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
  const samplePoints = SAMPLE_POINT_FIELDS.map((field) =>
    text(normalized[field]),
  ).filter(Boolean)
  if (!adReady || samplePoints.length) {
    payload.sample_points = samplePoints
  }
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

export function validateProductEditForm(form = {}) {
  const normalized = applyProductEditCausality({ ...form })
  const errors = {}
  const aiEnabled = normalized.ai_listing === "开"
  const uploadEnabled = normalized.upload_store === "开"
  const manualEnabled = manualListingEnabled(normalized)
  const adOpen = anyAdSwitchOpen(normalized)
  const adReady = adReadyWithAsin(normalized)

  for (const field of FIXED_REQUIRED_FIELDS) {
    if (!text(normalized[field])) {
      setRequiredError(errors, field, FIELD_META[field]?.label || field)
    }
  }

  if (normalized.product_type && !["新品", "老品"].includes(normalized.product_type)) {
    errors.product_type = "新/老品只能选择新品或老品"
  }

  const listingRequired = listingBasicRequired(normalized)
  for (const [field, required] of Object.entries(listingRequired)) {
    if (required && !text(normalized[field])) {
        setRequiredError(errors, field, FIELD_META[field].label)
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

  if (aiEnabled && !adReady) {
    if (!text(normalized.sample_source)) {
      errors.sample_source = "样本来源不能为空"
    } else if (normalized.sample_source === "样本ASIN处抓取") {
      const asins = RPA_SAMPLE_ASIN_SLOTS.map((slot) => normalized[slot.field])
      if (!asins.some((asin) => text(asin))) {
        errors.sample_source = "ASIN 抓取时至少填写 1 个样本 ASIN"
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

  if (
    adOpen &&
    text(normalized.restock_test) !== "开" &&
    !text(normalized.restock_test_asin)
  ) {
    errors.restock_test_asin =
      "广告流程开启且发补货测试关闭时，ASIN不能为空"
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

  const asinFields = []
  if (
    normalized.upload_store === "开" &&
    normalized.product_type === "老品"
  ) {
    asinFields.push("original_asin")
  }
  if (anyAdSwitchOpen(normalized) && normalized.restock_test !== "开") {
    asinFields.push("restock_test_asin")
  }
  for (const field of asinFields) {
    const asin = text(normalized[field]).toUpperCase()
    if (asin && !/^B[0-9A-Z]{9}$/.test(asin)) {
      errors[field] = "ASIN 应为 10 位且以 B 开头"
    }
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
  const adReady = adReadyWithAsin(normalized)

  if (FIXED_REQUIRED_FIELDS.has(field)) return true
  if (listingBasicRequired(normalized)[field]) return true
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
  if (aiEnabled && !adReady && field === "sample_source") return true
  if (
    aiEnabled &&
    !adReady &&
    normalized.sample_source === "直接提供样本数据" &&
    SAMPLE_CONTENT_FIELDS.includes(field)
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
  if (
    anyAdSwitchOpen(normalized) &&
    text(normalized.restock_test) !== "开" &&
    field === "restock_test_asin"
  ) {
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
    if (!country) {
      warnings.push("该店铺没有唯一匹配的国家，请先检查店铺配置。")
    }
  }
  return warnings
}

export function productEditSectionErrors(section, errors = {}) {
  if (section.key === "validation") return Object.values(errors)
  const fieldNames = new Set(
    section.fields.flatMap((field) => [
      field.field,
      ...(field.errorFields || []),
    ]),
  )
  if (section.key === "new-images") fieldNames.add("image_links")
  return Object.entries(errors)
    .filter(([field]) => fieldNames.has(field))
    .map(([, message]) => message)
}
