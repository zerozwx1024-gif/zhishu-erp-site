// @vitest-environment jsdom

/**
 * Locks current behavior of AmazonListingTable, RpaSummaryTable,
 * AmazonUploadStoreTable, AmazonAdOpenTable and AmazonUploadVideoTable:
 * rendered root/empty form, exposed column order, optimistic updates and
 * server refresh after a partial AdOpen reset failure.
 */

import { flushPromises, mount, shallowMount } from "@vue/test-utils"
import { beforeEach, describe, expect, it, vi } from "vitest"

const message = vi.hoisted(() => ({
  success: vi.fn(),
  error: vi.fn(),
  warning: vi.fn(),
}))

const api = vi.hoisted(() => ({
  deleteAmazonProductSummary: vi.fn(),
  fetchAiProviderBalance: vi.fn(),
  fetchAllAmazonProductPages: vi.fn(),
  fetchAmazonImportDropdownOptions: vi.fn(),
  fetchAmazonListingValidationConfig: vi.fn(),
  fetchAmazonProductFilterOptions: vi.fn(),
  fetchAmazonProductPrompt: vi.fn(),
  resetAmazonProductAdOpenFeedback: vi.fn(),
  resetAmazonProductRestockTest: vi.fn(),
  resetAmazonProductUpload: vi.fn(),
  resetAmazonProductUploadVideo: vi.fn(),
  retryAmazonListing: vi.fn(),
  selectAmazonListing: vi.fn(),
  updateAmazonProductAdOpenKeywords: vi.fn(),
  updateAmazonProductAdOpenSwitch: vi.fn(),
  updateAmazonProductAiListing: vi.fn(),
  updateAmazonProductRestockTest: vi.fn(),
  updateAmazonProductSampleSource: vi.fn(),
  updateAmazonProductSummary: vi.fn(),
  updateAmazonProductUploadData: vi.fn(),
  updateAmazonProductUploadStore: vi.fn(),
  updateAmazonProductUploadVideoData: vi.fn(),
  updateAmazonProductUploadVideoSwitch: vi.fn(),
}))

vi.mock("element-plus", async (importOriginal) => ({
  ...(await importOriginal()),
  ElMessage: message,
  ElMessageBox: {
    confirm: vi.fn(() => Promise.resolve()),
    prompt: vi.fn(),
  },
}))

vi.mock("../online.api", () => api)

vi.mock("@/modules/auth/auth.store", () => ({
  useAuthStore: () => ({
    hasPermission: () => true,
  }),
}))

import AmazonAdOpenTable from "../AmazonAdOpenTable.vue"
import AmazonListingFilterBar from "../AmazonListingFilterBar.vue"
import AmazonListingTable from "../AmazonListingTable.vue"
import AmazonRestockTestTable from "../AmazonRestockTestTable.vue"
import AmazonUploadStoreTable from "../AmazonUploadStoreTable.vue"
import AmazonUploadVideoTable from "../AmazonUploadVideoTable.vue"
import OnlineFilterOptionsNotice from "../OnlineFilterOptionsNotice.vue"
import RpaSummaryTable from "../RpaSummaryTable.vue"
import { AD_OPEN_CAMPAIGNS } from "../ad-open"

function mountTable(Component, products = []) {
  return shallowMount(Component, {
    props: {
      products,
      totalRows: products.length,
      currentPage: 1,
      pageSize: 20,
      adConfigs: [],
    },
    global: {
      directives: {
        "online-row-selection": {},
        "online-column-resize": {},
      },
    },
  })
}

function columnProjection(columns) {
  const normalize = (column) => ({
    key: column.key || column.prop || "",
    label: column.label || "",
  })
  return {
    count: columns.length,
    first: columns.slice(0, 3).map(normalize),
    last: columns.slice(-3).map(normalize),
  }
}

