import { describe, expect, it } from 'vitest'

import {
  normalizeAmazonImportItem,
  normalizeAmazonImportRecord,
} from './import-record'

describe('normalizeAmazonImportRecord', () => {
  it('maps import batch statistics for the record table', () => {
    expect(
      normalizeAmazonImportRecord({
        id: 12,
        batch_no: 'IMP20261116143000ABCD',
        file_name: 'amazon-products.xlsm',
        created_at: '2026-11-16T14:30:00.123456',
        total_rows: 120,
        success_rows: 116,
        failed_rows: 4,
        created_rows: 100,
        updated_rows: 16,
        operator_name: '张三',
      }),
    ).toEqual({
      id: 12,
      batchNo: 'IMP20261116143000ABCD',
      fileName: 'amazon-products.xlsm',
      importedAt: '2026-11-16 14:30:00',
      totalCount: 120,
      importableCount: 116,
      failedCount: 4,
      createdCount: 100,
      updatedCount: 16,
      operator: '张三',
    })
  })

  it('uses zero and empty fallbacks for incomplete batches', () => {
    expect(normalizeAmazonImportRecord({ total_rows: null })).toMatchObject({
      batchNo: '',
      fileName: '',
      importedAt: '',
      totalCount: 0,
      importableCount: 0,
      failedCount: 0,
      operator: '',
    })
  })
})

describe('normalizeAmazonImportItem', () => {
  it('maps imported row details and results', () => {
    expect(
      normalizeAmazonImportItem({
        id: 9,
        row_number: 8,
        outcome: 'failed',
        msku: 'SKU-8',
        store: 'store-a',
        data: { MSKU: 'SKU-8', 店铺: 'store-a', 品牌: 'Arabest' },
        errors: [
          {
            column: 'K',
            field: '品牌',
            message: '品牌：品牌不能为空',
          },
          {
            column: 'M',
            field: '售价',
            message: '售价：必须填写数字',
          },
        ],
      }),
    ).toMatchObject({
      id: 9,
      rowNumber: 8,
      outcome: 'failed',
      outcomeLabel: '失败',
      outcomeType: 'danger',
      msku: 'SKU-8',
      store: 'store-a',
      data: { 品牌: 'Arabest' },
      errorColumns: 'K；M',
      errorFields: '品牌；售价',
      errorMessages: '品牌不能为空；必须填写数字',
      errorDetails: [
        'K列（品牌）：品牌不能为空',
        'M列（售价）：必须填写数字',
      ],
      errorDetail:
        'K列（品牌）：品牌不能为空；M列（售价）：必须填写数字',
    })
  })
})
