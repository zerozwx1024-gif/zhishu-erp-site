import { defineStore } from 'pinia'
import { computed, ref } from 'vue'

import { authApi } from './auth.api'
import { ACCOUNT_KEY, clearSession as clearStoredSession, getAccount, getToken, saveSession } from './auth.session'

const ORGANIZATION_MANAGEMENT_ROLE_CODES = new Set(['GM'])

export const useAuthStore = defineStore('auth', () => {
  const token = ref(getToken())
  const account = ref(getAccount())

  const isAuthenticated = computed(() => Boolean(token.value))
  const displayName = computed(() => account.value?.user_name || account.value?.username || '未登录')
  const accountRole = computed(() => {
    if (!account.value) return ''
    if (account.value.is_super_admin) return '超级管理员'
    return account.value.role_names?.[0] || '普通账号'
  })
  const isSuperAdmin = computed(() => Boolean(account.value?.is_super_admin))
  const canAccessOrganizationManagement = computed(() => {
    if (isSuperAdmin.value) return true
    if (Array.isArray(account.value?.role_codes)) {
      return account.value.role_codes.some((code) =>
        ORGANIZATION_MANAGEMENT_ROLE_CODES.has(code),
      )
    }
    return account.value?.role_names?.includes('总经理') || false
  })
  const canManagePromptConfig = computed(
    () => hasPermission('prompt.manage'),
  )
  const avatarText = computed(() => (displayName.value || 'U').slice(0, 1).toUpperCase())
  const avatar = computed(() => account.value?.avatar || '')

  function hasPermission(permission) {
    if (isSuperAdmin.value) return true
    return (account.value?.permission_codes || []).includes(permission)
  }

  function setSession(nextToken, nextAccount) {
    token.value = nextToken
    account.value = nextAccount
    saveSession(nextToken, nextAccount)
  }

  async function updateAvatar(nextAvatar) {
    if (!account.value?.id) return
    const { data } = await authApi.updateAvatar(nextAvatar)
    account.value = data
    sessionStorage.setItem(ACCOUNT_KEY, JSON.stringify(data))
  }

  function clearSession() {
    token.value = ''
    account.value = null
    clearStoredSession()
  }

  async function fetchMe() {
    if (!token.value) return
    try {
      const { data } = await authApi.me()
      account.value = data
      sessionStorage.setItem(ACCOUNT_KEY, JSON.stringify(data))
    } catch {
      clearSession()
    }
  }

  return {
    token,
    account,
    isAuthenticated,
    displayName,
    accountRole,
    isSuperAdmin,
    canAccessOrganizationManagement,
    canManagePromptConfig,
    hasPermission,
    avatarText,
    avatar,
    updateAvatar,
    setSession,
    clearSession,
    fetchMe,
  }
})
