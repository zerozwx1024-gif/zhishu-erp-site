import http from '@/shared/api/http'

import { clearSession, getToken } from './auth.session'

http.interceptors.request.use((config) => {
  const token = getToken()
  if (token) {
    config.headers.Authorization = 'Bearer ' + token
  }
  return config
})

function loginPath() {
  const base = import.meta.env.BASE_URL || '/'
  return `${base.replace(/\/$/, '')}/login`
}

http.interceptors.response.use(
  (response) => response,
  (error) => {
    const status = error.response?.status
    const url = error.config?.url || ''
    if (status === 401 && !url.includes('/auth/login/')) {
      clearSession()
      sessionStorage.removeItem('erp_open_tabs')
      const target = loginPath()
      if (window.location.pathname !== target) {
        window.location.replace(target)
      }
    }
    return Promise.reject(error)
  },
)
