<script setup>
import { onBeforeUnmount, onMounted, ref } from "vue";

import {
  applyStructuredCellClass,
  distributeColumnWidths,
  findTruncatedElement,
  getCellDisplayText,
  protectShortHeaderWidth,
  selectTableColumnWidth,
} from "./tableTextOverflow";
import {
  TABLE_LAYOUT_REFRESH_EVENT,
  TABLE_SCROLL_SYNC_EVENT,
} from "@/shared/ui/tableLayout";
import {
  applyCachedColumnWidths,
  cacheColumnWidths,
  cachedColumnWidthsOf,
} from "@/shared/ui/columnResize";

const OPEN_DELAY = 260;
const MAX_MEASURED_ROWS = 40;

const visible = ref(false);
const text = ref("");
const reference = ref(null);
let activeCell = null;
let pendingCell = null;
let openTimer = null;
let closeTimer = null;
let scanFrame = 0;
let measureContext = null;
let scrollingUntil = 0;
const tableColumnWidths = new WeakMap();
const tableLayoutSignatures = new WeakMap();

function clearOpenTimer() {
  if (!openTimer) return;
  window.clearTimeout(openTimer);
  openTimer = null;
}

function clearCloseTimer() {
  if (!closeTimer) return;
  window.clearTimeout(closeTimer);
  closeTimer = null;
}

function cancelClose() {
  clearCloseTimer();
}

function scheduleClose() {
  clearCloseTimer();
  closeTimer = window.setTimeout(() => {
    closeTimer = null;
    closePopover();
  }, 120);
}

function closePopover() {
  clearOpenTimer();
  clearCloseTimer();
  pendingCell = null;
  activeCell = null;
  visible.value = false;
  reference.value = null;
}

function handleCellEnter(cell) {
  if (cell === activeCell || cell === pendingCell) return;
  closePopover();
  pendingCell = cell;

  openTimer = window.setTimeout(() => {
    openTimer = null;
    pendingCell = null;
    if (!cell.isConnected || !findTruncatedElement(cell)) return;

    const displayText = getCellDisplayText(cell);
    if (!displayText) return;

    activeCell = cell;
    text.value = displayText;
    reference.value = cell;
    visible.value = true;
  }, OPEN_DELAY);
}

function handleMouseOver(event) {
  if (!(event.target instanceof Element)) return;
  if (event.target.closest(".table-cell-text-popover")) {
    cancelClose();
    return;
  }
  const cell = event.target.closest(
    "td.el-table__cell, th.el-table__cell",
  );
  if (!cell) return;
  if (cell === activeCell || cell === pendingCell) return;
  if (performance.now() < scrollingUntil) return;
  applyStructuredCellClass(cell);
  if (cell.querySelector("[data-rich-preview]")) return;
  handleCellEnter(cell);
}

function handleMouseOut(event) {
  if (!(event.target instanceof Element)) return;
  const popover = event.target.closest(".table-cell-text-popover");
  if (popover) {
    const related = event.relatedTarget;
    if (!(related instanceof Node) || !popover.contains(related)) {
      scheduleClose();
    }
    return;
  }
  const cell = event.target.closest(
    "td.el-table__cell, th.el-table__cell",
  );
  if (!cell) return;

  const related = event.relatedTarget;
  if (related instanceof Node && cell.contains(related)) return;
  if (
    related instanceof Element &&
    related.closest(".table-cell-text-popover")
  ) {
    return;
  }
  if (cell === pendingCell || cell === activeCell) scheduleClose();
}

function handleScroll(event) {
  if (!(event.target instanceof Element)) return;
  if (event.target.closest(".table-cell-text-popover")) {
    return;
  }
  if (!event.target.closest(".el-table")) return;
  scrollingUntil = performance.now() + 120;
  if (visible.value || pendingCell) closePopover();
}

function handleResize() {
  if (visible.value || pendingCell) closePopover();
  scheduleStructuredCellScan();
}

function handleTableLayoutRefresh() {
  scheduleStructuredCellScan();
}

function handleTableScrollSync() {
  document.querySelectorAll(".el-table").forEach((table) => {
    syncTableScrollPosition(table);
    const widths = tableColumnWidths.get(table);
    if (widths) applyFixedColumnOffsets(table, widths, true);
  });
}

