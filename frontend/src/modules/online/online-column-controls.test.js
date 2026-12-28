// @vitest-environment jsdom

import { beforeEach, describe, expect, it } from "vitest"
import { reactive, ref } from "vue"

import {
  DEFAULT_TABLE_COLUMN_CONTROLS,
  buildColumnControlCapabilities,
  buildDefaultColumnControlModes,
  columnControlTemplateSignature,
  normalizeColumnControlModes,
  readOnlineColumnControlModes,
  readOnlineColumnControlTemplates,
  useOnlineColumnControls,
  writeOnlineColumnControlModes,
  writeOnlineColumnControlTemplates,
} from "./online-column-controls"

const columns = [
  { key: "date_time", label: "导入日期" },
  { key: "msku", label: "MSKU" },
  { key: "store", label: "店铺" },
  { key: "brand", label: "品牌" },
  { key: "upload_switch", label: "上传开关" },
]
const filterConfig = [
  { key: "importDate", label: "导入日期" },
  { key: "store", label: "店铺" },
  { key: "uploadStore", label: "上传开关" },
]
const searchOptions = [
  { label: "MSKU", value: "msku" },
  { label: "品牌", value: "brand" },
]

describe("online column controls", () => {
  beforeEach(() => {
    window.localStorage.clear()
  })

  it("uses the total table config as the temporary default", () => {
    const capabilities = buildColumnControlCapabilities(
      columns,
      filterConfig,
      searchOptions,
    )
    expect(buildDefaultColumnControlModes(capabilities)).toEqual({
      date_time: "filter",
      msku: "search",
      store: "filter",
      brand: "display",
      upload_switch: "display",
    })
  })

  it("uses the captured per-table defaults instead of legacy storage", () => {
    const capabilities = buildColumnControlCapabilities(
      columns,
      filterConfig,
      searchOptions,
    )
    expect(
      buildDefaultColumnControlModes(capabilities, "temp-sheet"),
    ).toEqual({
      date_time: "filter",
      msku: "search",
      store: "filter",
      brand: "display",
      upload_switch: "display",
    })
    expect(
      DEFAULT_TABLE_COLUMN_CONTROLS["ad-open"]["switch:spManualKeyword"],
    ).toBe("filter")
    localStorage.setItem(
      "erp:online-column-controls:v1:temp-sheet",
      JSON.stringify({
        version: 1,
        modes: {
          msku: "display",
          date_time: "display",
        },
      }),
    )
    const filterState = reactive({ importDate: "", store: "" })
    const searchType = ref("msku")
    const searchText = ref("")
    const batchSearchApplied = ref("")
    const controls = useOnlineColumnControls({
      tableKey: "temp-sheet",
      columns,
      filterConfig,
      searchOptions,
      filterState,
      searchType,
      searchText,
      batchSearchApplied,
    })
    expect(controls.columnControls.value.msku).toBe("search")
    expect(controls.columnControls.value.date_time).toBe("filter")
  })

  it("keeps explicit modes for the same defaults and resets after a default update", () => {
    const filterState = reactive({ importDate: "", store: "" })
    const searchType = ref("msku")
    const searchText = ref("")
    const batchSearchApplied = ref("")
    const options = {
      tableKey: "temp-sheet",
      columns,
      filterConfig,
      searchOptions,
      filterState,
      searchType,
      searchText,
      batchSearchApplied,
    }
    const first = useOnlineColumnControls(options)
    first.setColumnControls({
      ...first.defaultColumnControls.value,
      msku: "display",
    })
    const sameDefaults = useOnlineColumnControls(options)
    expect(sameDefaults.columnControls.value.msku).toBe("display")

    localStorage.setItem(
      "erp:online-column-control-default-signature:v1:temp-sheet",
      "stale-default-template",
    )
    const updatedDefaults = useOnlineColumnControls(options)
    expect(updatedDefaults.columnControls.value.msku).toBe("search")
  })

  it("maps extra filters to their real table columns", () => {
    const capabilities = buildColumnControlCapabilities(
      columns,
      filterConfig,
      searchOptions,
    )
    expect(
      capabilities.find((column) => column.key === "upload_switch"),
    ).toMatchObject({
      canFilter: true,
      filterKey: "uploadStore",
    })
    expect(
      capabilities.find((column) => column.key === "brand"),
    ).toMatchObject({
      canSearch: true,
      searchValue: "brand",
    })
  })

  it("allows every column to switch among all three modes", () => {
    const capabilities = buildColumnControlCapabilities(
      columns,
      filterConfig,
      searchOptions,
    )
    const defaults = buildDefaultColumnControlModes(capabilities)
    const normalized = normalizeColumnControlModes(
      {
        date_time: "search",
        brand: "search",
        upload_switch: "filter",
      },
      capabilities,
      defaults,
    )
    expect(normalized.date_time).toBe("search")
    expect(normalized.brand).toBe("search")
    expect(normalized.upload_switch).toBe("filter")
    writeOnlineColumnControlModes("demo", normalized)
    expect(readOnlineColumnControlModes("demo")).toEqual(normalized)
  })

  it("creates a fallback filter control for a column without a preset mapping", () => {
    const fallbackColumns = [
      ...columns,
      { key: "color", label: "颜色" },
    ]
    const filterState = reactive({})
    const searchType = ref("")
    const searchText = ref("")
    const batchSearchApplied = ref("")
    const controls = useOnlineColumnControls({
      tableKey: "fallback",
      columns: fallbackColumns,
      filterConfig,
      searchOptions,
      rows: [
        { color: "白色" },
        { color: "黑色" },
        { color: "白色" },
      ],
      getValue: (row, key) => row[key],
      knownFilterOptions: () => ({}),
      filterState,
      searchType,
      searchText,
      batchSearchApplied,
    })
    controls.setColumnControls({
      ...controls.defaultColumnControls.value,
      color: "filter",
    })

    expect(
      controls.effectiveFilterConfig.value.find(
        (item) => item.columnKey === "color",
      ),
    ).toMatchObject({
      key: "column:color",
      generic: true,
    })
    expect(controls.columnFilterOptions.value["column:color"]).toEqual([
      "白色",
      "黑色",
    ].sort((left, right) =>
      left.localeCompare(right, "zh-CN", { numeric: true }),
    ))
  })

  it("orders controls by the current table column order", () => {
    const filterState = reactive({ importDate: "", store: "" })
    const searchType = ref("msku")
    const searchText = ref("")
    const batchSearchApplied = ref("")
    const controls = useOnlineColumnControls({
      tableKey: "ordered",
      columns,
      columnOrder: ["store", "date_time", "msku", "brand"],
      filterConfig,
      searchOptions,
      filterState,
      searchType,
      searchText,
      batchSearchApplied,
    })

    expect(
      controls.effectiveFilterConfig.value.map((item) => item.key),
    ).toEqual(["store", "importDate"])
    expect(
      controls.effectiveSearchOptions.value.map((item) => item.value),
    ).toEqual(["msku"])
  })

  it("fills explicit filter options from table rows when known options are empty", () => {
    const filterState = reactive({})
    const searchType = ref("")
    const searchText = ref("")
    const batchSearchApplied = ref("")
    const controls = useOnlineColumnControls({
      tableKey: "fallback-options",
      columns,
      columnOrder: columns.map((column) => column.key),
      filterConfig,
      searchOptions,
      rows: [
        { upload_switch: "开" },
        { upload_switch: "关" },
      ],
      getValue: (row, key) => row[key],
      knownFilterOptions: () => ({ uploadStore: [] }),
      filterState,
      searchType,
      searchText,
      batchSearchApplied,
    })
    controls.setColumnControls({
      ...controls.defaultColumnControls.value,
      upload_switch: "filter",
    })
    const uploadFilter = controls.effectiveFilterConfig.value.find(
      (item) => item.key === "uploadStore",
    )

    expect(uploadFilter.columnKey).toBe("upload_switch")
    expect(controls.columnFilterOptions.value.uploadStore).toEqual([
      "关",
      "开",
    ])
  })

  it("builds visible controls and clears removed filters", () => {
    const filterState = reactive({
      importDate: "2026-12-01",
      store: "Demo",
      uploadStore: "开",
    })
    const searchType = ref("msku")
    const searchText = ref("SKU")
    const batchSearchApplied = ref("SKU\nSKU-2")
    const controls = useOnlineColumnControls({
      tableKey: "demo",
      columns,
      filterConfig,
      searchOptions,
      filterState,
      searchType,
      searchText,
      batchSearchApplied,
    })

    expect(controls.effectiveFilterConfig.value.map((item) => item.key)).toEqual([
      "importDate",
      "store",
    ])
    expect(
      controls.effectiveSearchOptions.value.map((item) => item.value),
    ).toEqual(["msku"])

    controls.setColumnControls({
      date_time: "display",
      msku: "display",
      store: "filter",
      brand: "search",
      upload_switch: "filter",
    })
    expect(filterState.importDate).toBe("")
    expect(filterState.uploadStore).toBe("")
    expect(searchType.value).toBe("brand")
    expect(searchText.value).toBe("")
    expect(batchSearchApplied.value).toBe("")
  })

  it("stores personal filter and search templates per user and table", () => {
    const template = {
      id: "template-1",
      name: "日常运营",
      columnControls: {
        date_time: "filter",
        msku: "search",
        brand: "search",
      },
      updatedAt: "2026-12-26T15:00:00.000Z",
    }
    writeOnlineColumnControlTemplates("user-1", "rpa-summary", [template])

    expect(
      readOnlineColumnControlTemplates("user-1", "rpa-summary"),
    ).toEqual([template])
    expect(
      readOnlineColumnControlTemplates("user-2", "rpa-summary"),
    ).toEqual([])
    expect(
      columnControlTemplateSignature(template.columnControls),
    ).toBe(
      columnControlTemplateSignature({
        brand: "search",
        msku: "search",
        date_time: "filter",
      }),
    )
  })
})
