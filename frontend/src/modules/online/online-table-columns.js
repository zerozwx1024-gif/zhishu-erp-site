import { computed, nextTick, ref, watch } from "vue"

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
    return { hiddenKeys: [], exportHiddenKeys: [], pinnedKeys: null }
  }
  try {
    const value = JSON.parse(
      window.localStorage.getItem(storageKey(tableKey)) || "{}",
    )
    return {
      hiddenKeys: normalizeKeys(value?.hiddenKeys),
      exportHiddenKeys: normalizeKeys(value?.exportHiddenKeys),
      pinnedKeys: Array.isArray(value?.pinnedKeys)
        ? normalizeKeys(value.pinnedKeys)
        : null,
    }
  } catch {
    return { hiddenKeys: [], exportHiddenKeys: [], pinnedKeys: null }
  }
}

export function writeOnlineTableColumnPreferences(
  tableKey,
  hiddenKeys,
  exportHiddenKeys,
  pinnedKeys,
) {
  if (typeof window === "undefined") return
  window.localStorage.setItem(
    storageKey(tableKey),
    JSON.stringify({
      hiddenKeys: normalizeKeys(hiddenKeys),
      exportHiddenKeys: normalizeKeys(exportHiddenKeys),
      pinnedKeys: normalizeKeys(pinnedKeys),
    }),
  )
}

export function useOnlineTableColumns(
  tableKey,
  columns,
  { defaultPinnedKeys = [] } = {},
) {
  const preferences = readOnlineTableColumnPreferences(tableKey)
  const allKeys = columns.map((column) => column.key)
  const hiddenKeys = ref(
    preferences.hiddenKeys.filter((key) => allKeys.includes(key)),
  )
  const exportHiddenKeys = ref(
    preferences.exportHiddenKeys.filter((key) => allKeys.includes(key)),
  )
  const initialPinnedKeys =
    preferences.pinnedKeys === null
      ? normalizeKeys(defaultPinnedKeys)
      : preferences.pinnedKeys
  const pinnedKeys = ref(
    initialPinnedKeys.filter(
      (key) =>
        allKeys.includes(key) && !hiddenKeys.value.includes(key),
    ),
  )

  watch(
    [hiddenKeys, exportHiddenKeys, pinnedKeys],
    ([nextHiddenKeys, nextExportHiddenKeys, nextPinnedKeys]) => {
      writeOnlineTableColumnPreferences(
        tableKey,
        nextHiddenKeys,
        nextExportHiddenKeys,
        nextPinnedKeys.filter(
          (key) => !nextHiddenKeys.includes(key),
        ),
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
    pinnedKeys.value = pinnedKeys.value.filter(
      (key) => !hiddenKeys.value.includes(key),
    )
  }

  function setExportHiddenKeys(keys) {
    exportHiddenKeys.value = normalizeKeys(keys).filter((key) =>
      allKeys.includes(key),
    )
  }

  function setPinnedKeys(keys) {
    pinnedKeys.value = normalizeKeys(keys).filter(
      (key) =>
        allKeys.includes(key) && !hiddenKeys.value.includes(key),
    )
  }

  function isPinned(key) {
    return pinnedKeys.value.includes(key)
  }

  function resetColumns() {
    hiddenKeys.value = []
    exportHiddenKeys.value = []
    pinnedKeys.value = normalizeKeys(defaultPinnedKeys).filter((key) =>
      allKeys.includes(key),
    )
  }

  return {
    hiddenKeys,
    exportHiddenKeys,
    pinnedKeys,
    defaultPinnedKeys: normalizeKeys(defaultPinnedKeys),
    visibleColumns,
    exportColumns,
    isVisible,
    isPinned,
    setHiddenKeys,
    setExportHiddenKeys,
    setPinnedKeys,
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

export async function applyPinnedTableColumns(
  tableRef,
  columns,
  pinnedKeys,
) {
  await nextTick()
  const table = tableRef?.value || tableRef
  const columnState =
    table?.store?.states?._columns?.value ||
    table?.store?.states?.columns?.value
  if (!Array.isArray(columnState)) return false

  const pinned = new Set(normalizeKeys(pinnedKeys))
  const pinnedLabels = new Set(
    columns
      .filter((column) => pinned.has(column.key))
      .map((column) => String(column.label || "")),
  )
  let changed = false
  columnState.forEach((column) => {
    if (!column?.label || column.fixed === "right") return
    const nextFixed = pinnedLabels.has(String(column.label))
      ? "left"
      : false
    if (column.fixed !== nextFixed) {
      column.fixed = nextFixed
      changed = true
    }
  })
  if (changed) {
    await nextTick()
    table.store?.scheduleLayout?.(true, true)
    table.doLayout?.()
  }
  return changed
}
