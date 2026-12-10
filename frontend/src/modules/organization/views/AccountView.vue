<script setup>
import { CopyDocument, Plus, Search } from '@element-plus/icons-vue'
import { ElMessage, ElMessageBox } from 'element-plus'
import { computed, onBeforeUnmount, onMounted, reactive, ref, watch } from 'vue'

import { accountApi, readPage, roleApi, userApi } from '../organization.api'
import {
  ORGANIZATION_PAGE_SIZE,
  ORGANIZATION_PAGE_SIZES,
} from '../organization.pagination'
import { formatDateTime, statusTagType } from '../organization.utils'
import { useAuthStore } from '@/modules/auth/auth.store'
import ProTable from '@/shared/components/ProTable.vue'

const auth = useAuthStore()

const loading = ref(false)
const saving = ref(false)
const keyword = ref('')
const statusFilter = ref('')
const accounts = ref([])
const total = ref(0)
const currentPage = ref(1)
const pageSize = ref(ORGANIZATION_PAGE_SIZE)
const users = ref([])
const roles = ref([])
const accountOptions = ref([])
const dialogVisible = ref(false)
const passwordRevealLoadingId = ref(null)
const revealedPasswords = reactive({})
const formRef = ref()
const form = reactive(defaultForm())
let passwordHideTimer = null

const rules = {
  username: [
    { required: true, message: '请输入登录账号', trigger: 'blur' },
    {
      pattern: /^[\p{L}\p{N}\p{M}_·.@ -]{2,64}$/u,
      message: '账号只能使用姓名中的文字、字母、数字、空格及 _ · . @ -，长度 2-64 位',
      trigger: 'blur',
    },
  ],
  password: [
    {
      validator: (rule, value, callback) => {
        if (!form.id && !value) {
          callback(new Error('新建账号必须设置登录密码'))
          return
        }
        if (value && value.length < 8) {
          callback(new Error('密码至少 8 位'))
          return
        }
        callback()
      },
      trigger: 'blur',
    },
  ],
  password_confirm: [
    {
      validator: (rule, value, callback) => {
        if (!form.password && !value) {
          callback()
          return
        }
        if (!value) {
          callback(new Error('请再次输入密码'))
          return
        }
        if (value !== form.password) {
          callback(new Error('两次输入的密码不一致'))
          return
        }
        callback()
      },
      trigger: 'blur',
    },
  ],
}

const availableUsers = computed(() =>
  users.value.filter(
    (user) =>
      !accountOptions.value.some(
        (account) => account.user_id === user.id && account.id !== form.id,
      ) || user.id === form.user,
  ),
)
const columns = computed(() => [
  { field: 'username', title: '登录账号', minWidth: 130 },
  { field: 'user_employee_no', title: '工号', minWidth: 100 },
  { field: 'user_name', title: '绑定用户', minWidth: 110 },
  { field: 'organization_name', title: '组织 / 部门', minWidth: 180 },
  { field: 'role_names', title: '角色', minWidth: 160 },
  { field: 'status', title: '状态', width: 96 },
  {
    field: 'is_super_admin',
    title: '超级管理员',
    width: 104,
    align: 'center',
  },
  { field: 'password_updated_at', title: '密码更新', minWidth: 160 },
  ...(auth.hasPermission('account.reveal_password')
    ? [
        {
          field: 'current_password',
          title: '当前密码',
          minWidth: 190,
        },
      ]
    : []),
  { field: 'last_login_at', title: '最后登录', minWidth: 160 },
  ...(auth.hasPermission('account.field.last_login_ip')
    ? [{ field: 'last_login_ip', title: '最后登录 IP', minWidth: 130 }]
    : []),
])

function defaultForm() {
  return {
    id: null,
    username: '',
    password: '',
    password_confirm: '',
    user: null,
    email: '',
    mobile: '',
    roles: [],
    status: 'active',
    is_super_admin: false,
    password_updated_at: null,
    remark: '',
  }
}

async function load() {
  hideRevealedPasswords()
  loading.value = true
  try {
    const response = await accountApi.list({
      page: currentPage.value,
      page_size: pageSize.value,
      search: keyword.value.trim() || undefined,
      status: statusFilter.value || undefined,
    })
    const page = readPage(response)
    accounts.value = page.results
    total.value = page.count
    if (!page.results.length && page.count && currentPage.value > 1) {
      currentPage.value -= 1
    }
  } catch {
    ElMessage.error('加载账号数据失败')
  } finally {
    loading.value = false
  }
}

