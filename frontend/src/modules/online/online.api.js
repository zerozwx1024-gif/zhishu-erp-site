import http from '@/shared/api/http'
import { getToken } from '@/modules/auth/auth.session'

export const ONLINE_API_BASE = import.meta.env.VITE_ONLINE_API_BASE || '/online'

function onlinePath(path) {
  return `${ONLINE_API_BASE}${path}`
}

function onlineRequestUrl(path) {
  const target = onlinePath(path)
  if (/^https?:\/\//i.test(target)) return target
  const base = String(
    http?.defaults?.baseURL || import.meta.env.VITE_API_BASE_URL || '',
  ).replace(/\/+$/, '')
  if (!base) return target
  return `${base}/${target.replace(/^\/+/, '')}`
}

const FILTER_OPTIONS_CACHE_TTL_MS = 15000
const IMPORT_DROPDOWN_OPTIONS_CACHE_TTL_MS = 60000
const IMPORT_VIEW_CACHE_TTL_MS = 30000
let filterOptionsCache = null
let filterOptionsCacheTime = 0
let filterOptionsRequest = null
let importDropdownOptionsCache = null
let importDropdownOptionsCacheTime = 0
let importDropdownOptionsRequest = null
const importViewCache = new Map()
const importViewRequests = new Map()

export function uploadAmazonImportFile(file) {
  const formData = new FormData()
  formData.append('file', file)
  return http.post(onlinePath('/amazon-import/upload/'), formData, {
    timeout: 120000,
  })
}

export function downloadAmazonImportTemplate() {
  return http.get(onlinePath('/amazon-import/template/'), {
    responseType: 'blob',
    timeout: 30000,
  })
}

function pagedData(response) {
  const data = response?.data
  if (Array.isArray(data)) return { count: data.length, results: data }
  return {
    count: Number(data?.count || 0),
    results: Array.isArray(data?.results) ? data.results : [],
  }
}

function normalizedCacheValue(value) {
  if (Array.isArray(value)) {
    return value.map(normalizedCacheValue)
  }
  if (!value || typeof value !== 'object') return value
  return Object.fromEntries(
    Object.keys(value)
      .sort()
      .map((key) => [key, normalizedCacheValue(value[key])]),
  )
}

function importViewCacheKey({ page, pageSize, filters, view }) {
  return JSON.stringify(
    normalizedCacheValue({
      page,
      pageSize,
      filters: filters || {},
      view: view || '',
    }),
  )
}

export function getCachedAmazonImportView(options = {}) {
  const key = importViewCacheKey(options)
  const entry = importViewCache.get(key)
  if (!entry || Date.now() - entry.cachedAt > IMPORT_VIEW_CACHE_TTL_MS) {
    importViewCache.delete(key)
    return null
  }
  return entry.value
}

export function invalidateAmazonImportViewCache() {
  importViewCache.clear()
}

export async function fetchAmazonImportView({
  page = 1,
  pageSize = 20,
  filters = {},
  view = '',
  signal = undefined,
} = {}) {
  const requestOptions = { page, pageSize, filters, view }
  const cacheKey = importViewCacheKey(requestOptions)
  if (!signal) {
    const pending = importViewRequests.get(cacheKey)
    if (pending) return pending
  }

  const common = { page, page_size: pageSize, paged: 1 }
  if (view) common.view = view
  const requestConfig = {
    params: { ...common, ...filters, _ts: Date.now() },
    timeout: 20000,
  }
  if (signal) requestConfig.signal = signal
  const request = http
    .get(onlinePath('/amazon-products/'), requestConfig)
    .then((response) => {
      const productPage = pagedData(response)
      const value = {
        products: productPage.results,
        productCount: productPage.count,
        batches: [],
        errors: [],
      }
      importViewCache.set(cacheKey, {
        value,
        cachedAt: Date.now(),
      })
      return value
    })
    .finally(() => {
      if (importViewRequests.get(cacheKey) === request) {
        importViewRequests.delete(cacheKey)
      }
    })
  if (!signal) importViewRequests.set(cacheKey, request)
  return request
}

export async function fetchAmazonProductRevision({ signal } = {}) {
  const response = await http.get(onlinePath('/amazon-products/revision/'), {
    timeout: 5000,
    ...(signal ? { signal } : {}),
  })
  return String(response.data?.revision || '')
}

export async function watchAmazonProductRevisions({
  signal,
  onRevision,
} = {}) {
  const token = getToken()
  const response = await fetch(
    onlineRequestUrl('/amazon-products/revision-stream/'),
    {
      method: 'GET',
      cache: 'no-store',
      headers: {
        Accept: 'application/x-ndjson',
        ...(token ? { Authorization: `Bearer ${token}` } : {}),
      },
      signal,
    },
  )
  if (!response.ok) {
    throw new Error(`Revision stream failed: ${response.status}`)
  }
  if (!response.body) {
    throw new Error('Revision stream is unavailable')
  }
  const reader = response.body.getReader()
  const decoder = new TextDecoder()
  let buffer = ''
  while (true) {
    const { value, done } = await reader.read()
    buffer += decoder.decode(value || new Uint8Array(), { stream: !done })
    const lines = buffer.split(/\r?\n/)
    buffer = lines.pop() || ''
    for (const line of lines) {
      const text = line.trim()
      if (!text) continue
      const payload = JSON.parse(text)
      if (payload?.revision) onRevision?.(String(payload.revision))
    }
    if (done) break
  }
  if (buffer.trim()) {
    const payload = JSON.parse(buffer)
    if (payload?.revision) onRevision?.(String(payload.revision))
  }
}

export async function fetchAmazonBatches({ page = 1, pageSize = 20 } = {}) {
  const response = await http.get(onlinePath('/amazon-import-batches/'), {
    params: { page, page_size: pageSize, _ts: Date.now() },
    timeout: 20000,
  })
  return pagedData(response)
}

export async function fetchAllAmazonProductPages({
  filters = {},
  view = '',
  pageSize = 500,
  maxRows = 50000,
  onProgress,
} = {}) {
  const rows = []
  const seen = new Set()
  let page = 1
  let total = 0
  let truncated = false

  while (rows.length < maxRows) {
    const result = await fetchAmazonImportView({
      page,
      pageSize,
      filters,
      view,
    })
    const products = Array.isArray(result.products) ? result.products : []
    total = Number(result.productCount || 0)
    const loadedBeforePage = rows.length
    products.forEach((product, index) => {
      const key = String(product?.id ?? `page:${page}:${index}`)
      if (seen.has(key)) return
      seen.add(key)
      rows.push(product)
    })
    onProgress?.({
      page,
      loaded: rows.length,
      total,
    })
    if (!products.length || rows.length >= total) break
    if (rows.length === loadedBeforePage) {
      truncated = true
      break
    }
    page += 1
  }

  if (rows.length > maxRows) {
    rows.length = maxRows
    truncated = true
  } else if (total > maxRows && rows.length >= maxRows) {
    truncated = true
  } else if (total > rows.length) {
    truncated = true
  }

  return {
    rows,
    total,
    truncated,
  }
}

export async function fetchAllAmazonBatches({
  pageSize = 500,
  maxRows = 10000,
  onProgress,
} = {}) {
  const rows = []
  const seen = new Set()
  let page = 1
  let total = 0
  let truncated = false

  while (rows.length < maxRows) {
    const result = await fetchAmazonBatches({ page, pageSize })
    const batches = Array.isArray(result.results) ? result.results : []
    total = Number(result.count || 0)
    const loadedBeforePage = rows.length
    batches.forEach((batch, index) => {
      const key = String(batch?.id ?? `page:${page}:${index}`)
      if (seen.has(key)) return
      seen.add(key)
      rows.push(batch)
    })
    onProgress?.({
      page,
      loaded: rows.length,
      total,
    })
    if (!batches.length || rows.length >= total) break
    if (rows.length === loadedBeforePage) {
      truncated = true
      break
    }
    page += 1
  }

  if (rows.length > maxRows) {
    rows.length = maxRows
    truncated = true
  } else if (total > maxRows && rows.length >= maxRows) {
    truncated = true
  } else if (total > rows.length) {
    truncated = true
  }

  return {
    rows,
    total,
    truncated,
  }
}

export async function fetchAmazonImportItems({
  batchId,
  result = 'all',
  page = 1,
  pageSize = 50,
} = {}) {
  const response = await http.get(onlinePath('/amazon-import-items/'), {
    params: {
      batch_id: batchId,
      result,
      page,
      page_size: pageSize,
    },
    timeout: 30000,
  })
  return pagedData(response)
}

export function generateAmazonListing(productId) {
  return http.post(
    onlinePath('/amazon-listing/generate/'),
    { product_id: productId },
    { timeout: 300000 },
  )
}

export function selectAmazonListing(productId, variantIndex, selection) {
  return http.post(
    onlinePath('/amazon-listing/select/'),
    {
      product_id: productId,
      variant_index: variantIndex,
      selection,
    },
    { timeout: 30000 },
  )
}

export function updateAmazonProductAiListing(productId, value) {
  return http.post(
    onlinePath(`/amazon-products/${productId}/ai-listing/`),
    { ai_listing: value },
    { timeout: 20000 },
  )
}

export function updateAmazonProductUploadStore(productId, value) {
  return http.post(
    onlinePath(`/amazon-products/${productId}/upload-store/`),
    { upload_store: value },
    { timeout: 20000 },
  )
}

export function updateAmazonProductUploadVideoSwitch(productId, value) {
  return http.post(
    onlinePath(`/amazon-products/${productId}/upload-video-switch/`),
    { upload_video: value },
    { timeout: 20000 },
  )
}

export function updateAmazonProductUploadVideoData(productId, payload) {
  return http.post(
    onlinePath(`/amazon-products/${productId}/upload-video-data/`),
    payload,
    { timeout: 30000 },
  )
}

export function resetAmazonProductUploadVideo(productId) {
  return http.post(
    onlinePath(`/amazon-products/${productId}/reset-upload-video/`),
    {},
    { timeout: 20000 },
  )
}

export function resetAmazonProductUpload(productId) {
  return http.post(
    onlinePath(`/amazon-products/${productId}/reset-upload/`),
    {},
    { timeout: 20000 },
  )
}

export function updateAmazonProductRestockTest(productId, value) {
  return http.post(
    onlinePath(`/amazon-products/${productId}/restock-test/`),
    { restock_test: value },
    { timeout: 20000 },
  )
}

export function resetAmazonProductRestockTest(productId) {
  return http.post(
    onlinePath(`/amazon-products/${productId}/reset-restock-test/`),
    {},
    { timeout: 20000 },
  )
}

export function updateAmazonProductRestockTestResult(productId, payload) {
  return http.post(
    onlinePath(`/amazon-products/${productId}/restock-test-result/`),
    payload,
    { timeout: 30000 },
  )
}

export function updateAmazonProductAdOpenSwitch(
  productId,
  campaignType,
  value,
) {
  return http.post(
    onlinePath(`/amazon-products/${productId}/ad-open-switch/`),
    {
      campaign_type: campaignType,
      value,
    },
    { timeout: 20000 },
  )
}

export function updateAmazonProductAdOpenFeedback(productId, payload) {
  return http.post(
    onlinePath(`/amazon-products/${productId}/ad-open-feedback/`),
    payload,
    { timeout: 30000 },
  )
}

export function resetAmazonProductAdOpenFeedback(
  productId,
  campaignTypes = [],
) {
  const campaignTypeList = Array.isArray(campaignTypes)
    ? campaignTypes
        .map((value) => String(value || "").trim())
        .filter(Boolean)
    : []
  const payload =
    campaignTypeList.length === 1
      ? { campaign_type: campaignTypeList[0] }
      : campaignTypeList.length > 1
        ? { campaign_types: campaignTypeList }
        : {}
  return http.post(
    onlinePath(`/amazon-products/${productId}/ad-open-reset/`),
    payload,
    { timeout: 20000 },
  )
}

export function updateAmazonProductUploadData(productId, payload) {
  return http.post(
    onlinePath(`/amazon-products/${productId}/upload-data/`),
    payload,
    { timeout: 30000 },
  )
}

export function updateAmazonProductAdOpenKeywords(productId, keywords) {
  return http.post(
    onlinePath(`/amazon-products/${productId}/ad-open-keywords/`),
    { keywords },
    { timeout: 30000 },
  )
}

export function updateAmazonProductSummary(productId, payload) {
  return http.post(
    onlinePath(`/amazon-products/${productId}/edit/`),
    payload,
    { timeout: 30000 },
  )
}

export function deleteAmazonProductSummary(productId) {
  return http.post(
    onlinePath(`/amazon-products/${productId}/delete/`),
    {},
    { timeout: 30000 },
  )
}

export function updateAmazonProductSampleSource(productId, payload) {
  return http.post(
    onlinePath(`/amazon-products/${productId}/sample-source/`),
    payload,
    { timeout: 30000 },
  )
}

export function retryAmazonListing(productId) {
  return http.post(
    onlinePath('/amazon-listing/retry/'),
    { product_id: productId },
    { timeout: 30000 },
  )
}

export function fetchAmazonListingReview(productId) {
  return http.get(
    onlinePath(`/amazon-products/${productId}/ai-listing-review/`),
    { timeout: 10000 },
  )
}

export function fetchAmazonListingValidationConfig() {
  return http.get(onlinePath('/amazon-listing/validation-config/'), {
    timeout: 10000,
  })
}

export async function fetchAiProviderBalance() {
  const response = await http.get(onlinePath('/ai-balance/'), {
    timeout: 25000,
  })
  return response.data || {}
}

export async function fetchAmazonProductFilterOptions() {
  const now = Date.now()
  if (
    filterOptionsCache &&
    now - filterOptionsCacheTime < FILTER_OPTIONS_CACHE_TTL_MS
  ) {
    return filterOptionsCache
  }
  if (filterOptionsRequest) return filterOptionsRequest

  filterOptionsRequest = http
    .get(onlinePath('/amazon-product-filter-options/'), {
      timeout: 30000,
    })
    .then((response) => {
      filterOptionsCache = Array.isArray(response.data?.rows)
        ? response.data.rows
        : []
      filterOptionsCacheTime = Date.now()
      return filterOptionsCache
    })
    .finally(() => {
      filterOptionsRequest = null
    })
  return filterOptionsRequest
}

export async function fetchAmazonImportDropdownOptions() {
  const now = Date.now()
  if (
    importDropdownOptionsCache &&
    now - importDropdownOptionsCacheTime <
      IMPORT_DROPDOWN_OPTIONS_CACHE_TTL_MS
  ) {
    return importDropdownOptionsCache
  }
  if (importDropdownOptionsRequest) return importDropdownOptionsRequest

  importDropdownOptionsRequest = http
    .get(onlinePath('/amazon-import-dropdown-options/'), {
      timeout: 30000,
    })
    .then((response) => {
      importDropdownOptionsCache =
        response.data && typeof response.data === 'object'
          ? response.data
          : {}
      importDropdownOptionsCacheTime = Date.now()
      return importDropdownOptionsCache
    })
    .finally(() => {
      importDropdownOptionsRequest = null
    })
  return importDropdownOptionsRequest
}

export async function fetchLingxingAdConfigs() {
  const response = await http.get(onlinePath('/lingxing-ad-configs/'), {
    timeout: 30000,
  })
  return Array.isArray(response.data?.rows) ? response.data.rows : []
}

export async function fetchRpaFeedbackHistory({ start, end } = {}) {
  const response = await http.get(
    onlinePath('/rpa-feedback-history/'),
    {
      params: { start, end },
      timeout: 30000,
    },
  )
  return {
    start: response.data?.start || '',
    end: response.data?.end || '',
    snapshots: Array.isArray(response.data?.snapshots)
      ? response.data.snapshots
      : [],
    tasks: Array.isArray(response.data?.tasks)
      ? response.data.tasks
      : [],
  }
}

export async function fetchAmazonProductPrompt(productId) {
  const response = await http.get(
    onlinePath(`/amazon-products/${productId}/ai-listing-prompt/`),
    { timeout: 20000 },
  )
  return response.data?.prompt || {}
}

export function downloadAmazonListingExport(filters = {}) {
  return http.get(onlinePath('/amazon-products/export/'), {
    params: filters,
    responseType: 'blob',
    timeout: 120000,
  })
}

export function fetchOnlinePreferenceTemplates(
  templateType,
  tableKey,
) {
  return http.get('/column-templates/', {
    params: {
      template_type: templateType,
      table_key: tableKey,
    },
  })
}

export function createOnlinePreferenceTemplate(payload) {
  return http.post('/column-templates/', payload)
}

export function updateOnlinePreferenceTemplate(id, payload) {
  return http.patch(`/column-templates/${id}/`, payload)
}

export function deleteOnlinePreferenceTemplate(id) {
  return http.delete(`/column-templates/${id}/`)
}
