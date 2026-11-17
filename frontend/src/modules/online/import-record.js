import { formatDateTimeSeconds } from './online.date'

function count(value) {
  const parsed = Number(value)
  return Number.isFinite(parsed) ? parsed : 0
}

export function normalizeAmazonImportRecord(row = {}) {
  return {
    id: row.id,
    batchNo: row.batch_no || '',
    fileName: row.file_name || '',
    importedAt: formatDateTimeSeconds(row.created_at),
    totalCount: count(row.total_rows),
    importableCount: count(row.success_rows),
    failedCount: count(row.failed_rows),
    createdCount: count(row.created_rows),
    updatedCount: count(row.updated_rows),
    operator: row.operator_name || '',
  }
}

const IMPORT_ITEM_OUTCOMES = {
  created: { label: '新增', type: 'success' },
  updated: { label: '更新', type: 'primary' },
  failed: { label: '失败', type: 'danger' },
}

function importErrorMessage(item = {}) {
  const field = String(item.field || '').trim()
  let message = String(item.message || '').trim()
  for (const separator of ['：', ':']) {
    const prefix = `${field}${separator}`
    if (field && message.startsWith(prefix)) {
      message = message.slice(prefix.length).trim()
      break
    }
  }
  return message
}

function formatImportError(item = {}) {
  const field = String(item.field || '').trim()
  const column = String(item.column || '').trim()
  const location = column
    ? `${column}列${field ? `（${field}）` : ''}`
    : field
  const message = importErrorMessage(item)
  return [location, message].filter(Boolean).join('：')
}

export function normalizeAmazonImportItem(row = {}) {
  const outcome = IMPORT_ITEM_OUTCOMES[row.outcome] || {
    label: row.outcome || '-',
    type: 'info',
  }
  const errors = Array.isArray(row.errors) ? row.errors : []
  const unique = (values) => [...new Set(values.filter(Boolean))]
  const errorDetails = errors
    .map(formatImportError)
    .filter(Boolean)
  return {
    id: row.id,
    rowNumber: row.row_number ?? row.excel_row ?? '',
    outcome: row.outcome || '',
    outcomeLabel: outcome.label,
    outcomeType: outcome.type,
    msku: row.data?.MSKU || row.msku || '',
    store: row.data?.['店铺'] || row.store || '',
    data: row.data && typeof row.data === 'object' ? row.data : {},
    errors,
    errorColumns: unique(errors.map((item) => item.column)).join('；'),
    errorFields: unique(errors.map((item) => item.field)).join('；'),
    errorMessages: errors
      .map(importErrorMessage)
      .filter(Boolean)
      .join('；'),
    errorDetails,
    errorDetail: errorDetails.join('；'),
  }
}
