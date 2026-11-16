import http from '@/shared/api/http'

function createResource(path) {
  return {
    list: (params) => http.get(`/${path}/`, { params }),
    options: (params) => http.get(`/${path}/options/`, { params }),
    create: (data) => http.post(`/${path}/`, data),
    update: (id, data) => http.put(`/${path}/${id}/`, data),
    remove: (id) => http.delete(`/${path}/${id}/`),
  }
}

export const organizationApi = createResource('organizations')
export const departmentApi = createResource('departments')
export const userApi = createResource('users')
export const roleApi = {
  ...createResource('roles'),
  permissionOptions: () => http.get('/roles/permission-options/'),
}
export const accountApi = {
  ...createResource('accounts'),
  revealPassword: (id) => http.post(`/accounts/${id}/reveal-password/`),
}

export function readPage(response) {
  const data = response.data
  if (Array.isArray(data)) {
    return { count: data.length, results: data }
  }
  return {
    count: Number(data?.count || 0),
    results: Array.isArray(data?.results) ? data.results : [],
  }
}
