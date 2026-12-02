<script setup>
import { Download, Operation } from "@element-plus/icons-vue"
import { ElMessage } from "element-plus"
import { computed, ref } from "vue"

import { tableExportCellValue } from "./online-table-columns"

const props = defineProps({
  columns: {
    type: Array,
    default: () => [],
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
])

const dialogVisible = ref(false)
const activeTab = ref("display")
const exporting = ref(false)
const exportProgress = ref({ loaded: 0, total: 0 })

const displayKeys = computed(() =>
  props.columns
    .filter((column) => !props.hiddenKeys.includes(column.key))
    .map((column) => column.key),
)
const exportKeys = computed(() =>
  props.columns
    .filter((column) => !props.exportHiddenKeys.includes(column.key))
    .map((column) => column.key),
)

function updateKeySet(kind, key, checked) {
  const selected = new Set(
    kind === "display" ? displayKeys.value : exportKeys.value,
  )
  if (checked) selected.add(key)
  else selected.delete(key)
  if (!selected.size) {
    ElMessage.warning(
      kind === "display" ? "至少保留一个展示列" : "至少选择一个导出列",
    )
    return
  }
  const hidden = props.columns
    .map((column) => column.key)
    .filter((columnKey) => !selected.has(columnKey))
  if (kind === "display") {
    emit("update:hiddenKeys", hidden)
  } else {
    emit("update:exportHiddenKeys", hidden)
  }
}

function selectAll(kind) {
  if (kind === "display") emit("update:hiddenKeys", [])
  else emit("update:exportHiddenKeys", [])
}

function resetDisplay() {
  emit("update:hiddenKeys", [])
}

function resetExport() {
  emit("update:exportHiddenKeys", [])
}

function copyDisplayToExport() {
  emit("update:exportHiddenKeys", [...props.hiddenKeys])
  activeTab.value = "export"
}

const exportScopeText = computed(() => {
  const total = props.totalRows || props.rows.length
  if (!props.loadRows) return `当前筛选已加载 ${props.rows.length} 条`
  return props.totalRows
    ? `将按当前筛选读取全部 ${total} 条`
    : "将按当前筛选读取全部结果"
})

const progressPercentage = computed(() => {
  const { loaded, total } = exportProgress.value
  if (!total) return 0
  return Math.min(100, Math.round((loaded / total) * 100))
})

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
  const value = props.getValue
    ? props.getValue(row, column)
    : row?.[column.key]
  return tableExportCellValue(value)
}

