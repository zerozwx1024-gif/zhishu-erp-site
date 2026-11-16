import http from '@/shared/api/http'

export function fetchAuditLogs(params) {
  return http.get('/audit-logs/', { params })
}
