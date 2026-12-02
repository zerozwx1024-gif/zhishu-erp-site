export default [
  {
    path: '/home',
    name: 'home',
    component: () => import('./HomeView.vue'),
    meta: {
      title: '首页',
      description: '常用入口与账号信息，快速进入日常模块。',
    },
  },
]
