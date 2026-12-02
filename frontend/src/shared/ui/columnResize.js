import { TABLE_LAYOUT_REFRESH_EVENT } from "./tableLayout"
import {
  fixedColumnIndexesFromHeader,
  fitColumnWidths,
} from "./tableAutoWidth"

const COLUMN_WIDTH_CACHE_KEY = "erp:online-column-widths:v2"
const LEGACY_COLUMN_WIDTH_CACHE_KEY = "erp:online-column-widths:v1"
const MIN_COLUMN_WIDTH = 60
const RESIZE_EDGE_SIZE = 12

function readWidthCache() {
  if (typeof window === "undefined") return {}
  try {
    window.sessionStorage.removeItem(LEGACY_COLUMN_WIDTH_CACHE_KEY)
    const value = JSON.parse(
      window.sessionStorage.getItem(COLUMN_WIDTH_CACHE_KEY) || "{}",
    )
    return value && typeof value === "object" && !Array.isArray(value)
      ? value
      : {}
  } catch {
    return {}
  }
}

const widthCache = readWidthCache()

function persistWidthCache() {
  if (typeof window === "undefined") return
  try {
    window.sessionStorage.setItem(
      COLUMN_WIDTH_CACHE_KEY,
      JSON.stringify(widthCache),
    )
  } catch {
    // Keep the in-memory cache when session storage is unavailable.
  }
}

function tableCacheKey(table) {
  if (!table.dataset.columnWidthCacheKey) {
    table.dataset.columnWidthCacheKey =
      defaultTableCacheKey()
  }
  return table.dataset.columnWidthCacheKey
}

