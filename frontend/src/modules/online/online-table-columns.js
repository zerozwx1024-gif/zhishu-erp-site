import { computed, nextTick, ref, watch } from "vue"

import {
  fitConfiguredColumnWidths,
  normalizeColumnWidthMap,
  normalizeOnlineColumnWidth,
} from "./online-column-widths"
import { reportLocalPreferenceWriteFailure } from "./local-preference-feedback"

const STORAGE_PREFIX = "erp:online-table-columns:v1:"
const CURRENT_STORAGE_VERSION = 4

function normalizeKeys(value) {
  if (!Array.isArray(value)) return []
  return [...new Set(value.map((item) => String(item || "").trim()).filter(Boolean))]
}

function storageKey(tableKey) {
  return `${STORAGE_PREFIX}${String(tableKey || "").trim()}`
}

function defaultWidthSignatureKey(tableKey) {
  return `${storageKey(tableKey)}:default-widths`
}

function widthsSignature(widths) {
  return JSON.stringify(
    Object.keys(widths)
      .sort()
      .map((key) => [key, widths[key]]),
  )
}

function readDefaultWidthSignature(tableKey) {
  if (typeof window === "undefined") return ""
  try {
    return window.localStorage.getItem(defaultWidthSignatureKey(tableKey)) || ""
  } catch {
    return ""
  }
}

function rememberDefaultWidthSignature(tableKey, signature) {
  if (typeof window === "undefined") return
  try {
    window.localStorage.setItem(
      defaultWidthSignatureKey(tableKey),
      signature,
    )
  } catch {
    reportLocalPreferenceWriteFailure()
  }
}

