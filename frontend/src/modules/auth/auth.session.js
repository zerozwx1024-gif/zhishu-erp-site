export const TOKEN_KEY = 'erp_token'
export const ACCOUNT_KEY = 'erp_account'

export function getToken() {
  return sessionStorage.getItem(TOKEN_KEY) || ''
}

export function getAccount() {
  try {
    return JSON.parse(sessionStorage.getItem(ACCOUNT_KEY) || 'null')
  } catch {
    return null
  }
}

export function saveSession(token, account) {
  sessionStorage.setItem(TOKEN_KEY, token)
  sessionStorage.setItem(ACCOUNT_KEY, JSON.stringify(account))
}

export function clearSession() {
  sessionStorage.removeItem(TOKEN_KEY)
  sessionStorage.removeItem(ACCOUNT_KEY)
}
