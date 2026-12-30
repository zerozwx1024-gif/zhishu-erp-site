function text(value) {
  return value === null || value === undefined
    ? ""
    : String(value).trim()
}

function normalizedList(value) {
  return Array.isArray(value)
    ? value.map(text).filter(Boolean)
    : []
}

function sameList(left, right) {
  const leftValues = normalizedList(left)
  const rightValues = normalizedList(right)
  return (
    leftValues.length === rightValues.length &&
    leftValues.every((value, index) => value === rightValues[index])
  )
}

function candidateByIndex(candidates, index) {
  return candidates.find(
    (candidate) => Number(candidate?.index) === Number(index),
  )
}

function validCandidateIndex(candidates, value) {
  const index = Number(value)
  return candidates.some((candidate) => Number(candidate.index) === index)
    ? index
    : null
}

export function createListingMixSelection(
  candidates = [],
  selected = null,
  fallbackIndex = null,
) {
  const fallback = validCandidateIndex(candidates, fallbackIndex)
  const sources =
    selected?.component_sources &&
    typeof selected.component_sources === "object"
      ? selected.component_sources
      : {}

  const findMatchingSource = (field) => {
    if (field === "title") {
      const title = text(selected?.title)
      return candidates.find((candidate) => text(candidate.title) === title)
        ?.index
    }
    const values =
      field === "bullets" ? selected?.bullets : selected?.keywords
    return candidates.find((candidate) =>
      sameList(
        field === "bullets" ? candidate.bullets : candidate.keywords,
        values,
      ),
    )?.index
  }

  const titleIndex =
    validCandidateIndex(candidates, sources.title) ??
    validCandidateIndex(candidates, findMatchingSource("title")) ??
    fallback
  const bulletsIndex =
    validCandidateIndex(candidates, sources.bullets) ??
    validCandidateIndex(candidates, findMatchingSource("bullets")) ??
    fallback
  const keywordsIndex =
    validCandidateIndex(candidates, sources.keywords) ??
    validCandidateIndex(candidates, findMatchingSource("keywords")) ??
    fallback

  return { titleIndex, bulletsIndex, keywordsIndex }
}

export function applySelectedListingToCandidates(
  candidates = [],
  selected = null,
  fallbackIndex = null,
) {
  if (!Array.isArray(candidates)) return []
  const sourceCandidates = candidates
    .filter((candidate) => candidate && typeof candidate === "object")
    .map((candidate) => ({
      ...candidate,
      bullets: Array.isArray(candidate.bullets)
        ? [...candidate.bullets]
        : candidate.bullets,
      keywords: Array.isArray(candidate.keywords)
        ? [...candidate.keywords]
        : candidate.keywords,
    }))
  if (!selected || typeof selected !== "object") return sourceCandidates

  const selection = createListingMixSelection(
    sourceCandidates,
    selected,
    fallbackIndex,
  )
  const title = text(selected.title)
  const bullets = normalizedList(selected.bullets).slice(0, 5)
  const keywords = normalizedList(selected.keywords).slice(0, 100)

  if (title) {
    const candidate = candidateByIndex(sourceCandidates, selection.titleIndex)
    if (candidate) candidate.title = title
  }
  if (bullets.length) {
    const candidate = candidateByIndex(sourceCandidates, selection.bulletsIndex)
    if (candidate) candidate.bullets = bullets
  }
  if (keywords.length) {
    const candidate = candidateByIndex(sourceCandidates, selection.keywordsIndex)
    if (candidate) candidate.keywords = keywords
  }
  return sourceCandidates
}

export function composeListingMix(candidates = [], selection = {}) {
  const titleCandidate = candidateByIndex(candidates, selection.titleIndex)
  const bulletsCandidate = candidateByIndex(candidates, selection.bulletsIndex)
  const keywordsCandidate = candidateByIndex(candidates, selection.keywordsIndex)
  return {
    title: text(titleCandidate?.title),
    bullets: normalizedList(bulletsCandidate?.bullets),
    keywords: normalizedList(keywordsCandidate?.keywords),
    component_sources: {
      title: Number(titleCandidate?.index || 0),
      bullets: Number(bulletsCandidate?.index || 0),
      keywords: Number(keywordsCandidate?.index || 0),
    },
  }
}

export function formatListingMixText(selection = {}) {
  const title = text(selection.title)
  const bullets = normalizedList(selection.bullets).slice(0, 5)
  const keywords = normalizedList(selection.keywords).slice(0, 100)
  return [title, bullets.join("\n"), keywords.join("\n")]
    .filter(Boolean)
    .join("\n\n")
}

export function listingMixSelectionLabel(selection = {}) {
  return [
    `标题第 ${selection.titleIndex || "-"} 份`,
    `五点第 ${selection.bulletsIndex || "-"} 份`,
    `ST 词第 ${selection.keywordsIndex || "-"} 份`,
  ].join(" · ")
}

export function missingListingSelection(selection = {}) {
  return [
    ["titleIndex", "标题"],
    ["bulletsIndex", "五点"],
    ["keywordsIndex", "ST 词"],
  ]
    .filter(([key]) => !Number.isInteger(Number(selection[key])) || Number(selection[key]) <= 0)
    .map(([, label]) => label)
}
