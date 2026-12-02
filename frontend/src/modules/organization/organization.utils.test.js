import { describe, expect, it } from 'vitest'

import {
  buildTree,
  flattenTree,
  formatDateTime,
  statusTagType,
  withoutSubtree,
} from './organization.utils'

const rows = [
  { id: 1, name: '总部', parent: null },
  { id: 2, name: '华东', parent: 1 },
  { id: 3, name: '上海', parent: 2 },
  { id: 4, name: '华南', parent: 1 },
]

describe('organization tree utilities', () => {
  it('builds nested trees and flattens every row', () => {
    const tree = buildTree(rows)
    expect(tree).toHaveLength(1)
    expect(tree[0].children[0].children[0].name).toBe('上海')
    expect(flattenTree(tree).map((row) => row.id)).toEqual([1, 2, 3, 4])
  })

  it('removes the selected subtree from parent options', () => {
    const tree = withoutSubtree(buildTree(rows), 2)
    expect(flattenTree(tree).map((row) => row.id)).toEqual([1, 4])
  })

  it('formats invalid dates without throwing', () => {
    expect(formatDateTime('')).toBe('-')
    expect(formatDateTime('not-a-date')).toBe('not-a-date')
  })

  it('maps account statuses to supported tags', () => {
    expect(statusTagType('active')).toBe('success')
    expect(statusTagType('locked')).toBe('warning')
    expect(statusTagType('disabled')).toBe('info')
  })
})
