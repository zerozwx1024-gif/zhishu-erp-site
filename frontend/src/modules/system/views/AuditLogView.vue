<script setup>
import { Refresh, Search } from '@element-plus/icons-vue'
import { ElMessage } from 'element-plus'
import { onMounted, ref } from 'vue'

import { formatDateTime } from '@/modules/organization/organization.utils'
import ProTable from '@/shared/components/ProTable.vue'
import { fetchAuditLogs } from '../audit.api'

const loading = ref(false)
const rows = ref([])
const total = ref(0)
const currentPage = ref(1)
const pageSize = ref(20)
const keyword = ref('')
const loadError = ref('')
const ordering = ref('-created_at')

const columns = [
  { field: 'created_at', title: '时间', minWidth: 168, sortable: true },
  { field: 'actor_username', title: '操作账号', minWidth: 130 },
  { field: 'action', title: '动作', minWidth: 120 },
  { field: 'resource', title: '资源', minWidth: 160 },
  { field: 'detail', title: '说明', minWidth: 240 },
  { field: 'ip_address', title: 'IP', minWidth: 130 },
  { field: 'success', title: '结果', width: 90, align: 'center' },
]

function readPage(response) {
  return {
    count: Number(response.data?.count || 0),
    results: Array.isArray(response.data?.results)
      ? response.data.results
      : [],
  }
}

async function load() {
  loading.value = true
  loadError.value = ''
  try {
    const page = readPage(
      await fetchAuditLogs({
        page: currentPage.value,
        page_size: pageSize.value,
        search: keyword.value.trim() || undefined,
        ordering: ordering.value,
      }),
    )
    rows.value = page.results
    total.value = page.count
  } catch (error) {
    loadError.value = error?.message || '请检查网络或稍后重试'
    ElMessage.error('加载审计日志失败')
  } finally {
    loading.value = false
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

function changeSort({ field, order }) {
  ordering.value = order ? `${order === 'desc' ? '-' : ''}${field}` : '-created_at'
  currentPage.value = 1
  load()
}

onMounted(load)
</script>

<template>
  <section class="page">
    <el-card shadow="never" class="table-card">
      <ProTable
        :rows="rows"
        :columns="columns"
        :loading="loading"
        :error="loadError"
        :total="total"
        :page="currentPage"
        :page-size="pageSize"
        :page-sizes="[20, 50, 100]"
        storage-key="system-audit"
        @page-change="changePage"
        @page-size-change="changePageSize"
        @sort-change="changeSort"
        @retry="load"
      >
        <template #toolbar>
          <el-input
            v-model="keyword"
            clearable
            placeholder="搜索账号、动作或资源"
            style="width: 280px"
            @keyup.enter="search"
          >
            <template #prefix>
              <el-icon><Search /></el-icon>
            </template>
          </el-input>
          <el-button :loading="loading" @click="load">
            <el-icon><Refresh /></el-icon>
            刷新
          </el-button>
        </template>

        <template #cell-created_at="{ row }">
          {{ formatDateTime(row.created_at) }}
        </template>
        <template #cell-actor_username="{ row }">
          {{ row.actor_username || '-' }}
        </template>
        <template #cell-resource="{ row }">
          {{ row.resource_type || '-' }}
          <span v-if="row.resource_id" class="muted">
            #{{ row.resource_id }}
          </span>
        </template>
        <template #cell-detail="{ row }">
          {{ row.detail || '-' }}
        </template>
        <template #cell-ip_address="{ row }">
          {{ row.ip_address || '-' }}
        </template>
        <template #cell-success="{ row }">
          <el-tag :type="row.success ? 'success' : 'danger'" effect="plain">
            {{ row.success ? '成功' : '失败' }}
          </el-tag>
        </template>
      </ProTable>
    </el-card>
  </section>
</template>
