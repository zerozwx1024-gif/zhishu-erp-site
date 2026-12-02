<script setup>
import { Plus, Search } from '@element-plus/icons-vue'
import { ElMessage, ElMessageBox } from 'element-plus'
import { computed, nextTick, onMounted, reactive, ref, watch } from 'vue'

import { departmentApi, organizationApi, readPage, userApi } from '../organization.api'
import { buildTree, statusTagType, withoutSubtree } from '../organization.utils'
import ListPagination from '../components/ListPagination.vue'
import { useAuthStore } from '@/modules/auth/auth.store'
import { refreshTableColumnLayouts } from '@/shared/ui/tableLayout'

const auth = useAuthStore()

const loading = ref(false)
const saving = ref(false)
const keyword = ref('')
const orgFilter = ref(null)
const departments = ref([])
const departmentOptions = ref([])
const organizations = ref([])
const users = ref([])
const total = ref(0)
const currentPage = ref(1)
const pageSize = ref(20)
const dialogVisible = ref(false)
const formRef = ref()
const form = reactive(defaultForm())

const rules = {
  organization: [{ required: true, message: '请选择所属组织', trigger: 'change' }],
  name: [{ required: true, message: '请输入部门名称', trigger: 'blur' }],
  code: [{ required: true, message: '请输入部门编码', trigger: 'blur' }],
}

const parentOptions = computed(() => {
  const scoped = form.organization
    ? departmentOptions.value.filter((item) => item.organization === form.organization)
    : []
  return withoutSubtree(buildTree(scoped), form.id)
})

function defaultForm() {
  return {
    id: null,
    organization: null,
    parent: null,
    name: '',
    code: '',
    leader: null,
    status: 'active',
    sort: 0,
    remark: '',
  }
}

async function load() {
  loading.value = true
  try {
    const response = await departmentApi.list({
      page: currentPage.value,
      page_size: pageSize.value,
      search: keyword.value.trim() || undefined,
      organization: orgFilter.value || undefined,
    })
    const page = readPage(response)
    departments.value = page.results
    total.value = page.count
    if (!page.results.length && page.count && currentPage.value > 1) {
      currentPage.value -= 1
    }
    await nextTick()
    refreshTableColumnLayouts()
  } catch {
    ElMessage.error('加载部门数据失败')
  } finally {
    loading.value = false
  }
}

async function loadLookups() {
  const [deptRes, orgRes, userRes] = await Promise.all([
    departmentApi.options(),
    organizationApi.options(),
    userApi.options(),
  ])
  departmentOptions.value = deptRes.data
  organizations.value = orgRes.data
  users.value = userRes.data
}

function openCreate() {
  Object.assign(form, defaultForm(), {
    organization: orgFilter.value || organizations.value[0]?.id || null,
  })
  dialogVisible.value = true
  formRef.value?.clearValidate()
}

function openEdit(row) {
  Object.assign(form, defaultForm(), {
    id: row.id,
    organization: row.organization,
    parent: row.parent,
    name: row.name,
    code: row.code,
    leader: row.leader,
    status: row.status,
    sort: row.sort,
    remark: row.remark,
  })
  dialogVisible.value = true
  formRef.value?.clearValidate()
}

function onOrganizationChange() {
  const parent = departmentOptions.value.find((item) => item.id === form.parent)
  if (parent && parent.organization !== form.organization) {
    form.parent = null
  }
}

async function submit() {
  await formRef.value.validate()
  saving.value = true
  try {
    const payload = { ...form }
    delete payload.id
    if (form.id) {
      await departmentApi.update(form.id, payload)
      ElMessage.success('部门已更新')
    } else {
      await departmentApi.create(payload)
      ElMessage.success('部门已创建')
    }
    dialogVisible.value = false
    await load()
    await loadLookups()
  } catch (error) {
    const data = error?.response?.data
    ElMessage.error(data ? Object.values(data).flat().join('；') : '保存失败')
  } finally {
    saving.value = false
  }
}

