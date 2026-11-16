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

export function buildFacetedFilterOptions(
  rows,
  filters,
  keys,
  { searchType = 'msku', searchText = '' } = {},
) {
  const source = Array.isArray(rows) ? rows : []
  const activeFilters = Object.entries(filters || {}).filter(
    ([key, value]) => keys.includes(key) && String(value || '').trim(),
  )
  const normalizedSearch = String(searchText || '').trim().toLocaleLowerCase()
  const searchKey = SEARCH_FACET_KEYS[searchType]

  return Object.fromEntries(
    keys.map((key) => {
      const otherFilters = activeFilters.filter(([filterKey]) => filterKey !== key)
      const values = new Set()
      for (const row of source) {
        if (
          otherFilters.some(
            ([filterKey, value]) =>
              String(row?.[filterKey] ?? '') !== String(value),
          )
        ) {
          continue
        }
        if (
          normalizedSearch &&
          searchKey &&
          !String(row?.[searchKey] ?? '')
            .toLocaleLowerCase()
            .includes(normalizedSearch)
        ) {
          continue
        }
        const value = String(row?.[key] ?? '').trim()
        if (value) values.add(value)
      }
      return [key, Array.from(values).sort(collator.compare)]
    }),
  )
}
