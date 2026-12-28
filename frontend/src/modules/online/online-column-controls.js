import { computed, ref, unref, watch } from "vue"
import { reportLocalPreferenceWriteFailure } from "./local-preference-feedback"

const STORAGE_PREFIX = "erp:online-column-controls:v1:"
const TEMPLATE_STORAGE_PREFIX = "erp:online-column-control-templates:v1:"
const MAX_TEMPLATES_PER_TABLE = 30

export const COLUMN_CONTROL_MODES = Object.freeze({
  FILTER: "filter",
  SEARCH: "search",
  DISPLAY: "display",
})

export const COLUMN_CONTROL_LABELS = Object.freeze({
  filter: "筛选",
  search: "搜索",
  display: "仅显示",
})

const DEFAULT_FILTER_COLUMNS = new Set([
  "import_date",
  "date_time",
  "owner_name",
  "department",
  "group_name",
  "store",
  "country",
])
const DEFAULT_SEARCH_COLUMNS = new Set(["msku"])

const FILTER_COLUMN_CANDIDATES = {
  importDate: ["import_date", "date_time"],
  ownerName: ["owner_name"],
  department: ["department"],
  groupName: ["group_name"],
  store: ["store"],
  country: ["country"],
  productType: ["product_type"],
  sampleStatus: ["sample_status"],
  taskStatus: ["generation_status"],
  listingData: ["confirmed", "listing_data"],
  uploadStore: ["upload_switch"],
  imageScrape: ["image_scrape"],
  canUpload: ["upload_condition"],
  uploadResult: ["upload_result"],
  uploadVideo: ["upload_switch"],
  testSwitch: ["restock_switch"],
  linkStatus: ["link_status"],
  testResult: ["restock_result"],
  restockResult: ["restock_result"],
  storageType: ["storage_type"],
  m3u8Status: ["video_link"],
}

const SEARCH_COLUMN_CANDIDATES = {
  asin: ["asin", "restock_asin"],
  fnsku: ["fnsku", "restock_fnsku"],
}

function sourceValue(source) {
  return typeof source === "function" ? source() : unref(source)
}

function safeModes(value) {
  if (!value || typeof value !== "object" || Array.isArray(value)) return {}
  return value
}

function resolveFilterColumnKey(item, columnKeys) {
  const explicit = String(item?.columnKey || "").trim()
  if (explicit && columnKeys.has(explicit)) return explicit
  const candidates =
    FILTER_COLUMN_CANDIDATES[item?.key] || [String(item?.key || "").trim()]
  return candidates.find((key) => columnKeys.has(key)) || ""
}

function resolveSearchColumnKey(item, columnKeys) {
  const explicit = String(item?.columnKey || "").trim()
  if (explicit && columnKeys.has(explicit)) return explicit
  const searchValue = String(item?.value || "").trim()
  const candidates = SEARCH_COLUMN_CANDIDATES[searchValue] || [searchValue]
  return candidates.find((key) => columnKeys.has(key)) || ""
}

export function buildColumnControlCapabilities(
  columns = [],
  filterConfig = [],
  searchOptions = [],
) {
  const columnKeys = new Set(columns.map((column) => column.key))
  const filterKeyByColumn = new Map()
  filterConfig.forEach((item) => {
    const columnKey = resolveFilterColumnKey(item, columnKeys)
    if (columnKey && !filterKeyByColumn.has(columnKey)) {
      filterKeyByColumn.set(columnKey, item.key)
    }
  })
  const searchValueByColumn = new Map()
  searchOptions.forEach((item) => {
    const columnKey = resolveSearchColumnKey(item, columnKeys)
    if (columnKey && !searchValueByColumn.has(columnKey)) {
      searchValueByColumn.set(columnKey, item.value)
    }
  })
  return columns.map((column) => ({
    ...column,
    filterKey: filterKeyByColumn.get(column.key) || "",
    searchValue: searchValueByColumn.get(column.key) || "",
    canFilter: true,
    canSearch: true,
  }))
}

export function buildDefaultColumnControlModes(capabilities = []) {
  return Object.fromEntries(
    capabilities.map((column) => {
      if (column.canFilter && DEFAULT_FILTER_COLUMNS.has(column.key)) {
        return [column.key, COLUMN_CONTROL_MODES.FILTER]
      }
      if (column.canSearch && DEFAULT_SEARCH_COLUMNS.has(column.key)) {
        return [column.key, COLUMN_CONTROL_MODES.SEARCH]
      }
      return [column.key, COLUMN_CONTROL_MODES.DISPLAY]
    }),
  )
}

