const LEGACY_COLUMN_WIDTH_CACHE_KEYS = [
  "erp:online-column-widths:v1",
  "erp:online-column-widths:v2",
]

export function clearColumnWidthCache() {
  if (typeof window === "undefined") return
  LEGACY_COLUMN_WIDTH_CACHE_KEYS.forEach((key) => {
    window.sessionStorage.removeItem(key)
  })
}

// Element Plus tables do not expose a stable runtime column-resize API.
// Keep the directive for template compatibility, but delegate resizing to
// ProTable/vxe-table, which owns its column model and fixed-column offsets.
export const onlineColumnResize = {
  mounted() {},
  unmounted() {},
}
