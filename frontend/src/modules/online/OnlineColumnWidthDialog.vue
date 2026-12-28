<script setup>
import { Search } from "@element-plus/icons-vue"
import { ElMessage, ElMessageBox } from "element-plus"
import { computed, ref, watch } from "vue"

import { useAuthStore } from "@/modules/auth/auth.store"
import OnlineTemplatePicker from "./OnlineTemplatePicker.vue"
import {
  onlineColumnGroups,
  onlineColumnGroupRank,
} from "./online-column-groups"
import {
  columnWidthsSignature,
  MAX_ONLINE_COLUMN_WIDTH,
  MIN_ONLINE_COLUMN_WIDTH,
  normalizeColumnWidthMap,
  readOnlineColumnWidthTemplates,
  writeOnlineColumnWidthTemplates,
} from "./online-column-widths"
import {
  accountTemplateErrorMessage,
  useAccountPreferenceTemplates,
} from "./online-account-templates"

const props = defineProps({
  modelValue: {
    type: Boolean,
    default: false,
  },
  columns: {
    type: Array,
    default: () => [],
  },
  columnWidths: {
    type: Object,
    default: () => ({}),
  },
  defaultColumnWidths: {
    type: Object,
    default: () => ({}),
  },
  templateKey: {
    type: String,
    default: "",
  },
})

const emit = defineEmits(["update:modelValue", "save"])
const auth = useAuthStore()
const searchText = ref("")
const draftWidths = ref({})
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
const normalizedDefaultWidths = computed(() =>
  normalizeColumnWidthMap(props.defaultColumnWidths, props.columns),
)
const {
  templates: userTemplates,
  load: loadAccountTemplates,
  create: createAccountTemplate,
  update: updateAccountTemplate,
  remove: removeAccountTemplate,
} = useAccountPreferenceTemplates({
  templateType: "widths",
  getTableKey: () => props.templateKey,
  getUserKey: () => templateUserKey.value,
  normalizeRemote: normalizeRemoteTemplate,
  normalizeLocal: normalizeLocalTemplate,
  toConfig: widthTemplateConfig,
  readCache: readOnlineColumnWidthTemplates,
  writeCache: writeOnlineColumnWidthTemplates,
})
const selectedUserTemplate = computed(() =>
  userTemplates.value.find(
    (template) => template.id === selectedTemplateId.value,
  ),
)
const templateNote = computed(() => {
  if (selectedUserTemplate.value) {
    return `个人宽度模板：${selectedUserTemplate.value.name}`
  }
  return "系统默认宽度模板"
})
const totalDraftWidth = computed(() =>
  props.columns.reduce(
    (sum, column) => sum + Number(draftWidths.value[column.key] || 0),
    0,
  ),
)

function resolvedTemplateWidths(template) {
  return normalizeColumnWidthMap(
    template?.columnWidths,
    props.columns,
    normalizedDefaultWidths.value,
  )
}

function applyWidths(widths) {
  draftWidths.value = normalizeColumnWidthMap(
    widths,
    props.columns,
    normalizedDefaultWidths.value,
  )
}

function clampDraftWidth(key) {
  const current = Number(draftWidths.value[key])
  if (!Number.isFinite(current)) {
    draftWidths.value[key] =
      normalizedDefaultWidths.value[key] || MIN_ONLINE_COLUMN_WIDTH
    return
  }
  draftWidths.value[key] = Math.min(
    MAX_ONLINE_COLUMN_WIDTH,
    Math.max(MIN_ONLINE_COLUMN_WIDTH, Math.round(current)),
  )
}

function currentTemplateWidths() {
  return normalizeColumnWidthMap(
    draftWidths.value,
    props.columns,
    normalizedDefaultWidths.value,
  )
}

function normalizeLocalTemplate(template) {
  return {
    id: String(template?.id || ""),
    name: String(template?.name || ""),
    columnWidths: resolvedTemplateWidths(template),
    updatedAt: String(template?.updatedAt || ""),
  }
}

function normalizeRemoteTemplate(template) {
  return {
    id: String(template?.id || ""),
    name: String(template?.name || ""),
    columnWidths: normalizeColumnWidthMap(
      template?.config?.columnWidths,
      props.columns,
      normalizedDefaultWidths.value,
    ),
    updatedAt: String(template?.updated_at || ""),
  }
}

