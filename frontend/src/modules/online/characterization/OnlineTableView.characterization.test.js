// @vitest-environment jsdom

/**
 * Locks the current orchestration behavior of OnlineTableView.vue:
 * server-page normalization, child-table props, filter events, and empty input.
 */

import { defineComponent, nextTick } from "vue"
import { flushPromises, mount } from "@vue/test-utils"
import { ElMessage } from "element-plus"
import { beforeEach, describe, expect, it, vi } from "vitest"

const api = vi.hoisted(() => ({
  downloadAmazonImportTemplate: vi.fn(),
  fetchAmazonBatches: vi.fn(),
  fetchAmazonImportView: vi.fn(),
  fetchLingxingAdConfigs: vi.fn(),
  getCachedAmazonImportView: vi.fn(),
  uploadAmazonImportFile: vi.fn(),
  watchAmazonProductRevisions: vi.fn(),
}))

vi.mock("../online.api", () => api)

vi.mock("../template-download", () => ({
  getTemplateFileHandle: vi.fn(),
  writeTemplateFile: vi.fn(),
}))

vi.mock("vue-router", () => ({
  onBeforeRouteLeave: vi.fn(),
  useRouter: () => ({ replace: vi.fn() }),
}))

vi.mock("@/modules/auth/auth.store", () => ({
  useAuthStore: () => ({
    hasPermission: () => true,
  }),
}))

vi.mock("@/shared/ui/tableLayout", () => ({
  refreshTableColumnLayouts: vi.fn(),
  syncTableScrollPositions: vi.fn(),
}))

import OnlineTableView from "../OnlineTableView.vue"

const ListingStub = defineComponent({
  name: "ListingStub",
  props: {
    products: { type: Array, default: () => [] },
    currentPage: { type: Number, default: 1 },
    pageSize: { type: Number, default: 50 },
    totalRows: { type: Number, default: 0 },
  },
  emits: ["refresh", "update:currentPage", "filterChange"],
  template: `
    <div
      data-testid="listing-child"
      :data-current-page="currentPage"
      :data-page-size="pageSize"
      :data-total-rows="totalRows"
    />
  `,
})

function mountView(products, count = products.length) {
  api.fetchAmazonImportView.mockResolvedValue({
    products,
    productCount: count,
  })
  return mount(OnlineTableView, {
    props: {
      tableKey: "amazon-automation",
      sheetKey: "temp-sheet",
    },
    global: {
      directives: {
        "online-row-selection": {},
        "online-column-resize": {},
      },
      stubs: {
        AmazonListingTable: ListingStub,
        ElCard: { template: "<div><slot /></div>" },
        ElConfigProvider: { template: "<div><slot /></div>" },
        ElPagination: true,
        ElTable: true,
        ElTableColumn: true,
        ElButton: true,
        ElTag: true,
        ElTooltip: true,
        ElDialog: true,
        ElAlert: true,
        ElEmpty: true,
      },
    },
  })
}

