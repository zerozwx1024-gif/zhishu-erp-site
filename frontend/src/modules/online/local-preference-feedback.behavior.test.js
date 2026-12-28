// @vitest-environment jsdom

/**
 * Locks local preference failure handling for useOnlineTableColumns and
 * useOnlineColumnControls: in-memory state remains active, no exception
 * escapes, and the user receives one grouped warning.
 */

import { nextTick, reactive } from "vue"
import { afterEach, beforeEach, describe, expect, it, vi } from "vitest"

const message = vi.hoisted(() => ({
  warning: vi.fn(),
}))

vi.mock("element-plus", () => ({
  ElMessage: message,
}))

import {
  reportLocalPreferenceWriteFailure,
} from "./local-preference-feedback"
import { useOnlineColumnControls } from "./online-column-controls"
import { useOnlineTableColumns } from "./online-table-columns"

describe("local preference write failure feedback", () => {
  beforeEach(() => {
    vi.clearAllMocks()
    localStorage.clear()
  })

  afterEach(() => {
    vi.restoreAllMocks()
  })

  it("uses a grouped non-blocking warning with the current-session message", () => {
    reportLocalPreferenceWriteFailure()
    expect(message.warning).toHaveBeenCalledWith({
      message:
        "本地设置保存失败，当前设置仅在本次打开期间有效。请检查浏览器存储权限或可用空间。",
      grouping: true,
    })
  })

  it("keeps table column changes active when localStorage rejects the write", async () => {
    const tableColumns = useOnlineTableColumns("storage-failure", [
      { key: "id", label: "ID" },
      { key: "msku", label: "MSKU" },
    ])
    vi.spyOn(Storage.prototype, "setItem").mockImplementation(() => {
      throw new DOMException("quota exceeded", "QuotaExceededError")
    })

    tableColumns.setHiddenKeys(["msku"])
    await nextTick()

    expect(tableColumns.hiddenKeys.value).toEqual(["msku"])
    expect(message.warning).toHaveBeenCalledTimes(1)
  })

  it("keeps column-control modes active when localStorage rejects the write", () => {
    const filterState = reactive({})
    const controls = useOnlineColumnControls({
      tableKey: "storage-failure",
      columns: [{ key: "msku", label: "MSKU", prop: "msku" }],
      columnOrder: ["msku"],
      filterConfig: [],
      searchOptions: [],
      rows: [],
      getValue: (_row, key) => key,
      knownFilterOptions: () => ({}),
      filterState,
      searchType: { value: "" },
      searchText: { value: "" },
      batchSearchApplied: { value: "" },
    })
    const before = { ...controls.columnControls.value }
    vi.spyOn(Storage.prototype, "setItem").mockImplementation(() => {
      throw new DOMException("storage disabled", "SecurityError")
    })

    controls.setColumnControls(before)

    expect(controls.columnControls.value).toBeDefined()
    expect(message.warning).toHaveBeenCalledTimes(1)
  })
})
