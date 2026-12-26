<script setup>
import { Search } from "@element-plus/icons-vue"
import { computed, ref, watch } from "vue"

import {
  COLUMN_CONTROL_LABELS,
  COLUMN_CONTROL_MODES,
  normalizeColumnControlModes,
} from "./online-column-controls"
import {
  onlineColumnGroups,
  onlineColumnGroupRank,
} from "./online-column-groups"

const props = defineProps({
  modelValue: {
    type: Boolean,
    default: false,
  },
  columns: {
    type: Array,
    default: () => [],
  },
  columnControls: {
    type: Object,
    default: () => ({}),
  },
  defaultColumnControls: {
    type: Object,
    default: () => ({}),
  },
})

const emit = defineEmits(["update:modelValue", "save"])
const searchText = ref("")
const draftModes = ref({})

const visible = computed({
  get: () => props.modelValue,
  set: (value) => emit("update:modelValue", value),
})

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
      for (const group of onlineColumnGroups(column)) {
        if (!groups.has(group)) groups.set(group, [])
        groups.get(group).push(column)
      }
    })
  return [...groups.entries()]
    .map(([name, columns]) => ({
      name,
      columns,
      rank: onlineColumnGroupRank(columns[0], name),
    }))
    .sort((left, right) => left.rank - right.rank)
})

function setMode(columnKey, mode) {
  draftModes.value = {
    ...draftModes.value,
    [columnKey]: mode,
  }
}

function restoreDefault() {
  draftModes.value = normalizeColumnControlModes(
    props.defaultColumnControls,
    props.columns,
    props.defaultColumnControls,
  )
}

function save() {
  emit(
    "save",
    normalizeColumnControlModes(
      draftModes.value,
      props.columns,
      props.defaultColumnControls,
    ),
  )
  visible.value = false
}

watch(
  () => props.modelValue,
  (isVisible) => {
    if (!isVisible) return
    searchText.value = ""
    draftModes.value = normalizeColumnControlModes(
      props.columnControls,
      props.columns,
      props.defaultColumnControls,
    )
  },
  { immediate: true },
)
</script>

<template>
  <Teleport to=".app-main">
    <el-drawer
      v-model="visible"
      title="筛选与搜索设置"
      direction="rtl"
      size="42vw"
      class="online-column-control-dialog"
      modal-class="online-column-drawer-modal"
      :append-to-body="false"
      :close-on-click-modal="false"
      :lock-scroll="false"
    >
      <div class="online-column-control-dialog__hint">
        临时默认模板沿用总表当前配置：基础条件作为筛选，MSKU 作为搜索。
        “仅显示”只展示数据，不提供筛选、搜索或修改数据的入口。
      </div>

      <div class="online-column-control-dialog__summary">
        <el-input
          v-model="searchText"
          :prefix-icon="Search"
          placeholder="搜索字段"
          clearable
        />
        <span>共 {{ columns.length }} 列</span>
      </div>

      <div class="online-column-control-dialog__groups">
        <section
          v-for="group in filteredGroups"
          :key="group.name"
          class="online-column-control-dialog__group"
        >
          <h4>{{ group.name }}</h4>
          <div class="online-column-control-dialog__list">
            <div
              v-for="column in group.columns"
              :key="column.key"
              class="online-column-control-dialog__item"
            >
              <span
                class="online-column-control-dialog__column-name"
                :title="column.label"
              >
                {{ column.label }}
              </span>
              <el-radio-group
                :model-value="draftModes[column.key] || 'display'"
                size="small"
                @update:model-value="setMode(column.key, $event)"
              >
                <el-radio
                  :value="COLUMN_CONTROL_MODES.FILTER"
                  :disabled="!column.canFilter"
                >
                  {{ COLUMN_CONTROL_LABELS.filter }}
                </el-radio>
                <el-radio
                  :value="COLUMN_CONTROL_MODES.SEARCH"
                  :disabled="!column.canSearch"
                >
                  {{ COLUMN_CONTROL_LABELS.search }}
                </el-radio>
                <el-radio :value="COLUMN_CONTROL_MODES.DISPLAY">
                  {{ COLUMN_CONTROL_LABELS.display }}
                </el-radio>
              </el-radio-group>
            </div>
          </div>
        </section>
        <el-empty
          v-if="!filteredGroups.length"
          description="没有匹配字段"
          :image-size="64"
        />
      </div>

      <template #footer>
        <div class="online-column-control-dialog__footer">
          <el-button @click="restoreDefault">
            恢复临时默认模板
          </el-button>
          <div>
            <el-button @click="visible = false">
              取消
            </el-button>
            <el-button type="primary" @click="save">
              保存并应用
            </el-button>
          </div>
        </div>
      </template>
    </el-drawer>
  </Teleport>
