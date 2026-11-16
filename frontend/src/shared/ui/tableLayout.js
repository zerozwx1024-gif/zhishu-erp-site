export const TABLE_LAYOUT_REFRESH_EVENT = 'erp:table-layout-refresh'
export const TABLE_SCROLL_SYNC_EVENT = 'erp:table-scroll-sync'

export function refreshTableColumnLayouts() {
  if (typeof window === 'undefined') return
  window.dispatchEvent(new Event(TABLE_LAYOUT_REFRESH_EVENT))
}

export function syncTableScrollPositions() {
  if (typeof window === 'undefined') return
  window.dispatchEvent(new Event(TABLE_SCROLL_SYNC_EVENT))
}
