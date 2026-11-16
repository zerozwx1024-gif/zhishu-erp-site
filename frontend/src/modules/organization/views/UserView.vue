<script setup>
import { Plus, Search } from '@element-plus/icons-vue'
import { ElMessage, ElMessageBox } from 'element-plus'
import { computed, nextTick, onMounted, reactive, ref, watch } from 'vue'

import { departmentApi, organizationApi, readPage, userApi } from '../organization.api'
import { statusTagType } from '../organization.utils'
import ListPagination from '../components/ListPagination.vue'
import { useAuthStore } from '@/modules/auth/auth.store'
import { refreshTableColumnLayouts } from '@/shared/ui/tableLayout'

const auth = useAuthStore()

const loading = ref(false)
const saving = ref(false)
const keyword = ref('')
const orgFilter = ref(null)
const users = ref([])
const total = ref(0)
const currentPage = ref(1)
const pageSize = ref(20)
const organizations = ref([])
const departments = ref([])
const dialogVisible = ref(false)
const formRef = ref()
const form = reactive(defaultForm())

const rules = {
  employee_no: [{ required: true, message: '请输入工号', trigger: 'blur' }],
  name: [{ required: true, message: '请输入姓名', trigger: 'blur' }],
}

const departmentOptions = computed(() =>
  form.organization
    ? departments.value.filter((item) => item.organization === form.organization)
    : departments.value,
)

function defaultForm() {
  return {
    id: null,
    employee_no: '',
    name: '',
    gender: 'male',
    mobile: '',
    email: '',
    position: '',
    organization: null,
    department: null,
    status: 'active',
    hire_date: null,
    remark: '',
  }
}

async function load() {
  loading.value = true
  try {
    const response = await userApi.list({
      page: currentPage.value,
      page_size: pageSize.value,
      search: keyword.value.trim() || undefined,
      organization: orgFilter.value || undefined,
    })
    const page = readPage(response)
    users.value = page.results
    total.value = page.count
    if (!page.results.length && page.count && currentPage.value > 1) {
      currentPage.value -= 1
    }
    await nextTick()
    refreshTableColumnLayouts()
  } catch {
    ElMessage.error('加载用户数据失败')
  } finally {
    loading.value = false
  }
}

async function loadLookups() {
  const [orgRes, deptRes] = await Promise.all([
    organizationApi.options(),
    departmentApi.options(),
  ])
  organizations.value = orgRes.data
  departments.value = deptRes.data
}

function refreshFilter() {
  search()
}

function openCreate() {
  Object.assign(form, defaultForm(), { organization: orgFilter.value || organizations.value[0]?.id || null })
  dialogVisible.value = true
  formRef.value?.clearValidate()
}

function openEdit(row) {
  Object.assign(form, defaultForm(), {
    id: row.id,
    employee_no: row.employee_no,
    name: row.name,
    gender: row.gender,
    mobile: row.mobile,
    email: row.email,
    position: row.position,
    organization: row.organization,
    department: row.department,
    status: row.status,
    hire_date: row.hire_date,
    remark: row.remark,
  })
  dialogVisible.value = true
  formRef.value?.clearValidate()
}

function onOrganizationChange() {
  const dept = departments.value.find((item) => item.id === form.department)
  if (dept && dept.organization !== form.organization) {
    form.department = null
  }
}

async function submit() {
  await formRef.value.validate()
  saving.value = true
  try {
    const payload = { ...form }
    delete payload.id
    if (form.id) {
      await userApi.update(form.id, payload)
      ElMessage.success('用户已更新')
    } else {
      await userApi.create(payload)
      ElMessage.success('用户已创建')
    }
    dialogVisible.value = false
    await load()
  } catch (error) {
    const data = error?.response?.data
    ElMessage.error(data ? Object.values(data).flat().join('；') : '保存失败')
  } finally {
    saving.value = false
  }
}

async function remove(row) {
  if (row.account_username) {
    ElMessage.warning('该用户已绑定登录账号，请先在账号管理中处理')
    return
  }
  try {
    await ElMessageBox.confirm(`确定删除用户「${row.name}」吗？`, '删除确认', { type: 'warning', confirmButtonText: '确定', cancelButtonText: '取消' })
  } catch {
    return
  }
  try {
    await userApi.remove(row.id)
    ElMessage.success('用户已删除')
    await load()
  } catch {
    ElMessage.error('删除失败')
  }
}

function search() {
  if (currentPage.value !== 1) currentPage.value = 1
  else load()
}

watch([currentPage, pageSize], load)

onMounted(async () => {
  await Promise.all([load(), loadLookups()])
})
</script>

