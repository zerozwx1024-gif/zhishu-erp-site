<script setup>
import { Refresh, Setting } from '@element-plus/icons-vue'
import zhCn from 'element-plus/es/locale/lang/zh-cn'
import { VxeGrid } from 'vxe-table'
import {
  computed,
  nextTick,
  onBeforeUnmount,
  onMounted,
  ref,
  useSlots,
  watch,
} from 'vue'

import {
  collectLeafColumns,
  defaultVisibleFields,
  readVisibleFields,
  writeVisibleFields,
} from './proTableState'
import { fitColumnWidths } from '../ui/tableAutoWidth'

import 'vxe-table/lib/style.css'

const props = defineProps({
  rows: { type: Array, default: () => [] },
  columns: { type: Array, default: () => [] },
  rowKey: { type: String, default: 'id' },
  loading: { type: Boolean, default: false },
  error: { type: String, default: '' },
  total: { type: Number, default: 0 },
  page: { type: Number, default: 1 },
  pageSize: { type: Number, default: 20 },
  pageSizes: {
    type: Array,
    default: () => [20, 50, 100, 200],
  },
  selection: { type: Boolean, default: false },
  reserveSelection: { type: Boolean, default: false },
  virtual: { type: Boolean, default: false },
  height: { type: [Number, String], default: '100%' },
  actionWidth: { type: Number, default: 140 },
  emptyText: { type: String, default: '暂无数据' },
  storageKey: { type: String, default: '' },
})

const emit = defineEmits([
  'page-change',
  'page-size-change',
  'selection-change',
  'sort-change',
  'retry',
])

const slots = useSlots()
const tableRef = ref(null)
const viewportRef = ref(null)
const viewportWidth = ref(0)
const leafColumns = computed(() => collectLeafColumns(props.columns))
const visibleFields = ref(readVisibleFields(props.storageKey, props.columns))
const columnSettingsOpen = ref(false)
let resizeObserver = null
let resizeFrame = 0

function normalizeSlotName(value) {
  return String(value || '').replace(/[-_]/g, '').toLowerCase()
}

function resolveCellSlotName(field) {
  const expected = normalizeSlotName(`cell-${field}`)
  return Object.keys(slots).find(
    (name) => normalizeSlotName(name) === expected,
  )
}

function decorateColumns() {
  const visible = new Set(visibleFields.value)
  const leafColumnsByField = new Map(
    leafColumns.value.map((column) => [column.field, column]),
  )

  const walk = (items) =>
    items.flatMap((column) => {
      if (Array.isArray(column.children) && column.children.length) {
        const children = walk(column.children)
        return children.length ? [{ ...column, children }] : []
      }
      if (!column.field || !visible.has(column.field)) return []
      const slotName = resolveCellSlotName(column.field)
      return [{
        ...column,
        slots:
          slotName && slots[slotName]
            ? { default: slotName }
            : column.slots,
        resizable: column.resizable !== false,
        showOverflow: column.showOverflow ?? 'tooltip',
        minWidth: column.minWidth || (column.width ? undefined : 100),
      }]
    })

  const decorated = walk(props.columns)
  if (props.selection) {
    decorated.unshift({
      type: 'checkbox',
      width: 44,
      fixed: 'left',
      align: 'center',
      resize: false,
    })
  }
  if (slots.actions) {
    decorated.push({
      field: '__actions',
      title: '操作',
      width: props.actionWidth,
      fixed: 'right',
      align: 'center',
      slots: { default: 'actions' },
      resize: false,
    })
  }

  const leafEntries = []
  const collectEntries = (items, inheritedFixed = false) => {
    items.forEach((column) => {
      const fixed = inheritedFixed || Boolean(column.fixed)
      if (Array.isArray(column.children) && column.children.length) {
        collectEntries(column.children, fixed)
      } else if (column.field || column.type === 'checkbox') {
        leafEntries.push({ column, fixed })
      }
    })
  }
  collectEntries(decorated)

  const fittedWidths = fitColumnWidths(
    leafEntries.map(
      ({ column }) => column.width || column.minWidth || 100,
    ),
    viewportWidth.value - 2,
    {
      fixedIndexes: leafEntries.flatMap(({ fixed }, index) =>
        fixed ? [index] : [],
      ),
    },
  )
  leafEntries.forEach(({ column }, index) => {
    column.width = fittedWidths[index]
  })

  return {
    columns: decorated,
    leafColumns: [
      ...leafColumnsByField.values(),
      ...(slots.actions
        ? [{ field: '__actions', title: '操作' }]
        : []),
    ],
  }
}

