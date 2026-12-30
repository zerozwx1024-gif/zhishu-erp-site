<script setup>
import {
  Download,
  Operation,
  ScaleToOriginal,
  Search,
} from "@element-plus/icons-vue"
import { ElMessage } from "element-plus"
import { ref } from "vue"

import OnlineColumnDialog from "./OnlineColumnDialog.vue"
import OnlineColumnControlDialog from "./OnlineColumnControlDialog.vue"
import OnlineColumnWidthDialog from "./OnlineColumnWidthDialog.vue"
import {
  expandExportColumns,
  tableExportCellValue,
} from "./online-table-columns"

const props = defineProps({
  columns: {
    type: Array,
    default: () => [],
  },
  exportColumns: {
    type: Array,
    default: () => [],
  },
  exportPresets: {
    type: Array,
    default: () => [],
  },
  exportExpansions: {
    type: Object,
    default: () => ({}),
  },
  exportDefaultAll: {
    type: Boolean,
    default: false,
  },
  rows: {
    type: Array,
    default: () => [],
  },
  hiddenKeys: {
    type: Array,
    default: () => [],
  },
  exportHiddenKeys: {
    type: Array,
    default: () => [],
  },
  pinnedKeys: {
    type: Array,
    default: () => [],
  },
  rightPinnedKeys: {
    type: Array,
    default: () => [],
  },
  columnOrder: {
    type: Array,
    default: () => [],
  },
  columnWidths: {
    type: Object,
    default: () => ({}),
  },
  columnControls: {
    type: Object,
    default: () => ({}),
  },
  columnControlColumns: {
    type: Array,
    default: () => [],
  },
  defaultColumnControls: {
    type: Object,
    default: () => ({}),
  },
  defaultPinnedKeys: {
    type: Array,
    default: () => [],
  },
  defaultRightPinnedKeys: {
    type: Array,
    default: () => [],
  },
  defaultColumnOrder: {
    type: Array,
    default: () => [],
  },
  defaultColumnWidths: {
    type: Object,
    default: () => ({}),
  },
  templateKey: {
    type: String,
    default: "",
  },
  fileName: {
    type: String,
    default: "online-table",
  },
  sheetName: {
    type: String,
    default: "数据",
  },
  getValue: {
    type: Function,
    default: null,
  },
  loadRows: {
    type: Function,
    default: null,
  },
  totalRows: {
    type: Number,
    default: 0,
  },
})

const emit = defineEmits([
  "update:hiddenKeys",
  "update:exportHiddenKeys",
  "update:pinnedKeys",
  "update:rightPinnedKeys",
  "update:columnOrder",
  "update:columnWidths",
  "update:columnControls",
])

const columnDialogVisible = ref(false)
const widthDialogVisible = ref(false)
const exportDialogVisible = ref(false)
const controlDialogVisible = ref(false)
const exporting = ref(false)

