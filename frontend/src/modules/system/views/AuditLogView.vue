<script setup>
import { Refresh, Search } from '@element-plus/icons-vue'
import { ElMessage } from 'element-plus'
import { nextTick, onMounted, ref, watch } from 'vue'

import { formatDateTime } from '@/modules/organization/organization.utils'
import { fetchAuditLogs } from '../audit.api'
import { refreshTableColumnLayouts } from '@/shared/ui/tableLayout'

const loading = ref(false)
const rows = ref([])
const total = ref(0)
const currentPage = ref(1)
const pageSize = ref(20)
const keyword = ref('')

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
  try {
    const page = readPage(
      await fetchAuditLogs({
        page: currentPage.value,
        page_size: pageSize.value,
        search: keyword.value.trim() || undefined,
        ordering: '-created_at',
      }),
    )
    rows.value = page.results
    total.value = page.count
    await nextTick()
    refreshTableColumnLayouts()
  } catch {
    ElMessage.error('加载审计日志失败')
  } finally {
    loading.value = false
  }
}

function search() {
  if (currentPage.value === 1) load()
  else currentPage.value = 1
}

watch([currentPage, pageSize], load)
onMounted(load)
</script>

<template>
  <section class="page">
    <el-card shadow="never" class="table-card">
      <div class="table-toolbar">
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
      </div>

      <el-table v-loading="loading" :data="rows" row-key="id" scrollbar-always-on>
        <el-table-column label="时间">
          <template #default="{ row }">
            {{ formatDateTime(row.created_at) }}
          </template>
        </el-table-column>
        <el-table-column prop="actor_username" label="操作账号">
          <template #default="{ row }">
            {{ row.actor_username || '-' }}
          </template>
        </el-table-column>
        <el-table-column prop="action" label="动作" />
        <el-table-column label="资源">
          <template #default="{ row }">
            {{ row.resource_type || '-' }}
            <span v-if="row.resource_id" class="muted">
              #{{ row.resource_id }}
            </span>
          </template>
        </el-table-column>
        <el-table-column prop="detail" label="说明">
          <template #default="{ row }">
            {{ row.detail || '-' }}
          </template>
        </el-table-column>
        <el-table-column prop="ip_address" label="IP">
          <template #default="{ row }">
            {{ row.ip_address || '-' }}
          </template>
        </el-table-column>
        <el-table-column label="结果">
          <template #default="{ row }">
            <el-tag :type="row.success ? 'success' : 'danger'" effect="plain">
              {{ row.success ? '成功' : '失败' }}
            </el-tag>
          </template>
        </el-table-column>
      </el-table>

      <el-pagination
        v-model:current-page="currentPage"
        v-model:page-size="pageSize"
        class="list-pagination"
        :total="total"
        :page-sizes="[20, 50, 100]"
        layout="total, prev, pager, next, sizes"
        background
      />
    </el-card>
  </section>
</template>
