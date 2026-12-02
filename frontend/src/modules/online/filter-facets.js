const SEARCH_FACET_KEYS = {
  msku: 'msku',
  chinese_keyword: 'chineseKeyword',
  english_keyword: 'englishKeyword',
  category_node: 'categoryNode',
}

const collator = new Intl.Collator('zh-CN', {
  numeric: true,
  sensitivity: 'base',
})

const rowValueCache = new WeakMap()

function facetValue(row, key) {
  let values = rowValueCache.get(row)
  if (!values) {
    values = new Map()
    rowValueCache.set(row, values)
  }
  if (!values.has(key)) {
    values.set(key, String(row?.[key] ?? '').trim())
  }
  return values.get(key)
}

export function buildFacetedFilterOptions(
  rows,
  filters,
  keys,
  { searchType = 'msku', searchText = '' } = {},
) {
  const source = Array.isArray(rows) ? rows : []
  const activeFilters = Object.entries(filters || {})
    .filter(([key, value]) => keys.includes(key) && String(value || '').trim())
    .map(([key, value]) => [key, String(value).trim()])
  const normalizedSearch = String(searchText || '').trim().toLocaleLowerCase()
  const searchKey = SEARCH_FACET_KEYS[searchType]
  const valuesByKey = Object.fromEntries(keys.map((key) => [key, new Set()]))

  for (const row of source) {
    if (
      normalizedSearch &&
      searchKey &&
      !facetValue(row, searchKey).toLocaleLowerCase().includes(normalizedSearch)
    ) {
      continue
    }

    let mismatchedKey = ''
    let mismatchCount = 0
    for (const [filterKey, filterValue] of activeFilters) {
      if (facetValue(row, filterKey) !== filterValue) {
        mismatchedKey = filterKey
        mismatchCount += 1
        if (mismatchCount > 1) break
      }
    }
    if (mismatchCount > 1) continue

    for (const key of keys) {
      if (mismatchedKey && mismatchedKey !== key) continue
      const value = facetValue(row, key)
      if (value) valuesByKey[key].add(value)
    }
  }

  return Object.fromEntries(
    keys.map((key) => [
      key,
      Array.from(valuesByKey[key]).sort(collator.compare),
    ]),
  )
}
