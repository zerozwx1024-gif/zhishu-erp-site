<script setup>
import {
  Check,
  Key,
  Lock,
  UserFilled,
  Warning,
} from '@element-plus/icons-vue'
import { ElMessage, ElMessageBox } from 'element-plus'
import {
  computed,
  nextTick,
  onBeforeUnmount,
  onMounted,
  reactive,
  ref,
  watch,
} from 'vue'

import { formatDateTime } from '@/shared/utils/date'
import { roleApi } from '../organization.api'
import {
  isRoleDirty,
  normalizeRoleCode,
  roleFormFromRow,
  rolePayload,
  roleSnapshot,
} from '../roleEditorModel'
import { summarizePermissionSelection } from '../rolePermissionModel'
import RolePermissionEditor from './RolePermissionEditor.vue'

const props = defineProps({
  modelValue: {
    type: Boolean,
    default: false,
  },
  role: {
    type: Object,
    default: null,
  },
  groups: {
    type: Array,
    default: () => [],
  },
  grantableCodes: {
    type: Array,
    default: null,
  },
  permissionLoading: {
    type: Boolean,
    default: false,
  },
  permissionError: {
    type: String,
    default: '',
  },
})

const emit = defineEmits([
  'update:modelValue',
  'saved',
  'retry-permissions',
])
const formRef = ref()
const saving = ref(false)
const form = reactive(roleFormFromRow(null))
const originalSnapshot = ref(roleSnapshot(form))
const serverErrors = ref({})

const dialogVisible = computed({
  get: () => props.modelValue,
  set: (value) => emit('update:modelValue', value),
})
const isCreate = computed(() => !form.id)
const roleStatusText = computed(
  () => (form.status === 'active' ? '启用' : '停用'),
)
const roleInitial = computed(
  () => (form.name.trim() || '新').slice(0, 1).toUpperCase(),
)
const dirty = computed(() =>
  isRoleDirty(form, originalSnapshot.value),
)
const permissionSummary = computed(() =>
  summarizePermissionSelection(
    props.groups,
    form.permission_codes,
  ),
)
const canSubmit = computed(
  () => !saving.value && (isCreate.value || dirty.value),
)

const rules = {
  name: [
    {
      required: true,
      whitespace: true,
      message: '请输入角色名称',
      trigger: 'blur',
    },
    {
      max: 50,
      message: '角色名称不能超过 50 个字符',
      trigger: 'blur',
    },
  ],
  code: [
    {
      required: true,
      message: '请输入角色编码',
      trigger: 'blur',
    },
    {
      pattern: /^[A-Z][A-Z0-9_-]{0,49}$/,
      message: '编码需以大写字母开头，只能包含大写字母、数字、下划线和连字符',
      trigger: 'blur',
    },
  ],
  description: [
    {
      max: 500,
      message: '角色描述不能超过 500 个字符',
      trigger: 'blur',
    },
  ],
}

function resetForm() {
  Object.assign(form, roleFormFromRow(props.role))
  originalSnapshot.value = roleSnapshot(form)
  serverErrors.value = {}
  nextTick(() => formRef.value?.clearValidate())
}

function handleCodeInput(value) {
  form.code = normalizeRoleCode(value)
  serverErrors.value.code = ''
}

function clearFieldError(field) {
  if (serverErrors.value[field]) serverErrors.value[field] = ''
}

function extractErrorMessages(error) {
  const data = error?.response?.data
  if (!data) return ['保存失败，请检查网络后重试']
  if (typeof data === 'string') return [data]

  const visibleFields = new Set([
    'name',
    'code',
    'description',
    'status',
    'sort',
  ])
  const nextErrors = {}
  const messages = []
  for (const [field, value] of Object.entries(data)) {
    const text = Array.isArray(value) ? value.join('；') : String(value)
    if (visibleFields.has(field)) nextErrors[field] = text
    else messages.push(text)
  }
  serverErrors.value = nextErrors
  if (messages.length) return messages
  if (Object.keys(nextErrors).length) {
    return ['部分字段需要调整，请检查弹窗中的提示']
  }
  return ['保存失败，请稍后重试']
}

async function submit() {
  if (saving.value) return
  try {
    await formRef.value?.validate()
  } catch {
    return
  }

  saving.value = true
  serverErrors.value = {}
  try {
    const payload = rolePayload(form)
    const response = form.id
      ? await roleApi.update(form.id, payload)
      : await roleApi.create(payload)
    originalSnapshot.value = roleSnapshot(form)
    ElMessage.success(isCreate.value ? '角色已创建' : '角色已更新')
    emit('saved', response.data)
    dialogVisible.value = false
  } catch (error) {
    ElMessage.error(extractErrorMessages(error).join('；'))
  } finally {
    saving.value = false
  }
}

