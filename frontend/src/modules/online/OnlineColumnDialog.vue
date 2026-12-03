<script setup>
import {
  CircleClose,
  Rank,
  Search,
} from "@element-plus/icons-vue"
import { ElMessage } from "element-plus"
import { computed, ref, watch } from "vue"

const props = defineProps({
  modelValue: {
    type: Boolean,
    default: false,
  },
  mode: {
    type: String,
    default: "columns",
  },
  columns: {
    type: Array,
    default: () => [],
  },
  hiddenKeys: {
    type: Array,
    default: () => [],
  },
  pinnedKeys: {
    type: Array,
    default: () => [],
  },
  defaultPinnedKeys: {
    type: Array,
    default: () => [],
  },
  totalRows: {
    type: Number,
    default: 0,
  },
})

const emit = defineEmits(["update:modelValue", "save"])
const MAX_PINNED_COLUMNS = 7

const searchText = ref("")
const selectedSearchText = ref("")
const draftHiddenKeys = ref([])
const draftPinnedKeys = ref([])

const visible = computed({
  get: () => props.modelValue,
  set: (value) => emit("update:modelValue", value),
})

watch(
  () => props.modelValue,
  (isVisible) => {
    if (!isVisible) return
    searchText.value = ""
    selectedSearchText.value = ""
    draftHiddenKeys.value = props.columns
      .map((column) => column.key)
      .filter((key) => props.hiddenKeys.includes(key))
    draftPinnedKeys.value = props.columns
      .map((column) => column.key)
      .filter(
        (key) =>
          props.pinnedKeys.includes(key) &&
          !props.hiddenKeys.includes(key),
      )
  },
  { immediate: true },
)

const selectedColumns = computed(() =>
  props.columns.filter(
    (column) => !draftHiddenKeys.value.includes(column.key),
  ),
)

function groupOf(column) {
  const key = String(column.key || "")
  const label = String(column.label || "")
  if (
    /^(id|date_time|import_date|msku|owner_name|department|group_name|store|country|site|product_type|currency)$/.test(
      key,
    )
  ) {
    return "基础信息"
  }
  if (
    /image|listing|point|attribute|keyword|brand|title|price|category|sample|prompt|图片|关键词|标题|品牌|价格|类目|样本|五点/.test(
      `${key} ${label}`,
    )
  ) {
    return "商品与内容"
  }
  if (
    /switch|feedback|result|condition|progress|status|confirmed|overall|actions|reset|retest|reupload|upload|开关|反馈|结果|条件|进度|状态|操作/.test(
      `${key} ${label}`,
    )
  ) {
    return "任务与状态"
  }
  return "其他信息"
}

const filteredGroups = computed(() => {
  const query = searchText.value.trim().toLowerCase()
  const groups = new Map()
  props.columns
    .filter((column) => {
      if (!query) return true
      return `${column.label || ""} ${column.key || ""}`
        .toLowerCase()
        .includes(query)
    })
    .forEach((column) => {
      const group = groupOf(column)
      if (!groups.has(group)) groups.set(group, [])
      groups.get(group).push(column)
    })
  return [...groups.entries()].map(([name, columns]) => ({
    name,
    columns,
  }))
})

const filteredSelectedColumns = computed(() => {
  const query = selectedSearchText.value.trim().toLowerCase()
  const ordered = [
    ...selectedColumns.value.filter((column) =>
      draftPinnedKeys.value.includes(column.key),
    ),
    ...selectedColumns.value.filter(
      (column) => !draftPinnedKeys.value.includes(column.key),
    ),
  ]
  if (!query) return ordered
  return ordered.filter((column) =>
    `${column.label || ""} ${column.key || ""}`
      .toLowerCase()
      .includes(query),
  )
})

function toggleColumn(column, checked) {
  const next = new Set(selectedColumns.value.map((item) => item.key))
  if (checked) next.add(column.key)
  else next.delete(column.key)
  if (!next.size) {
    ElMessage.warning("至少保留一个字段")
    return
  }
  draftHiddenKeys.value = props.columns
    .map((item) => item.key)
    .filter((key) => !next.has(key))
  if (!checked) {
    draftPinnedKeys.value = draftPinnedKeys.value.filter(
      (key) => key !== column.key,
    )
  }
}

function normalizePinnedKeys(keys) {
  const selected = new Set(selectedColumns.value.map((column) => column.key))
  return [...new Set(keys)].filter((key) => selected.has(key))
}