function widthTemplateConfig(template) {
  return {
    columnWidths: resolvedTemplateWidths(template),
  }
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

function matchingUserTemplate() {
  const signature = columnWidthsSignature(currentTemplateWidths())
  return userTemplates.value.find(
    (template) =>
      columnWidthsSignature(resolvedTemplateWidths(template)) === signature,
  )
}

const hasTemplateChanges = computed(() => {
  if (!props.templateKey) return false
  const baseline = selectedUserTemplate.value
    ? resolvedTemplateWidths(selectedUserTemplate.value)
    : normalizedDefaultWidths.value
  return (
    columnWidthsSignature(currentTemplateWidths()) !==
    columnWidthsSignature(baseline)
  )
})

function handleTemplateChange(templateId) {
  if (templateId === "default") {
    applyWidths(normalizedDefaultWidths.value)
    return
  }
  const template = userTemplates.value.find(
    (item) => item.id === templateId,
  )
  if (template) applyWidths(resolvedTemplateWidths(template))
}

async function addTemplate() {
  if (!props.templateKey) return null
  if (userTemplates.value.length >= 30) {
    ElMessage.warning("当前表格最多保存 30 个个人宽度模板")
    return null
  }
  try {
    const { value } = await ElMessageBox.prompt(
      "请输入模板名称，当前所有可见与隐藏字段的列宽会一起保存。",
      "新增列宽模板",
      {
        confirmButtonText: "保存模板",
        cancelButtonText: "取消",
        inputPlaceholder: "例如：运营宽表",
        inputValidator: (name) => {
          const normalized = String(name || "").trim()
          if (!normalized) return "模板名称不能为空"
          if (normalized.length > 40) return "模板名称不能超过 40 个字符"
          if (
            userTemplates.value.some(
              (template) =>
                template.name.toLowerCase() === normalized.toLowerCase(),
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
      columnWidths: currentTemplateWidths(),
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
  try {
    await updateAccountTemplate({
      ...template,
      columnWidths: currentTemplateWidths(),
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

async function deleteTemplate(template) {
  try {
    await ElMessageBox.confirm(
      `确定删除模板“${template.name}”？删除后不可恢复。`,
      "删除列宽模板",
      {
        confirmButtonText: "删除",
        cancelButtonText: "取消",
        type: "warning",
      },
    )
  } catch {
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
    applyWidths(normalizedDefaultWidths.value)
    emit("save", { columnWidths: normalizedDefaultWidths.value })
    visible.value = false
  }
  ElMessage.success(`模板“${template.name}”已删除`)
}

function restoreDefault() {
  selectedTemplateId.value = "default"
  applyWidths(normalizedDefaultWidths.value)
}

function closeDialog() {
  visible.value = false
}

async function save() {
  if (props.templateKey && hasTemplateChanges.value) {
    if (selectedUserTemplate.value) {
      try {
        await ElMessageBox.confirm(
          `模板“${selectedUserTemplate.value.name}”已修改，是否更新该模板并应用？`,
          "更新列宽模板",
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
  emit("save", { columnWidths: currentTemplateWidths() })
  visible.value = false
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

watch(
  () => props.modelValue,
  async (isVisible) => {
    if (!isVisible) return
    searchText.value = ""
    const templateLoad = loadUserTemplates()
    const current = normalizeColumnWidthMap(
      props.columnWidths,
      props.columns,
      normalizedDefaultWidths.value,
    )
    applyWidths(current)
    const matched = matchingUserTemplate()
    selectedTemplateId.value = matched?.id || "default"
    const initialSelectedId = selectedTemplateId.value
    await templateLoad
    if (selectedTemplateId.value !== initialSelectedId) return
    const remoteMatch = matchingUserTemplate(
      currentTemplateWidths(),
    )
    selectedTemplateId.value = remoteMatch?.id || "default"
    if (remoteMatch) applyWidths(resolvedTemplateWidths(remoteMatch))
  },
  { immediate: true },
)
</script>

<template>
  <Teleport to=".app-main">
    <el-drawer
      v-model="visible"
      title="列宽设置"
      direction="rtl"
      size="40vw"
      class="online-column-width-dialog"
      modal-class="online-column-drawer-modal"
      :append-to-body="false"
      :close-on-click-modal="false"
      :lock-scroll="false"
    >
      <OnlineTemplatePicker
        v-model="selectedTemplateId"
        class="online-column-width-dialog__template"
        default-label="默认宽度模板"
        :templates="userTemplates"
        :note="templateNote"
        can-create
        :can-delete="Boolean(selectedUserTemplate)"
        @change="handleTemplateChange"
        @create="addTemplate"
        @delete="deleteTemplate"
      />

      <div class="online-column-width-dialog__hint">
        单位 px，可设置 {{ MIN_ONLINE_COLUMN_WIDTH }}–{{ MAX_ONLINE_COLUMN_WIDTH }}。
        所有列宽之和超过表格容器宽度时保持设定宽度，并自动显示横向滚动条。
      </div>

      <div class="online-column-width-dialog__summary">
        <el-input
          v-model="searchText"
          :prefix-icon="Search"
          placeholder="搜索字段"
          clearable
        />
        <span>
          共 {{ columns.length }} 列，当前总宽 {{ totalDraftWidth }} px
        </span>
      </div>

      <div class="online-column-width-dialog__groups">
        <section
          v-for="group in filteredGroups"
          :key="group.name"
          class="online-column-width-dialog__group"
        >
          <h4>{{ group.name }}</h4>
          <div class="online-column-width-dialog__grid">
            <label
              v-for="column in group.columns"
              :key="column.key"
              class="online-column-width-dialog__item"
            >
              <span
                class="online-column-width-dialog__column-name"
                :title="column.label"
              >
                {{ column.label }}
              </span>
              <input
                v-model.number="draftWidths[column.key]"
                class="online-column-width-dialog__input"
                type="number"
                :min="MIN_ONLINE_COLUMN_WIDTH"
                :max="MAX_ONLINE_COLUMN_WIDTH"
                :step="10"
                @change="clampDraftWidth(column.key)"
              />
              <em>px</em>
            </label>
          </div>
        </section>
        <el-empty
          v-if="!filteredGroups.length"
          description="没有匹配字段"
          :image-size="64"
        />
      </div>

      <template #footer>
        <div class="online-column-width-dialog__footer">
          <el-button @click="restoreDefault">
            恢复默认宽度
          </el-button>
          <div>
            <el-button @click="closeDialog">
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
.online-column-width-dialog__template {
  flex: 0 0 auto;
  margin-bottom: 12px;
}

.online-column-width-dialog__hint {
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

.online-column-width-dialog__summary {
  display: flex;
  flex: 0 0 auto;
  align-items: center;
  justify-content: space-between;
  gap: 12px;
  margin-bottom: 10px;
}

.online-column-width-dialog__summary .el-input {
  width: 240px;
}

.online-column-width-dialog__summary span {
  color: #7b8491;
  font-size: 12px;
}

.online-column-width-dialog__groups {
  min-height: 0;
  flex: 1 1 auto;
  overflow: auto;
  padding: 2px 6px 14px 2px;
  scrollbar-gutter: stable;
  scrollbar-width: thin;
  scrollbar-color: #b8c0cb #f1f3f5;
}

.online-column-width-dialog__groups::-webkit-scrollbar {
  width: 8px;
}

.online-column-width-dialog__groups::-webkit-scrollbar-track {
  border-radius: 999px;
  background: #f1f3f5;
}

.online-column-width-dialog__groups::-webkit-scrollbar-thumb {
  border: 2px solid #f1f3f5;
  border-radius: 999px;
  background: #b8c0cb;
}

.online-column-width-dialog__group + .online-column-width-dialog__group {
  margin-top: 16px;
}

.online-column-width-dialog__group {
  content-visibility: auto;
  contain-intrinsic-size: auto 220px;
}

.online-column-width-dialog__group h4 {
  margin: 0 0 8px;
  color: #6f7b8b;
  font-size: 13px;
  font-weight: 600;
}

.online-column-width-dialog__grid {
  display: grid;
  grid-template-columns: repeat(2, minmax(0, 1fr));
  gap: 8px 12px;
}

.online-column-width-dialog__item {
  display: grid;
  min-width: 0;
  grid-template-columns: minmax(0, 1fr) 116px 18px;
  align-items: center;
  gap: 6px;
  padding: 7px 8px;
  border: 1px solid #e6e9ee;
  border-radius: 5px;
  background: #fbfcfd;
}

.online-column-width-dialog__column-name {
  min-width: 0;
  overflow: hidden;
  color: #303844;
  font-size: 12px;
  text-overflow: ellipsis;
  white-space: nowrap;
}

.online-column-width-dialog__input {
  width: 116px;
  height: 28px;
  padding: 0 6px;
  border: 1px solid #dcdfe6;
  border-radius: 4px;
  background: #fff;
  color: #303844;
  font: inherit;
  font-size: 12px;
  font-variant-numeric: tabular-nums;
  text-align: right;
  outline: none;
  transition:
    border-color 0.16s ease,
    box-shadow 0.16s ease;
}

.online-column-width-dialog__input:hover {
  border-color: #c0c4cc;
}

.online-column-width-dialog__input:focus {
  border-color: #409eff;
  box-shadow: 0 0 0 2px rgba(64, 158, 255, 0.14);
}

.online-column-width-dialog__item em {
  color: #8d96a3;
  font-size: 11px;
  font-style: normal;
}

.online-column-width-dialog__footer {
  display: flex;
  width: 100%;
  min-width: 0;
  align-items: center;
  justify-content: space-between;
  gap: 16px;
}

.online-column-width-dialog__footer > div {
  display: flex;
  gap: 8px;
}

@media (max-width: 820px) {
  .online-column-width-dialog__grid {
    grid-template-columns: 1fr;
  }
}
</style>

<style>
.online-column-width-dialog {
  width: 40vw !important;
  max-width: 40vw;
  height: 100%;
  border-radius: 8px 0 0 8px;
}

.online-column-width-dialog .el-drawer__header {
  flex: 0 0 auto;
  margin: 0;
  padding: 20px 24px 12px;
  border-bottom: 1px solid #edf0f3;
}

.online-column-width-dialog .el-drawer__title {
  color: #202936;
  font-size: 19px;
  font-weight: 600;
}

.online-column-width-dialog .el-drawer__body {
  display: flex;
  min-height: 0;
  flex: 1 1 auto;
  flex-direction: column;
  padding: 14px 18px 0;
  overflow: hidden;
}

.online-column-width-dialog .el-drawer__footer {
  flex: 0 0 auto;
  padding: 12px 18px 14px;
  border-top: 1px solid #eef1f4;
}
</style>
