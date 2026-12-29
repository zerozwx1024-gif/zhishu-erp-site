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

  it('keeps proxy configuration hidden even with its permission', () => {
    const navigation = buildSystemNavigation(
      (permission) => permission === 'proxy.manage',
    )

    expect(navigation).toEqual([
      expect.objectContaining({ key: 'dashboard' }),
    ])
  })

  it('does not register the retained proxy configuration route', () => {
    expect(
      systemRoutes.some((route) => route.path === '/system/proxy-config'),
    ).toBe(false)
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
      props: { configScope: 'generate' },
      meta: { title: '生成 Listing' },
    })
    expect(reviewRoute).toMatchObject({
      name: 'system-ai-config-review-listing',
      props: { configScope: 'review' },
      meta: { title: '审核 Listing' },
    })
  })

  it('does not register the removed prompt route', () => {
    expect(systemRoutes.some((route) => route.path === '/system/ai-prompt')).toBe(false)
  })
})