async function handleBeforeClose(done) {
  if (saving.value) return
  if (!dirty.value) {
    done()
    return
  }

  try {
    await ElMessageBox.confirm(
      '当前角色还有未保存的修改，关闭后这些修改会丢失。',
      '放弃未保存的修改？',
      {
        type: 'warning',
        confirmButtonText: '放弃修改',
        cancelButtonText: '继续编辑',
        distinguishCancelAndClose: true,
      },
    )
    done()
  } catch {
    // Stay in the editor when the user chooses to continue editing.
  }
}

function requestClose() {
  handleBeforeClose(() => {
    dialogVisible.value = false
  })
}

function handleKeyboard(event) {
  if (
    !props.modelValue ||
    saving.value ||
    !(event.ctrlKey || event.metaKey) ||
    event.key !== 'Enter'
  ) {
    return
  }
  event.preventDefault()
  submit()
}

watch(
  [() => props.modelValue, () => props.role?.id],
  ([visible]) => {
    if (visible) resetForm()
  },
  { immediate: true },
)

onMounted(() => window.addEventListener('keydown', handleKeyboard))
onBeforeUnmount(() =>
  window.removeEventListener('keydown', handleKeyboard),
)
</script>

<template>
  <el-dialog
    v-model="dialogVisible"
    class="role-editor-dialog"
    width="1160px"
    append-to-body
    destroy-on-close
    align-center
    :close-on-click-modal="false"
    :close-on-press-escape="!saving"
    :before-close="handleBeforeClose"
  >
    <template #header>
      <div class="role-dialog-header">
        <div class="role-dialog-avatar">
          <span>{{ roleInitial }}</span>
          <el-icon><UserFilled /></el-icon>
        </div>
        <div class="role-dialog-title">
          <span>ACCESS CONTROL · 角色权限</span>
          <h2>{{ isCreate ? '创建新角色' : '编辑角色' }}</h2>
          <p>
            {{
              isCreate
                ? "定义角色身份，并从系统导航中分配访问与操作权限。"
                : "调整角色资料和权限，保存后立即影响关联账号。"
            }}
          </p>
        </div>
        <div class="role-dialog-state">
          <span
            class="status-pill"
            :class="{
              'is-disabled': form.status === 'disabled',
            }"
          >
            {{ roleStatusText }}
          </span>
          <span v-if="dirty" class="dirty-pill">未保存</span>
        </div>
      </div>
    </template>

    <el-form
      ref="formRef"
      class="role-editor-form"
      :model="form"
      :rules="rules"
      label-position="top"
      autocomplete="off"
      @submit.prevent
    >
      <div class="role-editor-layout">
        <aside class="role-editor-sidebar">
          <section class="editor-panel">
            <header class="panel-heading">
              <div>
                <span>角色资料</span>
                <h3>基础信息</h3>
              </div>
              <el-icon><Key /></el-icon>
            </header>

            <el-form-item
              label="角色名称"
              prop="name"
              :error="serverErrors.name"
            >
              <el-input
                v-model="form.name"
                maxlength="50"
                placeholder="例如：销售主管"
                @input="clearFieldError('name')"
              />
            </el-form-item>

            <el-form-item
              label="角色编码"
              prop="code"
              :error="serverErrors.code"
            >
              <el-input
                :model-value="form.code"
                maxlength="50"
                placeholder="例如：SALES_MANAGER"
                @input="handleCodeInput"
              >
                <template #prefix>
                  <el-icon><Lock /></el-icon>
                </template>
              </el-input>
              <p class="field-hint">
                使用大写字母、数字、下划线和连字符（-）；建议保持稳定，避免外部流程依赖失效。
              </p>
            </el-form-item>

            <el-form-item
              label="角色描述"
              prop="description"
              :error="serverErrors.description"
            >
              <el-input
                v-model="form.description"
                type="textarea"
                :rows="4"
                maxlength="500"
                show-word-limit
                resize="none"
                placeholder="说明这个角色的职责和使用范围"
                @input="clearFieldError('description')"
              />
            </el-form-item>

            <div class="field-pair">
              <el-form-item label="状态" prop="status">
                <el-radio-group
                  v-model="form.status"
                  class="status-options"
                >
                  <el-radio-button value="active">
                    启用
                  </el-radio-button>
                  <el-radio-button value="disabled">
                    停用
                  </el-radio-button>
                </el-radio-group>
              </el-form-item>
              <el-form-item label="排序" prop="sort">
                <el-input-number
                  v-model="form.sort"
                  :min="0"
                  :max="9999"
                  controls-position="right"
                />
              </el-form-item>
            </div>

            <p class="status-hint">
              {{
                form.status === "active"
                  ? "启用后，拥有此角色的账号会获得所选权限。"
                  : "停用后，关联账号不会通过此角色获得权限。"
              }}
            </p>
          </section>

          <section v-if="!isCreate" class="editor-panel meta-panel">
            <header class="panel-heading">
              <div>
                <span>使用情况</span>
                <h3>角色信息</h3>
              </div>
            </header>
            <dl class="role-meta-list">
              <div>
                <dt>关联账号</dt>
                <dd>{{ form.account_count }} 个</dd>
              </div>
              <div>
                <dt>创建时间</dt>
                <dd>{{ formatDateTime(form.created_at) }}</dd>
              </div>
              <div>
                <dt>最后更新</dt>
                <dd>{{ formatDateTime(form.updated_at) }}</dd>
              </div>
            </dl>
          </section>

          <div
            v-if="form.account_count > 0"
            class="role-impact-note"
          >
            <el-icon><Warning /></el-icon>
            <div>
              <strong>影响已有账号</strong>
              <span>
                该角色关联 {{ form.account_count }}
                个账号，保存权限后会立即生效。
              </span>
            </div>
          </div>
        </aside>

        <section class="role-editor-main">
          <header class="permission-panel-heading">
            <div>
              <span>功能权限</span>
              <h3>配置角色可以访问和操作的页面</h3>
              <p>
                权限分为页面访问、业务操作和敏感数据字段；后两者会自动包含页面访问。
              </p>
            </div>
            <div class="permission-summary">
              <strong>{{ permissionSummary.selectedTotal }}</strong>
              <span>项权限已选</span>
            </div>
          </header>

          <el-alert
            v-if="permissionError"
            type="error"
            :closable="false"
            show-icon
            class="permission-error"
          >
            <template #title>
              权限配置加载失败
            </template>
            <div class="permission-error-body">
              <span>{{ permissionError }}</span>
              <el-button
                link
                type="primary"
                @click="emit('retry-permissions')"
              >
                重新加载
              </el-button>
            </div>
          </el-alert>
          <el-alert
            v-else-if="
              !permissionLoading &&
                permissionSummary.selectedTotal === 0
            "
            type="warning"
            :closable="false"
            show-icon
            class="permission-error"
            title="当前角色尚未选择权限。角色仍可保存，但关联账号不会获得任何功能权限。"
          />

          <RolePermissionEditor
            v-model="form.permission_codes"
            :groups="groups"
            :grantable-codes="grantableCodes"
            :loading="permissionLoading"
          />
        </section>
      </div>
    </el-form>

    <template #footer>
      <div class="role-dialog-footer">
        <div class="footer-state" aria-live="polite">
          <span
            class="state-dot"
            :class="{ 'is-dirty': dirty }"
          ></span>
          <span>
            {{ dirty ? "有未保存的修改" : "所有修改均已保存" }}
          </span>
          <span class="shortcut-hint">Ctrl + Enter 保存</span>
        </div>
        <div class="footer-actions">
          <el-button
            v-if="dirty && !saving"
            text
            @click="resetForm"
          >
            撤销更改
          </el-button>
          <el-button :disabled="saving" @click="requestClose">
            取消
          </el-button>
          <el-button
            type="primary"
            :loading="saving"
            :disabled="!canSubmit"
            @click="submit"
          >
            <el-icon v-if="!saving">
              <Check />
            </el-icon>
            {{ isCreate ? "创建角色" : "保存修改" }}
          </el-button>
        </div>
      </div>
    </template>
  </el-dialog>
