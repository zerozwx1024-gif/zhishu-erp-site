import { describe, expect, it } from "vitest"

import {
  listingReviewCandidate,
  listingReviewCandidateState,
} from "./amazon-listing-review"

describe("Amazon listing review state", () => {
  const review = {
    candidates: [
      { index: 1, status: "success", text: "[高风险] 示例" },
    ],
  }

  it("finds the review result for each generated candidate", () => {
    expect(listingReviewCandidate({ index: 1 }, review)).toEqual(
      review.candidates[0],
    )
    expect(listingReviewCandidate({ index: 2 }, review)).toBeNull()
  })

  it("shows loading while the worker has not returned a result", () => {
    expect(
      listingReviewCandidateState("running", { index: 2 }, review),
    ).toMatchObject({
      state: "loading",
      title: "审核 Listing 中",
    })
    expect(
      listingReviewCandidateState("pending", { index: 1 }, null),
    ).toMatchObject({
      state: "loading",
    })
  })

  it("shows the returned audit text without requiring manual selection", () => {
    expect(
      listingReviewCandidateState("success", { index: 1 }, review),
    ).toEqual({
      state: "result",
      title: "审核 Listing 结果",
      text: "[高风险] 示例",
    })
  })

  it("distinguishes failed and legacy not-started reviews", () => {
    expect(
      listingReviewCandidateState("failed", { index: 1 }, null).state,
    ).toBe("error")
    expect(
      listingReviewCandidateState("", { index: 1 }, null).state,
    ).toBe("idle")
  })
})
