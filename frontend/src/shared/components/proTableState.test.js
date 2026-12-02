// @vitest-environment jsdom

import { beforeEach, describe, expect, it } from 'vitest'

import {
  clearVisibleFields,
  collectLeafColumns,
  defaultVisibleFields,
  readVisibleFields,
  writeVisibleFields,
} from './proTableState'

const columns = [
  { field: 'name', title: '名称' },
  {
    title: '分组',
    children: [
      { field: 'status', title: '状态' },
      { field: 'internal', title: '内部字段', visible: false },
    ],
  },
]

describe('pro table column state', () => {
  beforeEach(() => {
    clearVisibleFields('test')
  })

  it('collects nested fields using the default visibility', () => {
    expect(collectLeafColumns(columns).map((column) => column.field)).toEqual([
      'name',
      'status',
      'internal',
    ])
    expect(defaultVisibleFields(columns)).toEqual(['name', 'status'])
  })

  it('ignores unknown and empty persisted fields', () => {
    writeVisibleFields('test', ['status', 'removed'])
    expect(readVisibleFields('test', columns)).toEqual(['status'])

    writeVisibleFields('test', [])
    expect(readVisibleFields('test', columns)).toEqual(['name', 'status'])
  })
})
