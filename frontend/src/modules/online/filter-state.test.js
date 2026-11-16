import { describe, expect, it } from 'vitest'

import { mergeFilterState } from './filter-state'

describe('filter state', () => {
  it('updates the existing reactive filter object in place', () => {
    const target = { ownerName: '', store: 'Store A' }
    const original = target

    const result = mergeFilterState(target, {
      ownerName: 'Alice',
      importDate: '2026-11-03',
    })

    expect(result).toBe(original)
    expect(target).toEqual({
      ownerName: 'Alice',
      store: 'Store A',
      importDate: '2026-11-03',
    })
  })
})