function defaultTableCacheKey() {
  const hashPath = window.location.hash
    .replace(/^#/, "")
    .split("?")[0]
  return hashPath || window.location.pathname || "online-table"
}

function tableColumnSignature(table) {
  const headerRow = table.querySelector(
    ".el-table__header-wrapper thead tr, thead tr",
  )
  const cells = headerRow
    ? Array.from(headerRow.children).filter(
        (cell) => cell instanceof HTMLTableCellElement,
      )
    : []
  if (!cells.length) return ""
  return cells
    .map((cell) => {
      const label = cell.textContent?.replace(/\s+/g, " ").trim() || ""
      const fixed =
        cell.classList.contains("el-table-fixed-column--left")
          ? "L"
          : cell.classList.contains("el-table-fixed-column--right")
            ? "R"
            : ""
      return `${label}:${fixed}`
    })
    .join("|")
}

function tableColumnGroups(table) {
  return Array.from(table.querySelectorAll("colgroup"))
}

function currentColumnWidths(table) {
  const group = tableColumnGroups(table)[0]
  if (!group) return []
  return Array.from(group.children).map((column) => {
    const styleWidth = Number.parseFloat(column.style.width)
    if (Number.isFinite(styleWidth) && styleWidth > 0) return styleWidth
    const renderedWidth = Math.round(column.getBoundingClientRect().width)
    if (renderedWidth > 0) return renderedWidth
    const explicit = Number.parseFloat(column.getAttribute("width"))
    return Number.isFinite(explicit) && explicit > 0 ? explicit : 0
  })
}

function applyWidths(table, widths) {
  tableColumnGroups(table).forEach((group) => {
    widths.forEach((width, index) => {
      const column = group.children[index]
      if (!column) return
      const value = `${width}px`
      if (column.style.width !== value) column.style.width = value
      if (column.getAttribute("width") !== String(width)) {
        column.setAttribute("width", String(width))
      }
    })
  })

  table
    .querySelectorAll(
      ".el-table__header-wrapper tr, .el-table__body-wrapper tr, .el-table__footer-wrapper tr",
    )
    .forEach((row) => {
      Array.from(row.cells).forEach((cell, index) => {
        if (!widths[index]) return
        const value = `${widths[index]}px`
        if (cell.style.width !== value) cell.style.width = value
        if (cell.style.minWidth !== value) cell.style.minWidth = value
        if (cell.style.maxWidth !== value) cell.style.maxWidth = value
      })
    })
}

function tableAvailableWidth(table) {
  const body = table.querySelector(
    ".el-table__body-wrapper .el-scrollbar__wrap",
  )
  const width = body?.clientWidth || table.clientWidth
  return Math.max(0, Math.floor(width))
}

function tableFixedColumnIndexes(table) {
  const headerRow = table.querySelector(
    ".el-table__header-wrapper thead tr, thead tr",
  )
  const cells = headerRow
    ? Array.from(headerRow.children).filter(
        (cell) => cell instanceof HTMLTableCellElement,
      )
    : []
  return fixedColumnIndexesFromHeader(cells)
}

function cancelScheduledAutoFit(table) {
  if (table.__onlineColumnAutoFitFrame) {
    window.cancelAnimationFrame(table.__onlineColumnAutoFitFrame)
    delete table.__onlineColumnAutoFitFrame
  }
}

function autoFitColumnWidths(table) {
  if (
    !table.isConnected ||
    table.dataset.columnResizing === "true"
  ) {
    return
  }

  const cachedWidths = cachedColumnWidthsOf(table)
  const measuredWidths = currentColumnWidths(table).filter(
    (width) => Number.isFinite(width) && width > 0,
  )
  if (!table.__onlineColumnBaseWidths) {
    table.__onlineColumnBaseWidths = (
      cachedWidths || measuredWidths
    ).slice()
  }

  const sourceWidths =
    cachedWidths ||
    table.__onlineColumnBaseWidths ||
    measuredWidths
  const widths = fitColumnWidths(
    sourceWidths,
    tableAvailableWidth(table),
    {
      fixedIndexes: tableFixedColumnIndexes(table),
    },
  )
  if (!widths.length) return
  applyWidths(table, widths)
}

function scheduleAutoFit(table) {
  cancelScheduledAutoFit(table)
  table.__onlineColumnAutoFitFrame = window.requestAnimationFrame(() => {
    table.__onlineColumnAutoFitFrame = window.requestAnimationFrame(() => {
      delete table.__onlineColumnAutoFitFrame
      autoFitColumnWidths(table)
    })
  })
}

function isHeaderResizeStart(table, event) {
  const target = event.target
  if (!(target instanceof Element)) return false
  if (target.closest(".el-table__column-resize-proxy")) return true
  const header = target.closest("th.el-table__cell")
  if (!header || !table.contains(header)) return false
  const rect = header.getBoundingClientRect()
  return Math.abs(event.clientX - rect.right) <= RESIZE_EDGE_SIZE
}

function columnIndexForHeader(table, header) {
  const row = header.parentElement
  const headerCells = row
    ? Array.from(row.children).filter(
        (cell) => cell instanceof HTMLTableCellElement,
      )
    : []
  return headerCells.indexOf(header)
}

function stopResizeTracking(table, drag) {
  if (table.__onlineColumnResizePointerMove) {
    window.removeEventListener(
      "pointermove",
      table.__onlineColumnResizePointerMove,
      true,
    )
  }
  if (table.__onlineColumnResizePointerUp) {
    window.removeEventListener(
      "pointerup",
      table.__onlineColumnResizePointerUp,
      true,
    )
  }
  if (table.__onlineColumnResizePointerCancel) {
    window.removeEventListener(
      "pointercancel",
      table.__onlineColumnResizePointerCancel,
      true,
    )
  }
  delete table.dataset.columnResizing
  drag.guide?.remove()
  document.body.style.cursor = ""
  document.body.style.userSelect = ""
}

function finishResize(table, event) {
  const drag = table.__onlineColumnResizeDrag
  if (!drag) return
  table.__onlineColumnResizeDrag = null
  stopResizeTracking(table, drag)

  const delta = event.clientX - drag.startX
  const nextWidth = Math.max(
    MIN_COLUMN_WIDTH,
    Math.round(drag.startWidth + delta),
  )
  const widths = drag.widths.slice()
  widths[drag.index] = nextWidth
  cacheColumnWidths(table, widths)
  window.dispatchEvent(new Event(TABLE_LAYOUT_REFRESH_EVENT))
}

function cancelResize(table) {
  const drag = table.__onlineColumnResizeDrag
  if (!drag) return
  table.__onlineColumnResizeDrag = null
  stopResizeTracking(table, drag)
}

function moveResize(table, event) {
  const drag = table.__onlineColumnResizeDrag
  if (!drag || !drag.guide) return
  const tableRect = table.getBoundingClientRect()
  drag.guide.style.left = `${event.clientX - tableRect.left}px`
}

export function cachedColumnWidthsOf(table) {
  const entry = widthCache[tableCacheKey(table)]
  const signature = tableColumnSignature(table)
  if (
    !entry ||
    !signature ||
    entry.signature !== signature ||
    !Array.isArray(entry.widths)
  ) {
    if (entry) {
      delete widthCache[tableCacheKey(table)]
      persistWidthCache()
    }
    return null
  }
  return entry.widths.slice()
}

export function cacheColumnWidths(table, widths) {
  if (!Array.isArray(widths) || !widths.length) return
  const signature = tableColumnSignature(table)
  if (!signature) return
  widthCache[tableCacheKey(table)] = {
    signature,
    widths: widths.slice(),
  }
  persistWidthCache()
  applyWidths(table, widths)
}

export function applyCachedColumnWidths(table) {
  const widths = cachedColumnWidthsOf(table)
  if (!widths) return false
  applyWidths(table, widths)
  return true
}

export function clearColumnWidthCache() {
  Object.keys(widthCache).forEach((key) => delete widthCache[key])
  persistWidthCache()
  if (typeof window !== "undefined") {
    window.sessionStorage.removeItem(LEGACY_COLUMN_WIDTH_CACHE_KEY)
  }
}

export const onlineColumnResize = {
  mounted(table, binding = {}) {
    table.classList.add("online-column-resize-enabled")
    table.classList.add("online-column-auto-fit")
    table.dataset.columnWidthCacheKey = String(
      binding.value || defaultTableCacheKey(),
    )
    table.__onlineColumnResizePointerDown = (event) => {
      if (event.button !== 0 || !isHeaderResizeStart(table, event)) return
      cancelScheduledAutoFit(table)
      const header = event.target.closest("th.el-table__cell")
      const index = header ? columnIndexForHeader(table, header) : -1
      const widths = currentColumnWidths(table).filter(
        (width) => Number.isFinite(width) && width > 0,
      )
      if (index < 0 || index >= widths.length) return

      event.preventDefault()
      event.stopPropagation()
      const guide = document.createElement("div")
      guide.className = "online-column-resize-guide"
      const tableRect = table.getBoundingClientRect()
      guide.style.left = `${event.clientX - tableRect.left}px`
      table.appendChild(guide)
      table.__onlineColumnResizeDrag = {
        startX: event.clientX,
        startWidth: widths[index],
        widths,
        index,
        guide,
      }
      table.dataset.columnResizing = "true"
      document.body.style.cursor = "col-resize"
      document.body.style.userSelect = "none"
      window.addEventListener(
        "pointermove",
        table.__onlineColumnResizePointerMove,
        true,
      )
      window.addEventListener(
        "pointerup",
        table.__onlineColumnResizePointerUp,
        true,
      )
      window.addEventListener(
        "pointercancel",
        table.__onlineColumnResizePointerCancel,
        true,
      )
    }
    table.__onlineColumnResizePointerMove = (event) => {
      moveResize(table, event)
    }
    table.__onlineColumnResizePointerUp = (event) => {
      finishResize(table, event)
    }
    table.__onlineColumnResizePointerCancel = () => {
      cancelResize(table)
    }
    table.addEventListener(
      "pointerdown",
      table.__onlineColumnResizePointerDown,
      true,
    )
    table.__onlineColumnAutoFitRefresh = () => scheduleAutoFit(table)
    window.addEventListener(
      TABLE_LAYOUT_REFRESH_EVENT,
      table.__onlineColumnAutoFitRefresh,
    )
    if (typeof ResizeObserver !== "undefined") {
      table.__onlineColumnResizeObserver = new ResizeObserver(() => {
        scheduleAutoFit(table)
      })
      table.__onlineColumnResizeObserver.observe(
        table.parentElement || table,
      )
    } else {
      window.addEventListener("resize", table.__onlineColumnAutoFitRefresh)
    }
    scheduleAutoFit(table)
  },
  unmounted(table) {
    table.classList.remove("online-column-resize-enabled")
    table.classList.remove("online-column-auto-fit")
    cancelScheduledAutoFit(table)
    table.__onlineColumnResizeObserver?.disconnect()
    delete table.__onlineColumnResizeObserver
    if (table.__onlineColumnAutoFitRefresh) {
      window.removeEventListener(
        TABLE_LAYOUT_REFRESH_EVENT,
        table.__onlineColumnAutoFitRefresh,
      )
      window.removeEventListener(
        "resize",
        table.__onlineColumnAutoFitRefresh,
      )
      delete table.__onlineColumnAutoFitRefresh
    }
    if (table.__onlineColumnResizePointerDown) {
      table.removeEventListener(
        "pointerdown",
        table.__onlineColumnResizePointerDown,
        true,
      )
      delete table.__onlineColumnResizePointerDown
    }
    if (table.__onlineColumnResizePointerUp) {
      window.removeEventListener(
        "pointerup",
        table.__onlineColumnResizePointerUp,
        true,
      )
      delete table.__onlineColumnResizePointerUp
    }
    if (table.__onlineColumnResizePointerMove) {
      window.removeEventListener(
        "pointermove",
        table.__onlineColumnResizePointerMove,
        true,
      )
      delete table.__onlineColumnResizePointerMove
    }
    if (table.__onlineColumnResizePointerCancel) {
      window.removeEventListener(
        "pointercancel",
        table.__onlineColumnResizePointerCancel,
        true,
      )
      delete table.__onlineColumnResizePointerCancel
    }
    table.__onlineColumnResizeDrag?.guide?.remove()
    delete table.__onlineColumnResizeDrag
  },
}
