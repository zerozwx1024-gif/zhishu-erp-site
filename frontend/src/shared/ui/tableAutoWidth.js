export const MIN_AUTO_COLUMN_WIDTH = 60

function normalizedWidths(widths) {
  return widths.map((width) => {
    const value = Math.round(Number(width))
    return Number.isFinite(value) && value > 0
      ? Math.max(MIN_AUTO_COLUMN_WIDTH, value)
      : 0
  })
}

export function fitColumnWidths(
  columnWidths,
  availableWidth,
  {
    fixedIndexes = [],
    minWidth = MIN_AUTO_COLUMN_WIDTH,
  } = {},
) {
  const widths = normalizedWidths(columnWidths)
  const available = Math.floor(Number(availableWidth))
  if (!widths.length || !Number.isFinite(available) || available <= 0) {
    return widths
  }

  const fixed = new Set(fixedIndexes)
  const flexibleIndexes = widths
    .map((_, index) => index)
    .filter((index) => widths[index] > 0 && !fixed.has(index))
  const totalWidth = widths.reduce((sum, width) => sum + width, 0)
  let remaining = available - totalWidth
  if (remaining <= 0 || !flexibleIndexes.length) return widths

  const weights = flexibleIndexes.map((index) =>
    Math.max(minWidth, widths[index]),
  )
  const weightTotal = weights.reduce((sum, weight) => sum + weight, 0)
  let assigned = 0

  flexibleIndexes.forEach((index, position) => {
    const extra = Math.floor((remaining * weights[position]) / weightTotal)
    widths[index] += extra
    assigned += extra
  })

  let remainder = remaining - assigned
  let position = flexibleIndexes.length - 1
  while (remainder > 0) {
    widths[flexibleIndexes[position]] += 1
    remainder -= 1
    position = position === 0 ? flexibleIndexes.length - 1 : position - 1
  }

  return widths
}

export function fixedColumnIndexesFromHeader(headerCells) {
  return headerCells.flatMap((cell, index) => {
    const fixed =
      cell.classList.contains("el-table-fixed-column--left") ||
      cell.classList.contains("el-table-fixed-column--right")
    return fixed ? [index] : []
  })
}
