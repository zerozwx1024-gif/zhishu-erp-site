export const ONLINE_AUTO_REFRESH_INTERVAL_MS = 10_000

export function canRunOnlineAutoRefresh({
  componentActive = false,
  visibilityState = "visible",
  loading = false,
  uploading = false,
  sheetKey = "",
} = {}) {
  if (!componentActive || visibilityState === "hidden") return false
  if (loading || uploading) return false
  return Boolean(sheetKey && sheetKey !== "rpa-charts")
}