function safeFileName() {
  const base = String(props.fileName || "online-table")
    .replace(/[\\/:*?"<>|]+/g, "-")
    .replace(/\s+/g, "-")
    .replace(/-+/g, "-")
    .replace(/^-|-$/g, "")
  const stamp = new Date()
    .toISOString()
    .slice(0, 19)
    .replace(/[-:T]/g, "")
  return `${base || "online-table"}_${stamp}.xlsx`
}

function excelValue(row, column) {
  if (typeof column?.getValue === "function") {
    return tableExportCellValue(column.getValue(row))
  }
  const value = props.getValue
    ? props.getValue(row, column)
    : row?.[column.key]
  return tableExportCellValue(value)
}

function saveColumnSettings({
  hiddenKeys,
  pinnedKeys,
  rightPinnedKeys,
  columnOrder,
}) {
  emit("update:hiddenKeys", hiddenKeys)
  emit("update:pinnedKeys", pinnedKeys)
  emit("update:rightPinnedKeys", rightPinnedKeys)
  emit("update:columnOrder", columnOrder)
  columnDialogVisible.value = false
}

function saveExportSettings({ hiddenKeys }) {
  emit("update:exportHiddenKeys", hiddenKeys)
  exportDialogVisible.value = false
  void exportExcel(hiddenKeys)
}

function saveColumnWidths({ columnWidths }) {
  emit("update:columnWidths", columnWidths)
  widthDialogVisible.value = false
}

function saveColumnControls(columnControls) {
  emit("update:columnControls", columnControls)
  controlDialogVisible.value = false
}

async function exportExcel(hiddenKeys = props.exportHiddenKeys) {
  if (exporting.value) return
  const selectedColumns = props.columns.filter(
    (column) => !hiddenKeys.includes(column.key),
  )
  const columns = expandExportColumns(
    selectedColumns,
    props.exportExpansions,
  )
  if (!columns.length) {
    ElMessage.warning("请至少选择一个导出列")
    return
  }
  if (!props.loadRows && !props.rows.length) {
    ElMessage.warning("当前没有可导出的数据")
    return
  }

  exporting.value = true
  try {
    let exportRows = props.rows
    let truncated = false
    if (props.loadRows) {
      const result = await props.loadRows()
      exportRows = Array.isArray(result) ? result : result?.rows || []
      truncated = Boolean(result?.truncated)
    }
    if (!exportRows.length) {
      ElMessage.warning("当前筛选条件下没有可导出的数据")
      return
    }

    const module = await import("exceljs")
    const ExcelJS = module.default || module
    const workbook = new ExcelJS.Workbook()
    workbook.creator = "指数 ERP"
    workbook.created = new Date()
    const worksheet = workbook.addWorksheet(props.sheetName || "数据", {
      views: [{ state: "frozen", ySplit: 1 }],
    })
    worksheet.columns = columns.map((column) => ({
      key: column.key,
      header: column.label,
      width: Math.min(42, Math.max(12, String(column.label || "").length * 2 + 4)),
    }))
    worksheet.addRows(
      exportRows.map((row) =>
        Object.fromEntries(
          columns.map((column) => [column.key, excelValue(row, column)]),
        ),
      ),
    )
    const header = worksheet.getRow(1)
    header.font = { bold: true, color: { argb: "FFFFFFFF" } }
    header.fill = {
      type: "pattern",
      pattern: "solid",
      fgColor: { argb: "FF2F5597" },
    }
    header.alignment = { vertical: "middle", horizontal: "center" }
    header.height = 24
    worksheet.eachRow((row, rowNumber) => {
      if (rowNumber === 1) return
      row.alignment = { vertical: "top", wrapText: true }
    })
    worksheet.autoFilter = {
      from: { row: 1, column: 1 },
      to: { row: 1, column: columns.length },
    }
    const buffer = await workbook.xlsx.writeBuffer()
    const url = URL.createObjectURL(
      new Blob([buffer], {
        type: "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
      }),
    )
    const link = document.createElement("a")
    link.href = url
    link.download = safeFileName()
    document.body.appendChild(link)
    link.click()
    link.remove()
    window.setTimeout(() => URL.revokeObjectURL(url), 1000)
    if (truncated) {
      ElMessage.warning(
        `已导出前 ${exportRows.length} 条数据、${columns.length} 个字段；数据量超过单次导出上限`,
      )
    } else {
      ElMessage.success(
        `已导出 ${exportRows.length} 条数据、${columns.length} 个字段`,
      )
    }
  } catch (error) {
    ElMessage.error(error?.message || "导出失败")
  } finally {
    exporting.value = false
  }
}
</script>

<template>
  <div class="online-table-tools">
    <el-tooltip content="列显影设置" placement="top">
      <el-button
        circle
        size="small"
        :icon="Operation"
        class="online-table-tools__button"
        aria-label="列显影设置"
        @click="columnDialogVisible = true"
      />
    </el-tooltip>
    <el-tooltip content="列宽设置" placement="top">
      <el-button
        circle
        size="small"
        :icon="ScaleToOriginal"
        class="online-table-tools__button"
        aria-label="列宽设置"
        @click="widthDialogVisible = true"
      />
    </el-tooltip>
    <el-tooltip content="查询数据设置" placement="top">
      <el-button
        circle
        size="small"
        :icon="Search"
        class="online-table-tools__button"
        aria-label="查询数据设置"
        @click="controlDialogVisible = true"
      />
    </el-tooltip>
    <el-tooltip content="导出设置" placement="top">
      <el-button
        circle
        size="small"
        :icon="Download"
        :loading="exporting"
        class="online-table-tools__button"
        aria-label="导出设置"
        @click="exportDialogVisible = true"
      />
    </el-tooltip>

    <OnlineColumnDialog
      v-model="columnDialogVisible"
      :columns="columns"
      :hidden-keys="hiddenKeys"
      :pinned-keys="pinnedKeys"
      :right-pinned-keys="rightPinnedKeys"
      :column-order="columnOrder"
      :default-pinned-keys="defaultPinnedKeys"
      :default-right-pinned-keys="defaultRightPinnedKeys"
      :default-column-order="defaultColumnOrder"
      :template-key="templateKey"
      :total-rows="totalRows"
      @save="saveColumnSettings"
    />
    <OnlineColumnWidthDialog
      v-model="widthDialogVisible"
      :columns="columns"
      :column-widths="columnWidths"
      :default-column-widths="defaultColumnWidths"
      :template-key="templateKey"
      @save="saveColumnWidths"
    />
    <OnlineColumnControlDialog
      v-model="controlDialogVisible"
      :columns="columnControlColumns"
      :column-controls="columnControls"
      :default-column-controls="defaultColumnControls"
      :template-key="templateKey"
      @save="saveColumnControls"
    />
    <OnlineColumnDialog
      v-model="exportDialogVisible"
      mode="export"
      :columns="exportColumns.length ? exportColumns : columns"
      :hidden-keys="exportHiddenKeys"
      :pinned-keys="pinnedKeys"
      :right-pinned-keys="rightPinnedKeys"
      :column-order="columnOrder"
      :default-pinned-keys="defaultPinnedKeys"
      :default-right-pinned-keys="defaultRightPinnedKeys"
      :default-column-order="defaultColumnOrder"
      :template-key="templateKey"
      :export-presets="exportPresets"
      :export-default-all="exportDefaultAll"
      :total-rows="totalRows"
      @save="saveExportSettings"
    />
  </div>
</template>

<style scoped>
.online-table-tools {
  display: inline-flex;
  align-items: center;
  gap: 6px;
}

.online-table-tools__button {
  width: 28px;
  height: 28px;
  padding: 0;
  margin-left: 0;
}
</style>