async function loadLookups() {
  const [userRes, roleRes, accountRes] = await Promise.all([
    userApi.options(),
    roleApi.options(),
    accountApi.options(),
  ])
  users.value = userRes.data
  roles.value = roleRes.data
  accountOptions.value = accountRes.data
}

function openCreate() {
  Object.assign(form, defaultForm())
  dialogVisible.value = true
  formRef.value?.clearValidate()
}

function openEdit(row) {
  Object.assign(form, defaultForm(), {
    id: row.id,
    username: row.username,
    user: row.user,
    email: row.email,
    mobile: row.mobile,
    roles: row.roles || [],
    status: row.status,
    is_super_admin: row.is_super_admin,
    password_updated_at: row.password_updated_at,
    remark: row.remark,
  })
  dialogVisible.value = true
  formRef.value?.clearValidate()
}

function isPasswordRevealed(row) {
  return Object.prototype.hasOwnProperty.call(revealedPasswords, row.id)
}

function hideRevealedPasswords() {
  if (passwordHideTimer) {
    window.clearTimeout(passwordHideTimer)
    passwordHideTimer = null
  }
  Object.keys(revealedPasswords).forEach((key) => {
    delete revealedPasswords[key]
  })
}

function hidePassword(row) {
  delete revealedPasswords[row.id]
}

async function togglePassword(row) {
  if (isPasswordRevealed(row)) {
    hidePassword(row)
    return
  }
  if (passwordRevealLoadingId.value) return
  passwordRevealLoadingId.value = row.id
  try {
    const { data } = await accountApi.revealPassword(row.id)
    hideRevealedPasswords()
    revealedPasswords[row.id] = data.password
    passwordHideTimer = window.setTimeout(hideRevealedPasswords, 30000)
  } catch (error) {
    ElMessage.error(
      error?.response?.data?.detail || '当前密码无法查看，请重新设置密码',
    )
  } finally {
    passwordRevealLoadingId.value = null
  }
}

async function copyRevealedPassword(row) {
  const password = revealedPasswords[row.id]
  if (!password) return
  try {
    await navigator.clipboard.writeText(password)
    ElMessage.success('当前密码已复制')
  } catch {
    const textarea = document.createElement('textarea')
    textarea.value = password
    textarea.style.position = 'fixed'
    textarea.style.opacity = '0'
    document.body.appendChild(textarea)
    textarea.select()
    const copied = document.execCommand('copy')
    document.body.removeChild(textarea)
    if (copied) {
      ElMessage.success('当前密码已复制')
    } else {
      ElMessage.error('复制失败，请手动选择密码复制')
    }
  }
}

function onUserChange(userId) {
  const user = users.value.find((item) => item.id === userId)
  if (!user) return
  form.username = user.name
  if (!form.email) form.email = user.email || ''
  if (!form.mobile) form.mobile = user.mobile || ''
}

async function submit() {
  try {
    await formRef.value.validate()
  } catch {
    return
  }

  saving.value = true
  let saved = false
  try {
    const payload = { ...form }
    const passwordChanged = Boolean(payload.password)
    delete payload.id
    delete payload.password_confirm
    if (!payload.password) delete payload.password
    if (form.id) {
      await accountApi.update(form.id, payload)
      ElMessage.success(passwordChanged ? '账号及密码已更新' : '账号已更新')
    } else {
      await accountApi.create(payload)
      ElMessage.success('账号已创建')
    }
    saved = true
    dialogVisible.value = false
  } catch (error) {
    const data = error?.response?.data
    ElMessage.error(data ? Object.values(data).flat().join('；') : '保存失败')
  } finally {
    saving.value = false
  }

  if (!saved) return
  try {
    await load()
    await loadLookups()
  } catch {
    ElMessage.warning('账号已保存，但列表刷新失败，请手动刷新页面')
  }
}

async function remove(row) {
  try {
    await ElMessageBox.confirm(`确定删除登录账号「${row.username}」吗？`, '删除确认', { type: 'warning', confirmButtonText: '确定', cancelButtonText: '取消' })
  } catch {
    return
  }
  try {
    await accountApi.remove(row.id)
    ElMessage.success('账号已删除')
    await load()
  } catch {
    ElMessage.error('删除失败')
  }
}

function search() {
  if (currentPage.value !== 1) currentPage.value = 1
  else load()
}