function togglePinned(column) {
  if (props.mode !== "columns") return
  const current = new Set(draftPinnedKeys.value)
  if (current.has(column.key)) {
    current.delete(column.key)
  } else {
    if (current.size >= MAX_PINNED_COLUMNS) {
      ElMessage.warning(`最多固定 ${MAX_PINNED_COLUMNS} 列`)
      return
    }
    current.add(column.key)
  }
  draftPinnedKeys.value = props.columns
    .map((item) => item.key)
    .filter((key) => current.has(key))
}

function selectAll() {
  draftHiddenKeys.value = []
}

function restoreDefault() {
  draftHiddenKeys.value = []
  draftPinnedKeys.value = normalizePinnedKeys(
    props.defaultPinnedKeys,
  )
}

function closeDialog() {
  visible.value = false
}

function save() {
  if (!selectedColumns.value.length) {
    ElMessage.warning("至少保留一个字段")
    return
  }
  emit("save", {
    hiddenKeys: [...draftHiddenKeys.value],
    pinnedKeys:
      props.mode === "columns" ? [...draftPinnedKeys.value] : [],
  })
}
</script>

<template>
  <el-dialog
    v-model="visible"
    :title="mode === 'export' ? '导出' : '列配置'"
    width="980px"
    class="online-column-dialog"
    align-center
    append-to-body
    :close-on-click-modal="false"
  >
    <div class="online-column-dialog__template">
      <el-select
        model-value="default"
        class="online-column-dialog__template-select"
        placeholder="选择模板"
      >
        <el-option label="默认模板" value="default" />
      </el-select>
      <span class="online-column-dialog__template-note">
        当前表格字段配置
      </span>
    </div>

    <div
      v-if="mode === 'export'"
      class="online-column-dialog__scope"
    >
      <span class="online-column-dialog__scope-mark"></span>
      数据筛选
      <el-checkbox :model-value="true" disabled>
        按当前筛选导出{{ totalRows ? `（全部 ${totalRows} 条）` : "" }}
      </el-checkbox>
    </div>

    <div class="online-column-dialog__section-title">
      <span></span>
      {{ mode === "export" ? "导出字段" : "展示字段" }}
      <el-button link type="primary" @click="selectAll">
        全选
      </el-button>
    </div>

    <div class="online-column-dialog__split">
      <section class="online-column-dialog__source">
        <el-input
          v-model="searchText"
          :prefix-icon="Search"
          placeholder="搜索字段"
          clearable
          class="online-column-dialog__search"
        />
        <div class="online-column-dialog__groups">
          <section
            v-for="group in filteredGroups"
            :key="group.name"
            class="online-column-dialog__group"
          >
            <h4>
              <i></i>
              {{ group.name }}
            </h4>
            <div class="online-column-dialog__checkbox-grid">
              <el-checkbox
                v-for="column in group.columns"
                :key="column.key"
                :model-value="
                  !draftHiddenKeys.includes(column.key)
                "
                @change="toggleColumn(column, $event)"
              >
                {{ column.label }}
              </el-checkbox>
            </div>
          </section>
        </div>
      </section>

      <aside class="online-column-dialog__selected">
        <div class="online-column-dialog__selected-heading">
          <strong>已选（{{ selectedColumns.length }}）</strong>
          <span>
            {{
              mode === "columns"
                ? `已固定 ${draftPinnedKeys.length} / ${MAX_PINNED_COLUMNS}`
                : "字段顺序"
            }}
          </span>
        </div>
        <el-input
          v-if="mode === 'export'"
          v-model="selectedSearchText"
          :prefix-icon="Search"
          placeholder="搜索已选字段"
          clearable
          class="online-column-dialog__selected-search"
        />
        <div class="online-column-dialog__selected-list">
          <div
            v-for="column in filteredSelectedColumns"
            :key="column.key"
            class="online-column-dialog__selected-item"
            :class="{
              'is-pinned': draftPinnedKeys.includes(column.key),
            }"
          >
            <el-icon><Rank /></el-icon>
            <span>{{ column.label }}</span>
            <button
              type="button"
              class="online-column-dialog__remove"
              :aria-label="`移除 ${column.label}`"
              title="从已选字段中移除"
              @click="toggleColumn(column, false)"
            >
              <el-icon><CircleClose /></el-icon>
            </button>
            <el-tooltip
              v-if="mode === 'columns'"
              :content="
                draftPinnedKeys.includes(column.key)
                  ? '取消固定'
                  : '固定到表格左侧'
              "
              placement="left"
            >
              <button
                type="button"
                class="online-column-dialog__pin"
                :class="{
                  'is-active': draftPinnedKeys.includes(column.key),
                }"
                :aria-label="
                  draftPinnedKeys.includes(column.key)
                    ? `取消固定 ${column.label}`
                    : `固定 ${column.label}`
                "
                @click="togglePinned(column)"
              >
                <svg
                  viewBox="0 0 24 24"
                  width="14"
                  height="14"
                  fill="none"
                  stroke="currentColor"
                  stroke-width="1.8"
                  stroke-linecap="round"
                  stroke-linejoin="round"
                  aria-hidden="true"
                >
                  <path
                    d="M9 3h6l-.8 6 3.3 2.4v2.1h-4.2V20L12 21l-1.3-1v-6.5H6.5v-2.1L9.8 9 9 3Z"
                  />
                </svg>
              </button>
            </el-tooltip>
          </div>
          <el-empty
            v-if="!filteredSelectedColumns.length"
            description="暂无已选字段"
            :image-size="56"
          />
        </div>
      </aside>
    </div>

    <template #footer>
      <div class="online-column-dialog__footer">
        <el-button @click="restoreDefault">
          恢复默认
        </el-button>
        <div>
          <el-button @click="closeDialog">
            取消
          </el-button>
          <el-button type="primary" @click="save">
            {{ mode === "export" ? "导出" : "保存并应用" }}
          </el-button>
        </div>
      </div>
    </template>
  </el-dialog>
