<script setup>
import { Plus, Search } from '@element-plus/icons-vue'
import { ElMessage, ElMessageBox } from 'element-plus'
import { nextTick, onMounted, reactive, ref, watch } from 'vue'

import { readPage, roleApi } from '../organization.api'
import { statusTagType } from '../organization.utils'
import ListPagination from '../components/ListPagination.vue'
import RolePermissionEditor from '../components/RolePermissionEditor.vue'
import { useAuthStore } from '@/modules/auth/auth.store'
import { refreshTableColumnLayouts } from '@/shared/ui/tableLayout'

const auth = useAuthStore()

const loading = ref(false)
const saving = ref(false)
const keyword = ref('')
const roles = ref([])
const total = ref(0)
const currentPage = ref(1)
const pageSize = ref(20)
const permissionGroups = ref([])
const dialogVisible = ref(false)
const formRef = ref()
const form = reactive(defaultForm())

const rules = {
  name: [{ required: true, message: '请输入角色名称', trigger: 'blur' }],
  code: [{ required: true, message: '请输入角色编码', trigger: 'blur' }],
}

function defaultForm() {
  return {
    id: null,
    name: '',
    code: '',
    description: '',
    status: 'active',
    sort: 0,
    permission_codes: [],
  }
}

async function load() {
  loading.value = true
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
      return
    }
    await nextTick()
    refreshTableColumnLayouts()
  } catch {
    ElMessage.error('加载角色数据失败')
  } finally {
    loading.value = false
  }
}

function openCreate() {
  Object.assign(form, defaultForm())
  dialogVisible.value = true
  formRef.value?.clearValidate()
}

function openEdit(row) {
  Object.assign(form, defaultForm(), {
    id: row.id,
    name: row.name,
    code: row.code,
    description: row.description,
    status: row.status,
    sort: row.sort,
    permission_codes: row.selected_permission_codes || [],
  })
  dialogVisible.value = true
  formRef.value?.clearValidate()
}

async function submit() {
  await formRef.value.validate()
  saving.value = true
  try {
    const payload = {
      ...form,
      permission_codes: form.permission_codes,
    }
    delete payload.id
    if (form.id) {
      await roleApi.update(form.id, payload)
      ElMessage.success('角色已更新')
    } else {
      await roleApi.create(payload)
      ElMessage.success('角色已创建')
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
  if (currentPage.value !== 1) currentPage.value = 1
  else load()
}

watch([currentPage, pageSize], load)

onMounted(async () => {
  const [, permissionResponse] = await Promise.all([
    load(),
    roleApi.permissionOptions(),
  ])
  permissionGroups.value = permissionResponse.data?.groups || []
})
</script>

<template>
  <section class="page">
    <el-card shadow="never" class="table-card">
      <div class="table-toolbar">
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
      </div>

      <el-table
        v-loading="loading"
        :data="roles"
        row-key="id"
        scrollbar-always-on
      >
        <el-table-column prop="name" label="角色名称" />
        <el-table-column prop="code" label="角色编码" />
        <el-table-column prop="description" label="描述">
          <template #default="{ row }">
            {{ row.description || '-' }}
          </template>
        </el-table-column>
        <el-table-column prop="account_count" label="账号数" align="center" />
        <el-table-column prop="permission_count" label="权限数" align="center" />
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
      :title="form.id ? '编辑角色' : '新增角色'"
      width="860px"
      destroy-on-close
    >
      <el-form ref="formRef" :model="form" :rules="rules" autocomplete="off" label-width="90px">
        <el-form-item label="角色名称" prop="name">
          <el-input v-model="form.name" maxlength="50" placeholder="例如：销售主管" />
        </el-form-item>
        <el-form-item label="角色编码" prop="code">
          <el-input v-model="form.code" maxlength="50" placeholder="例如：SALES_MANAGER" />
        </el-form-item>
        <el-form-item label="描述">
          <el-input v-model="form.description" type="textarea" :rows="3" maxlength="500" show-word-limit />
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
        <el-form-item label="功能权限" class="permission-form-item">
          <RolePermissionEditor
            v-model="form.permission_codes"
            :groups="permissionGroups"
          />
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
:deep(.el-form-item__content) {
  align-items: flex-start;
}

:deep(.el-form-item__content > .permission-editor) {
  width: 100%;
}

:deep(.permission-form-item .el-form-item__label) {
  font-size: 14px;
  line-height: 1.3;
}
</style>