function changePage(value) {
  currentPage.value = Number(value)
}

function changePageSize(value) {
  currentPage.value = 1
  pageSize.value = Number(value)
}

watch([currentPage, pageSize], load)

onMounted(async () => {
  await Promise.all([load(), loadLookups()])
})

onBeforeUnmount(hideRevealedPasswords)
</script>

<template>
  <section class="page">
    <el-card shadow="never" class="table-card">
      <ProTable
        :rows="accounts"
        :columns="columns"
        :loading="loading"
        :total="total"
        :page="currentPage"
        :page-size="pageSize"
        :page-sizes="ORGANIZATION_PAGE_SIZES"
        :action-width="120"
        storage-key="organization-accounts"
        @page-change="changePage"
        @page-size-change="changePageSize"
      >
        <template #toolbar>
          <el-input
            v-model="keyword"
            placeholder="搜索账号、姓名、邮箱或手机"
            clearable
            style="width: 260px"
            @keyup.enter="search"
          >
            <template #prefix>
              <el-icon><Search /></el-icon>
            </template>
          </el-input>
          <el-select
            v-model="statusFilter"
            placeholder="全部状态"
            clearable
            style="width: 150px"
            @change="search"
          >
            <el-option label="启用" value="active" />
            <el-option label="停用" value="disabled" />
            <el-option label="锁定" value="locked" />
          </el-select>
          <el-button
            v-if="auth.hasPermission('account.create')"
            type="primary"
            @click="openCreate"
          >
            <el-icon><Plus /></el-icon>
            新增账号
          </el-button>
        </template>
        <template #cell-user_employee_no="{ row }">
          {{ row.user_employee_no || "-" }}
        </template>
        <template #cell-user_name="{ row }">
          {{ row.user_name || "未绑定" }}
        </template>
        <template #cell-organization_name="{ row }">
          <span v-if="row.organization_name">
            {{ row.organization_name }}
          </span>
          <span v-if="row.department_name" class="muted">
            / {{ row.department_name }}
          </span>
          <span
            v-if="!row.organization_name && !row.department_name"
            class="muted"
          >
            -
          </span>
        </template>
        <template #cell-role_names="{ row }">
          <div class="table-role-list">
            <el-tag
              v-for="name in row.role_names"
              :key="name"
              class="role-tag"
              type="info"
              effect="plain"
            >
              {{ name }}
            </el-tag>
            <span v-if="!row.role_names?.length" class="muted">
              未分配
            </span>
          </div>
        </template>
        <template #cell-status="{ row }">
          <el-tag :type="statusTagType(row.status)" effect="plain">
            {{ row.status_display }}
          </el-tag>
        </template>
        <template #cell-is_super_admin="{ row }">
          <el-tag
            v-if="row.is_super_admin"
            type="danger"
            effect="plain"
          >
            是
          </el-tag>
          <span v-else class="muted">否</span>
        </template>
        <template #cell-password_updated_at="{ row }">
          {{ formatDateTime(row.password_updated_at) }}
        </template>
        <template #cell-current_password="{ row }">
          <div class="account-password-cell">
            <code
              v-if="isPasswordRevealed(row)"
              class="account-password-value"
            >
              {{ revealedPasswords[row.id] }}
            </code>
            <span
              v-else-if="row.password_revealable"
              class="password-mask"
            >
              ••••••••
            </span>
            <el-tooltip
              v-else
              content="该账号下次登录或重新设置密码后可查看"
              placement="top"
            >
              <span class="password-pending">待登录采集</span>
            </el-tooltip>
            <el-button
              v-if="row.password_revealable"
              link
              type="primary"
              :loading="passwordRevealLoadingId === row.id"
              @click="togglePassword(row)"
            >
              {{ isPasswordRevealed(row) ? "隐藏" : "显示" }}
            </el-button>
            <el-button
              v-if="isPasswordRevealed(row)"
              link
              type="primary"
              :icon="CopyDocument"
              @click="copyRevealedPassword(row)"
            />
          </div>
        </template>
        <template #cell-last_login_at="{ row }">
          {{ formatDateTime(row.last_login_at) }}
        </template>
        <template #cell-last_login_ip="{ row }">
          {{ row.last_login_ip || "-" }}
        </template>
        <template #actions="{ row }">
          <el-button
            v-if="auth.hasPermission('account.update')"
            link
            type="primary"
            @click="openEdit(row)"
          >
            编辑
          </el-button>
          <el-button
            v-if="auth.hasPermission('account.delete')"
            link
            type="danger"
            @click="remove(row)"
          >
            删除
          </el-button>
        </template>
      </ProTable>
    </el-card>

    <el-dialog
      v-model="dialogVisible"
      :title="form.id ? '编辑账号' : '新增账号'"
      width="600px"
      destroy-on-close
    >
      <el-form ref="formRef" :model="form" :rules="rules" autocomplete="off" label-width="100px">
        <el-form-item label="登录账号" prop="username">
          <el-input
            v-model="form.username"
            maxlength="64"
            :disabled="Boolean(form.user)"
            :placeholder="
              form.user
                ? '已自动使用绑定用户姓名'
                : '请选择绑定用户，或为独立账号输入登录名'
            "
          />
          <span v-if="form.user" class="form-hint">
            登录账号与绑定用户姓名保持一致
          </span>
        </el-form-item>
        <el-form-item
          :label="form.id ? '修改密码' : '登录密码'"
          prop="password"
        >
          <el-input
            v-model="form.password"
            type="password"
            show-password
            maxlength="64"
            autocomplete="new-password"
            :placeholder="form.id ? '留空则不修改，至少 8 位' : '至少 8 位'"
          />
        </el-form-item>
        <el-form-item
          v-if="!form.id || form.password"
          label="确认密码"
          prop="password_confirm"
        >
          <el-input
            v-model="form.password_confirm"
            type="password"
            show-password
            maxlength="64"
            autocomplete="new-password"
            placeholder="请再次输入密码"
          />
        </el-form-item>
        <el-form-item label="绑定用户">
          <el-select
            v-model="form.user"
            clearable
            filterable
            placeholder="请选择用户"
            style="width: 100%"
            @change="onUserChange"
          >
            <el-option
              v-for="user in availableUsers"
              :key="user.id"
              :label="`${user.name}（${user.employee_no}）`"
              :value="user.id"
            />
          </el-select>
        </el-form-item>
        <el-form-item
          v-if="auth.hasPermission('account.field.contact')"
          label="邮箱"
        >
          <el-input v-model="form.email" maxlength="120" placeholder="请输入邮箱" />
        </el-form-item>
        <el-form-item
          v-if="auth.hasPermission('account.field.contact')"
          label="手机号"
        >
          <el-input v-model="form.mobile" maxlength="30" placeholder="请输入手机号" />
        </el-form-item>
        <el-form-item label="所属角色">
          <el-select v-model="form.roles" multiple filterable placeholder="请选择角色" style="width: 100%">
            <el-option v-for="role in roles" :key="role.id" :label="role.name" :value="role.id" />
          </el-select>
        </el-form-item>
        <el-form-item label="状态">
          <el-radio-group v-model="form.status">
            <el-radio value="active">
              启用
            </el-radio>
            <el-radio value="disabled">
              停用
            </el-radio>
            <el-radio value="locked">
              锁定
            </el-radio>
          </el-radio-group>
        </el-form-item>
        <el-form-item v-if="auth.isSuperAdmin" label="超级管理员">
          <el-switch v-model="form.is_super_admin" />
          <span class="form-hint">开启后拥有系统全部权限</span>
        </el-form-item>
        <el-form-item label="备注">
          <el-input v-model="form.remark" type="textarea" :rows="3" maxlength="500" show-word-limit />
        </el-form-item>
      </el-form>
      <template #footer>
        <el-button @click="dialogVisible = false">
          取消
        </el-button>
        <el-button type="primary" :loading="saving" @click="submit">
          保存
        </el-button>
      </template>
    </el-dialog>
  </section>
</template>

<style scoped>
.account-password-cell {
  display: flex;
  align-items: center;
  gap: 6px;
  min-width: 0;
}

.table-role-list {
  display: flex;
  min-width: 0;
  align-items: center;
  gap: 4px;
  overflow: hidden;
}

.table-role-list .role-tag {
  flex: 0 0 auto;
  margin: 0;
}

.account-password-value {
  overflow: hidden;
  min-width: 0;
  flex: 1;
  color: #9a5600;
  font-size: 13px;
  text-overflow: ellipsis;
  white-space: nowrap;
}

.password-mask {
  flex: 1;
  color: #606b7c;
  letter-spacing: 2px;
}

.password-pending {
  flex: 1;
  color: #a0a8b5;
  font-size: 12px;
}
</style>

