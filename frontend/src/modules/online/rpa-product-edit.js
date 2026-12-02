const FIELD_META = {
  msku: { label: "MSKU", required: true },
  owner_name: { label: "归属人", required: true, type: "owner" },
  department: {
    label: "部门",
    required: true,
    readonly: true,
    hint: "由归属人对应的配置自动带出",
  },
  group_name: {
    label: "组名",
    required: true,
    readonly: true,
    hint: "由归属人对应的配置自动带出",
  },
  store: { label: "店铺", required: true, type: "store" },
  country: {
    label: "国家",
    required: true,
    readonly: true,
    hint: "由店铺对应的配置自动带出",
  },
  site: {
    label: "站点",
    required: true,
    readonly: true,
    hint: "由店铺对应的配置自动带出",
  },
  product_type: {
    label: "新/老品",
    required: true,
    type: "select",
    options: ["新品", "老品"],
  },
  chinese_keyword: { label: "中文核心关键词", required: true },
  english_keyword: { label: "英文核心关键词", required: true },
  brand: { label: "品牌", required: true },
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
  quantity: { label: "数量", type: "number", min: 0 },
  color: { label: "颜色" },
  capacity: { label: "容量" },
  size: { label: "尺寸" },
  product_weight: { label: "产品重量" },
  power: { label: "功率" },
  other: { label: "其他", multiline: true, wide: true },
}

export const RPA_PRODUCT_EDIT_FIELD_META = Object.freeze(FIELD_META)

export const RPA_PRODUCT_EDIT_SECTIONS = [
  {
    key: "identity",
    title: "基础归属",
    description: "归属人和店铺决定后续部门、组名、国家与站点，关联字段由现有配置校验。",
    fields: [
      "msku",
      "owner_name",
      "department",
      "group_name",
      "store",
      "country",
      "site",
      "product_type",
    ],
  },
  {
    key: "classification",
    title: "识别信息",
    description: "这些字段用于识别商品和准备 Listing；中文、英文关键词与品牌必须填写。",
    fields: ["chinese_keyword", "english_keyword", "brand", "category_node"],
  },
  {
    key: "logistics",
    title: "价格与物流规格",
    description: "上传店铺开关为“开”时，类目、售价、长宽高和重量都是上传前置条件。",
    fields: ["price", "length_cm", "width_cm", "height_cm", "weight_g", "quantity"],
  },
  {
    key: "attributes",
    title: "商品属性",
    description: "补充可用于 Listing 的产品属性；不得虚构材质、尺寸、容量或配件。",
    fields: ["color", "capacity", "size", "product_weight", "power", "other"],
  },
].map((section) => ({
  ...section,
  fields: section.fields.map((field) => ({
    field,
    ...FIELD_META[field],
  })),
}))

export const RPA_PRODUCT_EDIT_FIELDS = Object.freeze(
  Object.keys(FIELD_META),
)

const NUMERIC_FIELDS = new Set(
  RPA_PRODUCT_EDIT_FIELDS.filter(
    (field) => FIELD_META[field].type === "number",
  ),
)

function text(value) {
  return value === null || value === undefined
    ? ""
    : String(value).trim()
}

function addMappedValue(map, key, value) {
  const normalizedKey = text(key)
  const normalizedValue = text(value)
  if (!normalizedKey || !normalizedValue) return
  if (!map.has(normalizedKey)) map.set(normalizedKey, new Set())
  map.get(normalizedKey).add(normalizedValue)
}

export function createProductEditForm(row = {}) {
  return Object.fromEntries(
    RPA_PRODUCT_EDIT_FIELDS.map((field) => {
      const raw = row[field]
      if (NUMERIC_FIELDS.has(field)) {
        return [
          field,
          raw === null || raw === undefined || text(raw) === ""
            ? null
            : Number(raw),
        ]
      }
      return [field, raw ?? ""]
    }),
  )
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

function uniqueValue(set) {
  return set?.size === 1 ? [...set][0] : ""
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

export function buildProductEditPayload(form = {}) {
  return Object.fromEntries(
    RPA_PRODUCT_EDIT_FIELDS.map((field) => {
      const value = form[field]
      if (NUMERIC_FIELDS.has(field)) {
        return [
          field,
          value === null || value === undefined || text(value) === ""
            ? null
            : Number(value),
        ]
      }
      return [field, text(value)]
    }),
  )
}

export function validateProductEditForm(form = {}, { uploadStore = "" } = {}) {
  const errors = {}
  const storeUploadRequired = uploadStore === "开"

  for (const field of RPA_PRODUCT_EDIT_FIELDS) {
    const meta = FIELD_META[field]
    const required =
      meta.required ||
      (storeUploadRequired && meta.requiredWhenStoreUpload)
    if (required && text(form[field]) === "") {
      errors[field] = `${meta.label}不能为空`
    }
    if (
      meta.type === "number" &&
      text(form[field]) !== "" &&
      (!Number.isFinite(Number(form[field])) || Number(form[field]) < 0)
    ) {
      errors[field] = `${meta.label}必须为大于或等于 0 的数字`
    }
  }

  return errors
}

export function isProductEditFieldRequired(
  field,
  { uploadStore = "" } = {},
) {
  const meta = FIELD_META[field]
  return Boolean(
    meta?.required ||
      (uploadStore === "开" && meta?.requiredWhenStoreUpload),
  )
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
