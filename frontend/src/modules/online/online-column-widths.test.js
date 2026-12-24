// @vitest-environment jsdom
import { beforeEach, describe, expect, it } from "vitest"

import {
  columnWidthsSignature,
  fitConfiguredColumnWidths,
  normalizeColumnWidthMap,
  normalizeOnlineColumnWidth,
  readOnlineColumnWidthTemplates,
  writeOnlineColumnWidthTemplates,
} from "./online-column-widths"

describe("online column widths", () => {
  beforeEach(() => {
    localStorage.clear()
  })

  it("normalizes widths in pixels", () => {
    expect(normalizeOnlineColumnWidth("160.4")).toBe(160)
    expect(normalizeOnlineColumnWidth(39)).toBe(0)
    expect(normalizeOnlineColumnWidth(1201)).toBe(0)
    expect(normalizeOnlineColumnWidth("bad")).toBe(0)
  })

  it("keeps defaults, saved overrides and new columns aligned to current columns", () => {
    const columns = [
      { key: "id" },
      { key: "msku" },
      { key: "new_column" },
    ]
    expect(
      normalizeColumnWidthMap(
        { id: 80, msku: 300, removed: 200 },
        columns,
        { id: 72, msku: 220 },
      ),
    ).toEqual({ id: 80, msku: 300, new_column: 100 })
  })

  it("stores independent width templates for each user and table", () => {
    writeOnlineColumnWidthTemplates("user-1", "summary", [
      {
        id: "ops",
        name: "运营宽表",
        columnWidths: { id: 72, msku: 260 },
      },
    ])

    expect(
      readOnlineColumnWidthTemplates("user-1", "summary"),
    ).toEqual([
      {
        id: "ops",
        name: "运营宽表",
        columnWidths: { id: 72, msku: 260 },
        updatedAt: "",
      },
    ])
    expect(readOnlineColumnWidthTemplates("user-2", "summary")).toEqual([])
    expect(readOnlineColumnWidthTemplates("user-1", "upload")).toEqual([])
  })

  it("creates stable signatures regardless of key order", () => {
    expect(
      columnWidthsSignature({ msku: 260, id: 72 }),
    ).toBe(columnWidthsSignature({ id: 72, msku: 260 }))
  })

  it("expands configured columns proportionally until the table is filled", () => {
    expect(fitConfiguredColumnWidths([100, 200, 300], 1200)).toEqual([
      200,
      400,
      600,
    ])
    expect(fitConfiguredColumnWidths([100, 200, 300], 1000)).toEqual([
      167,
      333,
      500,
    ])
    expect(fitConfiguredColumnWidths([200, 300, 400], 600)).toEqual([
      200,
      300,
      400,
    ])
  })
})
