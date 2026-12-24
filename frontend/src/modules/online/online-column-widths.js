export const MIN_ONLINE_COLUMN_WIDTH = 40
export const MAX_ONLINE_COLUMN_WIDTH = 1200
export const DEFAULT_ONLINE_COLUMN_WIDTH = 100

const WIDTH_TEMPLATE_STORAGE_PREFIX =
  "erp:online-column-width-templates:v1:"
const MAX_TEMPLATES_PER_TABLE = 30

export function normalizeOnlineColumnWidth(value) {
  const width = Math.round(Number(value))
  if (!Number.isFinite(width)) return 0
  if (width < MIN_ONLINE_COLUMN_WIDTH || width > MAX_ONLINE_COLUMN_WIDTH) {
    return 0
  }
  return width
}

function normalizeStoredWidths(value) {
  if (!value || typeof value !== "object" || Array.isArray(value)) {
    return {}
  }
  const widths = {}
  for (const [rawKey, rawWidth] of Object.entries(value)) {
    const key = String(rawKey || "").trim()
    const width = normalizeOnlineColumnWidth(rawWidth)
    if (key && width) widths[key] = width
  }
  return widths
}

export function normalizeColumnWidthMap(
  value,
  columns = [],
  fallback = {},
) {
  const source = normalizeStoredWidths(value)
  const defaults = normalizeStoredWidths(fallback)
  const keys = Array.isArray(columns) && columns.length
    ? [
        ...new Set(
          columns
            .map((column) => String(column?.key || "").trim())
            .filter(Boolean),
        ),
      ]
    : [...new Set([...Object.keys(defaults), ...Object.keys(source)])]
  const result = {}
  for (const key of keys) {
    const width =
      source[key] ||
      defaults[key] ||
      (Array.isArray(columns) && columns.length
        ? DEFAULT_ONLINE_COLUMN_WIDTH
        : 0)
    if (width) result[key] = width
  }
  return result
}

export function columnWidthsSignature(widths = {}) {
  const normalized = normalizeStoredWidths(widths)
  return JSON.stringify(
    Object.keys(normalized)
      .sort()
      .map((key) => [key, normalized[key]]),
  )
}

export function fitConfiguredColumnWidths(columnWidths, availableWidth) {
  const widths = (Array.isArray(columnWidths) ? columnWidths : []).map(
    (width) => {
      const value = Math.round(Number(width))
      return Number.isFinite(value) && value > 0 ? value : 0
    },
  )
  const available = Math.floor(Number(availableWidth))
  const total = widths.reduce((sum, width) => sum + width, 0)
  if (
    !widths.length ||
    total <= 0 ||
    !Number.isFinite(available) ||
    available <= total
  ) {
    return widths
  }

  const quotas = widths.map((width) => (width * available) / total)
  const fitted = quotas.map((quota) => Math.floor(quota))
  const remainder = available - fitted.reduce((sum, width) => sum + width, 0)
  const remainderOrder = widths
    .map((width, index) => ({
      index,
      width,
      fraction: quotas[index] - fitted[index],
    }))
    .filter((item) => item.width > 0)
    .sort(
      (left, right) =>
        right.fraction - left.fraction || left.index - right.index,
    )
  if (remainderOrder.length) {
    for (let index = 0; index < remainder; index += 1) {
      fitted[remainderOrder[index % remainderOrder.length].index] += 1
    }
  }
  return fitted
}

function storageKey(userKey, templateKey) {
  return `${WIDTH_TEMPLATE_STORAGE_PREFIX}${String(
    userKey || "anonymous",
  )}:${String(templateKey || "default")}`
}

function normalizeTemplate(template) {
  const id = String(template?.id || "").trim()
  const name = String(template?.name || "").trim().slice(0, 40)
  if (!id || !name) return null
  return {
    id,
    name,
    columnWidths: normalizeStoredWidths(template?.columnWidths),
    updatedAt: String(template?.updatedAt || ""),
  }
}

export function readOnlineColumnWidthTemplates(userKey, templateKey) {
  if (typeof window === "undefined") return []
  try {
    const value = JSON.parse(
      window.localStorage.getItem(storageKey(userKey, templateKey)) || "[]",
    )
    if (!Array.isArray(value)) return []
    const seenIds = new Set()
    return value
      .map(normalizeTemplate)
      .filter((template) => {
        if (!template || seenIds.has(template.id)) return false
        seenIds.add(template.id)
        return true
      })
      .slice(0, MAX_TEMPLATES_PER_TABLE)
  } catch {
    return []
  }
}

export function writeOnlineColumnWidthTemplates(
  userKey,
  templateKey,
  templates,
) {
  if (typeof window === "undefined") return
  const next = (Array.isArray(templates) ? templates : [])
    .map(normalizeTemplate)
    .filter(Boolean)
    .slice(0, MAX_TEMPLATES_PER_TABLE)
  window.localStorage.setItem(
    storageKey(userKey, templateKey),
    JSON.stringify(next),
  )
}
