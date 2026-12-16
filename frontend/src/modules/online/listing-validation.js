export const DEFAULT_LISTING_VALIDATION_CONFIG = {
  limits: {
    title_min_chars: 170,
    title_max_chars: 200,
    bullet_total_min_chars: 1000,
    bullet_total_max_chars: 2000,
    st_total_min_chars: 200,
    st_total_max_chars: 500,
  },
  banned_words: [],
  banned_brands: [],
}

export function characterCount(value) {
  return Array.from(String(value || '')).length
}

export function parseKeywordText(value) {
  return String(value || '')
    .split(/\r?\n|、|，|,/)
    .map((keyword) => keyword.trim())
    .filter(Boolean)
}

function normalizeForMatch(value) {
  return String(value || '')
    .normalize('NFKC')
    .toLocaleLowerCase()
    .replace(/[^\p{L}\p{N}]+/gu, ' ')
    .replace(/\s+/g, ' ')
    .trim()
}

export function findBannedMatches(text, entries) {
  const normalizedText = ` ${normalizeForMatch(text)} `
  if (!normalizedText.trim()) return []
  const found = []
  const seen = new Set()
  for (const entry of entries || []) {
    const normalizedEntry = normalizeForMatch(entry)
    if (!normalizedEntry || seen.has(normalizedEntry)) continue
    if (normalizedText.includes(` ${normalizedEntry} `)) {
      found.push(entry)
      seen.add(normalizedEntry)
    }
  }
  return found
}

function bannedIssues(section, text, config) {
  const issues = []
  const bannedWords = findBannedMatches(text, config.banned_words)
  const bannedBrands = findBannedMatches(text, config.banned_brands)
  if (bannedWords.length) {
    issues.push({
      section,
      kind: 'banned-word',
      message: `${section}命中违禁词：${bannedWords.join('、')}`,
    })
  }
  if (bannedBrands.length) {
    issues.push({
      section,
      kind: 'banned-brand',
      message: `${section}命中违禁品牌：${bannedBrands.join('、')}`,
    })
  }
  return { issues, bannedWords, bannedBrands }
}

export function validateListingCandidate(candidate, config) {
  const settings = config || DEFAULT_LISTING_VALIDATION_CONFIG
  const limits = {
    ...DEFAULT_LISTING_VALIDATION_CONFIG.limits,
    ...(settings.limits || {}),
  }
  const title = String(candidate?.title || '').trim()
  const bullets = Array.isArray(candidate?.bullets)
    ? candidate.bullets.map((item) => String(item || '').trim())
    : []
  const keywords = Array.isArray(candidate?.keywords)
    ? candidate.keywords.map((item) => String(item || '').trim()).filter(Boolean)
    : []

  const titleIssues = []
  const titleLength = characterCount(title)
  if (!titleLength) {
    titleIssues.push({
      section: '标题',
      kind: 'missing',
      message: '标题为空',
    })
  } else if (
    titleLength < limits.title_min_chars ||
    titleLength > limits.title_max_chars
  ) {
    titleIssues.push({
      section: '标题',
      kind: 'length',
      message: `标题 ${titleLength} 字符，要求 ${limits.title_min_chars}–${limits.title_max_chars}`,
    })
  }
  const titleBanned = bannedIssues('标题', title, settings)
  titleIssues.push(...titleBanned.issues)

  const bulletIssues = []
  const bulletLengths = bullets.map(characterCount)
  if (bullets.length !== 5) {
    bulletIssues.push({
      section: '五点',
      kind: 'count',
      message: `五点应为 5 条，当前 ${bullets.length} 条`,
    })
  }
  bulletLengths.forEach((length, index) => {
    if (!length) {
      bulletIssues.push({
        section: `五点${index + 1}`,
        kind: 'missing',
        message: `五点${index + 1}为空`,
      })
    }
  })
  const bulletTotalLength = bulletLengths.reduce((total, length) => total + length, 0)
  if (
    bulletTotalLength < limits.bullet_total_min_chars ||
    bulletTotalLength > limits.bullet_total_max_chars
  ) {
    bulletIssues.push({
      section: '五点',
      kind: 'total-length',
      message: `五点合计 ${bulletTotalLength} 字符，要求 ${limits.bullet_total_min_chars}–${limits.bullet_total_max_chars}`,
    })
  }
  const bulletBanned = bannedIssues('五点', bullets.join(' '), settings)
  bulletIssues.push(...bulletBanned.issues)

  const keywordIssues = []
  const keywordLengths = keywords.map(characterCount)
  const keywordText = keywords.join('、')
  const stTotalLength = characterCount(keywordText)
  if (!keywords.length) {
    keywordIssues.push({
      section: 'ST词',
      kind: 'missing',
      message: 'ST 词为空',
    })
  }
  if (
    stTotalLength < limits.st_total_min_chars ||
    stTotalLength > limits.st_total_max_chars
  ) {
    keywordIssues.push({
      section: 'ST词',
      kind: 'total-length',
      message: `ST词合计 ${stTotalLength} 字符，要求 ${limits.st_total_min_chars}–${limits.st_total_max_chars}`,
    })
  }
  const keywordBanned = bannedIssues('ST词', keywordText, settings)
  keywordIssues.push(...keywordBanned.issues)

  const generationIssues = Array.isArray(candidate?.generation_issues)
    ? candidate.generation_issues
        .map((issue) =>
          typeof issue === 'string'
            ? {
                section: '生成校验',
                kind: 'generation-validation',
                message: issue,
              }
            : issue,
        )
        .filter((issue) => issue?.message)
    : []
  if (candidate?.needs_manual_adjustment && !generationIssues.length) {
    generationIssues.push({
      section: '生成校验',
      kind: 'generation-validation',
      message: '生成结果未完全通过自动校验，请人工微调',
    })
  }
  const issues = [
    ...generationIssues,
    ...titleIssues,
    ...bulletIssues,
    ...keywordIssues,
  ]
  return {
    valid: issues.length === 0,
    issues,
    title: {
      length: titleLength,
      issues: titleIssues,
      bannedWords: titleBanned.bannedWords,
      bannedBrands: titleBanned.bannedBrands,
    },
    bullets: {
      lengths: bulletLengths,
      totalCharacters: bulletTotalLength,
      issues: bulletIssues,
      bannedWords: bulletBanned.bannedWords,
      bannedBrands: bulletBanned.bannedBrands,
    },
    keywords: {
      lengths: keywordLengths,
      totalCharacters: stTotalLength,
      issues: keywordIssues,
      bannedWords: keywordBanned.bannedWords,
      bannedBrands: keywordBanned.bannedBrands,
    },
  }
}
