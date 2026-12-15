export function shouldRefreshParentSheet(sheetKey = "") {
  return Boolean(sheetKey && sheetKey !== "rpa-charts")
}

export function canRunOnlineAutoRefresh({
  componentActive = false,
  visibilityState = "visible",
  loading = false,
  refreshing = false,
  uploading = false,
  sheetKey = "",
} = {}) {
  if (!componentActive || visibilityState === "hidden") return false
  if (loading || refreshing || uploading) return false
  return Boolean(sheetKey)
}
