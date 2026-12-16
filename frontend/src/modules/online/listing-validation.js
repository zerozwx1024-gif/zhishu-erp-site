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

const TITLE_COMMON_WORDS = new Set([
  'a',
  'an',
  'and',
  'by',
  'for',
  'from',
  'in',
  'of',
  'on',
  'or',
  'the',
  'to',
  'with',
])
const TITLE_ALLOWED_CHARACTERS = /^[A-Za-z0-9 ,.'&+/%-]*$/
const NOTICE_KINDS = new Set([
  'title-repeat',
  'title-punctuation',
  'bullet-emoji',
  'bullet-format',
  'keyword-duplicate',
  'keyword-word-count',
])

function issueSeverity(issue) {
  if (NOTICE_KINDS.has(issue?.kind)) return 'notice'
  if (
    issue?.kind === 'generation-validation' &&
    /逗号|标点|重复|单词数|emoji|格式|可读性|微调/i.test(
      String(issue?.message || ''),
    )
  ) {
    return 'notice'
  }
  return 'error'
}

function normalizeIssue(issue) {
  return { ...issue, severity: issueSeverity(issue) }
}

function issueSummary(issues) {
  return {
    issues,
    hasErrors: issues.some((issue) => issue.severity === 'error'),
    notices: issues.filter((issue) => issue.severity === 'notice'),
  }
}

function startsWithEmoji(value) {
  const first = Array.from(String(value || '').trim())[0]
  if (!first) return false
  const codepoint = first.codePointAt(0)
  return (
    (codepoint >= 0x1f000 && codepoint <= 0x1faff) ||
    (codepoint >= 0x2600 && codepoint <= 0x27bf) ||
    (codepoint >= 0x2b00 && codepoint <= 0x2bff) ||
    [0x00a9, 0x00ae, 0x2122].includes(codepoint)
  )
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
  const invalidTitleCharacters = Array.from(
    new Set(
      Array.from(title).filter(
        (character) => !TITLE_ALLOWED_CHARACTERS.test(character),
      ),
    ),
  )
  if (invalidTitleCharacters.length) {
    const punctuationOnly = invalidTitleCharacters.every((character) =>
      /\p{P}/u.test(character),
    )
    titleIssues.push({
      section: '标题',
      kind: punctuationOnly ? 'title-punctuation' : 'invalid-character',
      message: punctuationOnly
        ? `标题包含可规范化的标点：${invalidTitleCharacters.join(' ')}`
        : `标题包含不允许的字符：${invalidTitleCharacters.join(' ')}`,
    })
  }
  const titleWordCounts = new Map()
  for (const word of title
    .toLocaleLowerCase()
    .match(/[A-Za-z0-9]+(?:-[A-Za-z0-9]+)?/g) || []) {
    if (TITLE_COMMON_WORDS.has(word)) continue
    titleWordCounts.set(word, (titleWordCounts.get(word) || 0) + 1)
  }
  const repeatedTitleWords = Array.from(titleWordCounts.entries())
    .filter(([, count]) => count > 2)
    .map(([word]) => word)
    .sort()
  if (repeatedTitleWords.length) {
    titleIssues.push({
      section: '标题',
      kind: 'title-repeat',
      message: `标题重复单词：${repeatedTitleWords.join('、')}`,
    })
  }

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
    const bullet = bullets[index] || ''
    if (length && !startsWithEmoji(bullet)) {
      bulletIssues.push({
        section: '五点',
        kind: 'bullet-emoji',
        message: `五条第${index + 1}条缺少开头 Emoji`,
      })
    }
    if (
      length &&
      (!bullet.includes('【') ||
        !bullet.includes('】') ||
        !bullet.includes('-'))
    ) {
      bulletIssues.push({
        section: '五点',
        kind: 'bullet-format',
        message: `五条第${index + 1}条格式不完整`,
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
  const normalizedKeywords = keywords.map((keyword) =>
    keyword.toLocaleLowerCase(),
  )
  if (new Set(normalizedKeywords).size !== normalizedKeywords.length) {
    keywordIssues.push({
      section: 'ST词',
      kind: 'keyword-duplicate',
      message: 'ST 词存在重复项',
    })
  }
  const invalidKeywordWords = []
  for (const keyword of keywords) {
    const englishWords =
      keyword.match(/[A-Za-z0-9]+(?:['-][A-Za-z0-9]+)?/g) || []
    const hasArabic = /[\u0600-\u06ff]/.test(keyword)
    if (!hasArabic && (englishWords.length < 2 || englishWords.length > 5)) {
      invalidKeywordWords.push(keyword)
    }
  }
  if (invalidKeywordWords.length) {
    keywordIssues.push({
      section: 'ST词',
      kind: 'keyword-word-count',
      message: `ST 词单词数应为 2–5 个：${invalidKeywordWords.slice(0, 5).join('、')}`,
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
  const normalizedGenerationIssues = generationIssues.map(normalizeIssue)
  const normalizedTitleIssues = titleIssues.map(normalizeIssue)
  const normalizedBulletIssues = bulletIssues.map(normalizeIssue)
  const normalizedKeywordIssues = keywordIssues.map(normalizeIssue)
  const issues = [
    ...normalizedGenerationIssues,
    ...normalizedTitleIssues,
    ...normalizedBulletIssues,
    ...normalizedKeywordIssues,
  ]
  const errorIssues = issues.filter((issue) => issue.severity === 'error')
  const noticeIssues = issues.filter((issue) => issue.severity === 'notice')
  return {
    valid: issues.length === 0,
    hasErrors: errorIssues.length > 0,
    errorIssues,
    noticeIssues,
    issues,
    title: {
      length: titleLength,
      ...issueSummary(normalizedTitleIssues),
      bannedWords: titleBanned.bannedWords,
      bannedBrands: titleBanned.bannedBrands,
    },
    bullets: {
      lengths: bulletLengths,
      totalCharacters: bulletTotalLength,
      ...issueSummary(normalizedBulletIssues),
      bannedWords: bulletBanned.bannedWords,
      bannedBrands: bulletBanned.bannedBrands,
    },
    keywords: {
      lengths: keywordLengths,
      totalCharacters: stTotalLength,
      ...issueSummary(normalizedKeywordIssues),
      bannedWords: keywordBanned.bannedWords,
      bannedBrands: keywordBanned.bannedBrands,
    },
  }
}