async function remove(row) {
  if (departmentOptions.value.some((item) => item.parent === row.id)) {
    ElMessage.warning('请先处理该部门的下级部门')
    return
  }
  if (row.member_count > 0) {
    ElMessage.warning('该部门下还有用户，请先调整用户归属')
    return
  }
  try {
    await ElMessageBox.confirm(`确定删除部门「${row.name}」吗？`, '删除确认', { type: 'warning', confirmButtonText: '确定', cancelButtonText: '取消' })
  } catch {
    return
  }
  try {
    await departmentApi.remove(row.id)
    ElMessage.success('部门已删除')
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
          placeholder="搜索部门名称或编码"
          clearable
          style="width: 240px"
          @keyup.enter="search"
        >
          <template #prefix>
            <el-icon><Search /></el-icon>
          </template>
        </el-input>
        <el-select v-model="orgFilter" placeholder="全部组织" clearable style="width: 200px" @change="search">
          <el-option v-for="org in organizations" :key="org.id" :label="org.name" :value="org.id" />
        </el-select>
        <el-button
          v-if="auth.hasPermission('department.create')"
          type="primary"
          @click="openCreate"
        >
          <el-icon><Plus /></el-icon>
          新增部门
        </el-button>
      </div>

      <el-table
        v-loading="loading"
        :data="departments"
        row-key="id"
        scrollbar-always-on
      >
        <el-table-column prop="name" label="部门名称" />
        <el-table-column prop="code" label="部门编码" />
        <el-table-column prop="organization_name" label="所属组织" />
        <el-table-column prop="parent_name" label="上级部门" />
        <el-table-column prop="leader_name" label="负责人">
          <template #default="{ row }">
            {{ row.leader_name || '-' }}
          </template>
        </el-table-column>
        <el-table-column prop="member_count" label="人数" align="center" />
        <el-table-column prop="status" label="状态">
          <template #default="{ row }">
            <el-tag :type="statusTagType(row.status)" effect="plain">
              {{ row.status_display }}
            </el-tag>
          </template>
        </el-table-column>
        <el-table-column prop="sort" label="排序" align="center" />
        <el-table-column label="操作" fixed="right">
          <template #default="{ row }">
            <el-button
              v-if="auth.hasPermission('department.update')"
              link
              type="primary"
              @click="openEdit(row)"
            >
              编辑
            </el-button>
            <el-button
              v-if="auth.hasPermission('department.delete')"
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
      :title="form.id ? '编辑部门' : '新增部门'"
      width="560px"
      destroy-on-close
    >
      <el-form ref="formRef" :model="form" :rules="rules" autocomplete="off" label-width="90px">
        <el-form-item label="所属组织" prop="organization">
          <el-select
            v-model="form.organization"
            placeholder="请选择组织"
            style="width: 100%"
            @change="onOrganizationChange"
          >
            <el-option v-for="org in organizations" :key="org.id" :label="org.name" :value="org.id" />
          </el-select>
        </el-form-item>
        <el-form-item label="上级部门">
          <el-tree-select
            v-model="form.parent"
            :data="parentOptions"
            node-key="id"
            :props="{ label: 'name', children: 'children' }"
            check-strictly
            clearable
            placeholder="不选择则为一级部门"
            style="width: 100%"
          />
        </el-form-item>
        <el-form-item label="部门名称" prop="name">
          <el-input v-model="form.name" maxlength="100" placeholder="例如：销售部" />
        </el-form-item>
        <el-form-item label="部门编码" prop="code">
          <el-input v-model="form.code" maxlength="50" placeholder="例如：SALES" />
        </el-form-item>
        <el-form-item label="负责人">
          <el-select v-model="form.leader" clearable filterable placeholder="请选择负责人" style="width: 100%">
            <el-option v-for="user in users" :key="user.id" :label="`${user.name}（${user.employee_no}）`" :value="user.id" />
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
          </el-radio-group>
        </el-form-item>
        <el-form-item label="排序">
          <el-input-number v-model="form.sort" :min="0" :max="9999" />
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
