const STORAGE_PREFIX = 'erp:pro-table:columns:'

export function collectLeafColumns(columns = []) {
  return columns.flatMap((column) => {
    if (Array.isArray(column.children) && column.children.length) {
      return collectLeafColumns(column.children)
    }
    return column.field ? [column] : []
  })
}

export function defaultVisibleFields(columns = []) {
  return collectLeafColumns(columns)
    .filter((column) => column.visible !== false)
    .map((column) => column.field)
}

export function readVisibleFields(storageKey, columns = []) {
  const available = new Set(collectLeafColumns(columns).map((column) => column.field))
  const defaults = defaultVisibleFields(columns)
  if (!storageKey || typeof window === 'undefined') return defaults

  try {
    const stored = JSON.parse(
      window.localStorage.getItem(`${STORAGE_PREFIX}${storageKey}`) || '[]',
    )
    const selected = Array.isArray(stored)
      ? stored.filter((field) => available.has(field))
      : []
    return selected.length ? selected : defaults
  } catch {
    return defaults
  }
}

export function writeVisibleFields(storageKey, fields) {
  if (!storageKey || typeof window === 'undefined') return
  window.localStorage.setItem(
    `${STORAGE_PREFIX}${storageKey}`,
    JSON.stringify(fields),
  )
}

export function clearVisibleFields(storageKey) {
  if (!storageKey || typeof window === 'undefined') return
  window.localStorage.removeItem(`${STORAGE_PREFIX}${storageKey}`)
}
