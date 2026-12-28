// @vitest-environment jsdom
import { beforeEach, describe, expect, it, vi } from "vitest"
import { nextTick } from "vue"

import {
  appendOrderKey,
  applyTableColumnOrder,
  expandExportColumns,
  readOnlineTableColumnPreferences,
  removeOrderKey,
  tableExportCellValue,
  toggleAllColumnSelection,
  useOnlineTableColumns,
  writeOnlineTableColumnPreferences,
} from "./online-table-columns"

describe("online table column preferences", () => {
  beforeEach(() => {
    localStorage.clear()
  })

  it("persists display and export column preferences independently", () => {
    writeOnlineTableColumnPreferences(
      "upload-store",
      ["id", "owner_name"],
      ["category_node"],
      ["msku", "store"],
      ["reupload"],
      ["msku", "store", "id"],
      { msku: 260, store: 160 },
    )

    expect(readOnlineTableColumnPreferences("upload-store")).toEqual({
      version: 4,
      hiddenKeys: ["id", "owner_name"],
      exportHiddenKeys: ["category_node"],
      pinnedKeys: ["msku", "store"],
      rightPinnedKeys: ["reupload"],
      columnOrder: ["msku", "store", "id"],
      columnWidths: { msku: 260, store: 160 },
    })
  })

  it("ignores malformed stored values", () => {
    localStorage.setItem("erp:online-table-columns:v1:test", "{bad json")
    expect(readOnlineTableColumnPreferences("test")).toEqual({
      version: 1,
      hiddenKeys: [],
      exportHiddenKeys: [],
      pinnedKeys: null,
      rightPinnedKeys: null,
      columnOrder: null,
      columnWidths: {},
    })
  })

  it("normalizes values for Excel cells", () => {
    expect(tableExportCellValue(["A", "", { value: 1 }])).toBe(
      'A\n{"value":1}',
    )
    expect(tableExportCellValue(null)).toBe("")
  })

  it("expands one export option into multiple Excel columns", () => {
    const columns = expandExportColumns(
      [
        { key: "msku", label: "MSKU" },
        { key: "result_preview", label: "结果预览" },
      ],
      {
        result_preview: Array.from({ length: 7 }, (_, index) => ({
          key: `part_${index + 1}`,
          label: `字段${index + 1}`,
        })),
      },
    )
    expect(columns.map((column) => column.key)).toEqual([
      "msku",
      "result_preview:part_1",
      "result_preview:part_2",
      "result_preview:part_3",
      "result_preview:part_4",
      "result_preview:part_5",
      "result_preview:part_6",
      "result_preview:part_7",
    ])
  })

  it("removes hidden columns and appends reselected columns to the end", () => {
    expect(removeOrderKey(["id", "msku", "status"], "msku")).toEqual([
      "id",
      "status",
    ])
    expect(appendOrderKey(["id", "status"], "msku")).toEqual([
      "id",
      "status",
      "msku",
    ])
  })

  it("toggles the select-all action between all and none", () => {
    const keys = ["id", "msku", "store"]

    expect(toggleAllColumnSelection([], keys)).toEqual(keys)
    expect(toggleAllColumnSelection(["id"], keys)).toEqual([])
    expect(toggleAllColumnSelection(keys, keys)).toEqual([])
  })

  it("uses default pins and removes hidden pinned columns", () => {
    const columns = [
      { key: "id", label: "ID" },
      { key: "msku", label: "MSKU" },
    ]
    const tableColumns = useOnlineTableColumns("default-pins", columns, {
      defaultPinnedKeys: ["id", "msku"],
    })

    expect(tableColumns.pinnedKeys.value).toEqual(["id", "msku"])
    tableColumns.setHiddenKeys(["msku"])
    expect(tableColumns.pinnedKeys.value).toEqual(["id"])
  })

  it("adds newly introduced default right pins to legacy preferences once", () => {
    localStorage.setItem(
      "erp:online-table-columns:v1:summary-pins",
      JSON.stringify({
        hiddenKeys: [],
        rightPinnedKeys: [],
        columnOrder: ["id", "actions"],
      }),
    )
    const tableColumns = useOnlineTableColumns(
      "summary-pins",
      [
        { key: "id", label: "ID" },
        { key: "actions", label: "操作" },
      ],
      { defaultRightPinnedKeys: ["actions"] },
    )

    expect(tableColumns.rightPinnedKeys.value).toEqual(["actions"])
  })

  it("reorders Element Plus column state", async () => {
    const columns = [
      { key: "id", label: "ID" },
      { key: "msku", label: "MSKU" },
      { key: "store", label: "店铺" },
    ]
    const state = columns.map((column, index) => ({
      label: column.label,
      no: index,
      width: [72, 220, 140][index],
      realWidth: 999,
    }))
    const scheduleLayout = vi.fn()
    const tableRef = {
      value: {
        store: {
          scheduleLayout,
          states: { _columns: { value: state } },
        },
        doLayout: vi.fn(),
      },
    }

    await applyTableColumnOrder(
      tableRef,
      columns,
      ["store", "id", "msku"],
      { id: 88, msku: 260, store: 160 },
    )

    expect(state.map((column) => column.label)).toEqual([
      "店铺",
      "ID",
      "MSKU",
    ])
    expect(state.map((column) => column.width)).toEqual([160, 88, 260])
    expect(state.every((column) => column.realWidth === null)).toBe(true)
    expect(scheduleLayout).toHaveBeenCalledWith(true, true)
  })

  it("lowers Element Plus minWidth when applying widths below 80px", async () => {
    const columns = [
      { key: "id", label: "ID" },
      { key: "msku", label: "MSKU" },
    ]
    const state = [
      { label: "ID", no: 0, width: 72, minWidth: 80, realWidth: 72 },
      {
        label: "MSKU",
        no: 1,
        width: 160,
        minWidth: 160,
        realWidth: 160,
      },
    ]
    const tableRef = {
      value: {
        $el: { clientWidth: 150 },
        store: {
          scheduleLayout: vi.fn(),
          states: { _columns: { value: state } },
        },
        doLayout: vi.fn(),
      },
    }

    await applyTableColumnOrder(
      tableRef,
      columns,
      ["id", "msku"],
      { id: 45, msku: 150 },
    )

    expect(state[0]).toMatchObject({
      width: 45,
      minWidth: 45,
      realWidth: null,
    })
    expect(state[1]).toMatchObject({
      width: 150,
      minWidth: 150,
      realWidth: null,
    })
  })

  it("uses configured default widths and applies saved overrides", async () => {
    const columns = [
      { key: "id", label: "ID" },
      { key: "msku", label: "MSKU" },
    ]
    const tableColumns = useOnlineTableColumns("width-defaults", columns, {
      defaultColumnWidths: { id: 72, msku: 220 },
    })

    expect(tableColumns.columnWidths.value).toEqual({ id: 72, msku: 220 })
    tableColumns.setColumnWidths({ msku: 310, removed: 180 })
    expect(tableColumns.columnWidths.value).toEqual({ id: 72, msku: 310 })
    await nextTick()
    expect(
      readOnlineTableColumnPreferences("width-defaults").columnWidths,
    ).toEqual({ msku: 310 })
  })

  it("drops legacy cached widths while preserving legacy column layout", () => {
    localStorage.setItem(
      "erp:online-table-columns:v1:legacy-widths",
      JSON.stringify({
        version: 3,
        hiddenKeys: ["store"],
        exportHiddenKeys: [],
        pinnedKeys: ["msku"],
        rightPinnedKeys: [],
        columnOrder: ["msku", "id", "store"],
        columnWidths: { msku: 310 },
      }),
    )
    const tableColumns = useOnlineTableColumns(
      "legacy-widths",
      [
        { key: "id", label: "ID" },
        { key: "msku", label: "MSKU" },
        { key: "store", label: "店铺" },
      ],
      {
        defaultColumnWidths: { id: 72, msku: 220, store: 140 },
      },
    )

    expect(tableColumns.columnWidths.value).toEqual({
      id: 72,
      msku: 220,
      store: 140,
    })
    expect(tableColumns.hiddenKeys.value).toEqual(["store"])
    expect(tableColumns.pinnedKeys.value).toEqual(["msku"])
    expect(tableColumns.columnOrder.value).toEqual([
      "msku",
      "id",
      "store",
    ])
  })

  it("applies changed code default widths even when current widths were saved", async () => {
    const columns = [
      { key: "id", label: "ID" },
      { key: "msku", label: "MSKU" },
    ]
    const first = useOnlineTableColumns("changed-defaults", columns, {
      defaultColumnWidths: { id: 72, msku: 220 },
    })
    first.setHiddenKeys(["id"])
    first.setColumnOrder(["msku", "id"])
    first.setColumnWidths({ msku: 310 })
    await nextTick()
    expect(
      readOnlineTableColumnPreferences("changed-defaults").columnWidths,
    ).toEqual({ msku: 310 })

    const deployed = useOnlineTableColumns(
      "changed-defaults",
      columns,
      {
        defaultColumnWidths: { id: 72, msku: 240 },
      },
    )

    expect(deployed.columnWidths.value).toEqual({ id: 72, msku: 240 })
    expect(deployed.hiddenKeys.value).toEqual(["id"])
    expect(deployed.columnOrder.value).toEqual(["msku", "id"])
  })

  it("migrates saved widths once to new table defaults", () => {
    localStorage.setItem(
      "erp:online-table-columns:v1:width-migration",
      JSON.stringify({
        version: 2,
        hiddenKeys: [],
        exportHiddenKeys: [],
        pinnedKeys: [],
        rightPinnedKeys: [],
        columnOrder: ["id", "condition:sbVideo"],
        columnWidths: { id: 45, "condition:sbVideo": 240 },
      }),
    )
    const columns = [
      { key: "id", label: "ID" },
      { key: "condition:sbVideo", label: "SB-视频-固定-反馈" },
    ]
    const tableColumns = useOnlineTableColumns(
      "width-migration",
      columns,
      {
        defaultColumnWidths: { id: 45, "condition:sbVideo": 130 },
        columnWidthMigrations: {
          "condition:sbVideo": { from: 240, to: 130 },
        },
      },
    )

    expect(tableColumns.columnWidths.value).toEqual({
      id: 45,
      "condition:sbVideo": 130,
    })
  })

  it("scales configured columns proportionally to fill remaining table width", async () => {
    const columns = [
      { key: "id", label: "ID" },
      { key: "msku", label: "MSKU" },
    ]
    const state = [
      { label: "ID", width: 72, no: 0 },
      { label: "MSKU", width: 220, no: 1 },
      { label: "Selection", width: 44, no: 2 },
      { label: "", minWidth: 1, no: 3 },
    ]
    const tableRef = {
      value: {
        $el: { clientWidth: 1000 },
        store: {
          scheduleLayout: vi.fn(),
          states: { _columns: { value: state } },
        },
        doLayout: vi.fn(),
      },
    }

    await applyTableColumnOrder(
      tableRef,
      columns,
      ["id", "msku"],
      { id: 80, msku: 320 },
    )

    expect(state.map((column) => column.width || column.minWidth)).toEqual([
      191,
      764,
      44,
      1,
    ])
    expect(
      state
        .slice(0, 2)
        .reduce((sum, column) => sum + column.width, 0),
    ).toBe(955)
  })
})