describe("business table characterization", () => {
  beforeEach(() => {
    vi.clearAllMocks()
    localStorage.clear()
    api.fetchAiProviderBalance.mockResolvedValue({ data: {} })
    api.fetchAllAmazonProductPages.mockResolvedValue({ rows: [] })
    api.fetchAmazonImportDropdownOptions.mockResolvedValue({ data: {} })
    api.fetchAmazonListingValidationConfig.mockResolvedValue({ data: {} })
    api.fetchAmazonProductFilterOptions.mockResolvedValue([])
    api.fetchAmazonProductPrompt.mockResolvedValue({ data: {} })
  })

  it("keeps empty-table roots and column boundary snapshots for all five tables", () => {
    const listing = mountTable(AmazonListingTable)
    const summary = mountTable(RpaSummaryTable)
    const upload = mountTable(AmazonUploadStoreTable)
    const adOpen = mountTable(AmazonAdOpenTable)
    const video = mountTable(AmazonUploadVideoTable)

    expect({
      listing: columnProjection(
        listing.vm.$.setupState.listingColumnOptions,
      ),
      summary: columnProjection(
        summary.vm.$.setupState.rpaSummaryColumnOptions,
      ),
      upload: columnProjection(
        upload.vm.$.setupState.uploadStoreColumnOptions,
      ),
      adOpen: columnProjection(
        adOpen.vm.$.setupState.adOpenColumnOptions,
      ),
      video: columnProjection(
        video.vm.$.setupState.uploadVideoColumnOptions,
      ),
      roots: {
        listing: listing.classes(),
        summary: summary.classes(),
        upload: upload.classes(),
        adOpen: adOpen.classes(),
        video: video.classes(),
      },
    }).toMatchInlineSnapshot(`
      {
        "adOpen": {
          "count": 26,
          "first": [
            {
              "key": "id",
              "label": "ID",
            },
            {
              "key": "date_time",
              "label": "导入日期",
            },
            {
              "key": "msku",
              "label": "MSKU",
            },
          ],
          "last": [
            {
              "key": "condition:sbVideo",
              "label": "SB-视频-固定-反馈",
            },
            {
              "key": "result",
              "label": "广告创建结果",
            },
            {
              "key": "reset",
              "label": "重试",
            },
          ],
        },
        "listing": {
          "count": 29,
          "first": [
            {
              "key": "id",
              "label": "ID",
            },
            {
              "key": "date_time",
              "label": "导入日期",
            },
            {
              "key": "msku",
              "label": "MSKU",
            },
          ],
          "last": [
            {
              "key": "result_selection",
              "label": "结果选择",
            },
            {
              "key": "result_preview",
              "label": "结果预览",
            },
            {
              "key": "confirmed",
              "label": "确认结果",
            },
          ],
        },
        "roots": {
          "adOpen": [
            "ad-open-sheet",
          ],
          "listing": [
            "ai-listing-sheet",
          ],
          "summary": [
            "rpa-summary-sheet",
          ],
          "upload": [
            "upload-store-sheet",
          ],
          "video": [
            "upload-video-sheet",
          ],
        },
        "summary": {
          "count": 62,
          "first": [
            {
              "key": "id",
              "label": "ID",
            },
            {
              "key": "import_date",
              "label": "导入日期",
            },
            {
              "key": "msku",
              "label": "MSKU",
            },
          ],
          "last": [
            {
              "key": "restock_fnsku",
              "label": "FNSKU",
            },
            {
              "key": "restock_storage",
              "label": "仓储类型",
            },
            {
              "key": "actions",
              "label": "操作",
            },
          ],
        },
        "upload": {
          "count": 43,
          "first": [
            {
              "key": "id",
              "label": "ID",
            },
            {
              "key": "date_time",
              "label": "导入日期",
            },
            {
              "key": "msku",
              "label": "MSKU",
            },
          ],
          "last": [
            {
              "key": "upload_result",
              "label": "上传结果",
            },
            {
              "key": "failure_reason",
              "label": "失败原因",
            },
            {
              "key": "reupload",
              "label": "重试",
            },
          ],
        },
        "video": {
          "count": 23,
          "first": [
            {
              "key": "id",
              "label": "ID",
            },
            {
              "key": "date_time",
              "label": "导入日期",
            },
            {
              "key": "msku",
              "label": "MSKU",
            },
          ],
          "last": [
            {
              "key": "upload_result",
              "label": "上传视频结果",
            },
            {
              "key": "failure_reason",
              "label": "失败原因",
            },
            {
              "key": "reupload",
              "label": "重试",
            },
          ],
        },
      }
    `)

    listing.unmount()
    summary.unmount()
    upload.unmount()
    adOpen.unmount()
    video.unmount()
  })

  it("defaults every table search to fuzzy and forwards exact mode", () => {
    for (const Component of [
      AmazonListingTable,
      RpaSummaryTable,
      AmazonUploadStoreTable,
      AmazonAdOpenTable,
      AmazonUploadVideoTable,
    ]) {
      const wrapper = mountTable(Component)
      const state = wrapper.vm.$.setupState

      expect(state.searchMode).toBe("fuzzy")
      state.searchType = "msku"
      state.searchText = "MSKU-001"
      expect(state.buildFilterQuery().search_mode).toBe("fuzzy")

      state.searchMode = "exact"
      expect(state.buildFilterQuery().search_mode).toBe("exact")
      wrapper.unmount()
    }
  })

  it("commits and rolls back AmazonListingTable AI-switch optimistic state", async () => {
    const row = {
      id: 11,
      ai_listing: "关",
      sample_source: "直接提供样本数据",
      has_manual_sample: true,
    }
    const wrapper = mountTable(AmazonListingTable, [row])
    const state = wrapper.vm.$.setupState

    api.updateAmazonProductAiListing.mockResolvedValueOnce({
      data: { ai_listing: "开", ai_tasks_queued: 2 },
    })
    await state.changeAiListing(row, "开")
    expect(state.localState[11]).toMatchObject({
      ai_listing: "开",
      ai_listing_task_status: "pending",
      _ai_listing_saving: false,
    })
    expect(wrapper.emitted("refresh")).toHaveLength(1)

    api.updateAmazonProductAiListing.mockRejectedValueOnce(
      new Error("network down"),
    )
    await state.changeAiListing(row, "关")
    expect(state.localState[11].ai_listing).toBe("开")
    wrapper.unmount()
  })

  it("renders the filter-options notice and emits retry once per click", async () => {
    const wrapper = mount(OnlineFilterOptionsNotice)
    expect(wrapper.text()).toContain("筛选项未完整加载")
    await wrapper.get("button").trigger("click")
    expect(wrapper.emitted("retry")).toHaveLength(1)

    await wrapper.setProps({ loading: true })
    expect(wrapper.get("button").attributes("disabled")).toBeDefined()
    expect(wrapper.text()).toContain("正在重试")
    wrapper.unmount()
  })

  it.each([
    ["AmazonListingTable", AmazonListingTable, null],
    ["RpaSummaryTable", RpaSummaryTable, null],
    ["AmazonUploadStoreTable", AmazonUploadStoreTable, null],
    ["AmazonAdOpenTable", AmazonAdOpenTable, []],
    ["AmazonUploadVideoTable", AmazonUploadVideoTable, []],
  ])(
    "%s exposes a non-blocking retry notice after filter options fail",
    async (_name, Component, expectedFailedRows) => {
      const wrapper = mountTable(Component)
      await flushPromises()
      const state = wrapper.vm.$.setupState
      api.fetchAmazonProductFilterOptions.mockRejectedValue(
        new Error("filter options unavailable"),
      )

      await state.loadFilterRows()

      expect(state.filterOptionsLoadFailed).toBe(true)
      expect(state.filterOptionsLoading).toBe(false)
      expect(state.remoteFilterRows).toEqual(expectedFailedRows)
      const slotNames = Object.keys(
        wrapper.findComponent(AmazonListingFilterBar).vm.$slots,
      )
      expect(slotNames).toContain("filter-options-error")

      api.fetchAmazonProductFilterOptions.mockResolvedValue([
        { owner_name: "张三" },
      ])
      await state.loadFilterRows()

      expect(state.filterOptionsLoadFailed).toBe(false)
      expect(state.filterOptionsLoading).toBe(false)
      expect(state.remoteFilterRows).toEqual([
        { owner_name: "张三" },
      ])
      wrapper.unmount()
    },
  )

  it("keeps UploadStore and UploadVideo optimistic row mutation and rollback semantics", async () => {
    const uploadRow = { id: 21, upload_store: "开" }
    const upload = mountTable(AmazonUploadStoreTable, [uploadRow])
    api.updateAmazonProductUploadStore.mockRejectedValueOnce(
      new Error("upload failed"),
    )
    await upload.vm.$.setupState.changeUploadStore(uploadRow, false)
    expect(uploadRow.upload_store).toBe("开")
    expect(uploadRow._upload_store_saving).toBe(false)

    const videoRow = { id: 22, upload_video: "关" }
    const video = mountTable(AmazonUploadVideoTable, [videoRow])
    api.updateAmazonProductUploadVideoSwitch.mockRejectedValueOnce(
      new Error("video failed"),
    )
    await video.vm.$.setupState.changeUploadVideo(videoRow, true)
    expect(videoRow.upload_video).toBe("关")
    expect(video.emitted("refresh")).toBeUndefined()

    upload.unmount()
    video.unmount()
  })

  it("dispatches the Summary task switch to the kind-specific current API", async () => {
    const row = { id: 31, ai_listing: "关" }
    const wrapper = mountTable(RpaSummaryTable, [row])
    const task = {
      key: "aiListing",
      kind: "aiListing",
      label: "AI Listing",
      switchField: "ai_listing",
    }
    api.updateAmazonProductAiListing.mockResolvedValueOnce({ data: {} })

    await wrapper.vm.$.setupState.changeTaskSwitch(row, task, true)

    expect(api.updateAmazonProductAiListing).toHaveBeenCalledWith(31, "开")
    wrapper.unmount()
  })

  it("saves duplicate sample ASIN slots from the listing sample dialog", async () => {
    const row = { id: 88 }
    api.updateAmazonProductSampleSource.mockResolvedValueOnce({ data: {} })
    const wrapper = mountTable(AmazonListingTable, [row])
    const state = wrapper.vm.$.setupState

    state.openSampleDialog(row)
    state.sampleForm.source = "样本ASIN处抓取"
    state.sampleForm.asins[1] = "b012345678"
    state.sampleForm.asins[2] = "B012345678"
    await state.saveSampleSource()

    expect(api.updateAmazonProductSampleSource).toHaveBeenCalledWith(88, {
      sample_source: "样本ASIN处抓取",
      sample_asins: [
        { sample_index: 1, asin: "B012345678" },
        { sample_index: 2, asin: "B012345678" },
      ],
    })
    wrapper.unmount()
  })

  it("uses the captured Summary template as the default filter and search controls", () => {
    const wrapper = mountTable(RpaSummaryTable)
    const columnControls = wrapper.vm.$.setupState.columnControls

    expect(columnControls.msku).toBe("search")
    expect(columnControls.store).toBe("filter")
    expect(columnControls.overall_feedback).toBe("filter")
    expect(columnControls.brand).toBe("display")
    wrapper.unmount()
  })

  it("builds generic Summary filter options from all filter rows", async () => {
    api.fetchAmazonProductFilterOptions.mockResolvedValueOnce([
      {
        id: 9901,
        ai_listing: "开",
        ai_listing_selected: null,
        ai_listing_candidates: [],
        ai_listing_task_status: "",
        sample_scrape_status: "failed",
      },
    ])
    const wrapper = mountTable(RpaSummaryTable)
    await flushPromises()

    const options = wrapper.vm.$.setupState.columnFilterOptions
    expect(options["column:feedback:aiListing"]).toContain("人工介入")
    expect(options["column:overall_feedback"]).toContain("人工介入")
    wrapper.unmount()
  })

  it("builds generic Listing filter options from all filter rows", async () => {
    api.fetchAmazonProductFilterOptions.mockResolvedValueOnce([
      { id: 9905, ai_listing: "开" },
    ])
    const wrapper = mountTable(AmazonListingTable)
    await new Promise((resolve) => setTimeout(resolve, 250))
    await flushPromises()

    const options = wrapper.vm.$.setupState.columnFilterOptions
    expect(options["column:ai_listing"]).toContain("开")
    wrapper.unmount()
  })

  it("builds generic UploadStore filter options from all filter rows", async () => {
    api.fetchAmazonProductFilterOptions.mockResolvedValueOnce([
      { id: 9906, product_type: "新品" },
    ])
    const wrapper = mountTable(AmazonUploadStoreTable)
    await flushPromises()

    const options = wrapper.vm.$.setupState.columnFilterOptions
    expect(options["column:product_type"]).toContain("新品")
    wrapper.unmount()
  })

  it("builds generic restock filter options from all filter rows", async () => {
    api.fetchAmazonProductFilterOptions.mockResolvedValueOnce([
      {
        id: 9902,
        restock_test: "关",
        restock_test_result: "",
        import_status: "可导入",
        upload_store: "关",
        upload_result: "",
        upload_time: "",
      },
    ])
    const wrapper = mountTable(AmazonRestockTestTable)
    await flushPromises()

    const options = wrapper.vm.$.setupState.columnFilterOptions
    expect(options["column:restock_condition"]).toContain("未开启")
    wrapper.unmount()
  })

  it("builds generic AdOpen filter options from all filter rows", async () => {
    api.fetchAmazonProductFilterOptions.mockResolvedValueOnce([
      {
        id: 9903,
        store: "S",
        owner_name: "O",
        date_time: "2026-12-01",
        msku: "M",
        department: "D",
        group_name: "G",
        country: "沙特",
        product_type: "新品",
        chinese_keyword: "word",
        ai_listing: "关",
        upload_store: "关",
        restock_test: "关",
        restock_test_asin: "B012345678",
        sp_auto_pick: "关",
        sp_manual_asin: "关",
        sp_manual_keyword: "关",
        sd_asin: "关",
        sd_audience: "关",
        sp_auto_pick_feedback: "",
        sp_manual_asin_feedback: "",
        sp_manual_keyword_feedback: "",
        sd_asin_feedback: "",
        sd_audience_feedback: "",
      },
    ])
    const wrapper = mountTable(AmazonAdOpenTable)
    await flushPromises()

    const options = wrapper.vm.$.setupState.columnFilterOptions
    expect(options["column:condition:spAutoPick"]).toContain("未开启")
    expect(options["column:switch:spAutoPick"]).toContain("关")
    wrapper.unmount()
  })

  it("builds generic UploadVideo filter options from all filter rows", async () => {
    api.fetchAmazonProductFilterOptions.mockResolvedValueOnce([
      {
        id: 9904,
        product_type: "新品",
        upload_video: "关",
      },
    ])
    const wrapper = mountTable(AmazonUploadVideoTable)
    await flushPromises()

    const options = wrapper.vm.$.setupState.columnFilterOptions
    expect(options["column:condition"]).toContain(
      "新品没有视频来源，无法开启开关",
    )
    expect(options["column:upload_condition"]).toContain("开关未开启")
    wrapper.unmount()
  })

  it("requests a server refresh after an AdOpen partial-reset failure", async () => {
    const [first, second] = AD_OPEN_CAMPAIGNS.filter(
      (campaign) => !campaign.disabled,
    )
    const row = {
      id: 41,
      [first.feedbackField]: "failed-one",
      [first.feedbackTimeField]: "2026-01-01 00:00:00",
      [second.feedbackField]: "failed-two",
      [second.feedbackTimeField]: "2026-01-01 00:00:00",
    }
    const wrapper = mountTable(AmazonAdOpenTable, [row])
    const state = wrapper.vm.$.setupState
    state.resetProduct = row
    state.resetCampaignTypes = [
      first.campaignType,
      second.campaignType,
    ]
    api.resetAmazonProductAdOpenFeedback
      .mockResolvedValueOnce({})
      .mockRejectedValueOnce(new Error("second reset failed"))

    await state.submitAdOpenReset()

    expect(api.resetAmazonProductAdOpenFeedback.mock.calls).toEqual([
      [41, [first.campaignType]],
      [41, [second.campaignType]],
    ])
    expect(row[first.feedbackField]).toBe("failed-one")
    expect(row[second.feedbackField]).toBe("failed-two")
    expect(wrapper.emitted("refresh")).toHaveLength(1)
    expect(message.error).toHaveBeenCalledWith("重新生成操作失败")
    wrapper.unmount()
  })
})
