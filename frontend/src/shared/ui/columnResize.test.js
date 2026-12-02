// @vitest-environment jsdom
import { describe, expect, it } from "vitest"

import {
  clearColumnWidthCache,
  onlineColumnResize,
} from "./columnResize"

describe("online column resize compatibility", () => {
  it("clears legacy Element table width caches", () => {
    sessionStorage.setItem("erp:online-column-widths:v1", "[200,300]")
    sessionStorage.setItem("erp:online-column-widths:v2", "{}")

    clearColumnWidthCache()

    expect(sessionStorage.getItem("erp:online-column-widths:v1")).toBeNull()
    expect(sessionStorage.getItem("erp:online-column-widths:v2")).toBeNull()
  })

  it("does not mutate Element table DOM", () => {
    const table = document.createElement("div")
    table.className = "el-table"
    table.innerHTML = `
      <table>
        <colgroup><col style="width: 100px"></colgroup>
      </table>
    `

    onlineColumnResize.mounted(table)

    expect(table.classList.contains("online-column-resize-enabled")).toBe(false)
    expect(table.querySelector("col").style.width).toBe("100px")
    onlineColumnResize.unmounted(table)
  })
})