</template>

<style scoped>
.online-column-control-dialog__hint {
  flex: 0 0 auto;
  margin-bottom: 12px;
  padding: 9px 12px;
  border: 1px solid #dbe7fb;
  border-radius: 6px;
  background: #f4f8ff;
  color: #516174;
  font-size: 12px;
  line-height: 1.6;
}

.online-column-control-dialog__summary {
  display: flex;
  flex: 0 0 auto;
  align-items: center;
  justify-content: space-between;
  gap: 12px;
  margin-bottom: 10px;
}

.online-column-control-dialog__summary .el-input {
  width: 240px;
}

.online-column-control-dialog__summary span {
  color: #7b8491;
  font-size: 12px;
}

.online-column-control-dialog__groups {
  min-height: 0;
  flex: 1 1 auto;
  overflow: auto;
  padding: 2px 6px 14px 2px;
  scrollbar-gutter: stable;
  scrollbar-width: thin;
  scrollbar-color: #b8c0cb #f1f3f5;
}

.online-column-control-dialog__groups::-webkit-scrollbar {
  width: 8px;
}

.online-column-control-dialog__groups::-webkit-scrollbar-track {
  border-radius: 999px;
  background: #f1f3f5;
}

.online-column-control-dialog__groups::-webkit-scrollbar-thumb {
  border: 2px solid #f1f3f5;
  border-radius: 999px;
  background: #b8c0cb;
}

.online-column-control-dialog__group + .online-column-control-dialog__group {
  margin-top: 16px;
}

.online-column-control-dialog__group {
  content-visibility: auto;
  contain-intrinsic-size: auto 220px;
}

.online-column-control-dialog__group h4 {
  margin: 0 0 8px;
  color: #6f7b8b;
  font-size: 13px;
  font-weight: 600;
}

.online-column-control-dialog__list {
  display: grid;
  gap: 8px;
}

.online-column-control-dialog__item {
  display: grid;
  min-width: 0;
  grid-template-columns: minmax(130px, 1fr) auto;
  align-items: center;
  gap: 12px;
  padding: 7px 10px;
  border: 1px solid #e6e9ee;
  border-radius: 5px;
  background: #fbfcfd;
}

.online-column-control-dialog__column-name {
  min-width: 0;
  overflow: hidden;
  color: #303844;
  font-size: 12px;
  text-overflow: ellipsis;
  white-space: nowrap;
}

.online-column-control-dialog__item :deep(.el-radio) {
  margin-right: 10px;
}

.online-column-control-dialog__item :deep(.el-radio:last-child) {
  margin-right: 0;
}

.online-column-control-dialog__footer {
  display: flex;
  width: 100%;
  align-items: center;
  justify-content: space-between;
  gap: 16px;
}

.online-column-control-dialog__footer > div {
  display: flex;
  gap: 8px;
}
</style>

<style>
.online-column-control-dialog {
  width: 42vw !important;
  max-width: 42vw;
  height: 100%;
  border-radius: 8px 0 0 8px;
}

.online-column-control-dialog .el-drawer__header {
  flex: 0 0 auto;
  margin: 0;
  padding: 20px 24px 12px;
  border-bottom: 1px solid #edf0f3;
}

@media (max-width: 900px) {
  .online-column-control-dialog {
    width: 92vw !important;
    max-width: 92vw;
  }
}
</style>
