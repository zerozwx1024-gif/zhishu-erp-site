export const LISTING_REVIEW_PENDING_STATUSES = new Set([
  "pending",
  "running",
])

export function listingReviewCandidate(candidate, review) {
  const results = Array.isArray(review?.candidates)
    ? review.candidates
    : []
  const candidateIndex = Number(candidate?.index || 0)
  return (
    results.find((item) => Number(item?.index) === candidateIndex) || null
  )
}

export function listingReviewCandidateState(status, candidate, review) {
  const result = listingReviewCandidate(candidate, review)
  if (result?.status === "success" && String(result.text || "").trim()) {
    return {
      state: "result",
      text: String(result.text).trim(),
      title: "审核 Listing 结果",
    }
  }
  if (LISTING_REVIEW_PENDING_STATUSES.has(String(status || ""))) {
    return {
      state: "loading",
      text: "正在对当前候选执行 Listing 风险审核，完成后会自动显示结果。",
      title: "审核 Listing 中",
    }
  }
  if (status === "failed") {
    return {
      state: "error",
      text: "审核任务暂时失败，系统会自动重试；若持续失败请检查审核模型配置。",
      title: "审核暂未完成",
    }
  }
  return {
    state: "idle",
    text: "当前候选还没有审核任务；重新生成 Listing 后会自动创建一次审核。",
    title: "尚未审核",
  }
}
