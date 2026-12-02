// @vitest-environment jsdom
import { beforeEach, describe, expect, it } from "vitest"

import {
  readOnlineTableColumnPreferences,
  tableExportCellValue,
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
    )

    expect(readOnlineTableColumnPreferences("upload-store")).toEqual({
      hiddenKeys: ["id", "owner_name"],
      exportHiddenKeys: ["category_node"],
    })
  })

  it("ignores malformed stored values", () => {
    localStorage.setItem("erp:online-table-columns:v1:test", "{bad json")
    expect(readOnlineTableColumnPreferences("test")).toEqual({
      hiddenKeys: [],
      exportHiddenKeys: [],
    })
  })

  it("normalizes values for Excel cells", () => {
    expect(tableExportCellValue(["A", "", { value: 1 }])).toBe(
      'A\n{"value":1}',
    )
    expect(tableExportCellValue(null)).toBe("")
  })
})