export function normalizeColumnControlModes(
  value,
  capabilities = [],
  defaults = {},
) {
  const source = safeModes(value)
  return Object.fromEntries(
    capabilities.map((column) => {
      const requested = source[column.key]
      const fallback =
        defaults[column.key] || COLUMN_CONTROL_MODES.DISPLAY
      if (requested === COLUMN_CONTROL_MODES.FILTER && column.canFilter) {
        return [column.key, requested]
      }
      if (requested === COLUMN_CONTROL_MODES.SEARCH && column.canSearch) {
        return [column.key, requested]
      }
      if (requested === COLUMN_CONTROL_MODES.DISPLAY) {
        return [column.key, requested]
      }
      return [column.key, fallback]
    }),
  )
}

function storageKey(tableKey) {
  return `${STORAGE_PREFIX}${String(tableKey || "").trim() || "default"}`
}

function templateStorageKey(userKey, templateKey) {
  return `${TEMPLATE_STORAGE_PREFIX}${String(userKey || "anonymous")}:${
    String(templateKey || "").trim() || "default"
  }`
}

export function readOnlineColumnControlModes(tableKey) {
  if (typeof window === "undefined") return {}
  try {
    const value = JSON.parse(window.localStorage.getItem(storageKey(tableKey)) || "{}")
    return safeModes(value?.modes)
  } catch {
    return {}
  }
}

export function writeOnlineColumnControlModes(tableKey, modes) {
  if (typeof window === "undefined") return
  window.localStorage.setItem(
    storageKey(tableKey),
    JSON.stringify({ version: 1, modes: safeModes(modes) }),
  )
}

export function columnControlTemplateSignature(controls = {}) {
  const source = safeModes(controls)
  return JSON.stringify(
    Object.keys(source)
      .sort()
      .map((key) => [key, source[key]]),
  )
}

function normalizeTemplate(template) {
  const id = String(template?.id || "").trim()
  const name = String(template?.name || "").trim().slice(0, 40)
  if (!id || !name) return null
  const controls = Object.fromEntries(
    Object.entries(safeModes(template?.columnControls)).filter(([, mode]) =>
      Object.values(COLUMN_CONTROL_MODES).includes(mode),
    ),
  )
  return {
    id,
    name,
    columnControls: controls,
    updatedAt: String(template?.updatedAt || ""),
  }
}