const decoratedColumns = computed(() => decorateColumns(props.columns))
const tableColumns = computed(() => decoratedColumns.value.columns)
const slotColumns = computed(() =>
  leafColumns.value.flatMap((column) => {
    const slotName = resolveCellSlotName(column.field)
    return slotName ? [{ ...column, slotName }] : []
  }),
)

const gridConfig = computed(() => ({
  border: 'inner',
  stripe: false,
  size: 'small',
  align: 'left',
  autoResize: true,
  syncResize: true,
  fit: true,
  columnConfig: {
    resizable: true,
    useKey: true,
    minWidth: 80,
    maxWidth: 1200,
  },
  rowConfig: {
    keyField: props.rowKey,
    isHover: true,
  },
  checkboxConfig: {
    reserve: props.reserveSelection,
    highlight: true,
  },
  scrollX: {
    enabled: true,
  },
  scrollY: {
    enabled: props.virtual,
    gt: 80,
  },
}))

function emitSelection() {
  emit('selection-change', tableRef.value?.getCheckboxRecords?.() || [])
}

function handleSortChange(event) {
  emit('sort-change', {
    field: event?.field,
    order: event?.order || null,
  })
}

function changePage(value) {
  emit('page-change', Number(value))
}

function changePageSize(value) {
  emit('page-size-change', Number(value))
}

function resetColumns() {
  visibleFields.value = defaultVisibleFields(props.columns)
}

function resizeGrid() {
  window.cancelAnimationFrame(resizeFrame)
  resizeFrame = window.requestAnimationFrame(() => {
    viewportWidth.value = viewportRef.value?.clientWidth || 0
    void nextTick(() => {
      tableRef.value?.refreshColumn?.()
    })
  })
}

onMounted(() => {
  const viewport = viewportRef.value
  viewportWidth.value = viewport?.clientWidth || 0
  if (viewport && typeof ResizeObserver !== 'undefined') {
    resizeObserver = new ResizeObserver(resizeGrid)
    resizeObserver.observe(viewport)
  }
})

onBeforeUnmount(() => {
  resizeObserver?.disconnect()
  resizeObserver = null
  window.cancelAnimationFrame(resizeFrame)
})

watch(
  visibleFields,
  (fields) => writeVisibleFields(props.storageKey, fields),
  { deep: true },
)

watch(
  () => props.columns,
  () => {
    const available = new Set(
      collectLeafColumns(props.columns).map((column) => column.field),
    )
    visibleFields.value = visibleFields.value.filter((field) =>
      available.has(field),
    )
    if (!visibleFields.value.length) {
      visibleFields.value = defaultVisibleFields(props.columns)
    }
  },
  { deep: true },
)
</script>

