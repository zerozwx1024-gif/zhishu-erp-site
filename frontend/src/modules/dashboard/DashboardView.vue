<script setup>
import { Coin, Connection, Monitor, Refresh } from '@element-plus/icons-vue'
import { computed, onMounted, ref } from 'vue'

import http from '@/shared/api/http'
import { currentDateTime } from '@/shared/utils/date'

const backendState = ref('checking')
const backendTime = ref('')
const backendVersion = ref('')
const environment = ref(import.meta.env.VITE_APP_ENV || 'development')
const frontendHost = window.location.host
const checkedAt = ref('')
const checking = ref(false)
const databaseState = ref('checking')
const databaseEngine = ref('mysql')
const databaseName = ref('zhishu_erp')

const backendStatus = computed(() => {
  if (backendState.value === 'online') {
    return { type: 'success', label: '连接正常' }
  }
  if (backendState.value === 'offline') {
    return { type: 'danger', label: '未连接' }
  }
  return { type: 'info', label: '检查中' }
})

const databaseStatus = computed(() => {
  if (databaseState.value === 'ok') {
    return { type: 'success', label: '连接正常' }
  }
  if (databaseState.value === 'error') {
    return { type: 'danger', label: '连接异常' }
  }
  return { type: 'info', label: '检查中' }
})
async function checkBackend() {
  if (checking.value) return
  checking.value = true
  backendState.value = 'checking'
  databaseState.value = 'checking'

  try {
    const { data } = await http.get('/health/')
    backendState.value = data.status === 'ok' ? 'online' : 'offline'
    backendTime.value = data.time
    backendVersion.value = data.version || ''
    environment.value = data.environment || environment.value
    databaseState.value = data.database?.status || 'error'
    databaseEngine.value = data.database?.engine || 'mysql'
    databaseName.value = '业务数据库'
  } catch {
    backendState.value = 'offline'
    backendTime.value = ''
    databaseState.value = 'error'
  } finally {
    checkedAt.value = currentDateTime('HH:mm:ss')
    checking.value = false
  }
}

onMounted(checkBackend)
</script>

<template>
  <section class="page dashboard">
    <div class="status-grid">
      <el-card shadow="never" class="workspace-card status-card">
        <div class="status-card__header">
          <div class="status-card__icon status-card__icon--blue">
            <el-icon><Monitor /></el-icon>
          </div>
          <el-tag type="success" effect="plain">
            运行中
          </el-tag>
        </div>
        <h3>前端服务</h3>
        <p>Vue 3 + Vite + Element Plus</p>
        <div class="status-card__meta">
          <span>开发地址</span>
          <strong>{{ frontendHost }}</strong>
        </div>
      </el-card>

      <el-card shadow="never" class="workspace-card status-card">
        <div class="status-card__header">
          <div class="status-card__icon status-card__icon--green">
            <el-icon><Connection /></el-icon>
          </div>
          <el-tag :type="backendStatus.type" effect="plain">
            {{ backendStatus.label }}
          </el-tag>
        </div>
        <h3>后端服务</h3>
        <p>Django 5 + REST Framework</p>
        <div class="status-card__meta">
          <span>健康接口</span>
          <strong>{{ backendVersion || '/api/health/' }}</strong>
        </div>
      </el-card>

      <el-card shadow="never" class="workspace-card status-card">
        <div class="status-card__header">
          <div class="status-card__icon status-card__icon--amber">
            <el-icon><Coin /></el-icon>
          </div>
          <el-tag :type="databaseStatus.type" effect="plain">
            {{ databaseStatus.label }}
          </el-tag>
        </div>
        <h3>{{ databaseEngine.toUpperCase() }} 数据库</h3>
        <p>{{ databaseName }}</p>
        <div class="status-card__meta">
          <span>{{ databaseEngine }}</span>
          <strong>{{ environment }}</strong>
        </div>
      </el-card>
    </div>

    <el-card shadow="never" class="workspace-card check-panel">
      <template #header>
        <div class="panel-header">
          <span>接口联通检查</span>
          <div class="panel-header__actions">
            <span v-if="checkedAt" class="checked-at">上次检查 {{ checkedAt }}</span>
            <el-button class="recheck-button" link type="primary" :loading="checking" @click="checkBackend">
              <el-icon><Refresh /></el-icon>
              重新检查
            </el-button>
          </div>
        </div>
      </template>

      <el-alert
        v-if="backendState === 'online'"
        title="前后端连接正常"
        type="success"
        :closable="false"
        show-icon
      >
        <template #default>
          <span>Django 返回时间：{{ backendTime }}</span>
        </template>
      </el-alert>

      <el-alert
        v-else-if="backendState === 'offline'"
        title="暂未连接 Django 服务"
        type="error"
        :closable="false"
        show-icon
      >
        <template #default>
          <span>请确认后端已运行在 127.0.0.1:8000。</span>
        </template>
      </el-alert>

      <el-skeleton v-else :rows="1" animated />

      <el-alert
        v-if="databaseState === 'error'"
        class="database-alert"
        title="MySQL 数据库连接异常"
        type="error"
        :closable="false"
        show-icon
      >
        <template #default>
          <span>请检查数据库服务、网络连通性或账号访问白名单。</span>
        </template>
      </el-alert>
    </el-card>
  </section>
</template>

<style scoped>
.dashboard {
  gap: var(--erp-space-4);
  overflow-y: auto;
}

.status-grid {
  display: grid;
  grid-template-columns: repeat(auto-fit, minmax(220px, 1fr));
  gap: 16px;
}

.status-card {
  border-color: var(--erp-color-border);
}

.status-card__header {
  display: flex;
  align-items: center;
  justify-content: space-between;
  gap: 12px;
}

.status-card__icon {
  display: grid;
  width: 38px;
  height: 38px;
  place-items: center;
  border-radius: 8px;
  font-size: 19px;
}

.status-card__icon--blue {
  color: #1d4ed8;
  background: #eff6ff;
}

.status-card__icon--green {
  color: #047857;
  background: #ecfdf5;
}

.status-card__icon--amber {
  color: #b45309;
  background: #fffbeb;
}

.status-card h3 {
  margin: 18px 0 0;
  color: #111827;
  font-size: 16px;
  font-weight: 650;
}

.status-card p {
  min-height: 20px;
  margin: 6px 0 18px;
  color: #6b7280;
  font-size: 13px;
}

.status-card__meta {
  display: flex;
  align-items: center;
  justify-content: space-between;
  gap: 12px;
  padding-top: 14px;
  border-top: 1px solid #f0f1f3;
  color: #6b7280;
  font-size: 12px;
}

.status-card__meta strong {
  overflow: hidden;
  color: #374151;
  font-weight: 600;
  text-overflow: ellipsis;
  white-space: nowrap;
}

.check-panel {
  border-color: var(--erp-color-border);
}

.panel-header {
  display: flex;
  align-items: center;
  justify-content: space-between;
  gap: 16px;
  color: #111827;
  font-size: 14px;
  font-weight: 600;
}

.panel-header__actions {
  display: flex;
  align-items: center;
  gap: 14px;
}

.checked-at {
  color: #9ca3af;
  font-size: 12px;
  font-weight: 400;
}

.recheck-button {
  font-size: 12px;
  font-weight: 500;
}

.database-alert {
  margin-top: 14px;
}

@media (max-width: 960px) {
  .status-grid {
    grid-template-columns: 1fr;
  }
}

@media (max-width: 640px) {
  .panel-header {
    align-items: flex-start;
    flex-direction: column;
    gap: 8px;
  }

  .panel-header__actions {
    justify-content: space-between;
    width: 100%;
  }
}
</style>
