// @vitest-environment jsdom

/**
 * Locks account-scoped template synchronization: server data is authoritative,
 * legacy browser templates are imported once, and mutations update server data
 * before replacing the in-memory list.
 */

import { beforeEach, describe, expect, it, vi } from "vitest"

const api = vi.hoisted(() => ({
  createOnlinePreferenceTemplate: vi.fn(),
  deleteOnlinePreferenceTemplate: vi.fn(),
  fetchOnlinePreferenceTemplates: vi.fn(),
  updateOnlinePreferenceTemplate: vi.fn(),
}))

vi.mock("./online.api", () => api)

import { useAccountPreferenceTemplates } from "./online-account-templates"

function store(overrides = {}) {
  return useAccountPreferenceTemplates({
    templateType: "columns",
    getTableKey: () => "temp-sheet",
    getUserKey: () => "77",
    normalizeRemote: (template) => ({
      id: String(template.id),
      name: template.name,
      hiddenKeys: template.config?.hiddenKeys || [],
      updatedAt: template.updated_at || "",
    }),
    normalizeLocal: (template) => ({
      id: String(template.id),
      name: template.name,
      hiddenKeys: template.hiddenKeys || [],
      updatedAt: template.updatedAt || "",
    }),
    toConfig: (template) => ({
      hiddenKeys: template.hiddenKeys || [],
    }),
    readCache: () => [],
    writeCache: vi.fn(),
    ...overrides,
  })
}

describe("online account template synchronization", () => {
  beforeEach(() => {
    vi.clearAllMocks()
    localStorage.clear()
  })

  it("uses the server list across devices and refreshes the browser cache", async () => {
    const writeCache = vi.fn()
    const templates = store({ writeCache })
    api.fetchOnlinePreferenceTemplates.mockResolvedValue({
      data: [
        {
          id: 9,
          name: "云端模板",
          config: { hiddenKeys: ["brand"] },
          updated_at: "2026-12-28T01:02:03Z",
        },
      ],
    })

    await templates.load()

    expect(api.fetchOnlinePreferenceTemplates).toHaveBeenCalledWith(
      "columns",
      "temp-sheet",
    )
    expect(templates.templates.value).toEqual([
      {
        id: "9",
        name: "云端模板",
        hiddenKeys: ["brand"],
        updatedAt: "2026-12-28T01:02:03Z",
      },
    ])
    expect(writeCache).toHaveBeenCalledWith(
      "77",
      "temp-sheet",
      templates.templates.value,
    )
  })

  it("imports legacy browser templates once when the account has none", async () => {
    const legacy = [
      {
        id: "legacy-1",
        name: "旧模板",
        hiddenKeys: ["owner"],
      },
    ]
    const templates = store({ readCache: () => legacy })
    api.fetchOnlinePreferenceTemplates.mockResolvedValue({ data: [] })
    api.createOnlinePreferenceTemplate.mockImplementation(
      async (payload) => ({
        data: {
          id: 12,
          name: payload.name,
          config: payload.config,
        },
      }),
    )

    await templates.load()

    expect(api.createOnlinePreferenceTemplate).toHaveBeenCalledWith({
      template_type: "columns",
      table_key: "temp-sheet",
      name: "旧模板",
      config: { hiddenKeys: ["owner"] },
    })
    expect(templates.templates.value[0]).toMatchObject({
      id: "12",
      name: "旧模板",
      hiddenKeys: ["owner"],
    })
    expect(
      localStorage.getItem(
        "erp:online-template-synced:v1:columns:77:temp-sheet",
      ),
    ).toBe("1")
  })

  it("creates, updates and deletes through account APIs before changing state", async () => {
    const templates = store()
    api.fetchOnlinePreferenceTemplates.mockResolvedValue({ data: [] })
    await templates.load()
    api.createOnlinePreferenceTemplate.mockResolvedValue({
      data: { id: 20, name: "新模板", config: { hiddenKeys: ["id"] } },
    })
    const created = await templates.create({
      name: "新模板",
      hiddenKeys: ["id"],
    })
    expect(created.id).toBe("20")

    api.updateOnlinePreferenceTemplate.mockResolvedValue({
      data: { id: 20, name: "新名称", config: { hiddenKeys: [] } },
    })
    await templates.update({ ...created, name: "新名称", hiddenKeys: [] })
    expect(api.updateOnlinePreferenceTemplate).toHaveBeenCalledWith("20", {
      name: "新名称",
      config: { hiddenKeys: [] },
    })

    api.deleteOnlinePreferenceTemplate.mockResolvedValue({})
    await templates.remove(templates.templates.value[0])
    expect(api.deleteOnlinePreferenceTemplate).toHaveBeenCalledWith("20")
    expect(templates.templates.value).toEqual([])
  })
})
