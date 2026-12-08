import { describe, expect, it } from 'vitest'

import {
  buildRestockCondition,
  canRestockRetest,
  hasRestockAsin,
  normalizeRestockAsin,
  restockLinkStatusText,
  restockResultFilterCode,
  restockResultMeta,
  restockRetestBlockedReason,
} from './restock-test'

const NOW = new Date('2026-11-05T12:00:00+08:00').getTime()

describe('restock table display values', () => {
  it('translates test results to Chinese', () => {
    expect(restockResultMeta('success').label).toBe('成功')
    expect(restockResultMeta('failed').label).toBe('失败')
    expect(restockResultMeta('idle').label).toBe('-')
    expect(restockResultFilterCode('成功')).toBe('success')
    expect(restockResultFilterCode('失败')).toBe('failed')
  })

  it('keeps link status as plain text and treats idle as empty', () => {
    expect(restockLinkStatusText('已禁止显示搜索结果')).toBe(
      '已禁止显示搜索结果',
    )
    expect(restockLinkStatusText('idle')).toBe('')
  })

  it('rejects placeholder and malformed ASIN values', () => {
    expect(hasRestockAsin('-')).toBe(false)
    expect(hasRestockAsin('缺少的信息')).toBe(false)
    expect(hasRestockAsin('B012345678')).toBe(true)
    expect(normalizeRestockAsin('b012345678')).toBe('B012345678')
  })
})

describe('restock test condition', () => {
  it('marks a row as tested when it already has a result', () => {
    const condition = buildRestockCondition(
      {
        has_listing_data: true,
        restock_test_result: 'failed',
        upload_result: '已上传',
        upload_time: '2026-11-05 08:00:00',
      },
      NOW,
    )
    expect(condition.label).toBe('已经进行测试')
    expect(condition.type).toBe('primary')
  })

  it('does not treat the default idle result as tested', () => {
    const condition = buildRestockCondition(
      {
        has_listing_data: true,
        restock_test_result: 'idle',
        upload_result: '已上传',
        upload_time: '2026-11-05 08:00:00',
      },
      NOW,
    )
    expect(condition.label).toBe('可以测试')
  })

  it('requires listing data first', () => {
    const condition = buildRestockCondition(
      {
        has_listing_data: false,
        upload_result: '已上传',
        upload_time: '2026-11-05 08:00:00',
      },
      NOW,
    )
    expect(condition.label).toBe('没有listing数据')
  })

  it('waits for upload completion', () => {
    expect(
      buildRestockCondition(
        {
          has_listing_data: true,
          upload_result: '未上传',
          upload_time: null,
        },
        NOW,
      ).label,
    ).toBe('等待上传亚马逊后台')
  })

  it('requires a complete upload time', () => {
    expect(
      buildRestockCondition(
        {
          has_listing_data: true,
          upload_result: '已上传',
          upload_time: '',
        },
        NOW,
      ).label,
    ).toBe('缺少上传时间')
  })

  it('waits until three hours have elapsed', () => {
    const condition = buildRestockCondition(
      {
        has_listing_data: true,
        upload_result: '已上传',
        upload_time: '2026-11-05 10:30:00',
      },
      NOW,
    )
    expect(condition.label).toBe('距离上传时间未满3小时')
    expect(condition.detail).toContain('1 小时 30 分钟')
  })

  it('allows testing after three hours', () => {
    expect(
      buildRestockCondition(
        {
          has_listing_data: true,
          upload_result: '已上传',
          upload_time: '2026-11-05 08:30:00',
        },
        NOW,
      ).label,
    ).toBe('可以测试')
  })
})

describe('restock retest eligibility', () => {
  it('allows a failed test with a normal link', () => {
    expect(
      canRestockRetest({
        restock_test_result: 'failed',
        restock_test_link_status: 'success',
      }),
    ).toBe(true)
  })

  it('blocks rows that have not been tested', () => {
    expect(
      restockRetestBlockedReason({
        restock_test_result: 'idle',
        restock_test_link_status: 'idle',
      }),
    ).toContain('已经进行测试')
  })

  it('blocks successful tests', () => {
    expect(
      restockRetestBlockedReason({
        restock_test_result: 'success',
        restock_test_link_status: 'success',
      }),
    ).toContain('成功')
  })

  it('blocks forbidden search-result link states', () => {
    expect(
      restockRetestBlockedReason({
        restock_test_result: 'failed',
        restock_test_link_status: '已禁止显示搜索结果',
      }),
    ).toContain('已禁止显示搜索结果')
  })
})
