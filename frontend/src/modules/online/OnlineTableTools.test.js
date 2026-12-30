// @vitest-environment jsdom

import { shallowMount } from "@vue/test-utils"
import { describe, expect, it } from "vitest"

import OnlineTableTools from "./OnlineTableTools.vue"

describe("OnlineTableTools", () => {
  it("keeps the table tool order and labels stable", () => {
    const wrapper = shallowMount(OnlineTableTools, {
      props: {
        columns: [{ key: "msku", label: "MSKU" }],
      },
    })

    expect(
      wrapper
        .findAllComponents({ name: "ElTooltip" })
        .map((tooltip) => tooltip.attributes("content")),
    ).toEqual([
      "列显影设置",
      "列宽设置",
      "查询数据设置",
      "导出设置",
    ])
  })
})
