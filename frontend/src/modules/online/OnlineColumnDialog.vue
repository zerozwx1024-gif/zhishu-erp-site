<script setup>
import {
  Search,
} from "@element-plus/icons-vue"
import { ElMessage, ElMessageBox } from "element-plus"
import { computed, ref, watch } from "vue"

import { useAuthStore } from "@/modules/auth/auth.store"
import OnlineTemplatePicker from "./OnlineTemplatePicker.vue"
import {
  readOnlineColumnExportTemplates,
  readOnlineColumnTemplates,
  writeOnlineColumnExportTemplates,
  writeOnlineColumnTemplates,
} from "./online-column-templates"
import {
  accountTemplateErrorMessage,
  useAccountPreferenceTemplates,
} from "./online-account-templates"
import {
  onlineColumnGroups,
  onlineColumnGroupRank,
} from "./online-column-groups"
import {
  appendOrderKey,
  removeOrderKey,
  toggleAllColumnSelection,
} from "./online-table-columns"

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
  rightPinnedKeys: {
    type: Array,
    default: () => [],
  },
  columnOrder: {
    type: Array,
    default: () => [],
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
  templateKey: {
    type: String,
    default: "",
  },
  exportPresets: {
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
const auth = useAuthStore()

const searchText = ref("")
const selectedSearchText = ref("")
const draftHiddenKeys = ref([])
const draftPinnedKeys = ref([])
const draftRightPinnedKeys = ref([])
const draftColumnOrder = ref([])
const selectedTemplateId = ref("default")

const visible = computed({
  get: () => props.modelValue,
  set: (value) => emit("update:modelValue", value),
})

const templateUserKey = computed(() =>
  String(
    auth.account?.id ||
      auth.account?.username ||
      auth.account?.user_name ||
      "anonymous",
  ),
)
const {
  templates: userTemplates,
  load: loadAccountTemplates,
  create: createAccountTemplate,
  update: updateAccountTemplate,
  remove: removeAccountTemplate,
} = useAccountPreferenceTemplates({
  getTemplateType: () =>
    props.mode === "export" ? "exports" : "columns",
  getTableKey: () => props.templateKey,
  getUserKey: () => templateUserKey.value,
  normalizeRemote: normalizeRemoteTemplate,
  normalizeLocal: normalizeLocalTemplate,
  toConfig: columnTemplateConfig,
  readCache: (userKey, tableKey) =>
    props.mode === "export"
      ? readOnlineColumnExportTemplates(userKey, tableKey)
      : readOnlineColumnTemplates(userKey, tableKey),
  writeCache: (userKey, tableKey, templates) =>
    props.mode === "export"
      ? writeOnlineColumnExportTemplates(userKey, tableKey, templates)
      : writeOnlineColumnTemplates(userKey, tableKey, templates),
})
const selectedUserTemplate = computed(() =>
  userTemplates.value.find(
    (template) => template.id === selectedTemplateId.value,
  ),
)
const selectedExportPreset = computed(() =>
  props.mode === "export"
    ? props.exportPresets.find(
        (preset) => preset.id === selectedTemplateId.value,
      )
    : null,
)
const templateNote = computed(() => {
  if (selectedUserTemplate.value) {
    return `个人模板：${selectedUserTemplate.value.name}`
  }
  if (selectedExportPreset.value) {
    return `初始导出模板：${selectedExportPreset.value.name}`
  }
  return props.mode === "export"
    ? "系统默认全选导出模板"
    : "系统默认全选模板"
})

function allColumnKeys() {
  return props.columns.map((column) => column.key)
}

function resolveColumnConfig(config = {}) {
  const allKeys = allColumnKeys()
  const hidden = new Set(config.hiddenKeys || [])
  const pinned = new Set(config.pinnedKeys || [])
  const rightPinned = new Set(config.rightPinnedKeys || [])
  const hiddenKeys = allKeys.filter((key) => hidden.has(key))
  const pinnedKeys = allKeys.filter(
    (key) => pinned.has(key) && !hidden.has(key),
  )
  const rightPinnedKeys = allKeys.filter(
    (key) =>
      rightPinned.has(key) &&
      !hidden.has(key) &&
      !pinnedKeys.includes(key),
  )
  const order = Array.isArray(config.columnOrder)
    ? config.columnOrder
    : []
  const columnOrder = [
    ...order.filter((key) => allKeys.includes(key)),
    ...allKeys.filter((key) => !order.includes(key)),
  ]
  return { hiddenKeys, pinnedKeys, rightPinnedKeys, columnOrder }
}

function applyColumnConfig(config = {}) {
  const resolved = resolveColumnConfig(config)
  draftHiddenKeys.value = resolved.hiddenKeys
  draftPinnedKeys.value = resolved.pinnedKeys
  draftRightPinnedKeys.value = resolved.rightPinnedKeys
  draftColumnOrder.value = resolved.columnOrder
}

function columnConfigSignature(config = {}) {
  const resolved = resolveColumnConfig(config)
  return JSON.stringify([
    resolved.hiddenKeys,
    resolved.pinnedKeys,
    resolved.rightPinnedKeys,
    resolved.columnOrder,
  ])
}

function defaultTemplateConfig() {
  if (props.mode === "export") {
    return {
      hiddenKeys: [],
      pinnedKeys: [],
      rightPinnedKeys: [],
      columnOrder: [],
    }
  }
  return {
    hiddenKeys: [],
    pinnedKeys: props.defaultPinnedKeys,
    rightPinnedKeys: props.defaultRightPinnedKeys,
    columnOrder: [
      ...props.defaultColumnOrder,
      ...allColumnKeys().filter(
        (key) => !props.defaultColumnOrder.includes(key),
      ),
    ],
  }
}

function normalizeLocalTemplate(template) {
  const config = resolveColumnConfig(template || {})
  return {
    id: String(template?.id || ""),
    name: String(template?.name || ""),
    ...(props.mode === "export"
      ? {
          hiddenKeys: config.hiddenKeys,
          pinnedKeys: [],
          rightPinnedKeys: [],
          columnOrder: [],
        }
      : config),
    updatedAt: String(template?.updatedAt || ""),
  }
}

function normalizeRemoteTemplate(template) {
  const config = resolveColumnConfig(template?.config || {})
  return {
    id: String(template?.id || ""),
    name: String(template?.name || ""),
    ...(props.mode === "export"
      ? {
          hiddenKeys: config.hiddenKeys,
          pinnedKeys: [],
          rightPinnedKeys: [],
          columnOrder: [],
        }
      : config),
    updatedAt: String(template?.updated_at || ""),
  }
}

function currentTemplateConfig() {
  if (props.mode === "export") {
    return {
      hiddenKeys: [...draftHiddenKeys.value],
      pinnedKeys: [],
      rightPinnedKeys: [],
      columnOrder: [],
    }
  }
  return {
    hiddenKeys: [...draftHiddenKeys.value],
    pinnedKeys: [...draftPinnedKeys.value],
    rightPinnedKeys: [...draftRightPinnedKeys.value],
    columnOrder: [...draftColumnOrder.value],
  }
}

function columnTemplateConfig(template) {
  if (props.mode === "export") {
    return {
      hiddenKeys: [...(template?.hiddenKeys || [])],
      pinnedKeys: [],
      rightPinnedKeys: [],
      columnOrder: [],
    }
  }
  return resolveColumnConfig(template || {})
}

async function loadUserTemplates() {
  if (!props.templateKey) {
    userTemplates.value = []
    return
  }
  try {
    await loadAccountTemplates()
  } catch {
    ElMessage.warning(
      "个人模板同步失败，当前显示本机缓存，请稍后重试。",
    )
  }
}

const hasTemplateChanges = computed(() => {
  if (!props.templateKey) return false
  const baseline =
    selectedUserTemplate.value || defaultTemplateConfig()
  return (
    columnConfigSignature(currentTemplateConfig()) !==
    columnConfigSignature(baseline)
  )
})

function matchingUserTemplate(config) {
  const signature = columnConfigSignature(config)
  return userTemplates.value.find(
    (template) => columnConfigSignature(template) === signature,
  )
}

function handleTemplateChange(templateId) {
  if (templateId === "default") {
    restoreDefault()
    return
  }
  const exportPreset = props.exportPresets.find(
    (preset) => preset.id === templateId,
  )
  if (props.mode === "export" && exportPreset) {
    const includedKeys = new Set(exportPreset.keys || [])
    applyColumnConfig({
      hiddenKeys: allColumnKeys().filter(
        (key) => !includedKeys.has(key),
      ),
      pinnedKeys: [],
      rightPinnedKeys: [],
      columnOrder: props.defaultColumnOrder,
    })
    return
  }
  const template = userTemplates.value.find(
    (item) => item.id === templateId,
  )
  if (template) applyColumnConfig(template)
}

async function addTemplate() {
  if (
    !["columns", "export"].includes(props.mode) ||
    !props.templateKey
  ) {
    return null
  }
  if (!selectedColumns.value.length) {
    ElMessage.warning("至少保留一个字段")
    return null
  }
  if (userTemplates.value.length >= 30) {
    ElMessage.warning("当前表格最多保存 30 个个人模板")
    return null
  }
  try {
    const { value } = await ElMessageBox.prompt(
      props.mode === "export"
        ? "请输入模板名称，当前选择的导出字段会一起保存。"
        : "请输入模板名称，当前字段、顺序和固定方式会一起保存。",
      props.mode === "export" ? "新增个人导出模板" : "新增列配置模板",
      {
        confirmButtonText: "保存模板",
        cancelButtonText: "取消",
        inputPlaceholder: "例如：日常运营视图",
        inputValidator: (name) => {
          const normalized = String(name || "").trim()
          if (!normalized) return "模板名称不能为空"
          if (normalized.length > 40) return "模板名称不能超过 40 个字符"
          if (
            userTemplates.value.some(
              (template) =>
                template.name.toLowerCase() ===
                normalized.toLowerCase(),
            )
          ) {
            return "模板名称已存在"
          }
          return true
        },
      },
    )
    const name = String(value || "").trim()
    const template = {
      name,
      ...currentTemplateConfig(),
    }
    const created = await createAccountTemplate(template)
    selectedTemplateId.value = created.id
    ElMessage.success(`模板“${name}”已保存`)
    return created
  } catch (error) {
    if (error === "cancel" || error === "close") return null
    ElMessage.error(accountTemplateErrorMessage(error, "新增模板失败"))
    return null
  }
}

async function updateSelectedTemplate() {
  const template = selectedUserTemplate.value
  if (!template) return false
  if (!selectedColumns.value.length) {
    ElMessage.warning("至少保留一个字段")
    return false
  }
  try {
    await updateAccountTemplate({
      ...template,
      ...currentTemplateConfig(),
    })
    ElMessage.success(`模板“${template.name}”已更新`)
    return true
  } catch (error) {
    ElMessage.error(
      accountTemplateErrorMessage(error, "更新模板失败"),
    )
    return false
  }
}

async function saveExportTemplate() {
  if (props.mode !== "export" || !props.templateKey) return null
  if (selectedUserTemplate.value && hasTemplateChanges.value) {
    return updateSelectedTemplate()
  }
  return addTemplate()
}

async function deleteTemplate(template) {
  try {
    await ElMessageBox.confirm(
      `确定删除模板“${template.name}”？删除后不可恢复。`,
      "删除列配置模板",
      {
        confirmButtonText: "删除",
        cancelButtonText: "取消",
        type: "warning",
      },
    )
  } catch (error) {
    if (error === "cancel" || error === "close") return
    ElMessage.error(error?.message || "删除模板失败")
    return
  }

  const wasSelected = selectedTemplateId.value === template.id
  try {
    await removeAccountTemplate(template)
  } catch (error) {
    ElMessage.error(
      accountTemplateErrorMessage(error, "删除模板失败"),
    )
    return
  }
  if (wasSelected) {
    selectedTemplateId.value = "default"
    restoreDefault()
    applyAndSave()
  }
  ElMessage.success(`模板“${template.name}”已删除`)
}

watch(
  () => props.modelValue,
  async (isVisible) => {
    if (!isVisible) return
    searchText.value = ""
    selectedSearchText.value = ""
    const templateLoad = loadUserTemplates()
    const currentConfig = {
      hiddenKeys: props.hiddenKeys,
      pinnedKeys: props.pinnedKeys,
      rightPinnedKeys: props.rightPinnedKeys,
      columnOrder: props.columnOrder,
    }
    const matchedTemplate =
      props.mode === "columns" && props.templateKey
        ? matchingUserTemplate(currentConfig)
        : null
    if (props.mode === "columns" && props.templateKey && !matchedTemplate) {
      selectedTemplateId.value = "default"
      restoreDefault()
    } else {
      selectedTemplateId.value = matchedTemplate?.id || "default"
      applyColumnConfig(currentConfig)
    }
    const initialSelectedId = selectedTemplateId.value
    await templateLoad
    if (selectedTemplateId.value !== initialSelectedId) return
    const remoteMatch =
      props.mode === "columns" && props.templateKey
        ? matchingUserTemplate(currentConfig)
        : null
    selectedTemplateId.value = remoteMatch?.id || "default"
    if (remoteMatch) applyColumnConfig(currentConfig)
  },
  { immediate: true },
)

const selectedColumns = computed(() => {
  const rank = new Map(
    draftColumnOrder.value.map((key, index) => [key, index]),
  )
  return props.columns
    .filter(
      (column) => !draftHiddenKeys.value.includes(column.key),
    )
    .sort(
      (left, right) =>
        (rank.get(left.key) ?? Number.MAX_SAFE_INTEGER) -
        (rank.get(right.key) ?? Number.MAX_SAFE_INTEGER),
    )
})
const pinnedColumnCount = computed(() => {
  const selected = new Set(
    selectedColumns.value.map((column) => column.key),
  )
  return new Set([
    ...draftPinnedKeys.value.filter((key) => selected.has(key)),
    ...draftRightPinnedKeys.value.filter((key) => selected.has(key)),
  ]).size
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

const filteredSelectedColumns = computed(() => {
  const query = selectedSearchText.value.trim().toLowerCase()
  const ordered = selectedColumns.value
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
    draftColumnOrder.value = removeOrderKey(
      draftColumnOrder.value,
      column.key,
    )
    draftPinnedKeys.value = draftPinnedKeys.value.filter(
      (key) => key !== column.key,
    )
    draftRightPinnedKeys.value = draftRightPinnedKeys.value.filter(
      (key) => key !== column.key,
    )
  } else {
    draftColumnOrder.value = appendOrderKey(
      draftColumnOrder.value,
      column.key,
    )
  }
}

function normalizePinnedKeys(keys) {
  const selected = new Set(selectedColumns.value.map((column) => column.key))
  return [...new Set(keys)].filter((key) => selected.has(key))
}

function pinnedSide(key) {
  if (draftPinnedKeys.value.includes(key)) return "left"
  if (draftRightPinnedKeys.value.includes(key)) return "right"
  return null
}

function setPinnedSide(column, side) {
  if (props.mode !== "columns") return
  const currentSide = pinnedSide(column.key)
  const nextLeft = new Set(draftPinnedKeys.value)
  const nextRight = new Set(draftRightPinnedKeys.value)
  nextLeft.delete(column.key)
  nextRight.delete(column.key)
  if (side && currentSide !== side) {
    if (nextLeft.size + nextRight.size >= MAX_PINNED_COLUMNS) {
      ElMessage.warning(`最多固定 ${MAX_PINNED_COLUMNS} 列`)
      return
    }
    if (side === "left") nextLeft.add(column.key)
    else nextRight.add(column.key)
  }
  draftPinnedKeys.value = props.columns
    .map((item) => item.key)
    .filter((key) => nextLeft.has(key))
  draftRightPinnedKeys.value = props.columns
    .map((item) => item.key)
    .filter((key) => nextRight.has(key))
}

function setPinnedSideFromMenu(event, column, side) {
  setPinnedSide(column, side)
  event.currentTarget.closest("details")?.removeAttribute("open")
}

function moveToTop(column) {
  draftColumnOrder.value = [
    column.key,
    ...draftColumnOrder.value.filter((key) => key !== column.key),
  ]
}

function moveColumnUp(column) {
  const index = draftColumnOrder.value.indexOf(column.key)
  if (index <= 0) return
  const next = [...draftColumnOrder.value]
  ;[next[index - 1], next[index]] = [next[index], next[index - 1]]
  draftColumnOrder.value = next
}

function selectAll() {
  draftHiddenKeys.value = toggleAllColumnSelection(
    draftHiddenKeys.value,
    allColumnKeys(),
  )
}

function restoreDefault() {
  draftHiddenKeys.value = []
  draftPinnedKeys.value = normalizePinnedKeys(
    props.defaultPinnedKeys,
  )
  draftRightPinnedKeys.value = normalizePinnedKeys(
    props.defaultRightPinnedKeys,
  ).filter((key) => !draftPinnedKeys.value.includes(key))
  draftColumnOrder.value = [
    ...normalizePinnedKeys(props.defaultColumnOrder),
    ...props.columns
      .map((column) => column.key)
      .filter(
        (key) => !props.defaultColumnOrder.includes(key),
      ),
  ]
}

function closeDialog() {
  visible.value = false
}

function applyAndSave() {
  emit("save", {
    hiddenKeys: [...draftHiddenKeys.value],
    pinnedKeys:
      props.mode === "columns" ? [...draftPinnedKeys.value] : [],
    rightPinnedKeys:
      props.mode === "columns"
        ? [...draftRightPinnedKeys.value]
        : [],
    columnOrder:
      props.mode === "columns" ? [...draftColumnOrder.value] : [],
  })
}

async function save() {
  if (!selectedColumns.value.length) {
    ElMessage.warning("至少保留一个字段")
    return
  }

  if (
    props.mode !== "export" &&
    props.templateKey &&
    hasTemplateChanges.value
  ) {
    if (selectedUserTemplate.value) {
      try {
        await ElMessageBox.confirm(
          `模板“${selectedUserTemplate.value.name}”已修改，是否更新该模板并应用？`,
          "更新列配置模板",
          {
            confirmButtonText: "更新并应用",
            cancelButtonText: "取消",
            type: "warning",
          },
        )
      } catch (error) {
        if (error === "cancel" || error === "close") return
        ElMessage.error(error?.message || "更新模板失败")
        return
      }
      if (!(await updateSelectedTemplate())) return
    } else {
      const template = await addTemplate()
      if (!template) return
    }
  }

  applyAndSave()
}
</script>

<template>
  <Teleport to=".app-main">
    <el-drawer
      v-model="visible"
      :title="mode === 'export' ? '导出' : '列配置'"
      direction="rtl"
      size="40vw"
      class="online-column-dialog"
      modal-class="online-column-drawer-modal"
      :append-to-body="false"
      :close-on-click-modal="false"
      :lock-scroll="false"
    >
      <OnlineTemplatePicker
        v-model="selectedTemplateId"
        class="online-column-dialog__template"
        default-label="默认全选模板"
        :templates="userTemplates"
        :presets="mode === 'export' ? exportPresets : []"
        :note="templateNote"
        :can-create="
          mode === 'export' &&
            (!selectedUserTemplate || hasTemplateChanges)
        "
        :create-label="
          selectedUserTemplate && hasTemplateChanges
            ? '更新模板'
            : '保存为模板'
        "
        :can-delete="Boolean(selectedUserTemplate)"
        @change="handleTemplateChange"
        @create="saveExportTemplate"
        @delete="deleteTemplate"
      />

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
                <el-tooltip
                  :content="group.name"
                  placement="top"
                  :show-after="300"
                >
                  <span
                    class="online-column-dialog__group-title"
                  >
                    {{ group.name }}
                  </span>
                </el-tooltip>
              </h4>
              <div class="online-column-dialog__checkbox-grid">
                <label
                  v-for="column in group.columns"
                  :key="column.key"
                  class="online-column-dialog__checkbox-item"
                  :title="column.label"
                >
                  <input
                    type="checkbox"
                    :checked="!draftHiddenKeys.includes(column.key)"
                    @change="
                      toggleColumn(column, $event.target.checked)
                    "
                  />
                  <span
                    class="online-column-dialog__checkbox-label"
                  >
                    {{ column.label }}
                  </span>
                </label>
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
                  ? `已固定 ${pinnedColumnCount} / ${MAX_PINNED_COLUMNS}`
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
              v-for="(column, index) in filteredSelectedColumns"
              :key="column.key"
              class="online-column-dialog__selected-item"
              :class="{
                'is-pinned-left': pinnedSide(column.key) === 'left',
                'is-pinned-right': pinnedSide(column.key) === 'right',
              }"
            >
              <span class="online-column-dialog__rank" aria-hidden="true">
                ≡
              </span>
              <button
                type="button"
                class="online-column-dialog__order"
                title="点击置顶"
                :aria-label="`将 ${column.label} 移到最前`"
                @click="moveToTop(column)"
              >
                {{ index + 1 }}
              </button>
              <span
                class="online-column-dialog__selected-label"
                :title="column.label"
              >
                {{ column.label }}
              </span>
              <button
                type="button"
                class="online-column-dialog__remove"
                :aria-label="`移除 ${column.label}`"
                title="从已选字段中移除"
                @click="toggleColumn(column, false)"
              >
                <span aria-hidden="true">×</span>
              </button>
              <button
                type="button"
                class="online-column-dialog__move-up"
                title="上移一列"
                :disabled="index === 0"
                :aria-label="`上移 ${column.label}`"
                @click="moveColumnUp(column)"
              >
                <span aria-hidden="true">↑</span>
              </button>
              <details
                v-if="mode === 'columns'"
                class="online-column-dialog__pin-menu-wrap"
              >
                <summary
                  class="online-column-dialog__pin"
                  :class="{
                    'is-left': pinnedSide(column.key) === 'left',
                    'is-right': pinnedSide(column.key) === 'right',
                  }"
                  :aria-label="`设置 ${column.label} 固定方式`"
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
                  <em v-if="pinnedSide(column.key)">
                    {{ pinnedSide(column.key) === "left" ? "L" : "R" }}
                  </em>
                </summary>
                <div class="online-column-dialog__pin-menu">
                  <button
                    type="button"
                    @click="
                      setPinnedSideFromMenu($event, column, 'left')
                    "
                  >
                    固定在左侧
                  </button>
                  <button
                    type="button"
                    @click="
                      setPinnedSideFromMenu($event, column, 'right')
                    "
                  >
                    固定在右侧
                  </button>
                  <button
                    type="button"
                    :disabled="!pinnedSide(column.key)"
                    @click="
                      setPinnedSideFromMenu($event, column, null)
                    "
                  >
                    取消固定
                  </button>
                </div>
              </details>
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
    </el-drawer>
  </Teleport>
</template>

<style scoped>
.online-column-dialog__template {
  flex: 0 0 auto;
  margin-bottom: 14px;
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
  grid-template-columns: minmax(0, 60fr) minmax(0, 40fr);
  height: auto;
  min-height: 0;
  flex: 1 1 auto;
  overflow: hidden;
  border: 1px solid #e1e5eb;
  border-radius: 4px;
}

.online-column-dialog__source {
  display: flex;
  min-width: 0;
  flex-direction: column;
  padding: 14px;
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

.online-column-dialog__group {
  content-visibility: auto;
  contain-intrinsic-size: auto 280px;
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

.online-column-dialog__group-title {
  min-width: 0;
  overflow: hidden;
  text-overflow: ellipsis;
  white-space: nowrap;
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
  gap: 9px 14px;
}

.online-column-dialog__checkbox-item {
  display: flex;
  min-width: 0;
  align-items: center;
  gap: 7px;
  color: #303844;
  font-size: 13px;
  cursor: pointer;
}

.online-column-dialog__checkbox-item input {
  width: 14px;
  height: 14px;
  flex: 0 0 14px;
  margin: 0;
  accent-color: #409eff;
  cursor: pointer;
}

.online-column-dialog__checkbox-label {
  min-width: 0;
  flex: 1;
  display: block;
  overflow: hidden;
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
  padding: 12px 14px 9px;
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
  padding: 5px 8px 10px;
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
  content-visibility: auto;
  contain-intrinsic-size: auto 34px;
}

.online-column-dialog__selected-item.is-pinned-left {
  background: #f2f7ff;
  color: #1f5da8;
}

.online-column-dialog__selected-item.is-pinned-right {
  background: #f4fbf7;
  color: #1d7a4b;
}

.online-column-dialog__rank {
  flex: 0 0 auto;
  color: #a0a8b3;
  font-size: 14px;
  line-height: 1;
}

.online-column-dialog__order {
  flex: 0 0 22px;
  width: 22px;
  height: 22px;
  padding: 0;
  border: 0;
  border-radius: 3px;
  background: transparent;
  color: #9aa2ad;
  font-size: 11px;
  line-height: 22px;
  cursor: pointer;
}

.online-column-dialog__order:hover {
  background: #e7eef9;
  color: #2563eb;
}

.online-column-dialog__selected-label {
  display: block;
  min-width: 0;
  flex: 1;
  overflow: hidden;
  text-overflow: ellipsis;
  white-space: nowrap;
}

.online-column-dialog__pin {
  position: relative;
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

.online-column-dialog__move-up {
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

.online-column-dialog__move-up:hover:not(:disabled) {
  background: #e7eef9;
  color: #2563eb;
}

.online-column-dialog__remove,
.online-column-dialog__move-up {
  font-size: 16px;
  line-height: 1;
}

.online-column-dialog__move-up:disabled {
  opacity: 0.35;
  cursor: default;
}

.online-column-dialog__remove:hover {
  background: #fef2f2;
  color: #dc2626;
}

.online-column-dialog__pin:hover {
  background: #e7eef9;
  color: #2563eb;
}

.online-column-dialog__pin.is-left {
  color: #2563eb;
}

.online-column-dialog__pin.is-right {
  color: #1d8a55;
}

.online-column-dialog__pin em {
  position: absolute;
  top: -2px;
  right: -2px;
  padding: 0 2px;
  border-radius: 3px;
  background: currentColor;
  color: #fff;
  font-size: 7px;
  font-style: normal;
  line-height: 10px;
}

.online-column-dialog__pin-menu {
  position: absolute;
  top: 28px;
  right: 0;
  z-index: 5;
  display: flex;
  width: 172px;
  flex-direction: column;
  padding: 4px;
  border: 1px solid #e4e7ed;
  border-radius: 6px;
  background: #fff;
  box-shadow: 0 8px 24px rgba(15, 23, 42, 0.14);
}

.online-column-dialog__pin-menu-wrap {
  position: relative;
  flex: 0 0 24px;
}

.online-column-dialog__pin-menu-wrap > summary {
  list-style: none;
}

.online-column-dialog__pin-menu-wrap > summary::-webkit-details-marker {
  display: none;
}

.online-column-dialog__pin-menu button {
  height: 32px;
  padding: 0 10px;
  border: 0;
  border-radius: 3px;
  background: transparent;
  color: #303844;
  font-size: 12px;
  text-align: left;
  cursor: pointer;
}

.online-column-dialog__pin-menu button:hover:not(:disabled) {
  background: #f2f6fb;
  color: #2563eb;
}

.online-column-dialog__pin-menu button:disabled {
  color: #b7bdc7;
  cursor: default;
}

.online-column-dialog__footer {
  display: flex;
  width: 100%;
  min-width: 0;
  align-items: center;
  justify-content: space-between;
  gap: 16px;
}

.online-column-dialog__footer > div {
  display: flex;
  flex: 0 0 auto;
  align-items: center;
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
  width: 40vw !important;
  max-width: 40vw;
  height: 100%;
  border-radius: 8px 0 0 8px;
}

.online-column-dialog .el-drawer__header {
  flex: 0 0 auto;
  margin: 0;
  padding: 20px 24px 12px;
  border-bottom: 1px solid #edf0f3;
}

.online-column-dialog .el-drawer__title {
  color: #202936;
  font-size: 19px;
  font-weight: 600;
}

.online-column-dialog .el-drawer__body {
  display: flex;
  min-height: 0;
  flex: 1 1 auto;
  flex-direction: column;
  padding: 14px 18px 0;
  overflow: hidden;
}

.online-column-dialog .el-drawer__footer {
  flex: 0 0 auto;
  min-width: 0;
  padding: 12px 18px 14px;
  border-top: 1px solid #eef1f4;
  overflow: visible;
}

.online-column-dialog .el-drawer__footer .el-button {
  flex: 0 0 auto;
  min-width: max-content;
  margin-left: 0;
  padding: 8px 15px;
  white-space: nowrap;
}

.online-column-drawer-modal {
  position: absolute !important;
  inset: 0;
}
</style>
