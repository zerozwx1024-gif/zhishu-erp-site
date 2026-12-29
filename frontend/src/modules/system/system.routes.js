import {
  SYSTEM_AI_CONFIG_GROUP_KEY,
  SYSTEM_AI_LISTING_GENERATE_PATH,
  SYSTEM_AI_LISTING_REVIEW_PATH,
  SYSTEM_PROXY_CONFIG_PATH,
  SYSTEM_PROXY_CONFIG_ENABLED,
} from './system.navigation'

export default [
  {
    path: SYSTEM_AI_LISTING_GENERATE_PATH,
    name: 'system-ai-config-generate-listing',
    component: () => import('./views/AiListingConfigView.vue'),
    props: {
      configScope: 'generate',
    },
    meta: {
      title: '生成 Listing',
      description: '配置 AI 模型与生成 Prompt，维护竞品学习、标题、五点、关键词规则及违禁内容。',
      systemGroup: SYSTEM_AI_CONFIG_GROUP_KEY,
      requiresPromptConfigAccess: true,
      permission: 'prompt.manage',
    },
  },
  {
    path: SYSTEM_AI_LISTING_REVIEW_PATH,
    name: 'system-ai-config-review-listing',
    component: () => import('./views/AiListingConfigView.vue'),
    props: {
      configScope: 'review',
    },
    meta: {
      title: '审核 Listing',
      description: '配置 AI Listing 审核模型、Prompt 与审核规则。',
      systemGroup: SYSTEM_AI_CONFIG_GROUP_KEY,
      requiresPromptConfigAccess: true,
      permission: 'prompt.manage',
    },
  },
  {
    path: '/system/ai-config',
    redirect: SYSTEM_AI_LISTING_GENERATE_PATH,
  },
  ...(SYSTEM_PROXY_CONFIG_ENABLED
    ? [
        {
          path: SYSTEM_PROXY_CONFIG_PATH,
          name: 'system-proxy-config',
          component: () => import('./views/ProxyConfigView.vue'),
          meta: {
            title: '代理配置',
            description: '管理 Mihomo 订阅链接、代理组和代理节点。',
            permission: 'proxy.manage',
          },
        },
      ]
    : []),
  {
    path: '/system/audit',
    name: 'system-audit',
    component: () => import('./views/AuditLogView.vue'),
    meta: {
      title: '审计日志',
      description: '查看登录、权限、账号、在线导入和 AI 任务的关键操作记录。',
      permission: 'audit.view',
    },
  },
]

