import { describe, expect, it } from 'vitest'

import { normalizeOnlineStatus, onlineStatusMeta } from './online.status'

describe('online status display', () => {
  it('shows raw backend states', () => {
    expect(onlineStatusMeta('success')).toEqual({
      label: 'success',
      type: 'success',
    })
    expect(onlineStatusMeta('failed')).toEqual({
      label: 'failed',
      type: 'danger',
    })
    expect(onlineStatusMeta('idle')).toEqual({
      label: 'idle',
      type: 'info',
    })
  })

  it('uses idle for missing states', () => {
    expect(normalizeOnlineStatus(null)).toBe('idle')
    expect(normalizeOnlineStatus('')).toBe('idle')
    expect(normalizeOnlineStatus('null')).toBe('idle')
  })

  it('preserves in-progress and partial states', () => {
    expect(onlineStatusMeta('pending').label).toBe('pending')
    expect(onlineStatusMeta('running').type).toBe('warning')
    expect(onlineStatusMeta('partial').label).toBe('partial')
  })
})