export function readOnlineColumnControlTemplates(userKey, templateKey) {
  if (typeof window === "undefined") return []
  try {
    const value = JSON.parse(
      window.localStorage.getItem(
        templateStorageKey(userKey, templateKey),
      ) || "[]",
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

export function writeOnlineColumnControlTemplates(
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
    templateStorageKey(userKey, templateKey),
    JSON.stringify(next),
  )
}

export function useOnlineColumnControls({
  tableKey,
  columns,
  columnOrder,
  filterConfig,
  searchOptions,
  rows,
  getValue,
  knownFilterOptions,
  filterState,
  searchType,
  searchText,
  batchSearchApplied,
}) {
  const resolvedColumns = computed(() => sourceValue(columns) || [])
  const resolvedColumnOrder = computed(
    () => sourceValue(columnOrder) || [],
  )
  const resolvedFilterConfig = computed(
    () => sourceValue(filterConfig) || [],
  )
  const resolvedSearchOptions = computed(
    () => sourceValue(searchOptions) || [],
  )
  const resolvedRows = computed(() => sourceValue(rows) || [])
  const columnControlColumns = computed(() =>
    buildColumnControlCapabilities(
      resolvedColumns.value,
      resolvedFilterConfig.value,
      resolvedSearchOptions.value,
    ),
  )
  const defaultColumnControls = computed(() =>
    buildDefaultColumnControlModes(columnControlColumns.value),
  )
  const columnControls = ref(
    normalizeColumnControlModes(
      readOnlineColumnControlModes(tableKey),
      columnControlColumns.value,
      defaultColumnControls.value,
    ),
  )
  const columnRank = computed(() => {
    const ordered = resolvedColumnOrder.value.filter((key) =>
      resolvedColumns.value.some((column) => column.key === key),
    )
    const ranks = new Map(
      ordered.map((key, index) => [key, index]),
    )
    resolvedColumns.value.forEach((column) => {
      if (!ranks.has(column.key)) ranks.set(column.key, ranks.size)
    })
    return ranks
  })

  function sortByColumnOrder(items, columnKeyOf) {
    return [...items].sort(
      (left, right) =>
        (columnRank.value.get(columnKeyOf(left)) ??
          Number.MAX_SAFE_INTEGER) -
        (columnRank.value.get(columnKeyOf(right)) ??
          Number.MAX_SAFE_INTEGER),
    )
  }

  const effectiveFilterConfig = computed(() => {
    const modeByFilterKey = new Map(
      columnControlColumns.value
        .filter((column) => column.filterKey)
        .map((column) => [column.filterKey, columnControls.value[column.key]]),
    )
    const columnByFilterKey = new Map(
      columnControlColumns.value
        .filter((column) => column.filterKey)
        .map((column) => [column.filterKey, column.key]),
    )
    const configured = resolvedFilterConfig.value
      .filter(
        (item) =>
          modeByFilterKey.get(item.key) === COLUMN_CONTROL_MODES.FILTER,
      )
      .map((item) => ({
        ...item,
        columnKey:
          item.columnKey || columnByFilterKey.get(item.key) || "",
      }))
    const explicitFilterColumns = new Set(
      columnControlColumns.value
        .filter((column) => column.filterKey)
        .map((column) => column.key),
    )
    const fallback = columnControlColumns.value
      .filter(
        (column) =>
          !explicitFilterColumns.has(column.key) &&
          columnControls.value[column.key] === COLUMN_CONTROL_MODES.FILTER,
      )
      .map((column) => ({
        key: `column:${column.key}`,
        columnKey: column.key,
        queryKey: column.key,
        label: column.label,
        generic: true,
      }))
    return sortByColumnOrder(
      [...configured, ...fallback],
      (item) => item.columnKey,
    )
  })

  const effectiveSearchOptions = computed(() => {
    const modeBySearchValue = new Map(
      columnControlColumns.value
        .filter((column) => column.searchValue)
        .map((column) => [column.searchValue, columnControls.value[column.key]]),
    )
    const configured = resolvedSearchOptions.value.filter(
      (item) => modeBySearchValue.get(item.value) === COLUMN_CONTROL_MODES.SEARCH,
    )
    const explicitSearchColumns = new Set(
      columnControlColumns.value
        .filter((column) => column.searchValue)
        .map((column) => column.key),
    )
    const fallback = columnControlColumns.value
      .filter(
        (column) =>
          !explicitSearchColumns.has(column.key) &&
          columnControls.value[column.key] === COLUMN_CONTROL_MODES.SEARCH,
      )
      .map((column) => ({
        label: column.label,
        value: column.key,
        columnKey: column.key,
        generic: true,
      }))
    return sortByColumnOrder(
      [...configured, ...fallback],
      (item) => item.columnKey,
    )
  })

  const columnFilterOptions = computed(() => {
    const result = {
      ...(sourceValue(knownFilterOptions) || {}),
    }
    const rowList = resolvedRows.value
    const valueReader =
      typeof getValue === "function"
        ? getValue
        : (row, key) => row?.[key]
    effectiveFilterConfig.value
      .filter((item) => item.columnKey)
      .forEach((item) => {
        if (Array.isArray(result[item.key]) && result[item.key].length) {
          return
        }
        const values = new Set()
        rowList.forEach((row) => {
          const value = valueReader(row, item.columnKey)
          const normalized = String(value ?? "").trim()
          if (normalized && normalized !== "-") values.add(normalized)
        })
        result[item.key] = Array.from(values).sort((left, right) =>
          left.localeCompare(right, "zh-CN", { numeric: true }),
        )
      })
    return result
  })

  const columnFilterQuery = computed(() =>
    Object.fromEntries(
      effectiveFilterConfig.value
        .filter((item) => item.generic)
        .map((item) => [
          item.queryKey || item.columnKey,
          filterState[item.key],
        ])
        .filter(([, value]) => value !== "" && value != null),
    ),
  )

  function pruneInactiveControls() {
    const allowedFilters = new Set(
      effectiveFilterConfig.value.map((item) => item.key),
    )
    Object.keys(filterState).forEach((key) => {
      if (!allowedFilters.has(key)) filterState[key] = ""
    })
    const allowedSearch = new Set(
      effectiveSearchOptions.value.map((item) => item.value),
    )
    if (!allowedSearch.has(searchType.value)) {
      searchType.value = effectiveSearchOptions.value[0]?.value || ""
      searchText.value = ""
      batchSearchApplied.value = ""
    }
  }

  function setColumnControls(nextModes, { persist = true } = {}) {
    columnControls.value = normalizeColumnControlModes(
      nextModes,
      columnControlColumns.value,
      defaultColumnControls.value,
    )
    if (persist) {
      try {
        writeOnlineColumnControlModes(tableKey, columnControls.value)
      } catch {
        reportLocalPreferenceWriteFailure()
      }
    }
    pruneInactiveControls()
  }

  function restoreDefaultColumnControls() {
    setColumnControls(defaultColumnControls.value)
  }

  function clearColumnFilters() {
    effectiveFilterConfig.value
      .filter((item) => item.generic)
      .forEach((item) => {
        filterState[item.key] = ""
      })
  }

  watch(
    [effectiveFilterConfig, effectiveSearchOptions],
    pruneInactiveControls,
    { immediate: true },
  )
  watch(
    columnControlColumns,
    () => {
      columnControls.value = normalizeColumnControlModes(
        columnControls.value,
        columnControlColumns.value,
        defaultColumnControls.value,
      )
      pruneInactiveControls()
    },
    { immediate: true },
  )

  return {
    columnControls,
    columnControlColumns,
    defaultColumnControls,
    effectiveFilterConfig,
    effectiveSearchOptions,
    columnFilterOptions,
    columnFilterQuery,
    setColumnControls,
    restoreDefaultColumnControls,
    clearColumnFilters,
  }
}
