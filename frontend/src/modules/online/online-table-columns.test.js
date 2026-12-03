// @vitest-environment jsdom
import { beforeEach, describe, expect, it } from "vitest"

import {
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