<template>
  <section class="page">
    <el-card shadow="never" class="table-card">
      <div class="table-toolbar">
        <el-input
          v-model="keyword"
          placeholder="搜索姓名、工号、手机号"
          clearable
          style="width: 260px"
          @keyup.enter="search"
        >
          <template #prefix>
            <el-icon><Search /></el-icon>
          </template>
        </el-input>
        <el-select v-model="orgFilter" placeholder="全部组织" clearable style="width: 200px" @change="refreshFilter">
          <el-option v-for="org in organizations" :key="org.id" :label="org.name" :value="org.id" />
        </el-select>
        <el-button
          v-if="auth.hasPermission('user.create')"
          type="primary"
          @click="openCreate"
        >
          <el-icon><Plus /></el-icon>
          新增用户
        </el-button>
      </div>

      <el-table
        v-loading="loading"
        :data="users"
        row-key="id"
        :default-sort="{ prop: 'employee_no', order: 'ascending' }"
        scrollbar-always-on
      >
        <el-table-column prop="employee_no" label="工号" sortable />
        <el-table-column prop="name" label="姓名" />
        <el-table-column prop="gender_display" label="性别" />
        <el-table-column prop="organization_name" label="所属组织">
          <template #default="{ row }">
            {{ row.organization_name || '-' }}
          </template>
        </el-table-column>
        <el-table-column prop="department_name" label="所属部门">
          <template #default="{ row }">
            {{ row.department_name || '-' }}
          </template>
        </el-table-column>
        <el-table-column prop="position" label="职位">
          <template #default="{ row }">
            {{ row.position || '-' }}
          </template>
        </el-table-column>
        <el-table-column
          v-if="auth.hasPermission('user.field.contact')"
          prop="mobile"
          label="手机号"
        >
          <template #default="{ row }">
            {{ row.mobile || '-' }}
          </template>
        </el-table-column>
        <el-table-column prop="account_username" label="登录账号">
          <template #default="{ row }">
            <el-tag v-if="row.account_username" type="success" effect="plain">
              {{ row.account_username }}
            </el-tag>
            <span v-else class="muted">未绑定</span>
          </template>
        </el-table-column>
        <el-table-column label="超级管理员" align="center">
          <template #default="{ row }">
            <el-tag
              v-if="row.account_is_super_admin"
              type="danger"
              effect="plain"
            >
              是
            </el-tag>
            <span v-else class="muted">否</span>
          </template>
        </el-table-column>
        <el-table-column prop="status" label="状态">
          <template #default="{ row }">
            <el-tag :type="statusTagType(row.status)" effect="plain">
              {{ row.status_display }}
            </el-tag>
          </template>
        </el-table-column>
        <el-table-column label="操作" fixed="right">
          <template #default="{ row }">
            <el-button
              v-if="auth.hasPermission('user.update')"
              link
              type="primary"
              @click="openEdit(row)"
            >
              编辑
            </el-button>
            <el-button
              v-if="auth.hasPermission('user.delete')"
              link
              type="danger"
              @click="remove(row)"
            >
              删除
            </el-button>
          </template>
        </el-table-column>
      </el-table>
      <ListPagination
        v-model:page="currentPage"
        v-model:page-size="pageSize"
        :total="total"
      />
    </el-card>

    <el-dialog
      v-model="dialogVisible"
      :title="form.id ? '编辑用户' : '新增用户'"
      width="600px"
      destroy-on-close
    >
      <el-form ref="formRef" :model="form" :rules="rules" autocomplete="off" label-width="90px">
        <el-form-item label="工号" prop="employee_no">
          <el-input v-model="form.employee_no" maxlength="50" placeholder="例如：EMP-001" />
        </el-form-item>
        <el-form-item label="姓名" prop="name">
          <el-input v-model="form.name" maxlength="50" placeholder="请输入姓名" />
        </el-form-item>
        <el-form-item label="性别">
          <el-radio-group v-model="form.gender">
            <el-radio value="male">
              男
            </el-radio>
            <el-radio value="female">
              女
            </el-radio>
            <el-radio value="other">
              其他
            </el-radio>
          </el-radio-group>
        </el-form-item>
        <el-form-item
          v-if="auth.hasPermission('user.field.contact')"
          label="手机号"
        >
          <el-input v-model="form.mobile" maxlength="30" placeholder="请输入手机号" />
        </el-form-item>
        <el-form-item
          v-if="auth.hasPermission('user.field.contact')"
          label="邮箱"
        >
          <el-input v-model="form.email" maxlength="120" placeholder="请输入邮箱" />
        </el-form-item>
        <el-form-item label="所属组织">
          <el-select v-model="form.organization" clearable placeholder="请选择组织" style="width: 100%" @change="onOrganizationChange">
            <el-option v-for="org in organizations" :key="org.id" :label="org.name" :value="org.id" />
          </el-select>
        </el-form-item>
        <el-form-item label="所属部门">
          <el-select v-model="form.department" clearable filterable placeholder="请选择部门" style="width: 100%">
            <el-option v-for="dept in departmentOptions" :key="dept.id" :label="dept.name" :value="dept.id" />
          </el-select>
        </el-form-item>
        <el-form-item label="职位">
          <el-input v-model="form.position" maxlength="100" placeholder="例如：销售经理" />
        </el-form-item>
        <el-form-item label="入职日期">
          <el-date-picker v-model="form.hire_date" type="date" value-format="YYYY-MM-DD" placeholder="选择日期" style="width: 100%" />
        </el-form-item>
        <el-form-item label="状态">
          <el-radio-group v-model="form.status">
            <el-radio value="active">
              启用
            </el-radio>
            <el-radio value="disabled">
              停用
            </el-radio>
          </el-radio-group>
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
