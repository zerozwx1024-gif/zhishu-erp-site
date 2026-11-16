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
