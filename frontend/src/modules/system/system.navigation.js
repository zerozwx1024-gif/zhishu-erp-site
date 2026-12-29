export const SYSTEM_AI_CONFIG_GROUP_KEY = 'ai-config'
export const SYSTEM_AI_LISTING_GENERATE_PATH =
  '/system/ai-config/generate-listing'
export const SYSTEM_AI_LISTING_REVIEW_PATH =
  '/system/ai-config/review-listing'
export const SYSTEM_PROXY_CONFIG_PATH = '/system/proxy-config'
export const SYSTEM_PROXY_CONFIG_ENABLED = false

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
    key: 'proxy-config',
    path: SYSTEM_PROXY_CONFIG_PATH,
    label: '代理配置',
    icon: 'connection',
    permission: 'proxy.manage',
    enabled: SYSTEM_PROXY_CONFIG_ENABLED,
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
  return (
    item.enabled !== false &&
    (!item.permission || hasPermission(item.permission))
  )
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
