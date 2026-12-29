// @vitest-environment jsdom

/**
 * Locks the current load, fallback, dirty-state and save behavior of
 * AiListingConfigView.vue.  The saved server payload is treated as authoritative.
 */

import { flushPromises, shallowMount } from "@vue/test-utils"
import { beforeEach, describe, expect, it, vi } from "vitest"

const message = vi.hoisted(() => ({
  success: vi.fn(),
  error: vi.fn(),
  warning: vi.fn(),
}))

const api = vi.hoisted(() => ({
  fetchAiPromptConfig: vi.fn(),
  previewAiPromptConfig: vi.fn(),
  saveAiPromptConfig: vi.fn(),
}))

vi.mock("element-plus", async (importOriginal) => ({
  ...(await importOriginal()),
  ElMessage: message,
  ElMessageBox: {
    confirm: vi.fn(() => Promise.resolve()),
  },
}))

vi.mock("../prompt-config.api", () => api)

import AiListingConfigView from "./AiListingConfigView.vue"

function mountView(props = {}) {
  return shallowMount(AiListingConfigView, { props })
}

describe("AiListingConfigView characterization", () => {
  beforeEach(() => {
    vi.clearAllMocks()
  })

  it("renders fallback metadata and an empty clean form when the API returns no fields", async () => {
    api.fetchAiPromptConfig.mockResolvedValueOnce({ data: {} })
    const wrapper = mountView()
    await flushPromises()
    const state = wrapper.vm.$.setupState

    expect({
      root: wrapper.classes(),
      activeTab: state.activeTab,
      activeStage: state.activeStage,
      stages: state.stageMeta.map((stage) => stage.key),
      providers: state.aiProviderCatalog.map((provider) => provider.value),
      dirty: state.isDirty,
      form: {
        banned_words: state.form.banned_words,
        listing_prompt_schema: state.form.listing_prompt_schema,
        provider: state.form.ai_model_config.provider,
        model: state.form.ai_model_config.model,
        base_url: state.form.ai_model_config.base_url,
      },
    }).toMatchInlineSnapshot(`
      {
        "activeStage": "learning",
        "activeTab": "model",
        "dirty": false,
        "form": {
          "banned_words": "",
          "base_url": "https://api.deepseek.com",
          "listing_prompt_schema": null,
          "model": "deepseek-flash",
          "provider": "deepseek",
        },
        "providers": [
          "deepseek",
          "chatgpt",
        ],
        "root": [
          "page",
          "prompt-config-page",
          "el-loading-parent--relative",
        ],
        "stages": [
          "learning",
          "title",
          "bullets",
          "keywords",
        ],
      }
    `)
    wrapper.unmount()
  })

  it("skips saving a clean form and posts the exact current payload once dirty", async () => {
    api.fetchAiPromptConfig.mockResolvedValueOnce({
      data: {
        ai_model_config: {
          value: {
            provider: "deepseek",
            model: "deepseek-v4-pro",
            reasoning_effort: "max",
            extra_body: { thinking: { type: "enabled" } },
            api_keys: [" key-a ", "key-a", "key-b"],
          },
        },
      },
    })
    const wrapper = mountView()
    await flushPromises()
    const state = wrapper.vm.$.setupState

    await state.saveConfig()
    expect(api.saveAiPromptConfig).not.toHaveBeenCalled()

    state.form.banned_words = "badword"
    state.form.ai_model_config.api_keys = []
    await state.saveConfig()
    expect(api.saveAiPromptConfig).not.toHaveBeenCalled()

    state.form.ai_model_config.api_keys = [" key-a ", "key-a", "key-b"]
    api.saveAiPromptConfig.mockResolvedValueOnce({ data: {} })
    await state.saveConfig()

    expect(api.saveAiPromptConfig).toHaveBeenCalledTimes(1)
    expect(api.saveAiPromptConfig).toHaveBeenCalledWith({
      banned_words: "badword",
      banned_brands: "",
      marketplace_compliance_guidance: "",
      marketplace_prohibited_content: "",
      listing_prompt_schema: null,
      ai_model_config: {
        provider: "deepseek",
        model: "deepseek-v4-pro",
        base_url: "https://api.deepseek.com",
        reasoning_effort: "max",
        extra_body: { thinking: { type: "enabled" } },
        api_keys: ["key-a", "key-b"],
      },
    }, "generate")
    expect(state.isDirty).toBe(false)
    wrapper.unmount()
  })

  it("keeps the local form and dirty state when saving fails", async () => {
    api.fetchAiPromptConfig.mockResolvedValueOnce({
      data: {
        banned_words: { value: "old" },
        ai_model_config: {
          value: {
            provider: "deepseek",
            model: "deepseek-flash",
            reasoning_effort: "high",
            extra_body: {},
            api_keys: ["key-a"],
          },
        },
      },
    })
    const wrapper = mountView()
    await flushPromises()
    const state = wrapper.vm.$.setupState
    state.form.banned_words = "unsaved"
    api.saveAiPromptConfig.mockRejectedValueOnce(
      new Error("save failed"),
    )

    await state.saveConfig()

    expect(state.form.banned_words).toBe("unsaved")
    expect(state.isDirty).toBe(true)
    expect(message.error).toHaveBeenCalledWith("save failed")
    wrapper.unmount()
  })

  it("loads and saves the review model independently with a relay Base URL", async () => {
    const reviewConfig = {
      provider: "chatgpt",
      model: "gpt-6.3-astra",
      base_url: "https://relay.example.com/v1",
      reasoning_effort: "high",
      extra_body: {},
      api_keys: ["relay-key"],
    }
    api.fetchAiPromptConfig.mockResolvedValueOnce({
      data: { ai_model_config: { value: reviewConfig } },
    })
    const wrapper = mountView({ configScope: "review" })
    await flushPromises()
    const state = wrapper.vm.$.setupState

    expect(api.fetchAiPromptConfig).toHaveBeenCalledWith("review")
    expect(state.form.ai_model_config.base_url).toBe(
      "https://relay.example.com/v1",
    )

    state.form.ai_model_config.api_keys.push("backup-relay-key")
    api.saveAiPromptConfig.mockResolvedValueOnce({ data: {} })
    await state.saveConfig()

    expect(api.saveAiPromptConfig).toHaveBeenCalledWith(
      expect.objectContaining({
        ai_model_config: expect.objectContaining({
          provider: "chatgpt",
          model: "gpt-6.3-astra",
          base_url: "https://relay.example.com/v1",
          api_keys: ["relay-key", "backup-relay-key"],
        }),
      }),
      "review",
    )
    wrapper.unmount()
  })

  it("rejects an invalid Base URL before saving", async () => {
    api.fetchAiPromptConfig.mockResolvedValueOnce({
      data: {
        ai_model_config: {
          value: {
            provider: "chatgpt",
            model: "gpt-6.3-astra",
            base_url: "https://api.openai.com/v1",
            reasoning_effort: "high",
            extra_body: {},
            api_keys: ["relay-key"],
          },
        },
      },
    })
    const wrapper = mountView({ configScope: "review" })
    await flushPromises()
    const state = wrapper.vm.$.setupState
    state.form.ai_model_config.base_url = "relay.example.com/v1"

    await state.saveConfig()

    expect(api.saveAiPromptConfig).not.toHaveBeenCalled()
    expect(message.warning).toHaveBeenCalledWith(
      "Base URL 必须是有效的 HTTP 或 HTTPS 地址",
    )
    wrapper.unmount()
  })

  it("keeps the five model fields in the required single-row order", async () => {
    api.fetchAiPromptConfig.mockResolvedValueOnce({ data: {} })
    const wrapper = shallowMount(AiListingConfigView, {
      global: {
        renderStubDefaultSlot: true,
      },
    })
    await flushPromises()

    const fields = wrapper.findAll(".model-config-grid > *")
    expect(fields).toHaveLength(5)
    expect(fields.slice(0, 3).map((field) => field.attributes("label"))).toEqual([
      "厂商",
      "模型",
      "思考模式",
    ])
    expect(fields[3].attributes("label")).toBeUndefined()
    expect(fields[4].classes()).toContain("model-base-url-row")
    wrapper.unmount()
  })
})
