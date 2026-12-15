import { describe, expect, it } from "vitest"

import {
  RPA_EDIT_SECTIONS,
  rpaEditSectionKey,
  rpaIsArchivedEditColumn,
} from "./rpa-product-edit-layout"

describe("rpa product edit layout", () => {
  it("keeps the merged sections in business order", () => {
    expect(RPA_EDIT_SECTIONS.map((section) => section.key)).toEqual([
      "required-basic",
      "flows",
      "optional-basic",
      "setup",
      "attributes",
      "samples",
      "listing",
      "images",
      "feedback",
      "business",
    ])
  })

  it("maps every configured legacy group to a section", () => {
    for (const section of RPA_EDIT_SECTIONS) {
      for (const group of section.groups) {
        expect(rpaEditSectionKey({ group })).toBe(section.key)
      }
    }
  })

  it("only archives fields that are currently not needed", () => {
    expect(
      rpaIsArchivedEditColumn({
        requirement: { kind: "dynamic-disabled" },
      }),
    ).toBe(true)
    expect(
      rpaIsArchivedEditColumn({
        requirement: { kind: "fixed-disabled" },
      }),
    ).toBe(false)
    expect(
      rpaIsArchivedEditColumn({
        requirement: { kind: "worker-generated" },
      }),
    ).toBe(false)
    expect(
      rpaIsArchivedEditColumn({
        requirement: { kind: "dynamic-required" },
      }),
    ).toBe(false)
  })
})
