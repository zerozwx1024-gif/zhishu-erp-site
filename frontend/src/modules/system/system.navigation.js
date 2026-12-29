export const SYSTEM_AI_CONFIG_GROUP_KEY = 'ai-config'
export const SYSTEM_AI_LISTING_GENERATE_PATH =
  '/system/ai-config/generate-listing'
export const SYSTEM_AI_LISTING_REVIEW_PATH =
  '/system/ai-config/review-listing'

const SYSTEM_NAVIGATION = [
  {
    key: 'dashboard',
    path: '/dashboard',
    label: '环境概览',
    icon: 'data-analysis',
    permission: null,
  },
  {
    key: SYSTEM_AI_CONFIG_GROUP_KEY,
    label: 'AI 配置',
    icon: 'setting',
    permission: 'prompt.manage',
    children: [
      {
        key: 'generate-listing',
        path: SYSTEM_AI_LISTING_GENERATE_PATH,
        label: '生成 Listing',
        permission: 'prompt.manage',
      },
      {
        key: 'review-listing',
        path: SYSTEM_AI_LISTING_REVIEW_PATH,
        label: '审核 Listing',
        permission: 'prompt.manage',
      },
    ],
  },
  {
    key: 'audit',
    path: '/system/audit',
    label: '审计日志',
    icon: 'tickets',
    permission: 'audit.view',
  },
]

function isVisible(item, hasPermission) {
  return !item.permission || hasPermission(item.permission)
}

export function buildSystemNavigation(hasPermission) {
  return SYSTEM_NAVIGATION.flatMap((item) => {
    if (!item.children) {
      return isVisible(item, hasPermission) ? [{ ...item }] : []
    }
    const children = item.children.filter((child) =>
      isVisible(child, hasPermission),
    )
    return children.length ? [{ ...item, children }] : []
  })
}
