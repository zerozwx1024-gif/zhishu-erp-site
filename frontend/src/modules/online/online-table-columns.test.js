// @vitest-environment jsdom
import { beforeEach, describe, expect, it, vi } from "vitest"

import {
  applyPinnedTableColumns,
  readOnlineTableColumnPreferences,
  tableExportCellValue,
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
    )

    expect(readOnlineTableColumnPreferences("upload-store")).toEqual({
      hiddenKeys: ["id", "owner_name"],
      exportHiddenKeys: ["category_node"],
      pinnedKeys: ["msku", "store"],
    })
  })

  it("ignores malformed stored values", () => {
    localStorage.setItem("erp:online-table-columns:v1:test", "{bad json")
    expect(readOnlineTableColumnPreferences("test")).toEqual({
      hiddenKeys: [],
      exportHiddenKeys: [],
      pinnedKeys: null,
    })
  })

  it("normalizes values for Excel cells", () => {
    expect(tableExportCellValue(["A", "", { value: 1 }])).toBe(
      'A\n{"value":1}',
    )
    expect(tableExportCellValue(null)).toBe("")
  })

  it("applies pinned columns to the table column state", async () => {
    const columns = [
      { key: "id", label: "ID" },
      { key: "msku", label: "MSKU" },
      { key: "store", label: "店铺" },
    ]
    const tableColumns = columns.map((column) => ({
      label: column.label,
      fixed: false,
    }))
    const doLayout = vi.fn()
    const scheduleLayout = vi.fn()
    const tableRef = {
      value: {
        store: {
          scheduleLayout,
          states: {
            _columns: { value: tableColumns },
          },
        },
        doLayout,
      },
    }

    await applyPinnedTableColumns(
      tableRef,
      columns,
      ["msku", "store"],
    )

    expect(tableColumns.map((column) => column.fixed)).toEqual([
      false,
      "left",
      "left",
    ])
    expect(scheduleLayout).toHaveBeenCalledWith(true, true)
    expect(doLayout).toHaveBeenCalledOnce()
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
})
