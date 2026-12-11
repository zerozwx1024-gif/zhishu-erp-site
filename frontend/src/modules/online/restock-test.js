export const RESTOCK_READY_HOURS = 3
export const RESTOCK_READY_RESULTS = new Set(['已上传'])
export const RESTOCK_TEST_SUCCESS_RESULTS = new Set([
  'success',
  '成功',
  '测试成功',
])

export const RESTOCK_TEST_BLOCKED_LINK_STATUSES = new Set([
  '已禁止显示搜索结果',
  // 预留：后续确认的其他禁止重新测试状态可继续加入此集合。
])

function text(value) {
  return value === null || value === undefined ? '' : String(value).trim()
}

export function normalizeRestockResult(value) {
  return text(value).replace(
    /\s+\d{4}[-/.]\d{1,2}[-/.]\d{1,2}(?:\s+\d{1,2}:\d{2}(?::\d{2})?)?$/,
    '',
  )
}

export function normalizeRestockAsin(value) {
  const asin = text(value).toUpperCase()
  return /^B[A-Z0-9]{9}$/.test(asin) ? asin : ''
}

export function hasRestockAsin(value) {
  return Boolean(normalizeRestockAsin(value))
}

export function restockResultMeta(value) {
  const result = normalizeRestockResult(value)
  const normalized = result.toLocaleLowerCase()
  if (!result || normalized === 'null' || normalized === 'idle') {
    return { label: '-', type: 'info', hasValue: false }
  }
  if (RESTOCK_TEST_SUCCESS_RESULTS.has(normalized)) {
    return { label: '成功', type: 'success', hasValue: true }
  }
  return { label: '失败', type: 'danger', hasValue: true }
}

export function restockResultFilterCode(label) {
  const normalized = text(label).toLocaleLowerCase()
  if (normalized === '成功') return 'success'
  if (normalized === '失败') return 'failed'
  return text(label)
}

export function restockLinkStatusText(value) {
  const status = text(value)
  return status.toLocaleLowerCase() === 'idle' ? '' : status
}

function parseDateTime(value) {
  const raw = text(value)
  if (!raw) return null
  let normalized = raw.includes('T')
    ? raw
    : raw.replace(/\//g, '-').replace(' ', 'T')
  if (!/(?:Z|[+-]\d{2}:?\d{2})$/i.test(normalized)) {
    normalized += '+08:00'
  }
  const parsed = new Date(normalized)
  return Number.isNaN(parsed.getTime()) ? null : parsed
}

function formatDuration(milliseconds) {
  const totalMinutes = Math.max(1, Math.ceil(milliseconds / 60000))
  const hours = Math.floor(totalMinutes / 60)
  const minutes = totalMinutes % 60
  if (!hours) return `${minutes} 分钟`
  return minutes ? `${hours} 小时 ${minutes} 分钟` : `${hours} 小时`
}

export function restockRetestBlockedReason(row) {
  const result = text(row?.restock_test_result)
  if (!result || result.toLocaleLowerCase() === 'idle') {
    return '测试条件必须为已经进行测试'
  }
  if (RESTOCK_TEST_SUCCESS_RESULTS.has(result.toLocaleLowerCase())) {
    return '测试成功时不能重新测试'
  }
  const linkStatus = text(row?.restock_test_link_status)
  if (RESTOCK_TEST_BLOCKED_LINK_STATUSES.has(linkStatus)) {
    return `链接状态为“${linkStatus}”时不能重新测试`
  }
  return ''
}

export function canRestockRetest(row) {
  return !restockRetestBlockedReason(row)
}

export function buildRestockCondition(row, nowValue = Date.now()) {
  const testResult = text(row?.restock_test_result)
  if (testResult && testResult.toLowerCase() !== 'idle') {
    return {
      label: '已经进行测试',
      type: 'primary',
      detail: `当前测试结果：${testResult}`,
    }
  }
  if (text(row?.restock_test) !== '开') {
    return {
      label: '未开启',
      type: 'info',
      detail: '发补货测试开关未开启',
    }
  }

  if (row?.import_status && row.import_status !== '可导入') {
    return {
      label: '导入校验未通过',
      type: 'danger',
      detail: `当前导入状态：${row.import_status}`,
    }
  }

  if (row?.upload_store !== '开') {
    return {
      label: '可以测试',
      type: 'success',
      detail: '上传店铺关闭，无需等待上传时间',
    }
  }

  const uploadResult = text(row?.upload_result)
  if (!RESTOCK_READY_RESULTS.has(uploadResult)) {
    return {
      label: '等待上传亚马逊后台',
      type: 'info',
      detail: `上传结果：${uploadResult || '未上传'}`,
    }
  }
  const uploadTime = parseDateTime(row?.upload_time)
  if (!uploadTime) {
    return {
      label: '缺少上传时间',
      type: 'warning',
      detail: '上传结果缺少上传时间',
    }
  }
  const requiredMilliseconds = RESTOCK_READY_HOURS * 60 * 60 * 1000
  const elapsed = nowValue - uploadTime.getTime()
  if (elapsed < requiredMilliseconds) {
    return {
      label: '距离上传时间未满3小时',
      type: 'warning',
      detail: `距离可测试还需 ${formatDuration(requiredMilliseconds - elapsed)}`,
    }
  }

  return {
    label: '可以测试',
    type: 'success',
    detail: `上传已满 ${RESTOCK_READY_HOURS} 小时`,
  }
}
