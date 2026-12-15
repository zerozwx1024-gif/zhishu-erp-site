// @vitest-environment jsdom
import { createPinia, setActivePinia } from "pinia"
import { beforeEach, describe, expect, it } from "vitest"

import { HOME_TAB, useTabsStore } from "./tabs.store"

describe("app tabs for grouped online views", () => {
  beforeEach(() => {
    setActivePinia(createPinia())
  })

  it("reuses one tab while switching views inside a section", () => {
    const tabs = useTabsStore()

    tabs.addTab({
      path: "/online/amazon-automation/rpa-summary",
      title: "ignored",
    })
    tabs.addTab({
      path: "/online/amazon-automation/upload-store",
      title: "ignored",
    })

    expect(tabs.tabs).toHaveLength(2)
    expect(tabs.tabs[0]).toEqual(HOME_TAB)
    expect(tabs.tabs[1]).toMatchObject({
      path: "/online/amazon-automation/upload-store",
      title: "全自动化 · 运营工作台",
      groupKey: "online:amazon-automation:operations",
    })
  })

  it("creates a separate tab for a different online section", () => {
    const tabs = useTabsStore()

    tabs.addTab({
      path: "/online/amazon-automation/rpa-summary",
      title: "",
    })
    tabs.addTab({
      path: "/online/amazon-automation/temp-sheet",
      title: "",
    })
    tabs.addTab({
      path: "/online/amazon-automation/rpa-charts",
      title: "",
    })

    expect(tabs.tabs.map((tab) => tab.title)).toEqual([
      "首页",
      "全自动化 · 运营工作台",
      "全自动化 · AI 生成",
      "全自动化 · 数据看板",
    ])
  })
})
