import { computed, ref, watch } from "vue"

const STORAGE_PREFIX = "erp:online-table-columns:v1:"

function normalizeKeys(value) {
  if (!Array.isArray(value)) return []
  return [...new Set(value.map((item) => String(item || "").trim()).filter(Boolean))]
}

function storageKey(tableKey) {
  return `${STORAGE_PREFIX}${String(tableKey || "").trim()}`
}

export function readOnlineTableColumnPreferences(tableKey) {
  if (typeof window === "undefined") {
    return { hiddenKeys: [], exportHiddenKeys: [] }
  }
  try {
    const value = JSON.parse(
      window.localStorage.getItem(storageKey(tableKey)) || "{}",
    )
    return {
      hiddenKeys: normalizeKeys(value?.hiddenKeys),
      exportHiddenKeys: normalizeKeys(value?.exportHiddenKeys),
    }
  } catch {
    return { hiddenKeys: [], exportHiddenKeys: [] }
  }
}

export function writeOnlineTableColumnPreferences(
  tableKey,
  hiddenKeys,
  exportHiddenKeys,
) {
  if (typeof window === "undefined") return
  window.localStorage.setItem(
    storageKey(tableKey),
    JSON.stringify({
      hiddenKeys: normalizeKeys(hiddenKeys),
      exportHiddenKeys: normalizeKeys(exportHiddenKeys),
    }),
  )
}

export function useOnlineTableColumns(tableKey, columns) {
  const preferences = readOnlineTableColumnPreferences(tableKey)
  const allKeys = columns.map((column) => column.key)
  const hiddenKeys = ref(
    preferences.hiddenKeys.filter((key) => allKeys.includes(key)),
  )
  const exportHiddenKeys = ref(
    preferences.exportHiddenKeys.filter((key) => allKeys.includes(key)),
  )

  watch(
    [hiddenKeys, exportHiddenKeys],
    ([nextHiddenKeys, nextExportHiddenKeys]) => {
      writeOnlineTableColumnPreferences(
        tableKey,
        nextHiddenKeys,
        nextExportHiddenKeys,
      )
    },
    { deep: true },
  )

  const visibleColumns = computed(() =>
    columns.filter((column) => !hiddenKeys.value.includes(column.key)),
  )
  const exportColumns = computed(() =>
    columns.filter((column) => !exportHiddenKeys.value.includes(column.key)),
  )

  function isVisible(key) {
    return !hiddenKeys.value.includes(key)
  }

  function setHiddenKeys(keys) {
    hiddenKeys.value = normalizeKeys(keys).filter((key) => allKeys.includes(key))
  }

  function setExportHiddenKeys(keys) {
    exportHiddenKeys.value = normalizeKeys(keys).filter((key) =>
      allKeys.includes(key),
    )
  }

  function resetColumns() {
    hiddenKeys.value = []
    exportHiddenKeys.value = []
  }

  return {
    hiddenKeys,
    exportHiddenKeys,
    visibleColumns,
    exportColumns,
    isVisible,
    setHiddenKeys,
    setExportHiddenKeys,
    resetColumns,
  }
}

export function tableExportCellValue(value) {
  if (value === null || value === undefined) return ""
  if (Array.isArray(value)) {
    return value
      .map((item) => tableExportCellValue(item))
      .filter(Boolean)
      .join("\n")
  }
  if (typeof value === "object") {
    return JSON.stringify(value)
  }
  return String(value)
}
