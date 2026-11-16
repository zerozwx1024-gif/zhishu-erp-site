const STATUS_TYPES = {
  idle: 'info',
  pending: 'warning',
  running: 'warning',
  success: 'success',
  partial: 'warning',
  failed: 'danger',
}

export function normalizeOnlineStatus(value) {
  const status = String(value ?? '').trim().toLocaleLowerCase()
  return !status || status === 'null' ? 'idle' : status
}

export function onlineStatusMeta(value) {
  const status = normalizeOnlineStatus(value)
  return {
    label: status,
    type: STATUS_TYPES[status] || 'info',
  }
}
