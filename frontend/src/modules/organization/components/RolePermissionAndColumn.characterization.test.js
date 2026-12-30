// @vitest-environment jsdom

/**
 * Locks the current behavior of RolePermissionEditor.vue and
 * OnlineColumnDialog.vue: deterministic permission updates, draft isolation,
 * save event payload, and account-scoped browser template storage.
 */

import { flushPromises, shallowMount } from "@vue/test-utils"
import { beforeEach, describe, expect, it, vi } from "vitest"

const message = vi.hoisted(() => ({
  success: vi.fn(),
  error: vi.fn(),
  warning: vi.fn(),
}))

const box = vi.hoisted(() => ({
  confirm: vi.fn(() => Promise.resolve()),
  prompt: vi.fn(),
}))

const templateApi = vi.hoisted(() => ({
  createOnlinePreferenceTemplate: vi.fn(),
  deleteOnlinePreferenceTemplate: vi.fn(),
  fetchOnlinePreferenceTemplates: vi.fn(),
  updateOnlinePreferenceTemplate: vi.fn(),
}))

vi.mock("element-plus", async (importOriginal) => ({
  ...(await importOriginal()),
  ElMessage: message,
  ElMessageBox: box,
}))

vi.mock("@/modules/auth/auth.store", () => ({
  useAuthStore: () => ({
    account: { id: 77, username: "characterization-user" },
  }),
}))

vi.mock("../../online/online.api", () => templateApi)

import OnlineColumnDialog from "../../online/OnlineColumnDialog.vue"
import RolePermissionEditor from "./RolePermissionEditor.vue"

const groups = [
  {
    key: "online",
    label: "在线表",
    menus: [
      {
        key: "ad-open",
        label: "开广告",
        visibility: "online.ad_open.view",
        visibility_label: "查看开广告",
        actions: [
          {
            code: "online.ad_open.update",
            label: "修改广告开关",
          },
          {
            code: "online.ad_open.reset",
            label: "重新创建广告",
          },
        ],
        fields: [],
      },
    ],
  },
]

describe("RolePermissionEditor characterization", () => {
  it("renders the selected permission tree and emits a sorted deduplicated model", async () => {
    const wrapper = shallowMount(RolePermissionEditor, {
      props: {
        groups,
        modelValue: ["online.ad_open.view"],
        grantableCodes: null,
      },
    })
    await flushPromises()
    const state = wrapper.vm.$.setupState
    const menu = groups[0].menus[0]

    expect({
      root: wrapper.classes(),
      selectedCount: state.selectedCount,
      allCodes: state.allCodes,
      currentMenuSelectedCount: state.currentMenuSelectedCount,
    }).toMatchInlineSnapshot(`
      {
        "allCodes": [
          "online.ad_open.view",
          "online.ad_open.update",
          "online.ad_open.reset",
        ],
        "currentMenuSelectedCount": 1,
        "root": [
          "permission-editor",
        ],
        "selectedCount": 1,
      }
    `)

    state.toggleAction(menu, "online.ad_open.update", true)
    expect(wrapper.emitted("update:modelValue")?.at(-1)).toEqual([
      ["online.ad_open.update", "online.ad_open.view"],
    ])

    state.toggleVisibility(menu, false)
    expect(wrapper.emitted("update:modelValue")?.at(-1)).toEqual([[]])
    wrapper.unmount()
  })

  it("renders an empty permission set without inventing a selection", () => {
    const wrapper = shallowMount(RolePermissionEditor, {
      props: { groups: [], modelValue: [] },
    })
    const state = wrapper.vm.$.setupState
    expect(state.selectedNode).toBeNull()
    expect(state.selectedPermission).toBeNull()
    expect(state.filteredGroups).toEqual([])
    wrapper.unmount()
  })

})

const columns = [
  { key: "id", label: "ID", group: "基础数据" },
  { key: "msku", label: "MSKU", group: "基础数据" },
  { key: "owner", label: "归属人", group: "基础数据" },
]

function mountColumnDialog(overrides = {}) {
  return shallowMount(OnlineColumnDialog, {
    props: {
      modelValue: false,
      mode: "columns",
      columns,
      hiddenKeys: [],
      pinnedKeys: [],
      rightPinnedKeys: [],
      columnOrder: ["id", "msku", "owner"],
      defaultPinnedKeys: ["id"],
      defaultRightPinnedKeys: [],
      defaultColumnOrder: ["id", "msku", "owner"],
      templateKey: "characterization-table",
      exportPresets: [],
      totalRows: 0,
      ...overrides,
    },
  })
}

