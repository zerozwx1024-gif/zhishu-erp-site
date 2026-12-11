export const AD_SWITCH_FIELDS = Object.freeze([
  "sp_auto_fixed",
  "sp_auto_pick",
  "sp_manual_asin",
  "sp_manual_keyword",
  "sd_asin",
  "sd_audience",
])

function text(value) {
  return value === null || value === undefined
    ? ""
    : String(value).trim()
}

export function productFlowMode(row = {}) {
  const aiListing = text(row.ai_listing)
  const uploadStore = text(row.upload_store)
  const restockTest = text(row.restock_test)

  if (aiListing === "开") return "ai"
  if (aiListing !== "关") return "invalid"
  if (uploadStore === "开") return "upload"
  if (uploadStore !== "关") return "invalid"
  if (restockTest === "开") return "restock"
  if (restockTest !== "关") return "invalid"
  if (AD_SWITCH_FIELDS.some((field) => text(row[field]) === "开")) {
    return "ad"
  }
  return "idle"
}

export function manualListingEnabled(row = {}) {
  return productFlowMode(row) === "upload"
}

export function adOnlyEnabled(row = {}) {
  return productFlowMode(row) === "ad"
}

export function normalizeProductAsin(value) {
  const asin = text(value).toUpperCase()
  return /^B[A-Z0-9]{9}$/.test(asin) ? asin : ""
}
