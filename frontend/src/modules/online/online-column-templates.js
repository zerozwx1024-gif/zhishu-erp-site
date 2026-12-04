const TEMPLATE_STORAGE_PREFIX = "erp:online-column-templates:v1:"
const MAX_TEMPLATES_PER_TABLE = 30

function normalizeKeys(value) {
  if (!Array.isArray(value)) return []
  return [...new Set(value.map((item) => String(item || "").trim()).filter(Boolean))]
}

function storageKey(userKey, templateKey) {
  return `${TEMPLATE_STORAGE_PREFIX}${String(userKey || "anonymous")}:${String(
    templateKey || "default",
  )}`
}

function normalizeTemplate(template) {
  const id = String(template?.id || "").trim()
  const name = String(template?.name || "").trim().slice(0, 40)
  if (!id || !name) return null
  return {
    id,
    name,
    hiddenKeys: normalizeKeys(template?.hiddenKeys),
    pinnedKeys: normalizeKeys(template?.pinnedKeys),
    rightPinnedKeys: normalizeKeys(template?.rightPinnedKeys),
    columnOrder: normalizeKeys(template?.columnOrder),
    updatedAt: String(template?.updatedAt || ""),
  }
}

export function readOnlineColumnTemplates(userKey, templateKey) {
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

export function writeOnlineColumnTemplates(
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