export function readOnlineTableColumnPreferences(tableKey) {
  if (typeof window === "undefined") {
    return {
      version: 1,
      hiddenKeys: [],
      exportHiddenKeys: [],
      pinnedKeys: null,
      rightPinnedKeys: null,
      columnOrder: null,
      columnWidths: {},
    }
  }
  try {
    const value = JSON.parse(
      window.localStorage.getItem(storageKey(tableKey)) || "{}",
    )
    return {
      version: Number(value?.version || 1),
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
      columnWidths: normalizeColumnWidthMap(value?.columnWidths),
    }
  } catch {
    return {
      version: 1,
      hiddenKeys: [],
      exportHiddenKeys: [],
      pinnedKeys: null,
      rightPinnedKeys: null,
      columnOrder: null,
      columnWidths: {},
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
  columnWidths = {},
) {
  if (typeof window === "undefined") return
  window.localStorage.setItem(
    storageKey(tableKey),
    JSON.stringify({
      version: CURRENT_STORAGE_VERSION,
      hiddenKeys: normalizeKeys(hiddenKeys),
      exportHiddenKeys: normalizeKeys(exportHiddenKeys),
      pinnedKeys: normalizeKeys(pinnedKeys),
      rightPinnedKeys: normalizeKeys(rightPinnedKeys),
      columnOrder: normalizeKeys(columnOrder),
      columnWidths: normalizeColumnWidthMap(columnWidths),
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
    defaultColumnWidths = {},
    columnWidthMigrations = {},
  } = {},
) {
  const preferences = readOnlineTableColumnPreferences(tableKey)
  const allKeys = columns.map((column) => column.key)
  const resolvedDefaultColumnWidths = normalizeColumnWidthMap(
    defaultColumnWidths,
    columns,
  )
  const resolvedDefaultWidthSignature = widthsSignature(
    resolvedDefaultColumnWidths,
  )
  const storedDefaultWidthSignature =
    readDefaultWidthSignature(tableKey)
  const defaultsChanged =
    Boolean(storedDefaultWidthSignature) &&
    storedDefaultWidthSignature !== resolvedDefaultWidthSignature
  const migratedColumnWidths =
    preferences.version >= CURRENT_STORAGE_VERSION &&
    !defaultsChanged
      ? { ...preferences.columnWidths }
      : {}
  rememberDefaultWidthSignature(
    tableKey,
    resolvedDefaultWidthSignature,
  )
  if (preferences.version < 3) {
    for (const [key, migration] of Object.entries(columnWidthMigrations)) {
      const current = normalizeOnlineColumnWidth(migratedColumnWidths[key])
      const from = normalizeOnlineColumnWidth(migration?.from)
      const to = normalizeOnlineColumnWidth(migration?.to)
      if (current && from && to && current === from) {
        migratedColumnWidths[key] = to
      }
    }
  }
  const columnWidths = ref(
    normalizeColumnWidthMap(
      migratedColumnWidths,
      columns,
      resolvedDefaultColumnWidths,
    ),
  )
  const persistedColumnWidths = computed(() =>
    Object.fromEntries(
      Object.entries(columnWidths.value).filter(
        ([key, width]) =>
          width !== resolvedDefaultColumnWidths[key],
      ),
    ),
  )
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
  let initialRightPinnedKeys =
    preferences.rightPinnedKeys === null
      ? normalizeKeys(defaultRightPinnedKeys)
      : preferences.rightPinnedKeys
  if (preferences.version < 2) {
    initialRightPinnedKeys = [
      ...new Set([
        ...initialRightPinnedKeys,
        ...normalizeKeys(defaultRightPinnedKeys),
      ]),
    ]
  }
  const rightPinnedKeys = ref(
    initialRightPinnedKeys.filter(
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
    [
      hiddenKeys,
      exportHiddenKeys,
      pinnedKeys,
      rightPinnedKeys,
      columnOrder,
      columnWidths,
    ],
    ([
      nextHiddenKeys,
      nextExportHiddenKeys,
      nextPinnedKeys,
      nextRightPinnedKeys,
      nextColumnOrder,
    ]) => {
      try {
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
          persistedColumnWidths.value,
        )
      } catch {
        reportLocalPreferenceWriteFailure()
      }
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

  function setColumnWidths(widths) {
    columnWidths.value = normalizeColumnWidthMap(
      widths,
      columns,
      resolvedDefaultColumnWidths,
    )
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
    setColumnWidths(resolvedDefaultColumnWidths)
  }

  return {
    hiddenKeys,
    exportHiddenKeys,
    pinnedKeys,
    rightPinnedKeys,
    columnOrder,
    columnWidths,
    defaultPinnedKeys: normalizeKeys(defaultPinnedKeys),
    defaultRightPinnedKeys: normalizeKeys(defaultRightPinnedKeys),
    defaultColumnOrder: [
      ...normalizeKeys(defaultColumnOrder).filter((key) =>
        allKeys.includes(key),
      ),
      ...allKeys.filter((key) => !defaultColumnOrder.includes(key)),
    ],
    defaultColumnWidths: resolvedDefaultColumnWidths,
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
    setColumnWidths,
    resetColumns,
  }
}

const tableWidthObservers = new WeakMap()

function runtimeTableWidth(table) {
  const width = Number(
    table?.$el?.clientWidth ||
      table?.vnode?.el?.clientWidth ||
      table?.store?.states?.tableWidth?.value ||
      0,
  )
  return Number.isFinite(width) && width > 0 ? Math.floor(width) : 0
}

function applyColumnWidthsToState(table, columnState, columns, columnWidths) {
  if (columnWidths === null) return false
  const normalizedWidths = normalizeColumnWidthMap(columnWidths, columns)
  const keyByLabel = new Map(
    columns.map((column) => [String(column.label || ""), column.key]),
  )
  const configured = []
  let reservedWidth = 0
  columnState.forEach((column) => {
    const key = keyByLabel.get(String(column.label || ""))
    const width = normalizeOnlineColumnWidth(normalizedWidths[key])
    if (key && width) {
      configured.push({ column, width })
      return
    }
    const reserved = Number(column.width || column.minWidth || 80)
    if (Number.isFinite(reserved) && reserved > 0) reservedWidth += reserved
  })
  const availableWidth = Math.max(
    0,
    runtimeTableWidth(table) - reservedWidth,
  )
  const fittedWidths = fitConfiguredColumnWidths(
    configured.map((item) => item.width),
    availableWidth,
  )
  let changed = false
  configured.forEach((item, index) => {
    const width = fittedWidths[index]
    if (!width) return
    const widthChanged = Number(item.column.width) !== width
    const minWidthChanged = Number(item.column.minWidth) !== width
    if (!widthChanged && !minWidthChanged) return
    item.column.width = width
    item.column.minWidth = width
    item.column.realWidth = null
    changed = true
  })
  return changed
}

function observeTableWidth(table, columns, columnWidths) {
  if (typeof ResizeObserver === "undefined") return
  const element = table?.$el || table?.vnode?.el
  if (!element || element.nodeType !== 1) return
  let entry = tableWidthObservers.get(table)
  if (!entry) {
    entry = { observer: null, columns, columnWidths }
    entry.observer = new ResizeObserver(() => {
      const columnState =
        table?.store?.states?._columns?.value ||
        table?.store?.states?.columns?.value
      if (!Array.isArray(columnState)) return
      if (
        applyColumnWidthsToState(
          table,
          columnState,
          entry.columns,
          entry.columnWidths,
        )
      ) {
        table.store?.scheduleLayout?.(true, true)
        table.doLayout?.()
      }
    })
    entry.observer.observe(element)
    tableWidthObservers.set(table, entry)
  } else {
    entry.columns = columns
    entry.columnWidths = columnWidths
  }
}

export async function applyTableColumnOrder(
  tableRef,
  columns,
  columnOrder,
  columnWidths = null,
) {
  await nextTick()
  const table = tableRef?.value || tableRef
  const columnState =
    table?.store?.states?._columns?.value ||
    table?.store?.states?.columns?.value
  if (!Array.isArray(columnState)) return false

  const optionByKey = new Map(columns.map((column) => [column.key, column]))
  applyColumnWidthsToState(table, columnState, columns, columnWidths)
  observeTableWidth(table, columns, columnWidths)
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
