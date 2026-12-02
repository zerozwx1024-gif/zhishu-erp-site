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
  const indexes = candidates.map((candidate) => Number(candidate.index))
  const fallback = validCandidateIndex(candidates, fallbackIndex)
  const first = fallback ?? indexes[0] ?? 1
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
    first
  const bulletsIndex =
    validCandidateIndex(candidates, sources.bullets) ??
    validCandidateIndex(candidates, findMatchingSource("bullets")) ??
    titleIndex
  const keywordsIndex =
    validCandidateIndex(candidates, sources.keywords) ??
    validCandidateIndex(candidates, findMatchingSource("keywords")) ??
    titleIndex

  return { titleIndex, bulletsIndex, keywordsIndex }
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

export function listingMixSelectionLabel(selection = {}) {
  return [
    `标题第 ${selection.titleIndex || "-"} 份`,
    `五点第 ${selection.bulletsIndex || "-"} 份`,
    `ST 词第 ${selection.keywordsIndex || "-"} 份`,
  ].join(" · ")
}
