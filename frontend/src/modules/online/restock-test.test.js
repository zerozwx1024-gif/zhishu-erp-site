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

describe('restock table display values', () => {
  it('translates test results to Chinese', () => {
    expect(restockResultMeta('success').label).toBe('成功')
    expect(restockResultMeta('failed').label).toBe('失败')
    expect(restockResultMeta('assigned')).toMatchObject({
      label: '测试中',
      type: 'warning',
      hasValue: true,
    })
    expect(restockResultMeta('idle').label).toBe('-')
    expect(restockResultFilterCode('成功')).toBe('success')
    expect(restockResultFilterCode('失败')).toBe('failed')
    expect(restockResultFilterCode('测试中')).toBe('assigned')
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
    const condition = buildRestockCondition({
      restock_test_result: 'failed',
    })
    expect(condition.label).toBe('已经进行测试')
    expect(condition.type).toBe('primary')
  })

  it('shows the disabled state when the switch is off', () => {
    expect(
      buildRestockCondition({
        restock_test: '关',
        restock_test_result: 'idle',
      }).label,
    ).toBe('未开启')
  })

  it('waits for upload completion when upload and restock are both on', () => {
    expect(
      buildRestockCondition({
        ai_listing: '关',
        upload_store: '开',
        restock_test: '开',
        restock_test_result: 'idle',
        upload_result: '未上传',
      }).label,
    ).toBe('等待上传亚马逊后台')
  })

  it('allows testing when AI and upload are off and restock is on', () => {
    expect(
      buildRestockCondition({
        ai_listing: '关',
        upload_store: '关',
        restock_test: '开',
        restock_test_result: 'idle',
        import_status: '可导入',
      }).label,
    ).toBe('可以测试')
  })

  it('blocks testing when import validation has not passed', () => {
    expect(
      buildRestockCondition({
        ai_listing: '关',
        upload_store: '关',
        restock_test: '开',
        restock_test_result: 'idle',
        import_status: '需修正',
      }).label,
    ).toBe('导入校验未通过')
  })

  it('applies the three-hour wait only when upload store is on', () => {
    const now = Date.parse('2026-11-05T12:00:00+08:00')
    expect(
      buildRestockCondition(
        {
          upload_store: '开',
          restock_test: '开',
          restock_test_result: 'idle',
          upload_result: 'success',
          upload_time: '2026-11-05 10:30:00',
        },
        now,
      ).label,
    ).toBe('距离上传时间未满3小时')
    expect(
      buildRestockCondition(
        {
          upload_store: '开',
          restock_test: '开',
          restock_test_result: 'idle',
          upload_result: 'success',
          upload_time: '2026-11-05 08:30:00',
        },
        now,
      ).label,
    ).toBe('可以测试')
    expect(
      buildRestockCondition(
        {
          upload_store: '关',
          restock_test: '开',
          restock_test_result: 'idle',
        },
        now,
      ).label,
    ).toBe('可以测试')
    expect(
      buildRestockCondition(
        {
          upload_store: '开',
          restock_test: '开',
          restock_test_result: 'idle',
          upload_result: '已上传',
          upload_time: '2026-11-05 08:30:00',
        },
        now,
      ).label,
    ).toBe('可以测试')
    expect(
      buildRestockCondition(
        {
          upload_store: '开',
          restock_test: '开',
          restock_test_result: 'idle',
          upload_result: '已导入',
          upload_time: '2026-11-05 08:30:00',
        },
        now,
      ).label,
    ).toBe('等待上传亚马逊后台')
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
    ).toContain('没有可清除')
  })

  it('allows clearing successful tests for regeneration', () => {
    expect(
      canRestockRetest({
        restock_test_result: 'success',
        restock_test_link_status: 'success',
      }),
    ).toBe(true)
  })

  it('allows clearing failed results with any link state', () => {
    expect(
      canRestockRetest({
        restock_test_result: 'failed',
        restock_test_link_status: '已禁止显示搜索结果',
      }),
    ).toBe(true)
  })
})
