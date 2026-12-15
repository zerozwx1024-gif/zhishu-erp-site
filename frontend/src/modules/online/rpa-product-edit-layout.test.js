import { describe, expect, it } from "vitest"

import {
  RPA_EDIT_SECTIONS,
  rpaEditSectionKey,
  rpaEditSubsectionMeta,
  rpaIsArchivedEditColumn,
} from "./rpa-product-edit-layout"

describe("rpa product edit layout", () => {
  it("keeps five focused sections in a stable order", () => {
    expect(RPA_EDIT_SECTIONS.map((section) => section.key)).toEqual([
      "basic",
      "workflow",
      "store",
      "content",
      "results",
    ])
  })

  it("maps every configured legacy group to a section", () => {
    for (const section of RPA_EDIT_SECTIONS) {
      for (const group of section.groups) {
        expect(rpaEditSectionKey({ group })).toBe(section.key)
        expect(rpaEditSubsectionMeta(group).title).not.toBe("")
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