describe("OnlineColumnDialog characterization", () => {
  beforeEach(() => {
    localStorage.clear()
    vi.clearAllMocks()
    templateApi.fetchOnlinePreferenceTemplates.mockResolvedValue({ data: [] })
    templateApi.createOnlinePreferenceTemplate.mockImplementation(
      async (payload) => ({
        data: {
          id: 101,
          name: payload.name,
          config: payload.config,
          updated_at: "2026-12-28T01:02:03Z",
        },
      }),
    )
    templateApi.updateOnlinePreferenceTemplate.mockImplementation(
      async (id, payload) => ({
        data: {
          id,
          name: payload.name,
          config: payload.config,
          updated_at: "2026-12-28T01:02:03Z",
        },
      }),
    )
    templateApi.deleteOnlinePreferenceTemplate.mockResolvedValue({})
  })

  it("keeps defaults isolated in drafts until save emits the public payload", async () => {
    const wrapper = mountColumnDialog()
    await wrapper.setProps({ modelValue: true })
    await flushPromises()
    const state = wrapper.vm.$.setupState

    expect({
      visible: state.visible,
      drafts: {
        hidden: state.draftHiddenKeys,
        left: state.draftPinnedKeys,
        right: state.draftRightPinnedKeys,
        order: state.draftColumnOrder,
      },
      selectedTemplate: state.selectedTemplateId,
    }).toMatchInlineSnapshot(`
      {
        "drafts": {
          "hidden": [],
          "left": [
            "id",
          ],
          "order": [
            "id",
            "msku",
            "owner",
          ],
          "right": [],
        },
        "selectedTemplate": "default",
        "visible": true,
      }
    `)

    state.toggleColumn(columns[1], false)
    expect(wrapper.emitted("save")).toBeUndefined()
    expect(state.draftHiddenKeys).toEqual(["msku"])
    expect(wrapper.props("hiddenKeys")).toEqual([])

    state.applyAndSave()
    expect(wrapper.emitted("save")?.at(-1)).toEqual([
      {
        hiddenKeys: ["msku"],
        pinnedKeys: ["id"],
        rightPinnedKeys: [],
        columnOrder: ["id", "owner"],
      },
    ])
    wrapper.unmount()
  })

  it("stores a personal template through the account API and caches it locally", async () => {
    box.prompt.mockResolvedValueOnce({ value: "日常运营视图" })
    const wrapper = mountColumnDialog()
    await wrapper.setProps({ modelValue: true })
    await flushPromises()
    const state = wrapper.vm.$.setupState

    const template = await state.addTemplate()

    expect(template).toMatchObject({
      name: "日常运营视图",
      hiddenKeys: [],
      pinnedKeys: ["id"],
      rightPinnedKeys: [],
      columnOrder: ["id", "msku", "owner"],
    })
    expect(templateApi.createOnlinePreferenceTemplate).toHaveBeenCalledWith({
      template_type: "columns",
      table_key: "characterization-table",
      name: "日常运营视图",
      config: {
        hiddenKeys: [],
        pinnedKeys: ["id"],
        rightPinnedKeys: [],
        columnOrder: ["id", "msku", "owner"],
      },
    })
    const storageKey =
      "erp:online-column-templates:v1:77:characterization-table"
    const stored = JSON.parse(localStorage.getItem(storageKey))
    expect(stored).toHaveLength(1)
    expect(stored[0]).toMatchObject({
      name: "日常运营视图",
      pinnedKeys: ["id"],
    })
    wrapper.unmount()
  })

  it("does not claim a personal template was saved when the account API fails", async () => {
    box.prompt.mockResolvedValueOnce({ value: "无法保存的模板" })
    const wrapper = mountColumnDialog()
    await wrapper.setProps({ modelValue: true })
    await flushPromises()
    const state = wrapper.vm.$.setupState
    templateApi.createOnlinePreferenceTemplate.mockRejectedValueOnce({
      response: { data: { detail: "服务器保存失败" } },
    })

    const template = await state.addTemplate()

    expect(template).toBeNull()
    expect(state.userTemplates).toEqual([])
    expect(message.success).not.toHaveBeenCalled()
    expect(message.error).toHaveBeenCalledWith("服务器保存失败")
    wrapper.unmount()
  })

  it("saves and reloads personal export templates through the account API", async () => {
    box.prompt.mockResolvedValueOnce({ value: "个人导出模板" })
    const wrapper = mountColumnDialog({
      mode: "export",
      exportPresets: [{ id: "preset-1", name: "系统导出预设", keys: ["id"] }],
    })
    await wrapper.setProps({ modelValue: true })
    await flushPromises()
    const state = wrapper.vm.$.setupState
    expect(
      templateApi.fetchOnlinePreferenceTemplates,
    ).toHaveBeenCalledWith("exports", "characterization-table")

    state.toggleColumn(columns[1], false)
    const created = await state.saveExportTemplate()

    expect(created).toMatchObject({
      id: "101",
      name: "个人导出模板",
      hiddenKeys: ["msku"],
      pinnedKeys: [],
      rightPinnedKeys: [],
      columnOrder: [],
    })
    expect(templateApi.createOnlinePreferenceTemplate).toHaveBeenCalledWith({
      template_type: "exports",
      table_key: "characterization-table",
      name: "个人导出模板",
      config: {
        hiddenKeys: ["msku"],
        pinnedKeys: [],
        rightPinnedKeys: [],
        columnOrder: [],
      },
    })
    expect(
      JSON.parse(
        localStorage.getItem(
          "erp:online-export-templates:v1:77:characterization-table",
        ),
      )[0].name,
    ).toBe("个人导出模板")
    state.applyAndSave()
    expect(wrapper.emitted("save")?.at(-1)).toEqual([
      {
        hiddenKeys: ["msku"],
        pinnedKeys: [],
        rightPinnedKeys: [],
        columnOrder: [],
      },
    ])
    wrapper.unmount()
  })

  it("exports the selected fields without forcing a personal template prompt", async () => {
    const wrapper = mountColumnDialog({
      mode: "export",
      exportPresets: [{ id: "preset-1", name: "系统导出预设", keys: ["id"] }],
    })
    await wrapper.setProps({ modelValue: true })
    await flushPromises()
    const state = wrapper.vm.$.setupState
    state.toggleColumn(columns[1], false)
    box.prompt.mockClear()

    await state.save()

    expect(box.prompt).not.toHaveBeenCalled()
    expect(templateApi.createOnlinePreferenceTemplate).not.toHaveBeenCalled()
    expect(wrapper.emitted("save")?.at(-1)).toEqual([
      {
        hiddenKeys: ["msku"],
        pinnedKeys: [],
        rightPinnedKeys: [],
        columnOrder: [],
      },
    ])
    wrapper.unmount()
  })

  it("opens the AI listing export drawer with all columns and applies its preset", async () => {
    const exportColumns = [
      { key: "other", label: "其他", group: "基础数据" },
      { key: "result_preview", label: "结果预览", group: "运行反馈" },
      { key: "result_selection", label: "结果选择", group: "运行反馈" },
      { key: "store", label: "店铺", group: "基础数据" },
      { key: "owner_name", label: "归属人", group: "基础数据" },
      { key: "msku", label: "MSKU", group: "基础数据" },
    ]
    const wrapper = mountColumnDialog({
      mode: "export",
      columns: exportColumns,
      hiddenKeys: ["msku", "store"],
      exportHiddenKeys: ["msku", "store"],
      defaultColumnOrder: exportColumns.map((column) => column.key),
      templateKey: "temp-sheet",
      exportDefaultAll: true,
      exportPresets: [
        {
          id: "listing-result-confirm",
          name: "listing结果确认",
          keys: [
            "msku",
            "owner_name",
            "store",
            "result_selection",
            "result_preview",
          ],
        },
      ],
    })
    await wrapper.setProps({ modelValue: true })
    await flushPromises()
    const state = wrapper.vm.$.setupState

    expect(state.selectedTemplateId).toBe("default")
    expect(state.draftHiddenKeys).toEqual([])
    expect(state.selectedColumns.map((column) => column.key)).toEqual([
      "other",
      "result_preview",
      "result_selection",
      "store",
      "owner_name",
      "msku",
    ])

    state.selectedTemplateId = "listing-result-confirm"
    state.handleTemplateChange("listing-result-confirm")
    expect(state.selectedTemplateId).toBe("listing-result-confirm")
    expect(state.selectedColumns.map((column) => column.key)).toEqual([
      "result_preview",
      "result_selection",
      "store",
      "owner_name",
      "msku",
    ])
    wrapper.unmount()
  })
})
