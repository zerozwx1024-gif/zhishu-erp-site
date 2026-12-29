import { describe, expect, it } from 'vitest'

import {
  buildSystemNavigation,
  SYSTEM_AI_LISTING_GENERATE_PATH,
  SYSTEM_AI_LISTING_REVIEW_PATH,
} from './system.navigation'
import systemRoutes from './system.routes'

describe('system AI configuration navigation', () => {
  it('groups the two listing pages under AI configuration', () => {
    const navigation = buildSystemNavigation(
      (permission) => permission === 'prompt.manage',
    )

    expect(navigation).toEqual([
      expect.objectContaining({ key: 'dashboard', label: '环境概览' }),
      expect.objectContaining({
        key: 'ai-config',
        label: 'AI 配置',
        children: [
          expect.objectContaining({
            label: '生成 Listing',
            path: SYSTEM_AI_LISTING_GENERATE_PATH,
          }),
          expect.objectContaining({
            label: '审核 Listing',
            path: SYSTEM_AI_LISTING_REVIEW_PATH,
          }),
        ],
      }),
    ])
  })

  it('hides the AI configuration group without permission', () => {
    const navigation = buildSystemNavigation(() => false)

    expect(navigation.map((item) => item.key)).toEqual(['dashboard'])
  })

  it('registers distinct named routes for generating and reviewing listings', () => {
    const generateRoute = systemRoutes.find(
      (route) => route.path === SYSTEM_AI_LISTING_GENERATE_PATH,
    )
    const reviewRoute = systemRoutes.find(
      (route) => route.path === SYSTEM_AI_LISTING_REVIEW_PATH,
    )

    expect(generateRoute).toMatchObject({
      name: 'system-ai-config-generate-listing',
      meta: { title: '生成 Listing' },
    })
    expect(reviewRoute).toMatchObject({
      name: 'system-ai-config-review-listing',
      meta: { title: '审核 Listing' },
    })
  })

  it('redirects the old prompt route to listing generation', () => {
    expect(
      systemRoutes.find((route) => route.path === '/system/ai-prompt'),
    ).toEqual({
      path: '/system/ai-prompt',
      redirect: SYSTEM_AI_LISTING_GENERATE_PATH,
    })
  })
})
