import { describe, expect, it } from 'vitest'

import {
  PRODUCT_BASE_FILTER_CONFIG,
  productBaseFilterState,
  productFilterConfig,
} from './filter-config'

describe('product filter config', () => {
  it('keeps the shared first six filters in a stable order', () => {
    expect(PRODUCT_BASE_FILTER_CONFIG.map((item) => item.key)).toEqual([
      'importDate',
      'ownerName',
      'department',
      'groupName',
      'store',
      'country',
    ])
    expect(
      productFilterConfig([{ key: 'uploadStore', label: '上传开关' }]).map(
        (item) => item.key,
      ),
    ).toEqual([
      'importDate',
      'ownerName',
      'department',
      'groupName',
      'store',
      'country',
      'uploadStore',
    ])
  })

  it('creates an empty state for every shared filter', () => {
    expect(productBaseFilterState()).toEqual({
      importDate: '',
      ownerName: '',
      department: '',
      groupName: '',
      store: '',
      country: '',
    })
  })
})
