import { describe, expect, it } from 'vitest'

import { buildFacetedFilterOptions } from './filter-facets'

const rows = [
  {
    msku: 'A-001',
    ownerName: '夏永康',
    groupName: '3.2',
    store: 'lontime',
  },
  {
    msku: 'B-001',
    ownerName: '米欣',
    groupName: '1.1',
    store: 'kulsa',
  },
]

const keys = ['ownerName', 'groupName', 'store']

describe('filter facets', () => {
  it('limits group options by the selected owner', () => {
    const options = buildFacetedFilterOptions(
      rows,
      { ownerName: '夏永康', groupName: '' },
      keys,
    )

    expect(options.groupName).toEqual(['3.2'])
    expect(new Set(options.ownerName)).toEqual(
      new Set(['夏永康', '米欣']),
    )
  })

  it('keeps all groups when no owner is selected', () => {
    const options = buildFacetedFilterOptions(rows, {}, keys)

    expect(options.groupName).toEqual(['1.1', '3.2'])
  })

  it('handles multiple active filters in one pass', () => {
    const options = buildFacetedFilterOptions(
      rows,
      { ownerName: '夏永康', store: 'lontime' },
      keys,
    )

    expect(options.ownerName).toEqual(['夏永康'])
    expect(options.groupName).toEqual(['3.2'])
    expect(options.store).toEqual(['lontime'])
  })

  it('applies search before building every facet', () => {
    const searchRows = [
      ...rows,
      {
        msku: 'B-002',
        ownerName: '夏永康',
        groupName: '2.2',
        store: 'amazon',
      },
    ]
    const options = buildFacetedFilterOptions(
      searchRows,
      { ownerName: '夏永康' },
      keys,
      { searchType: 'msku', searchText: 'B-00' },
    )

    expect(options.ownerName).toEqual(['米欣', '夏永康'])
    expect(options.groupName).toEqual(['2.2'])
    expect(options.store).toEqual(['amazon'])
  })
})
