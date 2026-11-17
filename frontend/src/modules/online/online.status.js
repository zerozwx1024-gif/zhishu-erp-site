const STATUS_TYPES = {
  idle: 'info',
  pending: 'warning',
  running: 'warning',
  success: 'success',
  partial: 'warning',
  failed: 'danger',
}

const STATUS_LABELS = {
  idle: '未开始',
  pending: '等待中',
  running: '进行中',
  success: '成功',
  partial: '部分成功',
  failed: '失败',
}

export function normalizeOnlineStatus(value) {
  const status = String(value ?? '').trim().toLocaleLowerCase()
  return !status || status === 'null' ? 'idle' : status
}

export function onlineStatusMeta(value) {
  const status = normalizeOnlineStatus(value)
  return {
    label: STATUS_LABELS[status] || status,
    type: STATUS_TYPES[status] || 'info',
  }
}
