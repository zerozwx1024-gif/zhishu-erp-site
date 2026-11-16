export function formatDateOnly(value) {
  if (value === null || value === undefined || value === '') return ''
  const text = String(value).trim()
  const match = text.match(/^(\d{4})[-/.](\d{1,2})[-/.](\d{1,2})/)
  if (!match) return text
  return [
    match[1],
    match[2].padStart(2, '0'),
    match[3].padStart(2, '0'),
  ].join('-')
}

export function formatDateTimeSeconds(value) {
  if (value === null || value === undefined || value === '') return ''
  const text = String(value).trim()
  const match = text.match(
    /^(\d{4})[-/.](\d{1,2})[-/.](\d{1,2})(?:[T\s]+(\d{1,2}):(\d{1,2})(?::(\d{1,2}))?)?/,
  )
  if (!match) return text

  const date = [
    match[1],
    match[2].padStart(2, '0'),
    match[3].padStart(2, '0'),
  ].join('-')
  const time = [
    (match[4] || '0').padStart(2, '0'),
    (match[5] || '0').padStart(2, '0'),
    (match[6] || '0').padStart(2, '0'),
  ].join(':')
  return `${date} ${time}`
}
