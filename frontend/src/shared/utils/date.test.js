import { describe, expect, it } from 'vitest'

import {
  currentDateTime,
  formatDateTime,
  toZonedTime,
} from './date'

describe('date timezone helpers', () => {
  it('converts UTC timestamps to the configured enterprise timezone', () => {
    expect(
      formatDateTime('2026-12-02T16:30:45Z', undefined, 'Asia/Shanghai'),
    ).toBe('2026-12-03 00:30:45')
  })

  it('treats zone-less API values as enterprise local time', () => {
    expect(toZonedTime('2026-12-02 08:15:00', 'Asia/Shanghai')?.format())
      .toBe('2026-12-02T08:15:00+08:00')
  })

  it('formats the current enterprise time without browser-local drift', () => {
    expect(currentDateTime('YYYY-MM-DD', 'Asia/Shanghai')).toMatch(
      /^\d{4}-\d{2}-\d{2}$/,
    )
  })

  it('returns the display fallback for invalid values', () => {
    expect(formatDateTime('not-a-date')).toBe('-')
  })
})