</template>

<style scoped>
:global(.role-editor-dialog .el-dialog__body) {
  max-height: calc(100vh - 190px);
  padding-top: var(--erp-space-2);
  overflow-y: auto;
}

.role-dialog-header {
  display: flex;
  align-items: center;
  gap: var(--erp-space-3);
  padding-right: 28px;
}

.role-dialog-avatar {
  position: relative;
  display: grid;
  width: 46px;
  height: 46px;
  flex: 0 0 46px;
  color: var(--erp-color-primary);
  background: var(--erp-color-primary-soft);
  border: var(--erp-border-width) solid
    color-mix(
      in srgb,
      var(--erp-color-primary) 18%,
      var(--erp-color-border)
    );
  border-radius: var(--erp-radius-md);
  font-size: 18px;
  font-weight: var(--erp-font-weight-semibold);
  place-items: center;
}

.role-dialog-avatar .el-icon {
  position: absolute;
  right: 4px;
  bottom: 3px;
  color: var(--erp-color-text-muted);
  font-size: 11px;
}

.role-dialog-title {
  min-width: 0;
  flex: 1;
}

.role-dialog-title > span,
.permission-panel-heading > div > span,
.panel-heading span {
  color: var(--erp-color-text-muted);
  font-size: 10px;
  font-weight: var(--erp-font-weight-medium);
  letter-spacing: 0.05em;
}