function tableLayoutSignature(table) {
  const rows = table.querySelectorAll(
    ".el-table__body-wrapper tr.el-table__row",
  );
  if (!rows.length) return "empty";
  const first = rows[0];
  const last = rows[rows.length - 1];
  return [
    rows.length,
    first.dataset.rowKey || "",
    last.dataset.rowKey || "",
    first.cells.length,
  ].join(":");
}

function scanStructuredCells() {
  const tables = document.querySelectorAll(".el-table");
  tables.forEach((table) => {
    const signature = tableLayoutSignature(table);
    if (tableLayoutSignatures.get(table) === signature) return;
    tableLayoutSignatures.set(table, signature);
    table
      .querySelectorAll("td.el-table__cell")
      .forEach((cell) => applyStructuredCellClass(cell));
    fitTableColumnWidths(table);
  });
}

function scheduleStructuredCellScan() {
  if (scanFrame) return;
  scanFrame = window.requestAnimationFrame(() => {
    scanFrame = window.requestAnimationFrame(() => {
      scanFrame = 0;
      scanStructuredCells();
    });
  });
}

function sampleRowsForMeasurement(rows) {
  if (rows.length <= MAX_MEASURED_ROWS) return rows;
  const sampled = [];
  const step = (rows.length - 1) / (MAX_MEASURED_ROWS - 1);
  for (let index = 0; index < MAX_MEASURED_ROWS; index += 1) {
    sampled.push(rows[Math.round(index * step)]);
  }
  return sampled;
}

function getTagCellRequiredWidth(cell) {
  const content = cell.querySelector(":scope > .cell");
  const tags = Array.from(content?.querySelectorAll(".el-tag") || []);
  const icons = Array.from(
    content?.querySelectorAll("[data-table-status-icon]") || [],
  );
  const details = Array.from(
    content?.querySelectorAll("[data-table-status-detail]") || [],
  );
  if (!content || (!tags.length && !icons.length && !details.length)) {
    return 0;
  }

  const contentStyle = window.getComputedStyle(content);
  const statusCell = icons[0]?.closest(".table-status-cell");
  const layoutStyle = statusCell
    ? window.getComputedStyle(statusCell)
    : contentStyle;
  const paddingWidth =
    (Number.parseFloat(contentStyle.paddingLeft) || 0) +
    (Number.parseFloat(contentStyle.paddingRight) || 0);
  const gap = Number.parseFloat(layoutStyle.columnGap) || 0;
  let width =
    paddingWidth +
    Math.max(0, tags.length + icons.length + details.length - 1) * gap;

  tags.forEach((tag) => {
    const style = window.getComputedStyle(tag);
    width +=
      tag.scrollWidth +
      (Number.parseFloat(style.marginLeft) || 0) +
      (Number.parseFloat(style.marginRight) || 0);
  });

  icons.forEach((icon) => {
    const style = window.getComputedStyle(icon);
    const renderedWidth = icon.getBoundingClientRect().width;
    width +=
      (renderedWidth ||
        Number.parseFloat(style.width) ||
        Number.parseFloat(style.fontSize) ||
        16) +
      (Number.parseFloat(style.marginLeft) || 0) +
      (Number.parseFloat(style.marginRight) || 0);
  });

  details.forEach((detail) => {
    width += getMeasuredTextWidth(
      detail,
      getCellDisplayText(detail),
    );
  });

  return Math.ceil(width + 6);
}

function getMeasuredTextWidth(element, text) {
  if (!text) return 0;
  if (!measureContext) {
    measureContext = document.createElement("canvas").getContext("2d");
  }
  if (!measureContext) return text.length * 14;

  const style = window.getComputedStyle(element);
  measureContext.font = [
    style.fontStyle,
    style.fontWeight,
    style.fontSize,
    style.fontFamily,
  ].join(" ");
  const padding =
    (Number.parseFloat(style.paddingLeft) || 0) +
    (Number.parseFloat(style.paddingRight) || 0);
  return Math.ceil(measureContext.measureText(text).width + padding + 8);
}

function getCellTextWidth(cell) {
  const content = cell.querySelector(":scope > .cell") || cell;
  return getMeasuredTextWidth(content, getCellDisplayText(cell));
}