async function exportExcel() {
  if (exporting.value) return
  const columns = props.columns.filter((column) =>
    exportKeys.value.includes(column.key),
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
  exportProgress.value = {
    loaded: props.rows.length,
    total: props.totalRows || props.rows.length,
  }
  try {
    let exportRows = props.rows
    let truncated = false
    if (props.loadRows) {
      const result = await props.loadRows((nextProgress) => {
        exportProgress.value = {
          loaded: Number(nextProgress?.loaded || 0),
          total: Number(nextProgress?.total || 0),
        }
      })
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
    <el-button size="small" :icon="Operation" @click="dialogVisible = true">
      列配置
    </el-button>
    <el-button
      size="small"
      :icon="Download"
      :loading="exporting"
      @click="exportExcel"
    >
      {{ exporting ? "正在导出" : "自定义导出" }}
    </el-button>

    <el-dialog
      v-model="dialogVisible"
      title="表格列配置与自定义导出"
      width="680px"
      class="online-table-tools-dialog"
      append-to-body
    >
      <div class="online-table-tools-summary">
        展示 {{ displayKeys.length }} / {{ columns.length }} 列 · 导出
        {{ exportKeys.length }} / {{ columns.length }} 列 · {{ exportScopeText }}
      </div>
      <div v-if="exporting" class="online-table-tools-progress">
        <div>
          <span>正在按当前筛选读取数据</span>
          <strong>
            {{ exportProgress.loaded }} / {{ exportProgress.total || "..." }}
          </strong>
        </div>
        <el-progress
          :percentage="progressPercentage"
          :show-text="false"
          :stroke-width="6"
        />
      </div>
      <el-tabs v-model="activeTab">
        <el-tab-pane label="展示列" name="display">
          <div class="online-table-tools-actions">
            <el-button size="small" @click="selectAll('display')">
              全部显示
            </el-button>
            <el-button size="small" @click="resetDisplay">
              恢复默认
            </el-button>
            <el-button size="small" type="primary" plain @click="copyDisplayToExport">
              同步到导出列
            </el-button>
          </div>
          <div class="online-table-column-list">
            <label
              v-for="column in columns"
              :key="`display-${column.key}`"
              class="online-table-column-option"
              :class="{ 'is-visible': displayKeys.includes(column.key) }"
            >
              <el-checkbox
                :model-value="displayKeys.includes(column.key)"
                @change="updateKeySet('display', column.key, $event)"
              />
              <span>{{ column.label }}</span>
            </label>
          </div>
        </el-tab-pane>

        <el-tab-pane label="导出列" name="export">
          <div class="online-table-tools-actions">
            <el-button size="small" @click="selectAll('export')">
              全部导出
            </el-button>
            <el-button size="small" @click="resetExport">
              恢复默认
            </el-button>
          </div>
          <div class="online-table-column-list">
            <label
              v-for="column in columns"
              :key="`export-${column.key}`"
              class="online-table-column-option"
              :class="{ 'is-visible': exportKeys.includes(column.key) }"
            >
              <el-checkbox
                :model-value="exportKeys.includes(column.key)"
                @change="updateKeySet('export', column.key, $event)"
              />
              <span>{{ column.label }}</span>
            </label>
          </div>
        </el-tab-pane>
      </el-tabs>
      <template #footer>
        <div class="online-table-tools-footer">
          <span>配置会自动记忆；导出仅包含所选字段，并按当前筛选读取完整数据。</span>
          <div>
            <el-button @click="dialogVisible = false">
              关闭
            </el-button>
            <el-button type="primary" :loading="exporting" @click="exportExcel">
              按所选列导出
            </el-button>
          </div>
        </div>
      </template>
    </el-dialog>
  </div>
</template>

<style scoped>
.online-table-tools {
  display: inline-flex;
  align-items: center;
  gap: 6px;
}

.online-table-tools :deep(.el-button) {
  margin-left: 0;
}

.online-table-tools-summary {
  margin-bottom: 12px;
  padding: 8px 10px;
  border-radius: 6px;
  background: #f5f8fc;
  color: #607086;
  font-size: 12px;
}

.online-table-tools-progress {
  margin: -4px 0 14px;
  padding: 10px 12px;
  border: 1px solid #dce8f3;
  border-radius: 6px;
  background: #f8fbfe;
}

.online-table-tools-progress > div {
  display: flex;
  align-items: center;
  justify-content: space-between;
  gap: 12px;
  margin-bottom: 7px;
  color: #52667a;
  font-size: 12px;
}

.online-table-tools-progress strong {
  color: #315f85;
  font-variant-numeric: tabular-nums;
}

.online-table-tools-actions {
  display: flex;
  gap: 8px;
  margin-bottom: 12px;
}

.online-table-column-list {
  display: grid;
  grid-template-columns: repeat(3, minmax(0, 1fr));
  gap: 6px;
  max-height: 430px;
  overflow-y: auto;
  padding-right: 4px;
}

.online-table-column-option {
  display: flex;
  min-width: 0;
  align-items: center;
  gap: 4px;
  padding: 7px 8px;
  border: 1px solid #e8edf5;
  border-radius: 6px;
  color: #66758a;
  font-size: 12px;
  cursor: pointer;
}

.online-table-column-option.is-visible {
  border-color: #bfd6ea;
  background: #f4f9fd;
  color: #2f5f83;
}

.online-table-column-option span {
  overflow: hidden;
  text-overflow: ellipsis;
  white-space: nowrap;
}

.online-table-tools-footer {
  display: flex;
  align-items: center;
  justify-content: space-between;
  gap: 16px;
}

.online-table-tools-footer > span {
  color: #8a96a8;
  font-size: 11px;
}

@media (max-width: 760px) {
  .online-table-column-list {
    grid-template-columns: repeat(2, minmax(0, 1fr));
  }
}
</style>