.role-dialog-title h2 {
  margin: 1px 0 0;
  color: var(--erp-color-text);
  font-size: 18px;
  font-weight: var(--erp-font-weight-semibold);
  line-height: var(--erp-line-height-compact);
}

.role-dialog-title p {
  margin: 3px 0 0;
  color: var(--erp-color-text-secondary);
  font-size: var(--erp-font-size-xs);
  line-height: 1.5;
}

.role-dialog-state {
  display: flex;
  flex: 0 0 auto;
  align-items: center;
  gap: 6px;
}

.status-pill,
.dirty-pill {
  display: inline-flex;
  height: 24px;
  align-items: center;
  padding: 0 9px;
  font-size: 11px;
  font-weight: var(--erp-font-weight-medium);
  line-height: 24px;
  border-radius: 999px;
}

.status-pill {
  color: var(--erp-color-success);
  background: color-mix(
    in srgb,
    var(--erp-color-success) 10%,
    var(--erp-color-surface)
  );
}

.status-pill.is-disabled {
  color: var(--erp-color-text-secondary);
  background: var(--erp-color-surface-subtle);
}

.dirty-pill {
  color: var(--erp-color-warning);
  background: color-mix(
    in srgb,
    var(--erp-color-warning) 10%,
    var(--erp-color-surface)
  );
}

.role-editor-layout {
  display: grid;
  grid-template-columns: 320px minmax(0, 1fr);
  align-items: start;
  gap: var(--erp-space-4);
}

.role-editor-sidebar,
.role-editor-main {
  min-width: 0;
}

.role-editor-sidebar {
  display: flex;
  flex-direction: column;
  gap: var(--erp-space-3);
}

.editor-panel {
  padding: var(--erp-space-4);
  background: var(--erp-color-surface-subtle);
  border: var(--erp-border-width) solid var(--erp-color-border);
  border-radius: var(--erp-radius-md);
}

.panel-heading {
  display: flex;
  align-items: flex-start;
  justify-content: space-between;
  gap: var(--erp-space-2);
  margin-bottom: var(--erp-space-4);
}

.panel-heading > div {
  display: flex;
  min-width: 0;
  flex-direction: column;
  gap: 1px;
}

.panel-heading h3,
.permission-panel-heading h3 {
  margin: 0;
  color: var(--erp-color-text);
  font-size: var(--erp-font-size-base);
  font-weight: var(--erp-font-weight-semibold);
  line-height: var(--erp-line-height-compact);
}

.panel-heading > .el-icon {
  color: var(--erp-color-text-muted);
}

.editor-panel :deep(.el-form-item) {
  margin-bottom: var(--erp-space-3);
}

.editor-panel :deep(.el-form-item:last-of-type) {
  margin-bottom: 0;
}

.editor-panel :deep(.el-form-item__label) {
  padding-bottom: 5px;
  font-size: var(--erp-font-size-xs);
}

.field-pair {
  display: grid;
  grid-template-columns: minmax(0, 1fr) 104px;
  gap: var(--erp-space-2);
}

.field-pair :deep(.el-input-number) {
  width: 100%;
}

.status-options {
  display: grid;
  grid-template-columns: 1fr 1fr;
  width: 100%;
}

.status-options :deep(.el-radio-button) {
  width: 100%;
}

.status-options :deep(.el-radio-button__inner) {
  width: 100%;
  padding-inline: 8px;
}

.field-hint,
.status-hint {
  margin: 5px 0 0;
  color: var(--erp-color-text-muted);
  font-size: 10px;
  line-height: 1.5;
}

.status-hint {
  padding: 8px 10px;
  background: var(--erp-color-surface);
  border-radius: var(--erp-radius-sm);
}