function getColumnWidth(table, columnIndex, headerCells, rows) {
  let requiredWidth = 0;
  let hasTag = false;
  let hasStatusDetail = false;

  rows.forEach((row) => {
    const cell = row.cells[columnIndex];
    if (!cell) return;
    requiredWidth = Math.max(requiredWidth, getCellTextWidth(cell));
    const hasStatusContent = Boolean(
      cell.querySelector(
        "[data-table-status-icon], [data-table-status-detail]",
      ),
    );
    hasStatusDetail ||= Boolean(
      cell.querySelector("[data-table-status-detail]"),
    );
    if (
      !cell.classList.contains("table-cell--tag-value") &&
      !hasStatusContent
    ) {
      return;
    }
    hasTag = true;
    requiredWidth = Math.max(
      requiredWidth,
      getTagCellRequiredWidth(cell),
    );
  });

  const selectedWidth = selectTableColumnWidth(Math.ceil(requiredWidth));
  const headerCell = headerCells[columnIndex];
  let headerRequiredWidth = 0;
  if (headerCell) {
    const headerContent =
      headerCell.querySelector(":scope > .cell") || headerCell;
    headerRequiredWidth = getMeasuredTextWidth(
      headerContent,
      getCellDisplayText(headerCell),
    );
  }
  return {
    hasTag: hasTag && !hasStatusDetail,
    width: protectShortHeaderWidth(
      selectedWidth,
      headerRequiredWidth,
    ),
  };
}

function setTableColumnWidths(table, widths) {
  tableColumnWidths.set(table, widths);
  const widthSignature = widths.join(",");
  const totalWidth = widths.reduce((sum, width) => sum + width, 0);
  const columnGroups = Array.from(table.querySelectorAll("colgroup"));
  const needsColumnLayout = columnGroups.some(
    (group) => group.dataset.columnLayout !== widthSignature,
  );

  if (needsColumnLayout) {
    columnGroups.forEach((group) => {
      widths.forEach((width, index) => {
        const column = group.children[index];
        if (!column) return;
        column.style.width = `${width}px`;
        column.setAttribute("width", String(width));
      });
      group.dataset.columnLayout = widthSignature;
    });
  }

  const tableWidth = `${totalWidth}px`;
  table
    .querySelectorAll(
      ".el-table__header, .el-table__body, .el-table__footer",
    )
    .forEach((tableElement) => {
      if (tableElement.style.width !== tableWidth) {
        tableElement.style.width = tableWidth;
      }
    });

  table
    .querySelectorAll(
      ".el-table__header-wrapper tr, .el-table__body-wrapper tr, .el-table__footer-wrapper tr",
    )
    .forEach((row) => {
      Array.from(row.cells).forEach((cell, index) => {
        const widthValue = widths[index] || 0;
        const width = `${widthValue}px`;
        if (cell.style.width !== width) cell.style.width = width;
        if (cell.style.minWidth !== width) cell.style.minWidth = width;
        if (cell.style.maxWidth !== width) cell.style.maxWidth = width;
      });
    });
  applyFixedColumnOffsets(table, widths);
  syncTableScrollPosition(table);
}

function syncTableScrollPosition(table) {
  const scrollLeft = table.querySelector(".el-scrollbar__wrap")?.scrollLeft || 0;
  const headerWrapper = table.querySelector(".el-table__header-wrapper");
  const footerWrapper = table.querySelector(".el-table__footer-wrapper");
  if (headerWrapper && headerWrapper.scrollLeft !== scrollLeft) {
    headerWrapper.scrollLeft = scrollLeft;
  }
  if (footerWrapper && footerWrapper.scrollLeft !== scrollLeft) {
    footerWrapper.scrollLeft = scrollLeft;
  }
}

