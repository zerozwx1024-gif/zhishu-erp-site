import http from '@/shared/api/http'

export function fetchProxyConfig() {
  return http.get('/online/proxy-config/', { timeout: 20000 })
}

export function saveProxyConfig(subscriptionUrl) {
  return http.post(
    '/online/proxy-config/',
    { subscription_url: subscriptionUrl },
    { timeout: 60000 },
  )
}
