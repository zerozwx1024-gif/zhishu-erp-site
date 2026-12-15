// @vitest-environment jsdom
import { beforeEach, describe, expect, it, vi } from "vitest"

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
    )

    expect(readOnlineTableColumnPreferences("upload-store")).toEqual({
      hiddenKeys: ["id", "owner_name"],
      exportHiddenKeys: ["category_node"],
      pinnedKeys: ["msku", "store"],
      rightPinnedKeys: ["reupload"],
      columnOrder: ["msku", "store", "id"],
    })
  })

  it("ignores malformed stored values", () => {
    localStorage.setItem("erp:online-table-columns:v1:test", "{bad json")
    expect(readOnlineTableColumnPreferences("test")).toEqual({
      hiddenKeys: [],
      exportHiddenKeys: [],
      pinnedKeys: null,
      rightPinnedKeys: null,
      columnOrder: null,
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

  it("reorders Element Plus column state", async () => {
    const columns = [
      { key: "id", label: "ID" },
      { key: "msku", label: "MSKU" },
      { key: "store", label: "店铺" },
    ]
    const state = columns.map((column, index) => ({
      label: column.label,
      no: index,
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
    )

    expect(state.map((column) => column.label)).toEqual([
      "店铺",
      "ID",
      "MSKU",
    ])
    expect(scheduleLayout).toHaveBeenCalledWith(true, true)
  })
})
