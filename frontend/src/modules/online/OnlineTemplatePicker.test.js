// @vitest-environment jsdom

import { mount } from "@vue/test-utils"
import { describe, expect, it } from "vitest"

import OnlineTemplatePicker from "./OnlineTemplatePicker.vue"

describe("OnlineTemplatePicker", () => {
  it("selects templates through a native control and emits management actions", async () => {
    const template = { id: "daily", name: "日常视图" }
    const wrapper = mount(OnlineTemplatePicker, {
      props: {
        modelValue: "default",
        defaultLabel: "默认模板",
        templates: [template],
        note: "个人模板：日常视图",
        canCreate: true,
        canDelete: true,
      },
    })

    const select = wrapper.get("select")
    expect(select.findAll("option").map((option) => option.text())).toEqual([
      "默认模板",
      "日常视图",
    ])

    await select.setValue("daily")
    expect(wrapper.emitted("update:modelValue")).toEqual([["daily"]])
    expect(wrapper.emitted("change")).toEqual([["daily"]])

    await wrapper.get(".online-template-picker__create").trigger("click")
    expect(wrapper.emitted("create")).toHaveLength(1)

    await wrapper.setProps({ modelValue: "daily" })
    await wrapper.get(".online-template-picker__delete").trigger("click")
    expect(wrapper.emitted("delete")).toEqual([[template]])
  })
})
