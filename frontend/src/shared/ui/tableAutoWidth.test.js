import { describe, expect, it } from "vitest"

import { fitColumnWidths } from "./tableAutoWidth"

describe("table auto width", () => {
  it("expands flexible columns to use available width", () => {
    expect(
      fitColumnWidths([100, 200, 300], 720, { fixedIndexes: [0] }),
    ).toEqual([100, 248, 372])
  })

  it("keeps columns scrollable when the container is narrower", () => {
    expect(
      fitColumnWidths([200, 300, 400], 600, { fixedIndexes: [0] }),
    ).toEqual([200, 300, 400])
  })

  it("does not stretch when every column is fixed", () => {
    expect(
      fitColumnWidths([100, 120], 800, { fixedIndexes: [0, 1] }),
    ).toEqual([100, 120])
  })
})
