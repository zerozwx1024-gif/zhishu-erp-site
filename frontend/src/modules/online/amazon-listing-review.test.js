import { describe, expect, it } from "vitest"

import {
  listingCharacterTagPasses,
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

  it("marks a no-risk audit result as safe", () => {
    const safeReview = {
      candidates: [
        {
          index: 1,
          status: "success",
          text: "[无明显]｜该商品信息暂无风险内容",
        },
        {
          index: 2,
          status: "success",
          text: "[无明显]｜暂无风险内容\n[高风险]｜仍需检查",
        },
      ],
    }

    expect(
      listingReviewCandidateState("success", { index: 1 }, safeReview).state,
    ).toBe("safe")
    expect(
      listingReviewCandidateState("success", { index: 2 }, safeReview).state,
    ).toBe("result")
  })

  it("distinguishes failed and legacy not-started reviews", () => {
    expect(
      listingReviewCandidateState("failed", { index: 1 }, null).state,
    ).toBe("error")
    expect(
      listingReviewCandidateState("", { index: 1 }, null).state,
    ).toBe("idle")
  })

  it("uses character limits for header tags instead of content notices", () => {
    const validation = {
      valid: false,
      hasErrors: false,
      title: { length: 190 },
      bullets: { totalCharacters: 1638 },
      keywords: { totalCharacters: 453 },
    }
    const limits = {
      title_min_chars: 170,
      title_max_chars: 200,
      bullet_total_min_chars: 1000,
      bullet_total_max_chars: 2000,
      st_total_min_chars: 200,
      st_total_max_chars: 500,
    }

    expect(listingCharacterTagPasses(validation, limits)).toEqual({
      title: true,
      bullets: true,
      keywords: true,
    })
    expect(
      listingCharacterTagPasses(
        {
          title: { length: 201 },
          bullets: { totalCharacters: 999 },
          keywords: { totalCharacters: 501 },
        },
        limits,
      ),
    ).toEqual({
      title: false,
      bullets: false,
      keywords: false,
    })
  })
})
