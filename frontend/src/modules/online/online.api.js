import http from '@/shared/api/http'

export const ONLINE_API_BASE = import.meta.env.VITE_ONLINE_API_BASE || '/online'

function onlinePath(path) {
  return `${ONLINE_API_BASE}${path}`
}

export function uploadAmazonImportFile(file) {
  const formData = new FormData()
  formData.append('file', file)
  return http.post(onlinePath('/amazon-import/upload/'), formData, {
    timeout: 120000,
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

export async function fetchAmazonImportView({
  page = 1,
  pageSize = 20,
  filters = {},
} = {}) {
  const common = { page, page_size: pageSize, paged: 1 }
  const products = await http.get(onlinePath('/amazon-products/'), {
    params: { ...common, ...filters },
    timeout: 20000,
  })
  const productPage = pagedData(products)
  return {
    products: productPage.results,
    productCount: productPage.count,
    batches: [],
    errors: [],
  }
}

export async function fetchAmazonBatches({ page = 1, pageSize = 20 } = {}) {
  const response = await http.get(onlinePath('/amazon-import-batches/'), {
    params: { page, page_size: pageSize },
    timeout: 20000,
  })
  return pagedData(response)
}

export async function fetchAmazonErrors({
  page = 1,
  pageSize = 20,
  batchId = null,
} = {}) {
  const response = await http.get(onlinePath('/amazon-import-errors/'), {
    params: {
      page,
      page_size: pageSize,
      batch_id: batchId || undefined,
    },
    timeout: 20000,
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

export function resetAmazonProductAdOpenFeedback(productId, campaignType) {
  return http.post(
    onlinePath(`/amazon-products/${productId}/ad-open-reset/`),
    { campaign_type: campaignType },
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
  const response = await http.get(onlinePath('/amazon-product-filter-options/'), {
    timeout: 30000,
  })
  return Array.isArray(response.data?.rows) ? response.data.rows : []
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
