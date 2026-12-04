<script setup>
import { onBeforeUnmount, onMounted, ref } from "vue";

import {
  applyStructuredCellClass,
  findTruncatedElement,
  getCellDisplayText,
} from "./tableTextOverflow";
import {
  TABLE_LAYOUT_REFRESH_EVENT,
} from "@/shared/ui/tableLayout";

const OPEN_DELAY = 260;

const visible = ref(false);
const text = ref("");
const reference = ref(null);
let activeCell = null;
let pendingCell = null;
let openTimer = null;
let closeTimer = null;
let scanFrame = 0;
let scrollingUntil = 0;
let tableMutationObserver = null;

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

function scanStructuredCells() {
  const tables = document.querySelectorAll(".el-table");
  tables.forEach((table) => {
    table
      .querySelectorAll("td.el-table__cell")
      .forEach((cell) => applyStructuredCellClass(cell));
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
  tableMutationObserver = new MutationObserver((mutations) => {
    const hasTableMutation = mutations.some((mutation) =>
      Array.from(mutation.addedNodes).some(
        (node) =>
          node instanceof Element &&
          (node.matches(".el-table, .el-table *") ||
            Boolean(node.querySelector(".el-table"))),
      ),
    );
    if (hasTableMutation) scheduleStructuredCellScan();
  });
  tableMutationObserver.observe(document.body, {
    childList: true,
    subtree: true,
  });
  scheduleStructuredCellScan();
});

onBeforeUnmount(() => {
  closePopover();
  if (scanFrame) window.cancelAnimationFrame(scanFrame);
  tableMutationObserver?.disconnect();
  tableMutationObserver = null;
  document.removeEventListener("mouseover", handleMouseOver, true);
  document.removeEventListener("mouseout", handleMouseOut, true);
  document.removeEventListener("scroll", handleScroll, true);
  window.removeEventListener("resize", handleResize);
  window.removeEventListener(
    TABLE_LAYOUT_REFRESH_EVENT,
    handleTableLayoutRefresh,
  );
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