.role-meta-list {
  display: flex;
  flex-direction: column;
  gap: 8px;
  margin: 0;
}

.role-meta-list > div {
  display: flex;
  align-items: flex-start;
  justify-content: space-between;
  gap: var(--erp-space-3);
}

.role-meta-list dt {
  color: var(--erp-color-text-muted);
  font-size: 11px;
}

.role-meta-list dd {
  margin: 0;
  color: var(--erp-color-text-secondary);
  font-size: 11px;
  text-align: right;
}

.role-impact-note {
  display: flex;
  align-items: flex-start;
  gap: var(--erp-space-2);
  padding: 11px var(--erp-space-3);
  color: var(--erp-color-warning);
  background: color-mix(
    in srgb,
    var(--erp-color-warning) 8%,
    var(--erp-color-surface)
  );
  border: var(--erp-border-width) solid
    color-mix(
      in srgb,
      var(--erp-color-warning) 22%,
      var(--erp-color-border)
    );
  border-radius: var(--erp-radius-md);
}

.role-impact-note > .el-icon {
  flex: 0 0 auto;
  margin-top: 2px;
}

.role-impact-note > div {
  display: flex;
  flex-direction: column;
  gap: 2px;
}

.role-impact-note strong {
  font-size: var(--erp-font-size-xs);
}

.role-impact-note span {
  color: var(--erp-color-text-secondary);
  font-size: 10px;
  line-height: 1.5;
}

.role-editor-main {
  display: flex;
  flex-direction: column;
  gap: var(--erp-space-3);
}

.permission-panel-heading {
  display: flex;
  align-items: flex-start;
  justify-content: space-between;
  gap: var(--erp-space-4);
  padding: 2px 2px 0;
}

.permission-panel-heading > div:first-child {
  min-width: 0;
}

.permission-panel-heading h3 {
  margin-top: 2px;
  font-size: var(--erp-font-size-lg);
}

.permission-panel-heading p {
  margin: 4px 0 0;
  color: var(--erp-color-text-secondary);
  font-size: var(--erp-font-size-xs);
  line-height: 1.55;
}

.permission-summary {
  display: flex;
  flex: 0 0 auto;
  align-items: baseline;
  gap: 5px;
  padding: 8px 12px;
  background: var(--erp-color-primary-soft);
  border-radius: var(--erp-radius-md);
}

.permission-summary strong {
  color: var(--erp-color-primary);
  font-size: 20px;
  line-height: 1;
}

.permission-summary span {
  color: var(--erp-color-primary);
  font-size: 11px;
}

.permission-error {
  margin: 0;
}

.permission-error-body {
  display: flex;
  flex-wrap: wrap;
  align-items: center;
  justify-content: space-between;
  gap: var(--erp-space-2);
}

.role-dialog-footer {
  display: flex;
  align-items: center;
  justify-content: space-between;
  gap: var(--erp-space-4);
}

.footer-state {
  display: flex;
  min-width: 0;
  flex-wrap: wrap;
  align-items: center;
  gap: 7px;
  color: var(--erp-color-text-secondary);
  font-size: var(--erp-font-size-xs);
}

.state-dot {
  width: 7px;
  height: 7px;
  flex: 0 0 7px;
  background: var(--erp-color-success);
  border-radius: 50%;
}

.state-dot.is-dirty {
  background: var(--erp-color-warning);
}

.shortcut-hint {
  color: var(--erp-color-text-muted);
  font-size: 10px;
}

.footer-actions {
  display: flex;
  flex: 0 0 auto;
  align-items: center;
}

@media (max-width: 1100px) {
  .role-dialog-header {
    align-items: flex-start;
  }

  .role-editor-layout {
    grid-template-columns: 1fr;
  }

  .role-editor-sidebar {
    display: grid;
    grid-template-columns: minmax(0, 1.15fr) minmax(250px, 0.85fr);
    align-items: start;
  }

  .role-impact-note {
    grid-column: 1 / -1;
  }
}

@media (max-width: 820px) {
  .role-dialog-state {
    display: none;
  }
}

@media (max-width: 620px) {
  .role-dialog-title p,
  .role-dialog-avatar {
    display: none;
  }

  .role-editor-sidebar {
    display: flex;
  }

  .field-pair {
    grid-template-columns: 1fr;
  }

  .permission-panel-heading {
    flex-direction: column;
  }

  .role-dialog-footer {
    align-items: stretch;
    flex-direction: column;
  }

  .footer-actions {
    justify-content: flex-end;
  }

  .shortcut-hint {
    display: none;
  }
}
</style>
