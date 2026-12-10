import { describe, expect, it } from 'vitest'
import { ref } from 'vue'

import {
  ORGANIZATION_PAGE_SIZE,
  ORGANIZATION_PAGE_SIZES,
  useClientPagination,
} from './organization.pagination'

describe('useClientPagination', () => {
  it('matches the online table pagination options', () => {
    expect(ORGANIZATION_PAGE_SIZE).toBe(100)
    expect(ORGANIZATION_PAGE_SIZES).toEqual([100, 200, 500, 1000])
  })

  it('returns the requested slice and total count', () => {
    const source = ref(Array.from({ length: 45 }, (_, index) => index + 1))
    const pagination = useClientPagination(source, 20)

    expect(pagination.total.value).toBe(45)
    expect(pagination.pageCount.value).toBe(3)
    expect(pagination.pagedRows.value).toHaveLength(20)
    pagination.currentPage.value = 3
    expect(pagination.pagedRows.value).toEqual([41, 42, 43, 44, 45])
  })
})
