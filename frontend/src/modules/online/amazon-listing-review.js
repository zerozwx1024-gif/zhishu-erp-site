export const LISTING_REVIEW_PENDING_STATUSES = new Set([
  "pending",
  "running",
])

const SAFE_REVIEW_PATTERN = /\[无明显\]|暂无风险内容|未发现风险|无风险/
const RISK_REVIEW_PATTERN = /\[(?:高|中|低)?风险\]|\[违禁词\]|\[违规/

export function listingReviewCandidate(candidate, review) {
  const results = Array.isArray(review?.candidates)
    ? review.candidates
    : []
  const candidateIndex = Number(candidate?.index || 0)
  return (
    results.find((item) => Number(item?.index) === candidateIndex) || null
  )
}

export function listingReviewTextHasNoRisk(text) {
  const value = String(text || "").trim()
  return (
    SAFE_REVIEW_PATTERN.test(value) &&
    !RISK_REVIEW_PATTERN.test(value)
  )
}

export function listingReviewCandidateState(status, candidate, review) {
  const result = listingReviewCandidate(candidate, review)
  if (result?.status === "success" && String(result.text || "").trim()) {
    const text = String(result.text).trim()
    return {
      state: listingReviewTextHasNoRisk(text) ? "safe" : "result",
      text,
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

export function listingCharacterTagPasses(validation, limits) {
  const titleMin = Number(limits?.title_min_chars || 0)
  const titleMax = Number(limits?.title_max_chars || Number.MAX_SAFE_INTEGER)
  const bulletMin = Number(limits?.bullet_total_min_chars || 0)
  const bulletMax = Number(
    limits?.bullet_total_max_chars || Number.MAX_SAFE_INTEGER,
  )
  const stMin = Number(limits?.st_total_min_chars || 0)
  const stMax = Number(limits?.st_total_max_chars || Number.MAX_SAFE_INTEGER)
  const titleLength = Number(validation?.title?.length || 0)
  const bulletLength = Number(validation?.bullets?.totalCharacters || 0)
  const stLength = Number(validation?.keywords?.totalCharacters || 0)
  return {
    title: titleLength >= titleMin && titleLength <= titleMax,
    bullets: bulletLength >= bulletMin && bulletLength <= bulletMax,
    keywords: stLength >= stMin && stLength <= stMax,
  }
}
