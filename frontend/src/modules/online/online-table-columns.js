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
    return {
      hiddenKeys: [],
      exportHiddenKeys: [],
      pinnedKeys: null,
      rightPinnedKeys: null,
      columnOrder: null,
    }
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
      rightPinnedKeys: Array.isArray(value?.rightPinnedKeys)
        ? normalizeKeys(value.rightPinnedKeys)
        : null,
      columnOrder: Array.isArray(value?.columnOrder)
        ? normalizeKeys(value.columnOrder)
        : null,
    }
  } catch {
    return {
      hiddenKeys: [],
      exportHiddenKeys: [],
      pinnedKeys: null,
      rightPinnedKeys: null,
      columnOrder: null,
    }
  }
}

export function writeOnlineTableColumnPreferences(
  tableKey,
  hiddenKeys,
  exportHiddenKeys,
  pinnedKeys,
  rightPinnedKeys,
  columnOrder,
) {
  if (typeof window === "undefined") return
  window.localStorage.setItem(
    storageKey(tableKey),
    JSON.stringify({
      hiddenKeys: normalizeKeys(hiddenKeys),
      exportHiddenKeys: normalizeKeys(exportHiddenKeys),
      pinnedKeys: normalizeKeys(pinnedKeys),
      rightPinnedKeys: normalizeKeys(rightPinnedKeys),
      columnOrder: normalizeKeys(columnOrder),
    }),
  )
}

export function useOnlineTableColumns(
  tableKey,
  columns,
  {
    defaultPinnedKeys = [],
    defaultRightPinnedKeys = [],
    defaultColumnOrder = [],
  } = {},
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
  const rightPinnedKeys = ref(
    (
      preferences.rightPinnedKeys === null
        ? normalizeKeys(defaultRightPinnedKeys)
        : preferences.rightPinnedKeys
    ).filter(
      (key) =>
        allKeys.includes(key) &&
        !hiddenKeys.value.includes(key) &&
        !pinnedKeys.value.includes(key),
    ),
  )
  const initialOrder =
    preferences.columnOrder === null
      ? normalizeKeys(defaultColumnOrder)
      : preferences.columnOrder
  const columnOrder = ref([
    ...initialOrder.filter((key) => allKeys.includes(key)),
    ...allKeys.filter((key) => !initialOrder.includes(key)),
  ])

  watch(
    [hiddenKeys, exportHiddenKeys, pinnedKeys, rightPinnedKeys, columnOrder],
    ([
      nextHiddenKeys,
      nextExportHiddenKeys,
      nextPinnedKeys,
      nextRightPinnedKeys,
      nextColumnOrder,
    ]) => {
      writeOnlineTableColumnPreferences(
        tableKey,
        nextHiddenKeys,
        nextExportHiddenKeys,
        nextPinnedKeys.filter(
          (key) => !nextHiddenKeys.includes(key),
        ),
        nextRightPinnedKeys.filter(
          (key) => !nextHiddenKeys.includes(key),
        ),
        nextColumnOrder,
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
    rightPinnedKeys.value = rightPinnedKeys.value.filter(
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
    rightPinnedKeys.value = rightPinnedKeys.value.filter(
      (key) => !pinnedKeys.value.includes(key),
    )
  }

  function setRightPinnedKeys(keys) {
    rightPinnedKeys.value = normalizeKeys(keys).filter(
      (key) =>
        allKeys.includes(key) &&
        !hiddenKeys.value.includes(key),
    )
    pinnedKeys.value = pinnedKeys.value.filter(
      (key) => !rightPinnedKeys.value.includes(key),
    )
  }

  function setColumnOrder(keys) {
    const normalized = normalizeKeys(keys).filter((key) =>
      allKeys.includes(key),
    )
    columnOrder.value = [
      ...normalized,
      ...allKeys.filter((key) => !normalized.includes(key)),
    ]
  }

  function isPinned(key) {
    return pinnedKeys.value.includes(key)
  }

  function isRightPinned(key) {
    return rightPinnedKeys.value.includes(key)
  }

  function fixedPosition(key) {
    if (pinnedKeys.value.includes(key)) return "left"
    if (rightPinnedKeys.value.includes(key)) return "right"
    return false
  }

  function resetColumns() {
    hiddenKeys.value = []
    exportHiddenKeys.value = []
    pinnedKeys.value = normalizeKeys(defaultPinnedKeys).filter((key) =>
      allKeys.includes(key),
    )
    rightPinnedKeys.value = normalizeKeys(defaultRightPinnedKeys).filter(
      (key) =>
        allKeys.includes(key) && !pinnedKeys.value.includes(key),
    )
    setColumnOrder(defaultColumnOrder)
  }

  return {
    hiddenKeys,
    exportHiddenKeys,
    pinnedKeys,
    rightPinnedKeys,
    columnOrder,
    defaultPinnedKeys: normalizeKeys(defaultPinnedKeys),
    defaultRightPinnedKeys: normalizeKeys(defaultRightPinnedKeys),
    defaultColumnOrder: [
      ...normalizeKeys(defaultColumnOrder).filter((key) =>
        allKeys.includes(key),
      ),
      ...allKeys.filter((key) => !defaultColumnOrder.includes(key)),
    ],
    visibleColumns,
    exportColumns,
    isVisible,
    isPinned,
    isRightPinned,
    fixedPosition,
    setHiddenKeys,
    setExportHiddenKeys,
    setPinnedKeys,
    setRightPinnedKeys,
    setColumnOrder,
    resetColumns,
  }
}

export async function applyTableColumnOrder(
  tableRef,
  columns,
  columnOrder,
) {
  await nextTick()
  const table = tableRef?.value || tableRef
  const columnState =
    table?.store?.states?._columns?.value ||
    table?.store?.states?.columns?.value
  if (!Array.isArray(columnState)) return false

  const optionByKey = new Map(columns.map((column) => [column.key, column]))
  const rankByLabel = new Map()
  normalizeKeys(columnOrder).forEach((key, index) => {
    const column = optionByKey.get(key)
    if (column) rankByLabel.set(String(column.label || ""), index)
  })

  let nextRank = rankByLabel.size
  columnState.forEach((column) => {
    const rank = rankByLabel.get(String(column.label || ""))
    column.no = rank == null ? nextRank++ : rank
  })
  columnState.sort((left, right) => left.no - right.no)
  table.store?.scheduleLayout?.(true, true)
  table.doLayout?.()
  return true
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

export function expandExportColumns(columns = [], expansions = {}) {
  return columns.flatMap((column) => {
    const expansion = expansions?.[column.key]
    if (!Array.isArray(expansion) || !expansion.length) {
      return [column]
    }
    return expansion.map((item) => ({
      ...item,
      key: `${column.key}:${item.key}`,
    }))
  })
}

export function appendOrderKey(columnOrder, key) {
  return [
    ...normalizeKeys(columnOrder).filter((item) => item !== key),
    key,
  ]
}

export function removeOrderKey(columnOrder, key) {
  return normalizeKeys(columnOrder).filter((item) => item !== key)
}

export function toggleAllColumnSelection(hiddenKeys, allKeys) {
  return normalizeKeys(hiddenKeys).length ? [] : normalizeKeys(allKeys)
}
