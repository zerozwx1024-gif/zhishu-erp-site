import http from '@/shared/api/http'

export const authApi = {
  login: (data) => http.post('/auth/login/', data),
  logout: () => http.post('/auth/logout/'),
  me: () => http.get('/auth/me/'),
  updateAvatar: (avatar) => http.patch('/auth/me/', { avatar }),
  changePassword: (currentPassword, newPassword) =>
    http.post('/auth/change-password/', {
      current_password: currentPassword,
      new_password: newPassword,
    }),
}
