<script setup>
import { Search } from "@element-plus/icons-vue"
import { ElMessage, ElMessageBox } from "element-plus"
import { computed, ref, watch } from "vue"

import { useAuthStore } from "@/modules/auth/auth.store"
import OnlineTemplatePicker from "./OnlineTemplatePicker.vue"
import {
  COLUMN_CONTROL_LABELS,
  COLUMN_CONTROL_MODES,
  columnControlTemplateSignature,
  normalizeColumnControlModes,
  readOnlineColumnControlTemplates,
  writeOnlineColumnControlTemplates,
} from "./online-column-controls"
import {
  accountTemplateErrorMessage,
  useAccountPreferenceTemplates,
} from "./online-account-templates"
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
  templateKey: {
    type: String,
    default: "",
  },
})

const emit = defineEmits(["update:modelValue", "save"])
const auth = useAuthStore()
const searchText = ref("")
const draftModes = ref({})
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
  templateType: "controls",
  getTableKey: () => props.templateKey,
  getUserKey: () => templateUserKey.value,
  normalizeRemote: normalizeRemoteTemplate,
  normalizeLocal: normalizeLocalTemplate,
  toConfig: controlTemplateConfig,
  readCache: readOnlineColumnControlTemplates,
  writeCache: writeOnlineColumnControlTemplates,
})
const selectedUserTemplate = computed(() =>
  userTemplates.value.find(
    (template) => template.id === selectedTemplateId.value,
  ),
)
const templateNote = computed(() => {
  if (selectedUserTemplate.value) {
    return `个人筛选搜索模板：${selectedUserTemplate.value.name}`
  }
  return "临时默认模板：沿用总表当前配置"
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

function applyModes(modes) {
  draftModes.value = normalizeColumnControlModes(
    modes,
    props.columns,
    props.defaultColumnControls,
  )
}

function currentTemplateControls() {
  return normalizeColumnControlModes(
    draftModes.value,
    props.columns,
    props.defaultColumnControls,
  )
}

function resolvedTemplateControls(template) {
  return normalizeColumnControlModes(
    template?.columnControls,
    props.columns,
    props.defaultColumnControls,
  )
}

function normalizeLocalTemplate(template) {
  return {
    id: String(template?.id || ""),
    name: String(template?.name || ""),
    columnControls: normalizeColumnControlModes(
      template?.columnControls,
      props.columns,
      props.defaultColumnControls,
    ),
    updatedAt: String(template?.updatedAt || ""),
  }
}

function normalizeRemoteTemplate(template) {
  return {
    id: String(template?.id || ""),
    name: String(template?.name || ""),
    columnControls: normalizeColumnControlModes(
      template?.config?.columnControls,
      props.columns,
      props.defaultColumnControls,
    ),
    updatedAt: String(template?.updated_at || ""),
  }
}

function controlTemplateConfig(template) {
  return {
    columnControls: normalizeColumnControlModes(
      template?.columnControls,
      props.columns,
      props.defaultColumnControls,
    ),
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

function matchingUserTemplate(controls = currentTemplateControls()) {
  const signature = columnControlTemplateSignature(controls)
  return userTemplates.value.find(
    (template) =>
      columnControlTemplateSignature(
        resolvedTemplateControls(template),
      ) === signature,
  )
}

const hasTemplateChanges = computed(() => {
  if (!props.templateKey) return false
  const baseline = selectedUserTemplate.value
    ? resolvedTemplateControls(selectedUserTemplate.value)
    : normalizeColumnControlModes(
        props.defaultColumnControls,
        props.columns,
        props.defaultColumnControls,
      )
  return (
    columnControlTemplateSignature(currentTemplateControls()) !==
    columnControlTemplateSignature(baseline)
  )
})

function restoreDefault() {
  selectedTemplateId.value = "default"
  applyModes(props.defaultColumnControls)
}

function handleTemplateChange(templateId) {
  if (templateId === "default") {
    restoreDefault()
    return
  }
  const template = userTemplates.value.find(
    (item) => item.id === templateId,
  )
  if (!template) return
  selectedTemplateId.value = template.id
  applyModes(template.columnControls)
}

async function addTemplate() {
  if (!props.templateKey) return null
  if (userTemplates.value.length >= 30) {
    ElMessage.warning("当前表格最多保存 30 个个人模板")
    return null
  }
  try {
    const { value } = await ElMessageBox.prompt(
      "请输入模板名称，当前所有字段的筛选、搜索、仅显示设置会一起保存。",
      "新增筛选搜索模板",
      {
        confirmButtonText: "保存模板",
        cancelButtonText: "取消",
        inputPlaceholder: "例如：日常运营筛选",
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
      columnControls: currentTemplateControls(),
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
      columnControls: currentTemplateControls(),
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
      "删除筛选搜索模板",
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
    restoreDefault()
    emit("save", currentTemplateControls())
    visible.value = false
  }
  ElMessage.success(`模板“${template.name}”已删除`)
}

async function save() {
  if (props.templateKey && hasTemplateChanges.value) {
    if (selectedUserTemplate.value) {
      try {
        await ElMessageBox.confirm(
          `模板“${selectedUserTemplate.value.name}”已修改，是否更新该模板并应用？`,
          "更新筛选搜索模板",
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
  emit("save", currentTemplateControls())
  visible.value = false
}

watch(
  () => props.modelValue,
  async (isVisible) => {
    if (!isVisible) return
    searchText.value = ""
    const templateLoad = loadUserTemplates()
    const current = normalizeColumnControlModes(
      props.columnControls,
      props.columns,
      props.defaultColumnControls,
    )
    applyModes(current)
    const initialTemplateId =
      matchingUserTemplate(current)?.id || "default"
    selectedTemplateId.value = initialTemplateId
    await templateLoad
    if (selectedTemplateId.value === initialTemplateId) {
      selectedTemplateId.value =
        matchingUserTemplate(current)?.id || "default"
    }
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
      <OnlineTemplatePicker
        v-model="selectedTemplateId"
        class="online-column-control-dialog__template"
        default-label="临时默认模板"
        :templates="userTemplates"
        :note="templateNote"
        can-create
        :can-delete="Boolean(selectedUserTemplate)"
        @change="handleTemplateChange"
        @create="addTemplate"
        @delete="deleteTemplate"
      />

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
                v-model="draftModes[column.key]"
                :name="`column-control-${column.key}`"
                size="small"
              >
                <el-radio
                  :value="COLUMN_CONTROL_MODES.FILTER"
                >
                  {{ COLUMN_CONTROL_LABELS.filter }}
                </el-radio>
                <el-radio
                  :value="COLUMN_CONTROL_MODES.SEARCH"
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
            恢复默认模板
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
.online-column-control-dialog__template {
  flex: 0 0 auto;
  margin-bottom: 12px;
}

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
  grid-template-columns: repeat(2, minmax(0, 1fr));
  gap: 8px 12px;
}

.online-column-control-dialog__item {
  display: grid;
  min-width: 0;
  grid-template-columns: minmax(0, 1fr) auto;
  align-items: center;
  gap: 8px;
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
  margin-right: 4px;
}

.online-column-control-dialog__item :deep(.el-radio:last-child) {
  margin-right: 0;
}

.online-column-control-dialog__item :deep(.el-radio-group) {
  flex-wrap: nowrap;
  white-space: nowrap;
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

@media (max-width: 900px) {
  .online-column-control-dialog__list {
    grid-template-columns: 1fr;
  }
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
