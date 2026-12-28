// @vitest-environment jsdom

/**
 * Locks the current orchestration behavior of OnlineTableView.vue:
 * server-page normalization, child-table props, filter events, and empty input.
 */

import { defineComponent, nextTick } from "vue"
import { flushPromises, mount } from "@vue/test-utils"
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
})
