// @vitest-environment jsdom

import ElementPlus from "element-plus"
import { mount } from "@vue/test-utils"
import { describe, expect, it, vi } from "vitest"

const templateApi = vi.hoisted(() => ({
  createOnlinePreferenceTemplate: vi.fn(),
  deleteOnlinePreferenceTemplate: vi.fn(),
  fetchOnlinePreferenceTemplates: vi.fn(() => Promise.resolve({ data: [] })),
  updateOnlinePreferenceTemplate: vi.fn(),
}))

vi.mock("./online.api", () => templateApi)

vi.mock("@/modules/auth/auth.store", () => ({
  useAuthStore: () => ({
    account: { id: "test-user" },
  }),
}))

import OnlineColumnControlDialog from "./OnlineColumnControlDialog.vue"

describe("OnlineColumnControlDialog", () => {
  it("allows changing a display-only column to filter or search", async () => {
    templateApi.fetchOnlinePreferenceTemplates.mockResolvedValue({ data: [] })
    const wrapper = mount(OnlineColumnControlDialog, {
      props: {
        modelValue: true,
        columns: [
          {
            key: "brand",
            label: "品牌",
            canFilter: true,
            canSearch: true,
          },
        ],
        columnControls: { brand: "display" },
        defaultColumnControls: { brand: "display" },
      },
      global: {
        plugins: [ElementPlus],
        stubs: {
          teleport: true,
          "el-drawer": {
            template:
              "<div><slot /><slot name='footer' /></div>",
          },
          OnlineTemplatePicker: true,
          "el-input": true,
          "el-empty": true,
        },
      },
    })

    const radios = wrapper.findAll('input[type="radio"]')
    await radios[0].setValue()
    await wrapper
      .find(".online-column-control-dialog__footer .el-button--primary")
      .trigger("click")

    expect(wrapper.emitted("save").at(-1)).toEqual([
      { brand: "filter" },
    ])
  })
})
