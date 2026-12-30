import { describe, expect, it } from "vitest"

import {
  listingColumnOptions,
  listingExportPresets,
} from "./amazon-listing-columns"

describe("Amazon listing export presets", () => {
  it("defines the listing result confirmation template with the required columns", () => {
    const preset = listingExportPresets.find(
      (item) => item.name === "listing结果确认",
    )
    const labelByKey = new Map(
      listingColumnOptions.map((column) => [column.key, column.label]),
    )

    expect(preset).toEqual({
      id: "listing-result-confirm",
      name: "listing结果确认",
      keys: [
        "msku",
        "owner_name",
        "store",
        "result_selection",
        "result_preview",
      ],
    })
    expect(preset.keys.map((key) => labelByKey.get(key))).toEqual([
      "MSKU",
      "归属人",
      "店铺",
      "结果选择",
      "结果预览",
    ])
  })
})
