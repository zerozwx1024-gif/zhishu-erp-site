import { describe, expect, it } from 'vitest'

import {
  DEFAULT_LISTING_VALIDATION_CONFIG,
  findBannedMatches,
  parseKeywordText,
  validateListingCandidate,
} from './listing-validation'

const validConfig = {
  ...DEFAULT_LISTING_VALIDATION_CONFIG,
  banned_words: ['Power Bank'],
  banned_brands: ['Apple'],
}

describe('listing validation', () => {
  it('flags title length and banned words by section', () => {
    const result = validateListingCandidate(
      {
        title: 'Power Bank for Apple travel use',
        bullets: ['Ok'],
        keywords: ['power bank'],
      },
      validConfig,
    )

    expect(result.valid).toBe(false)
    expect(result.title.issues.map((issue) => issue.message)).toEqual(
      expect.arrayContaining([
        expect.stringContaining('要求 170–200'),
        '标题命中违禁词：Power Bank',
        '标题命中违禁品牌：Apple',
      ]),
    )
  })

  it('checks combined bullet and ST character ranges', () => {
    const result = validateListingCandidate(
      {
        title: 'A'.repeat(180),
        bullets: [
          'B'.repeat(100),
          'B'.repeat(100),
          'B'.repeat(100),
          'B'.repeat(100),
          'B'.repeat(100),
        ],
        keywords: ['K'.repeat(260), 'K'.repeat(260)],
      },
      validConfig,
    )

    expect(result.bullets.issues).toEqual(
      expect.arrayContaining([
        expect.objectContaining({ kind: 'total-length' }),
      ]),
    )
    expect(result.keywords.issues).toEqual(
      expect.arrayContaining([
        expect.objectContaining({ kind: 'total-length' }),
      ]),
    )
  })

  it('matches whole banned phrases without matching substrings', () => {
    expect(findBannedMatches('Pineapple slicer', ['Apple'])).toEqual([])
    expect(findBannedMatches('Apple-compatible cable', ['Apple'])).toEqual([
      'Apple',
    ])
  })

  it('parses newline and comma keyword input', () => {
    expect(parseKeywordText('one two\nthree four, five six')).toEqual([
      'one two',
      'three four',
      'five six',
    ])
  })

  it('keeps manual adjustment warnings from a fallback generation', () => {
    const result = validateListingCandidate(
      {
        title: 'A'.repeat(180),
        bullets: Array.from({ length: 5 }, () => 'B'.repeat(200)),
        keywords: ['K'.repeat(130), 'M'.repeat(130)],
        needs_manual_adjustment: true,
        generation_issues: [
          {
            section: '关键词生成',
            kind: 'generation-validation',
            message: '关键词生成：关键词重复：pen holder',
          },
        ],
      },
      validConfig,
    )

    expect(result.valid).toBe(false)
    expect(result.issues[0].message).toContain('关键词重复')
  })
})
