export default [
  {
    path: '/system/ai-prompt',
    name: 'system-ai-prompt',
    component: () => import('./views/AiPromptConfigView.vue'),
    meta: {
      title: 'Prompt 配置',
      description: '编排 AI Listing 的五段 Prompt，维护生成规则、违禁词与违禁品牌。',
      requiresPromptConfigAccess: true,
      permission: 'prompt.manage',
    },
  },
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

