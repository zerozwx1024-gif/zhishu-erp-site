import { beforeEach, describe, expect, it, vi } from 'vitest'

import http from '@/shared/api/http'
import { translateEnglishLines } from './google-translate'

vi.mock('@/shared/api/http', () => ({
  default: {
    post: vi.fn(),
  },
}))

describe('translateEnglishLines', () => {
  beforeEach(() => {
    vi.clearAllMocks()
  })

  it('uses the server translation endpoint and preserves blank positions', async () => {
    http.post.mockResolvedValue({
      data: { translations: ['第一条', '第二条'] },
    })

    const result = await translateEnglishLines([
      'First point',
      '',
      'Second point',
    ])

    expect(http.post).toHaveBeenCalledWith(
      '/online/translate/',
      { texts: ['First point', 'Second point'] },
      { timeout: 30000 },
    )
    expect(result).toEqual(['第一条', '', '第二条'])
  })

  it('does not call the server when every value is blank', async () => {
    const result = await translateEnglishLines(['', '   '])

    expect(result).toEqual(['', ''])
    expect(http.post).not.toHaveBeenCalled()
  })
})