describe("OnlineTableView characterization", () => {
  beforeEach(() => {
    vi.clearAllMocks()
    sessionStorage.clear()
    api.getCachedAmazonImportView.mockReturnValue(null)
    api.fetchLingxingAdConfigs.mockResolvedValue([])
    api.fetchAmazonBatches.mockResolvedValue({ results: [], count: 0 })
    api.watchAmazonProductRevisions.mockReturnValue(new Promise(() => {}))
  })

  it("renders the custom sheet and locks default pagination and normalized row order", async () => {
    const wrapper = mountView([
      { id: 9, msku: "C", product_type: "老品" },
      { id: 2, msku: "A", product_type: "新品" },
      { id: 5, msku: "B", product_type: "老品" },
    ])
    await flushPromises()
    await nextTick()

    const child = wrapper.findComponent(ListingStub)
    expect(child.exists()).toBe(true)
    expect({
      root: wrapper.classes(),
      currentPage: child.props("currentPage"),
      pageSize: child.props("pageSize"),
      totalRows: child.props("totalRows"),
      rows: child.props("products").map((row) => ({
        id: row.id,
        serial: row.serial,
        msku: row.msku,
      })),
    }).toMatchInlineSnapshot(`
      {
        "currentPage": 1,
        "pageSize": 50,
        "root": [
          "page",
        ],
        "rows": [
          {
            "id": 2,
            "msku": "A",
            "serial": 1,
          },
          {
            "id": 5,
            "msku": "B",
            "serial": 2,
          },
          {
            "id": 9,
            "msku": "C",
            "serial": 3,
          },
        ],
        "totalRows": 3,
      }
    `)
    expect(api.fetchAmazonImportView).toHaveBeenCalledWith(
      expect.objectContaining({
        page: 1,
        pageSize: 50,
        view: "temp-sheet",
        filters: {},
      }),
    )
    wrapper.unmount()
  })

  it("passes an empty result to the custom table without synthesizing rows", async () => {
    const wrapper = mountView([], 0)
    await flushPromises()
    await nextTick()

    const child = wrapper.findComponent(ListingStub)
    expect(child.props("products")).toEqual([])
    expect(child.props("totalRows")).toBe(0)
    expect(wrapper.find(".online-custom-stage").exists()).toBe(true)
    wrapper.unmount()
  })

  it("schedules a server reload after the child emits a filter change", async () => {
    const wrapper = mountView([{ id: 1, msku: "A" }])
    await flushPromises()
    vi.clearAllMocks()
    api.fetchAmazonImportView.mockResolvedValue({
      products: [{ id: 1, msku: "A" }],
      productCount: 1,
    })

    wrapper
      .findComponent(ListingStub)
      .vm.$emit("filterChange", { owner_name: "张三" })
    await nextTick()
    await new Promise((resolve) => window.setTimeout(resolve, 0))
    await flushPromises()

    expect(api.fetchAmazonImportView).toHaveBeenCalledWith(
      expect.objectContaining({
        page: 1,
        pageSize: 50,
        view: "temp-sheet",
        filters: { owner_name: "张三" },
      }),
    )
    wrapper.unmount()
  })

  it("pauses, resumes and disposes async table retry timers with its lifecycle", async () => {
    const wrapper = mountView([{ id: 1, msku: "A" }])
    await flushPromises()
    const registry =
      wrapper.vm.$.setupState.asyncTableRetryRegistry
    const first = vi.fn()
    const second = vi.fn()
    const third = vi.fn()
    const fourth = vi.fn()
    vi.useFakeTimers()
    try {
      registry.schedule({ retry: first })
      await vi.advanceTimersByTimeAsync(599)
      expect(first).not.toHaveBeenCalled()
      await vi.advanceTimersByTimeAsync(1)
      expect(first).toHaveBeenCalledTimes(1)

      registry.schedule({ retry: second })
      registry.pause()
      await vi.advanceTimersByTimeAsync(1200)
      expect(second).not.toHaveBeenCalled()

      registry.schedule({ retry: third })
      registry.resume()
      await vi.advanceTimersByTimeAsync(599)
      expect(second).not.toHaveBeenCalled()
      expect(third).not.toHaveBeenCalled()
      await vi.advanceTimersByTimeAsync(1)
      expect(second).toHaveBeenCalledTimes(1)
      expect(third).toHaveBeenCalledTimes(1)

      registry.schedule({ retry: fourth })
      registry.dispose()
      await vi.advanceTimersByTimeAsync(600)
      expect(fourth).not.toHaveBeenCalled()
    } finally {
      vi.useRealTimers()
      wrapper.unmount()
    }
  })

  it("backs off revision-stream reconnects and resets after a valid revision", async () => {
    const wrapper = mountView([{ id: 1, msku: "A" }])
    await flushPromises()
    const state = wrapper.vm.$.setupState
    state.stopProductRevisionStream()
    api.watchAmazonProductRevisions.mockReset()
    api.watchAmazonProductRevisions.mockRejectedValue(
      new Error("offline"),
    )
    vi.useFakeTimers()
    try {
      await state.connectProductRevisionStream()
      const delays = [
        800,
        1600,
        3200,
        6400,
        12800,
        25600,
        30000,
        30000,
      ]
      let expectedCalls = 1
      expect(api.watchAmazonProductRevisions).toHaveBeenCalledTimes(
        expectedCalls,
      )
      for (const delay of delays) {
        await vi.advanceTimersByTimeAsync(delay - 1)
        expect(api.watchAmazonProductRevisions).toHaveBeenCalledTimes(
          expectedCalls,
        )
        await vi.advanceTimersByTimeAsync(1)
        expectedCalls += 1
        expect(api.watchAmazonProductRevisions).toHaveBeenCalledTimes(
          expectedCalls,
        )
      }

      state.applyProductRevision("revision-after-reconnect")
      expect(state.productRevisionReconnectAttempt).toBe(0)
    } finally {
      state.stopProductRevisionStream()
      vi.useRealTimers()
      wrapper.unmount()
    }
  })

  it("reports a session pagination write failure without losing in-memory pagination", async () => {
    const wrapper = mountView([{ id: 1, msku: "A" }])
    await flushPromises()
    const state = wrapper.vm.$.setupState
    const warning = vi
      .spyOn(ElMessage, "warning")
      .mockImplementation(() => {})
    vi.spyOn(Storage.prototype, "setItem").mockImplementation(() => {
      throw new DOMException("storage disabled", "SecurityError")
    })

    expect(() => state.rememberSheetPagination("temp-sheet")).not.toThrow()
    expect(state.paginationBySheet["temp-sheet"]).toMatchObject({
      currentPage: 1,
      pageSize: 50,
    })
    expect(warning).toHaveBeenCalledWith(
      expect.objectContaining({ grouping: true }),
    )
    warning.mockRestore()
    vi.restoreAllMocks()
    wrapper.unmount()
  })
})
