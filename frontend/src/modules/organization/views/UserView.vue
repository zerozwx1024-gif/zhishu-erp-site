<script setup>
import { Plus, Search } from '@element-plus/icons-vue'
import { ElMessage, ElMessageBox } from 'element-plus'
import { computed, onMounted, reactive, ref, watch } from 'vue'

import { departmentApi, organizationApi, readPage, userApi } from '../organization.api'
import {
  ORGANIZATION_PAGE_SIZE,
  ORGANIZATION_PAGE_SIZES,
} from '../organization.pagination'
import { statusTagType } from '../organization.utils'
import { useAuthStore } from '@/modules/auth/auth.store'
import ProTable from '@/shared/components/ProTable.vue'

const auth = useAuthStore()

const loading = ref(false)
const saving = ref(false)
const keyword = ref('')
const orgFilter = ref(null)
const users = ref([])
const total = ref(0)
const currentPage = ref(1)
const pageSize = ref(ORGANIZATION_PAGE_SIZE)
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
const columns = computed(() => [
  { field: 'employee_no', title: '工号', minWidth: 110 },
  { field: 'name', title: '姓名', minWidth: 110 },
  { field: 'gender_display', title: '性别', width: 76 },
  { field: 'organization_name', title: '所属组织', minWidth: 140 },
  { field: 'department_name', title: '所属部门', minWidth: 140 },
  { field: 'position', title: '职位', minWidth: 120 },
  ...(auth.hasPermission('user.field.contact')
    ? [{ field: 'mobile', title: '手机号', minWidth: 130 }]
    : []),
  { field: 'account_username', title: '登录账号', minWidth: 130 },
  {
    field: 'account_is_super_admin',
    title: '超级管理员',
    width: 104,
    align: 'center',
  },
  { field: 'status', title: '状态', width: 96 },
])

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
</script>

<template>
  <section class="page">
    <el-card shadow="never" class="table-card">
      <ProTable
        :rows="users"
        :columns="columns"
        :loading="loading"
        :total="total"
        :page="currentPage"
        :page-size="pageSize"
        :page-sizes="ORGANIZATION_PAGE_SIZES"
        :action-width="120"
        storage-key="organization-users"
        @page-change="changePage"
        @page-size-change="changePageSize"
      >
        <template #toolbar>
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
          <el-select
            v-model="orgFilter"
            placeholder="全部组织"
            clearable
            style="width: 200px"
            @change="refreshFilter"
          >
            <el-option
              v-for="org in organizations"
              :key="org.id"
              :label="org.name"
              :value="org.id"
            />
          </el-select>
          <el-button
            v-if="auth.hasPermission('user.create')"
            type="primary"
            @click="openCreate"
          >
            <el-icon><Plus /></el-icon>
            新增用户
          </el-button>
        </template>
        <template #cell-organization_name="{ row }">
          {{ row.organization_name || '-' }}
        </template>
        <template #cell-department_name="{ row }">
          {{ row.department_name || '-' }}
        </template>
        <template #cell-position="{ row }">
          {{ row.position || '-' }}
        </template>
        <template #cell-mobile="{ row }">
          {{ row.mobile || '-' }}
        </template>
        <template #cell-account_username="{ row }">
          <el-tag
            v-if="row.account_username"
            type="success"
            effect="plain"
          >
            {{ row.account_username }}
          </el-tag>
          <span v-else class="muted">未绑定</span>
        </template>
        <template #cell-account_is_super_admin="{ row }">
          <el-tag
            v-if="row.account_is_super_admin"
            type="danger"
            effect="plain"
          >
            是
          </el-tag>
          <span v-else class="muted">否</span>
        </template>
        <template #cell-status="{ row }">
          <el-tag :type="statusTagType(row.status)" effect="plain">
            {{ row.status_display }}
          </el-tag>
        </template>
        <template #actions="{ row }">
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
      </ProTable>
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
