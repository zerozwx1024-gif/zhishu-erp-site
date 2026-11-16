import http from '@/shared/api/http'

export async function translateEnglishLines(values, { required = true } = {}) {
  const source = Array.isArray(values)
    ? values.map((value) => String(value || '').trim())
    : []
  const translated = source.slice()
  const activeIndexes = source
    .map((value, index) => (value ? index : -1))
    .filter((index) => index >= 0)

  if (!activeIndexes.length) return translated

  try {
    const { data } = await http.post(
      '/online/translate/',
      { texts: activeIndexes.map((index) => source[index]) },
      { timeout: 30000 },
    )
    const results = Array.isArray(data?.translations) ? data.translations : []
    if (results.length !== activeIndexes.length) {
      throw new Error('翻译服务返回结果不完整')
    }
    activeIndexes.forEach((index, resultIndex) => {
      translated[index] = String(results[resultIndex] || source[index])
    })
  } catch (error) {
    if (required) throw error
  }
  return translated
}
