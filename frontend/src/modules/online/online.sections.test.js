import { describe, expect, it } from "vitest"

import { onlineTables } from "./online.config"
import {
  ONLINE_SECTIONS,
  onlineSectionForPath,
  onlineSectionForSheet,
} from "./online.sections"

describe("online workspace sections", () => {
  it("groups eight sheets into three focused modules", () => {
    expect(ONLINE_SECTIONS.map((section) => section.label)).toEqual([
      "运营工作台",
      "AI 生成",
      "数据看板",
    ])

    const configuredSheets = onlineTables.flatMap((table) =>
      table.sheets
        .filter((sheet) => sheet.placement !== "dialog")
        .map((sheet) => sheet.key),
    )
    const groupedSheets = ONLINE_SECTIONS.flatMap(
      (section) => section.sheets,
    )

    expect(groupedSheets).toHaveLength(configuredSheets.length)
    expect(new Set(groupedSheets).size).toBe(configuredSheets.length)
    expect([...groupedSheets].sort()).toEqual(
      [...configuredSheets].sort(),
    )
  })

  it("keeps the primary operation table as the default workbench view", () => {
    expect(onlineSectionForSheet("rpa-summary")?.defaultSheet).toBe(
      "rpa-summary",
    )
    expect(onlineSectionForSheet("upload-store")?.key).toBe(
      "operations",
    )
    expect(onlineSectionForSheet("product-data")?.key).toBe(
      "insights",
    )
  })

  it("derives one stable tab identity for all sheets in a section", () => {
    const summary = onlineSectionForPath(
      "/online/amazon-automation/rpa-summary",
    )
    const upload = onlineSectionForPath(
      "/online/amazon-automation/upload-store",
    )
    const charts = onlineSectionForPath(
      "/online/amazon-automation/rpa-charts",
    )

    expect(summary?.groupKey).toBe(upload?.groupKey)
    expect(summary?.groupKey).not.toBe(charts?.groupKey)
    expect(
      onlineSectionForPath("/online/amazon-automation/unknown"),
    ).toBeNull()
  })
})
