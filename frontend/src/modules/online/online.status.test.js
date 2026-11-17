import { describe, expect, it } from 'vitest'

import { normalizeOnlineStatus, onlineStatusMeta } from './online.status'

describe('online status display', () => {
  it('shows short Chinese labels for backend states', () => {
    expect(onlineStatusMeta('success')).toEqual({
      label: '成功',
      type: 'success',
    })
    expect(onlineStatusMeta('failed')).toEqual({
      label: '失败',
      type: 'danger',
    })
    expect(onlineStatusMeta('idle')).toEqual({
      label: '未开始',
      type: 'info',
    })
  })

  it('uses idle for missing states', () => {
    expect(normalizeOnlineStatus(null)).toBe('idle')
    expect(normalizeOnlineStatus('')).toBe('idle')
    expect(normalizeOnlineStatus('null')).toBe('idle')
  })

  it('maps in-progress and partial states to clear Chinese labels', () => {
    expect(onlineStatusMeta('pending').label).toBe('等待中')
    expect(onlineStatusMeta('running').label).toBe('进行中')
    expect(onlineStatusMeta('partial').label).toBe('部分成功')
  })
})
