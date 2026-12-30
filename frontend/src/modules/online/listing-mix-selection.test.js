import { describe, expect, it } from "vitest"

import {
  applySelectedListingToCandidates,
  composeListingMix,
  createListingMixSelection,
  formatListingMixText,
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

  it("applies adjusted selected components back to their source candidates", () => {
    const selected = {
      title: "Adjusted title one",
      bullets: ["Two A", "Two B edited", "Two C", "Two D", "Two E"],
      keywords: ["short keyword one", "short keyword two"],
      component_sources: {
        title: 1,
        bullets: 2,
        keywords: 2,
      },
    }

    const hydrated = applySelectedListingToCandidates(candidates, selected, 1)

    expect(hydrated).toEqual([
      {
        ...candidates[0],
        title: "Adjusted title one",
      },
      {
        ...candidates[1],
        bullets: selected.bullets,
        keywords: selected.keywords,
      },
    ])
    expect(candidates[0].title).toBe("Title one")
    expect(candidates[1].keywords).toEqual([
      "two-keyword-a",
      "two-keyword-b",
    ])
  })

  it("uses the saved variant when an older adjusted selection has no explicit sources", () => {
    const hydrated = applySelectedListingToCandidates(
      candidates,
      {
        title: "Legacy adjusted title",
        bullets: candidates[1].bullets,
        keywords: ["legacy adjusted keyword"],
      },
      2,
    )

    expect(hydrated[0].title).toBe("Title one")
    expect(hydrated[1].title).toBe("Legacy adjusted title")
    expect(hydrated[1].bullets).toEqual(candidates[1].bullets)
    expect(hydrated[1].keywords).toEqual(["legacy adjusted keyword"])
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

  it("formats copied listing sections with blank lines and item line breaks", () => {
    expect(
      formatListingMixText({
        title: " Listing title ",
        bullets: [" bullet one ", "bullet two"],
        keywords: ["keyword one", " keyword two "],
      }),
    ).toBe(
      "Listing title\n\n" +
        "bullet one\nbullet two\n\n" +
        "keyword one\nkeyword two",
    )
  })
})
