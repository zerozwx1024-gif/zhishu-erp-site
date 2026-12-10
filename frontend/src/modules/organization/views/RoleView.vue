<script setup>
import { Plus, Search } from '@element-plus/icons-vue'
import { ElMessage, ElMessageBox } from 'element-plus'
import { computed, onMounted, ref } from 'vue'

import { readPage, roleApi } from '../organization.api'
import {
  ORGANIZATION_PAGE_SIZE,
  ORGANIZATION_PAGE_SIZES,
} from '../organization.pagination'
import { statusTagType } from '../organization.utils'
import RoleEditorDialog from '../components/RoleEditorDialog.vue'
import { useAuthStore } from '@/modules/auth/auth.store'
import ProTable from '@/shared/components/ProTable.vue'

const auth = useAuthStore()

const loading = ref(false)
const keyword = ref('')
const roles = ref([])
const total = ref(0)
const currentPage = ref(1)
const pageSize = ref(ORGANIZATION_PAGE_SIZE)
const loadError = ref('')
const permissionGroups = ref([])
const permissionLoading = ref(false)
const permissionLoadError = ref('')
const editorVisible = ref(false)
const editingRole = ref(null)

const columns = [
  { field: 'name', title: '角色名称', minWidth: 150 },
  { field: 'code', title: '角色编码', minWidth: 150 },
  { field: 'description', title: '描述', minWidth: 240 },
  { field: 'account_count', title: '账号数', width: 90, align: 'center' },
  { field: 'permission_count', title: '权限数', width: 90, align: 'center' },
  { field: 'status', title: '状态', width: 100 },
  { field: 'sort', title: '排序', width: 80, align: 'center' },
]

const grantableCodes = computed(() =>
  auth.isSuperAdmin
    ? null
    : auth.account?.permission_codes || [],
)

async function load() {
  loading.value = true
  loadError.value = ''
  try {
    const response = await roleApi.list({
      page: currentPage.value,
      page_size: pageSize.value,
      search: keyword.value.trim() || undefined,
    })
    const page = readPage(response)
    roles.value = page.results
    total.value = page.count
    if (!page.results.length && page.count && currentPage.value > 1) {
      currentPage.value -= 1
      await load()
      return
    }
  } catch (error) {
    loadError.value = error?.message || '请检查网络或稍后重试'
    ElMessage.error('加载角色数据失败')
  } finally {
    loading.value = false
  }
}

function openCreate() {
  editingRole.value = null
  editorVisible.value = true
}

function openEdit(row) {
  editingRole.value = { ...row }
  editorVisible.value = true
}

async function handleRoleSaved() {
  await load()
}

async function loadPermissionOptions() {
  permissionLoading.value = true
  permissionLoadError.value = ''
  try {
    const response = await roleApi.permissionOptions()
    permissionGroups.value = response.data?.groups || []
  } catch (error) {
    permissionLoadError.value =
      error?.response?.data?.detail ||
      error?.message ||
      '请检查网络或稍后重试'
  } finally {
    permissionLoading.value = false
  }
}

async function remove(row) {
  if (row.account_count > 0) {
    ElMessage.warning('该角色下还有账号，请先调整账号角色')
    return
  }
  try {
    await ElMessageBox.confirm(`确定删除角色「${row.name}」吗？`, '删除确认', { type: 'warning', confirmButtonText: '确定', cancelButtonText: '取消' })
  } catch {
    return
  }
  try {
    await roleApi.remove(row.id)
    ElMessage.success('角色已删除')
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
  await Promise.all([
    load(),
    loadPermissionOptions(),
  ])
})
</script>

<template>
  <section class="page">
    <el-card shadow="never" class="table-card">
      <ProTable
        :rows="roles"
        :columns="columns"
        :loading="loading"
        :error="loadError"
        :total="total"
        :page="currentPage"
        :page-size="pageSize"
        :page-sizes="ORGANIZATION_PAGE_SIZES"
        storage-key="organization-roles"
        @page-change="changePage"
        @page-size-change="changePageSize"
        @retry="load"
      >
        <template #toolbar>
          <el-input
            v-model="keyword"
            placeholder="搜索角色名称或编码"
            clearable
            style="width: 260px"
            @keyup.enter="search"
          >
            <template #prefix>
              <el-icon><Search /></el-icon>
            </template>
          </el-input>
          <el-button
            v-if="auth.hasPermission('role.create')"
            type="primary"
            @click="openCreate"
          >
            <el-icon><Plus /></el-icon>
            新增角色
          </el-button>
        </template>
        <template #cell-description="{ row }">
          {{ row.description || '-' }}
        </template>
        <template #cell-status="{ row }">
          <el-tag :type="statusTagType(row.status)" effect="plain">
            {{ row.status_display }}
          </el-tag>
        </template>
        <template #actions="{ row }">
          <el-button
            v-if="auth.hasPermission('role.update')"
            link
            type="primary"
            @click="openEdit(row)"
          >
            编辑
          </el-button>
          <el-button
            v-if="auth.hasPermission('role.delete')"
            link
            type="danger"
            @click="remove(row)"
          >
            删除
          </el-button>
        </template>
      </ProTable>
    </el-card>

    <RoleEditorDialog
      v-model="editorVisible"
      :role="editingRole"
      :groups="permissionGroups"
      :grantable-codes="grantableCodes"
      :permission-loading="permissionLoading"
      :permission-error="permissionLoadError"
      @saved="handleRoleSaved"
      @retry-permissions="loadPermissionOptions"
    />
  </section>
</template>