function applyFixedColumnOffsets(table, widths, useRenderedWidths = false) {
  const headerCells = useRenderedWidths
    ? Array.from(
        table.querySelectorAll(
          ".el-table__header-wrapper tr:first-child th.el-table__cell",
        ),
      )
    : [];
  const offsetWidths = useRenderedWidths
    ? widths.map((width, index) => {
        const renderedWidth = headerCells[index]?.getBoundingClientRect().width;
        return renderedWidth > 0 ? renderedWidth : width;
      })
    : widths;
  const offsetSignature = [
    offsetWidths.join(","),
    tableLayoutSignature(table),
  ].join("|");
  if (table.dataset.fixedOffsetSignature === offsetSignature) return;
  table.dataset.fixedOffsetSignature = offsetSignature;

  const rows = table.querySelectorAll(
    ".el-table__header-wrapper tr, .el-table__body-wrapper tr, .el-table__footer-wrapper tr",
  );
  rows.forEach((row) => {
    const cells = Array.from(row.cells);

    let left = 0;
    cells.forEach((cell, index) => {
      if (!cell.classList.contains("el-table-fixed-column--left")) {
        return;
      }
      const nextLeft = `${left}px`;
      if (cell.style.left !== nextLeft) cell.style.left = nextLeft;
      left += offsetWidths[index] || 0;
    });

    let right = 0;
    for (let index = cells.length - 1; index >= 0; index -= 1) {
      const cell = cells[index];
      if (!cell.classList.contains("el-table-fixed-column--right")) {
        continue;
      }
      const nextRight = `${right}px`;
      if (cell.style.right !== nextRight) cell.style.right = nextRight;
      right += offsetWidths[index] || 0;
    }
  });
}

function fitTableColumnWidths(table) {
  if (applyCachedColumnWidths(table)) {
    const widths = cachedColumnWidthsOf(table);
    if (widths) {
      tableColumnWidths.set(table, widths);
      applyFixedColumnOffsets(table, widths, true);
      syncTableScrollPosition(table);
    }
    return;
  }
  const allRows = Array.from(
    table.querySelectorAll(".el-table__body-wrapper tr.el-table__row"),
  );
  if (!allRows.length) return;
  const rows = sampleRowsForMeasurement(allRows);
  const headerCells = Array.from(
    table.querySelectorAll(
      ".el-table__header-wrapper th.el-table__cell",
    ),
  );
  const columnCount = Math.max(
    headerCells.length,
    rows[0]?.cells.length || 0,
  );
  if (!columnCount) return;

  const widths = [];
  for (let index = 0; index < columnCount; index += 1) {
    widths.push(
      getColumnWidth(table, index, headerCells, rows).width,
    );
  }
  const scrollWrap = table.querySelector(".el-scrollbar__wrap");
  const containerWidth = scrollWrap?.clientWidth || 0;
  const distributedWidths = distributeColumnWidths(
    widths,
    containerWidth,
  );
  setTableColumnWidths(table, distributedWidths);
  cacheColumnWidths(table, distributedWidths);
}

onMounted(() => {
  document.addEventListener("mouseover", handleMouseOver, true);
  document.addEventListener("mouseout", handleMouseOut, true);
  document.addEventListener("scroll", handleScroll, {
    capture: true,
    passive: true,
  });
  window.addEventListener("resize", handleResize);
  window.addEventListener(
    TABLE_LAYOUT_REFRESH_EVENT,
    handleTableLayoutRefresh,
  );
  window.addEventListener(TABLE_SCROLL_SYNC_EVENT, handleTableScrollSync);
  scheduleStructuredCellScan();
});

onBeforeUnmount(() => {
  closePopover();
  if (scanFrame) window.cancelAnimationFrame(scanFrame);
  document.removeEventListener("mouseover", handleMouseOver, true);
  document.removeEventListener("mouseout", handleMouseOut, true);
  document.removeEventListener("scroll", handleScroll, true);
  window.removeEventListener("resize", handleResize);
  window.removeEventListener(
    TABLE_LAYOUT_REFRESH_EVENT,
    handleTableLayoutRefresh,
  );
  window.removeEventListener(TABLE_SCROLL_SYNC_EVENT, handleTableScrollSync);
});
</script>

<template>
  <el-popover
    v-if="reference"
    :visible="visible"
    trigger="manual"
    virtual-triggering
    :virtual-ref="reference"
    placement="top-start"
    :fallback-placements="['bottom-start', 'left-start', 'right-start']"
    :width="520"
    :show-after="0"
    :hide-after="0"
    :enterable="true"
    popper-class="table-cell-text-popover"
  >
    <div class="table-cell-text-popover__content">
      {{ text }}
    </div>
  </el-popover>
</template>
