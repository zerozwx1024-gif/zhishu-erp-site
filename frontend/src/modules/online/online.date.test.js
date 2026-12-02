import { describe, expect, it } from 'vitest'

import { formatDateOnly, formatDateTimeSeconds } from './online.date'

describe('formatDateOnly', () => {
  it('removes the time from ISO-like values', () => {
    expect(formatDateOnly('2026-10-31 12:34:56')).toBe('2026-10-31')
    expect(formatDateOnly('2026-10-31T12:34:56+08:00')).toBe('2026-10-31')
  })

  it('normalizes slash-separated dates', () => {
    expect(formatDateOnly('2026/1/5 08:00:00')).toBe('2026-01-05')
  })

  it('returns an empty value for empty input', () => {
    expect(formatDateOnly(null)).toBe('')
    expect(formatDateOnly('')).toBe('')
  })
})

describe('formatDateTimeSeconds', () => {
  it('keeps the date and time with seconds', () => {
    expect(formatDateTimeSeconds('2026-10-31 12:34:56')).toBe(
      '2026-10-31 12:34:56',
    )
    expect(formatDateTimeSeconds('2026-10-31T12:34:56+08:00')).toBe(
      '2026-10-31 12:34:56',
    )
  })

  it('normalizes slash-separated values and pads components', () => {
    expect(formatDateTimeSeconds('2026/1/5 8:06:7')).toBe(
      '2026-01-05 08:06:07',
    )
  })

  it('adds zero seconds when the source value has no seconds', () => {
    expect(formatDateTimeSeconds('2026-10-31 12:34')).toBe(
      '2026-10-31 12:34:00',
    )
  })

  it('returns an empty value for empty input', () => {
    expect(formatDateTimeSeconds(null)).toBe('')
    expect(formatDateTimeSeconds('')).toBe('')
  })
})