<template>
  <section class="pro-table">
    <div v-if="$slots.toolbar || leafColumns.length" class="pro-table__toolbar">
      <div class="pro-table__toolbar-main">
        <slot name="toolbar" />
      </div>
      <el-popover
        v-if="leafColumns.length"
        v-model:visible="columnSettingsOpen"
        placement="bottom-end"
        :width="220"
        trigger="click"
      >
        <template #reference>
          <el-button>
            <el-icon><Setting /></el-icon>
            列设置
          </el-button>
        </template>
        <div class="pro-table__column-settings">
          <div class="pro-table__column-settings-title">
            显示列
          </div>
          <el-checkbox-group v-model="visibleFields">
            <el-checkbox
              v-for="column in leafColumns"
              :key="column.field"
              :value="column.field"
            >
              {{ column.title || column.field }}
            </el-checkbox>
          </el-checkbox-group>
          <el-button text type="primary" @click="resetColumns">
            恢复默认
          </el-button>
        </div>
      </el-popover>
    </div>

    <div
      ref="viewportRef"
      v-loading="loading"
      class="pro-table__viewport"
    >
      <vxe-grid
        ref="tableRef"
        v-bind="gridConfig"
        :data="rows"
        :columns="tableColumns"
        :height="height"
        @sort-change="handleSortChange"
        @checkbox-change="emitSelection"
        @checkbox-all="emitSelection"
      >
        <template
          v-for="column in slotColumns"
          :key="column.field"
          #[column.slotName]="params"
        >
          <slot
            :name="column.slotName"
            v-bind="params"
          />
        </template>
        <template #empty>
          <slot name="empty">
            <el-empty :description="emptyText" :image-size="72" />
          </slot>
        </template>
        <template v-if="$slots.actions" #actions="{ row, rowIndex }">
          <slot name="actions" :row="row" :row-index="rowIndex" />
        </template>
      </vxe-grid>

      <div v-if="error" class="pro-table__error" role="alert">
        <el-result
          icon="error"
          title="数据加载失败"
          :sub-title="error"
        >
          <template #extra>
            <el-button type="primary" @click="emit('retry')">
              <el-icon><Refresh /></el-icon>
              重新加载
            </el-button>
          </template>
        </el-result>
      </div>
    </div>

    <div
      v-if="total > 0"
      class="list-pagination"
    >
      <el-config-provider :locale="zhCn">
        <el-pagination
          :current-page="page"
          :page-size="pageSize"
          :total="total"
          :page-sizes="pageSizes"
          :pager-count="7"
          :hide-on-single-page="false"
          layout="total, prev, pager, next, sizes, jumper"
          background
          @current-change="changePage"
          @size-change="changePageSize"
        />
      </el-config-provider>
    </div>
  </section>
</template>

<style scoped>
.pro-table {
  display: flex;
  flex: 1;
  min-width: 0;
  min-height: 0;
  flex-direction: column;
}

.pro-table__toolbar {
  display: flex;
  flex: 0 0 auto;
  align-items: center;
  gap: 10px;
  min-height: 34px;
  margin-bottom: var(--erp-space-3);
}

.pro-table__toolbar-main {
  display: flex;
  flex: 1;
  min-width: 0;
  flex-wrap: wrap;
  align-items: center;
  gap: 10px;
}

.pro-table__column-settings {
  display: flex;
  flex-direction: column;
  gap: var(--erp-space-2);
}

.pro-table__column-settings-title {
  color: var(--erp-color-text-secondary);
  font-size: var(--erp-font-size-xs);
  font-weight: var(--erp-font-weight-semibold);
}

.pro-table__column-settings :deep(.el-checkbox-group) {
  display: flex;
  flex-direction: column;
  gap: 2px;
}

.pro-table__viewport {
  position: relative;
  flex: 1;
  min-height: 0;
}

.pro-table__viewport :deep(.vxe-grid) {
  width: 100%;
}

.pro-table__error {
  position: absolute;
  z-index: 10;
  inset: 0;
  display: grid;
  place-items: center;
  background: color-mix(in srgb, var(--erp-color-surface) 94%, transparent);
}

.pro-table :deep(.vxe-table--header-wrapper) {
  background: var(--erp-color-surface-subtle);
}

.pro-table :deep(.vxe-header--column) {
  color: #374151;
  font-weight: var(--erp-font-weight-semibold);
}

.pro-table :deep(.vxe-body--row.row--hover) {
  background: var(--erp-color-primary-soft);
}

.pro-table :deep(.vxe-body--row),
.pro-table :deep(.vxe-body--column) {
  height: 32px;
}

.pro-table :deep(.vxe-body--column > .vxe-cell) {
  height: 32px !important;
  min-height: 32px !important;
  padding: 4px 8px;
}

.pro-table :deep(.vxe-body--column .vxe-cell--wrapper) {
  line-height: 24px;
}

.pro-table :deep(.vxe-header--column > .vxe-cell) {
  height: 40px !important;
  min-height: 40px !important;
  padding: 4px 8px;
}
</style>
