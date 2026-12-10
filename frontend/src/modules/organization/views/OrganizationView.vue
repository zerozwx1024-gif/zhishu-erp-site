<script setup>
import { Plus, Search } from '@element-plus/icons-vue'
import { ElMessage, ElMessageBox } from 'element-plus'
import { computed, onMounted, reactive, ref } from 'vue'

import { organizationApi, readPage, userApi } from '../organization.api'
import {
  ORGANIZATION_PAGE_SIZE,
  ORGANIZATION_PAGE_SIZES,
} from '../organization.pagination'
import { buildTree, statusTagType, withoutSubtree } from '../organization.utils'
import { useAuthStore } from '@/modules/auth/auth.store'
import ProTable from '@/shared/components/ProTable.vue'

const auth = useAuthStore()

const loading = ref(false)
const saving = ref(false)
const keyword = ref('')
const organizations = ref([])
const organizationOptions = ref([])
const users = ref([])
const total = ref(0)
const currentPage = ref(1)
const pageSize = ref(ORGANIZATION_PAGE_SIZE)
const loadError = ref('')
const dialogVisible = ref(false)
const formRef = ref()
const form = reactive(defaultForm())

const columns = [
  { field: 'name', title: '组织名称', minWidth: 150 },
  { field: 'code', title: '组织编码', minWidth: 140 },
  { field: 'parent_name', title: '上级组织', minWidth: 140 },
  { field: 'leader_name', title: '负责人', minWidth: 120 },
  { field: 'children_count', title: '下级组织', width: 100, align: 'center' },
  { field: 'status', title: '状态', width: 100 },
  { field: 'sort', title: '排序', width: 80, align: 'center' },
  { field: 'remark', title: '备注', minWidth: 200 },
]

const rules = {
  name: [{ required: true, message: '请输入组织名称', trigger: 'blur' }],
  code: [{ required: true, message: '请输入组织编码', trigger: 'blur' }],
}

const parentOptions = computed(() =>
  withoutSubtree(buildTree(organizationOptions.value), form.id),
)

function defaultForm() {
  return {
    id: null,
    name: '',
    code: '',
    parent: null,
    leader: null,
    status: 'active',
    sort: 0,
    remark: '',
  }
}

async function load() {
  loading.value = true
  loadError.value = ''
  try {
    const response = await organizationApi.list({
      page: currentPage.value,
      page_size: pageSize.value,
      search: keyword.value.trim() || undefined,
    })
    const page = readPage(response)
    organizations.value = page.results
    total.value = page.count
    if (!page.results.length && page.count && currentPage.value > 1) {
      currentPage.value -= 1
      await load()
    }
  } catch (error) {
    loadError.value = error?.message || '请检查网络或稍后重试'
    ElMessage.error('加载组织数据失败')
  } finally {
    loading.value = false
  }
}

async function loadLookups() {
  const [orgRes, userRes] = await Promise.all([
    organizationApi.options(),
    userApi.options(),
  ])
  organizationOptions.value = orgRes.data
  users.value = userRes.data
}

function openCreate(parent = null) {
  Object.assign(form, defaultForm(), { parent: parent ? parent.id : null })
  dialogVisible.value = true
  formRef.value?.clearValidate()
}

function openEdit(row) {
  Object.assign(form, defaultForm(), {
    id: row.id,
    name: row.name,
    code: row.code,
    parent: row.parent,
    leader: row.leader,
    status: row.status,
    sort: row.sort,
    remark: row.remark,
  })
  dialogVisible.value = true
  formRef.value?.clearValidate()
}

async function submit() {
  await formRef.value.validate()
  saving.value = true
  try {
    const payload = { ...form }
    delete payload.id
    if (form.id) {
      await organizationApi.update(form.id, payload)
      ElMessage.success('组织已更新')
    } else {
      await organizationApi.create(payload)
      ElMessage.success('组织已创建')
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
  if (row.is_system) {
    ElMessage.warning('系统预置组织不可删除')
    return
  }
  if (row.children_count > 0) {
    ElMessage.warning('请先处理该组织的下级组织')
    return
  }
  try {
    await ElMessageBox.confirm(`确定删除组织「${row.name}」吗？`, '删除确认', { type: 'warning', confirmButtonText: '确定', cancelButtonText: '取消' })
  } catch {
    return
  }
  try {
    await organizationApi.remove(row.id)
    ElMessage.success('组织已删除')
    await load()
  } catch {
    ElMessage.error('删除失败')
  }
}

function search() {
  currentPage.value = 1
  load()
}

function changePage(value) {
  currentPage.value = Number(value)
  load()
}

function changePageSize(value) {
  currentPage.value = 1
  pageSize.value = Number(value)
  load()
}

onMounted(async () => {
  await Promise.all([load(), loadLookups()])
})
</script>

<template>
  <section class="page">
    <el-card shadow="never" class="table-card">
      <ProTable
        :rows="organizations"
        :columns="columns"
        :loading="loading"
        :error="loadError"
        :total="total"
        :page="currentPage"
        :page-size="pageSize"
        :page-sizes="ORGANIZATION_PAGE_SIZES"
        :action-width="190"
        storage-key="organization-structure"
        @page-change="changePage"
        @page-size-change="changePageSize"
        @retry="load"
      >
        <template #toolbar>
          <el-input
            v-model="keyword"
            placeholder="搜索组织名称或编码"
            clearable
            style="width: 260px"
            @keyup.enter="search"
          >
            <template #prefix>
              <el-icon><Search /></el-icon>
            </template>
          </el-input>
          <el-button
            v-if="auth.hasPermission('organization.create')"
            type="primary"
            @click="openCreate()"
          >
            <el-icon><Plus /></el-icon>
            新增组织
          </el-button>
        </template>
        <template #cell-parent_name="{ row }">
          {{ row.parent_name || '-' }}
        </template>
        <template #cell-leader_name="{ row }">
          {{ row.leader_name || '-' }}
        </template>
        <template #cell-status="{ row }">
          <el-tag :type="statusTagType(row.status)" effect="plain">
            {{ row.status_display }}
          </el-tag>
        </template>
        <template #cell-remark="{ row }">
          {{ row.remark || '-' }}
        </template>
        <template #actions="{ row }">
          <el-button
            v-if="auth.hasPermission('organization.create')"
            link
            type="primary"
            @click="openCreate(row)"
          >
            新增下级
          </el-button>
          <el-button
            v-if="auth.hasPermission('organization.update')"
            link
            type="primary"
            @click="openEdit(row)"
          >
            编辑
          </el-button>
          <el-button
            v-if="auth.hasPermission('organization.delete')"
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
      :title="form.id ? '编辑组织' : '新增组织'"
      width="560px"
      destroy-on-close
    >
      <el-form ref="formRef" :model="form" :rules="rules" autocomplete="off" label-width="90px">
        <el-form-item label="上级组织">
          <el-tree-select
            v-model="form.parent"
            :data="parentOptions"
            node-key="id"
            :props="{ label: 'name', children: 'children' }"
            check-strictly
            clearable
            placeholder="不选择则为顶级组织"
            style="width: 100%"
          />
        </el-form-item>
        <el-form-item label="组织名称" prop="name">
          <el-input v-model="form.name" maxlength="100" placeholder="例如：华东分公司" />
        </el-form-item>
        <el-form-item label="组织编码" prop="code">
          <el-input v-model="form.code" maxlength="50" placeholder="例如：ORG-HD" />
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