</template>

<style scoped>
.online-column-dialog__template {
  display: flex;
  align-items: center;
  gap: 12px;
  margin-bottom: 14px;
}

.online-column-dialog__template-select {
  width: 190px;
}

.online-column-dialog__template-note {
  color: #7b8491;
  font-size: 12px;
}

.online-column-dialog__scope {
  display: flex;
  align-items: center;
  gap: 8px;
  margin: 2px 0 16px;
  color: #26303d;
  font-size: 14px;
}

.online-column-dialog__scope-mark,
.online-column-dialog__section-title > span {
  display: inline-block;
  width: 3px;
  height: 18px;
  border-radius: 2px;
  background: #2f6fed;
}

.online-column-dialog__section-title {
  display: flex;
  align-items: center;
  gap: 8px;
  margin-bottom: 12px;
  color: #223047;
  font-size: 15px;
  font-weight: 600;
}

.online-column-dialog__section-title .el-button {
  min-height: auto;
  margin-left: 2px;
  padding: 0;
  font-size: 13px;
}

.online-column-dialog__split {
  display: grid;
  grid-template-columns: minmax(0, 1fr) 280px;
  height: min(540px, calc(100vh - 250px));
  min-height: 360px;
  overflow: hidden;
  border: 1px solid #e1e5eb;
  border-radius: 4px;
}

.online-column-dialog__source {
  display: flex;
  min-width: 0;
  flex-direction: column;
  padding: 16px;
  overflow: hidden;
}

.online-column-dialog__search {
  flex: 0 0 auto;
  margin-bottom: 18px;
}

.online-column-dialog__groups {
  min-height: 0;
  flex: 1 1 auto;
  overflow: auto;
  padding-right: 6px;
  scrollbar-gutter: stable;
  scrollbar-width: thin;
  scrollbar-color: #b8c0cb #f1f3f5;
}

.online-column-dialog__group + .online-column-dialog__group {
  margin-top: 20px;
}

.online-column-dialog__group h4 {
  display: flex;
  align-items: center;
  gap: 7px;
  margin: 0 0 10px;
  color: #7b8491;
  font-size: 13px;
  font-weight: 500;
}

.online-column-dialog__group h4 i {
  display: inline-block;
  width: 5px;
  height: 5px;
  border-radius: 50%;
  background: #aab2bd;
}

.online-column-dialog__checkbox-grid {
  display: grid;
  grid-template-columns: repeat(3, minmax(0, 1fr));
  gap: 10px 18px;
}

.online-column-dialog__checkbox-grid :deep(.el-checkbox) {
  min-width: 0;
  margin-right: 0;
}

.online-column-dialog__checkbox-grid :deep(.el-checkbox__label) {
  min-width: 0;
  overflow: hidden;
  padding-left: 8px;
  color: #303844;
  font-size: 13px;
  text-overflow: ellipsis;
  white-space: nowrap;
}

