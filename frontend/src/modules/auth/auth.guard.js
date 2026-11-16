import { useAuthStore } from './auth.store'

export function installAuthGuard(router) {
  router.addRoute({
    path: '/login',
    name: 'login',
    component: () => import('@/modules/auth/LoginView.vue'),
    meta: {
      title: '登录',
      public: true,
    },
  })

  router.addRoute({
    path: '/change-password',
    name: 'change-password',
    component: () => import('@/modules/auth/ChangePasswordView.vue'),
    meta: {
      title: '修改密码',
      requiresAuthentication: true,
    },
  })

  router.addRoute({
    path: '/:pathMatch(.*)*',
    redirect: '/',
  })

  router.beforeEach(async (to) => {
    const auth = useAuthStore()
    if (to.meta.public) {
      if (to.path === '/login' && auth.isAuthenticated) {
        return { path: '/' }
      }
      return true
    }
    if (!auth.isAuthenticated) {
      return { path: '/login', query: { redirect: to.fullPath } }
    }
    if (!auth.account) {
      await auth.fetchMe()
      if (!auth.isAuthenticated) {
        return { path: '/login', query: { redirect: to.fullPath } }
      }
    }
    if (auth.account?.must_change_password && to.path !== '/change-password') {
      return { path: '/change-password' }
    }
    if (!auth.account?.must_change_password && to.path === '/change-password') {
      return { path: '/' }
    }
    if (to.meta.permission && !auth.hasPermission(to.meta.permission)) {
      return { path: '/dashboard' }
    }
    if (
      to.meta.requiresOrganizationManagement &&
      !auth.canAccessOrganizationManagement
    ) {
      return { path: '/dashboard' }
    }
    if (to.meta.requiresSuperAdmin && !auth.isSuperAdmin) {
      return { path: '/dashboard' }
    }
    if (to.meta.requiresPromptConfigAccess && !auth.canManagePromptConfig) {
      return { path: '/dashboard' }
    }
    return true
  })

  router.afterEach((to) => {
    document.title = to.meta.title ? to.meta.title + ' - 指数 ERP' : '指数 ERP'
  })
}
