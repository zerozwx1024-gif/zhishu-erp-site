import { describe, expect, it } from "vitest"

import {
  composeListingMix,
  createListingMixSelection,
  listingMixSelectionLabel,
  missingListingSelection,
} from "./listing-mix-selection"

const candidates = [
  {
    index: 1,
    title: "Title one",
    bullets: ["One A", "One B", "One C", "One D", "One E"],
    keywords: ["one-keyword-a", "one-keyword-b"],
  },
  {
    index: 2,
    title: "Title two",
    bullets: ["Two A", "Two B", "Two C", "Two D", "Two E"],
    keywords: ["two-keyword-a", "two-keyword-b"],
  },
]

describe("listing mix selection", () => {
  it("leaves every component unselected until the operator chooses", () => {
    expect(createListingMixSelection(candidates)).toEqual({
      titleIndex: null,
      bulletsIndex: null,
      keywordsIndex: null,
    })
  })

  it("restores explicit component sources", () => {
    expect(
      createListingMixSelection(candidates, {
        component_sources: {
          title: 1,
          bullets: 2,
          keywords: 1,
        },
      }),
    ).toEqual({
      titleIndex: 1,
      bulletsIndex: 2,
      keywordsIndex: 1,
    })
  })

  it("reports every component the operator still needs to select", () => {
    expect(missingListingSelection({})).toEqual(["标题", "五点", "ST 词"])
    expect(
      missingListingSelection({
        titleIndex: 1,
        bulletsIndex: null,
        keywordsIndex: 2,
      }),
    ).toEqual(["五点"])
    expect(
      missingListingSelection({
        titleIndex: 1,
        bulletsIndex: 2,
        keywordsIndex: 1,
      }),
    ).toEqual([])
  })

  it("restores old selections by matching their content", () => {
    expect(
      createListingMixSelection(candidates, {
        title: "Title one",
        bullets: candidates[1].bullets,
        keywords: candidates[0].keywords,
      }),
    ).toEqual({
      titleIndex: 1,
      bulletsIndex: 2,
      keywordsIndex: 1,
    })
  })

  it("combines title, bullets and ST words from different candidates", () => {
    const mixed = composeListingMix(candidates, {
      titleIndex: 1,
      bulletsIndex: 2,
      keywordsIndex: 1,
    })

    expect(mixed).toEqual({
      title: "Title one",
      bullets: candidates[1].bullets,
      keywords: candidates[0].keywords,
      component_sources: {
        title: 1,
        bullets: 2,
        keywords: 1,
      },
    })
    expect(
      listingMixSelectionLabel({
        titleIndex: 1,
        bulletsIndex: 2,
        keywordsIndex: 1,
      }),
    ).toBe("标题第 1 份 · 五点第 2 份 · ST 词第 1 份")
  })
})
