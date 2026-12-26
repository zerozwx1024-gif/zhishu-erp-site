// @vitest-environment jsdom

import { mount } from "@vue/test-utils"
import { describe, expect, it, vi } from "vitest"

vi.mock("@/modules/auth/auth.store", () => ({
  useAuthStore: () => ({
    hasPermission: () => true,
  }),
}))

vi.mock("./online.api", () => ({
  fetchAllAmazonProductPages: vi.fn(),
  fetchAmazonProductFilterOptions: vi.fn(() => Promise.resolve([])),
  resetAmazonProductUpload: vi.fn(),
  updateAmazonProductUploadData: vi.fn(),
  updateAmazonProductUploadStore: vi.fn(),
}))

import AmazonUploadStoreTable from "./AmazonUploadStoreTable.vue"

describe("AmazonUploadStoreTable", () => {
  it("renders with generated filter options without throwing", async () => {
    const wrapper = mount(AmazonUploadStoreTable, {
      props: {
        products: [
          {
            id: 1,
            msku: "SKU-1",
            store: "Demo",
            country: "沙特",
            upload_store: "开",
            brand: "Brand",
          },
        ],
        totalRows: 1,
      },
      global: {
        stubs: {
          teleport: true,
          "el-table": true,
          "el-table-column": true,
          "el-tag": true,
          "el-button": true,
          "el-dialog": true,
          "el-form": true,
          "el-form-item": true,
          "el-input": true,
          "el-tabs": true,
          "el-tab-pane": true,
          "el-alert": true,
          "el-switch": true,
          "el-tooltip": true,
          "el-empty": true,
          AmazonListingFilterBar: {
            props: ["options"],
            template: "<div>{{ JSON.stringify(options) }}</div>",
          },
          OnlineTableTools: true,
          AmazonUploadStoreCell: true,
          BusinessFailureReasonCell: true,
          BusinessResultCell: true,
        },
      },
    })
    await Promise.resolve()

    expect(wrapper.find(".upload-store-sheet").exists()).toBe(true)
  })
})
