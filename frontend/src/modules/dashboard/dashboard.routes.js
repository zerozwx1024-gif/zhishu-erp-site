export default [
  {
    path: '/',
    redirect: '/home',
  },
  {
    path: '/dashboard',
    name: 'dashboard',
    component: () => import('./DashboardView.vue'),
    meta: {
      title: '环境概览',
      description: '查看前后端运行状态和当前基础配置。',
    },
  },
]