.online-column-dialog__selected {
  display: flex;
  min-width: 0;
  min-height: 0;
  flex-direction: column;
  border-left: 1px solid #e1e5eb;
  background: #fbfcfd;
}

.online-column-dialog__selected-heading {
  display: flex;
  flex: 0 0 auto;
  align-items: center;
  justify-content: space-between;
  padding: 14px 16px 10px;
  border-bottom: 1px solid #edf0f3;
}

.online-column-dialog__selected-heading strong {
  color: #3d4653;
  font-size: 13px;
}

.online-column-dialog__selected-heading span {
  color: #9aa2ad;
  font-size: 11px;
}

.online-column-dialog__selected-search {
  flex: 0 0 auto;
  margin: 10px 12px 4px;
}

.online-column-dialog__selected-list {
  min-height: 0;
  flex: 1;
  overflow: auto;
  padding: 6px 10px 12px;
  scrollbar-gutter: stable;
  scrollbar-width: thin;
  scrollbar-color: #b8c0cb #f1f3f5;
}

.online-column-dialog__groups::-webkit-scrollbar,
.online-column-dialog__selected-list::-webkit-scrollbar {
  width: 8px;
  height: 8px;
}

.online-column-dialog__groups::-webkit-scrollbar-track,
.online-column-dialog__selected-list::-webkit-scrollbar-track {
  border-radius: 999px;
  background: #f1f3f5;
}

.online-column-dialog__groups::-webkit-scrollbar-thumb,
.online-column-dialog__selected-list::-webkit-scrollbar-thumb {
  border: 2px solid #f1f3f5;
  border-radius: 999px;
  background: #b8c0cb;
}

.online-column-dialog__selected-item {
  display: flex;
  height: 34px;
  align-items: center;
  gap: 8px;
  padding: 0 7px;
  border-bottom: 1px solid #f0f2f5;
  color: #4b5563;
  font-size: 12px;
}

.online-column-dialog__selected-item.is-pinned {
  background: #f2f7ff;
  color: #1f5da8;
}

.online-column-dialog__selected-item .el-icon {
  flex: 0 0 auto;
  color: #a0a8b3;
}

.online-column-dialog__selected-item > span {
  min-width: 0;
  flex: 1;
  overflow: hidden;
  text-overflow: ellipsis;
  white-space: nowrap;
}

.online-column-dialog__pin {
  display: inline-flex;
  flex: 0 0 24px;
  width: 24px;
  height: 24px;
  align-items: center;
  justify-content: center;
  padding: 0;
  border: 0;
  border-radius: 3px;
  background: transparent;
  color: #a0a8b3;
  cursor: pointer;
}

.online-column-dialog__remove {
  display: inline-flex;
  flex: 0 0 24px;
  width: 24px;
  height: 24px;
  align-items: center;
  justify-content: center;
  padding: 0;
  border: 0;
  border-radius: 3px;
  background: transparent;
  color: #a0a8b3;
  cursor: pointer;
}

.online-column-dialog__remove:hover {
  background: #fef2f2;
  color: #dc2626;
}

.online-column-dialog__pin:hover {
  background: #e7eef9;
  color: #2563eb;
}

.online-column-dialog__pin.is-active {
  color: #2563eb;
}

.online-column-dialog__footer {
  display: flex;
  align-items: center;
  justify-content: space-between;
}

.online-column-dialog__footer > div {
  display: flex;
  gap: 8px;
}

@media (max-width: 820px) {
  .online-column-dialog__split {
    grid-template-columns: 1fr;
    max-height: 70vh;
  }

  .online-column-dialog__selected {
    min-height: 220px;
    border-top: 1px solid #e1e5eb;
    border-left: 0;
  }

  .online-column-dialog__checkbox-grid {
    grid-template-columns: repeat(2, minmax(0, 1fr));
  }
}
</style>

<style>
.online-column-dialog {
  max-width: calc(100vw - 32px);
  border-radius: 6px;
}

.online-column-dialog .el-dialog__header {
  padding: 20px 24px 10px;
}

.online-column-dialog .el-dialog__title {
  color: #202936;
  font-size: 19px;
  font-weight: 600;
}

.online-column-dialog .el-dialog__body {
  padding: 4px 24px 0;
}

.online-column-dialog .el-dialog__footer {
  padding: 12px 24px 18px;
  border-top: 1px solid #eef1f4;
}
</style>
