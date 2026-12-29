<script setup>
import { ElMessage } from 'element-plus'
import { onMounted, reactive, ref } from 'vue'

import {
  fetchProxyConfig,
  saveProxyConfig,
} from '../proxy-config.api'

const loading = ref(false)
const saving = ref(false)
const form = reactive({
  subscriptionUrl: '',
})
const config = reactive({
  configured: false,
  subscription_host: '',
  updated_by: '',
  updated_at: '',
  running: false,
  version: '',
  groups: [],
  nodes: [],
  error: '',
})

function applyConfig(data = {}) {
  Object.assign(config, {
    configured: Boolean(data.configured),
    subscription_host: data.subscription_host || '',
    updated_by: data.updated_by || '',
    updated_at: data.updated_at || '',
    running: Boolean(data.running),
    version: data.version || '',
    groups: Array.isArray(data.groups) ? data.groups : [],
    nodes: Array.isArray(data.nodes) ? data.nodes : [],
    error: data.error || '',
  })
}

async function loadConfig() {
  loading.value = true
  try {
    const { data } = await fetchProxyConfig()
    applyConfig(data)
  } catch (error) {
    ElMessage.error(
      error.response?.data?.detail || error.message || '读取代理配置失败',
    )
  } finally {
    loading.value = false
  }
}

async function submitSubscription() {
  const url = form.subscriptionUrl.trim()
  if (!url && !config.configured) {
    ElMessage.warning('请填写 Clash/Mihomo 订阅链接')
    return
  }
  saving.value = true
  try {
    const { data } = await saveProxyConfig(url)
    applyConfig(data)
    form.subscriptionUrl = ''
    ElMessage.success(
      config.groups.length
        ? `订阅已应用，共加载 ${config.groups.length} 个代理组`
        : '订阅已应用',
    )
  } catch (error) {
    ElMessage.error(
      error.response?.data?.detail || error.message || '应用代理订阅失败',
    )
  } finally {
    saving.value = false
  }
}

function delayLabel(node) {
  if (!node.delay) return '未测速'
  return `${node.delay} ms`
}

onMounted(loadConfig)
</script>

<template>
  <section v-loading="loading" class="page proxy-config-page">
    <el-card shadow="never" class="workspace-card proxy-config-card">
      <header class="proxy-header">
        <div>
          <h2>代理配置</h2>
          <p>导入 Clash/Mihomo 订阅，用于服务器上的 freetrans 翻译请求。</p>
        </div>
        <div class="proxy-header-actions">
          <el-tag :type="config.running ? 'success' : 'danger'" effect="plain">
            {{ config.running ? 'Mihomo 运行中' : 'Mihomo 未运行' }}
          </el-tag>
          <el-button :disabled="loading || saving" @click="loadConfig">
            刷新状态
          </el-button>
        </div>
      </header>

      <el-alert
        v-if="config.error"
        :title="config.error"
        type="error"
        :closable="false"
        show-icon
      />

      <section class="proxy-panel">
        <div class="proxy-panel-heading">
          <div>
            <strong>订阅链接</strong>
            <span>
              保存后不会再次显示完整链接，只显示订阅域名。
            </span>
          </div>
          <el-tag v-if="config.configured" type="success" effect="plain">
            已配置 · {{ config.subscription_host || '订阅源' }}
          </el-tag>
        </div>
        <el-form label-position="top" @submit.prevent="submitSubscription">
          <el-form-item label="Clash / Mihomo 订阅地址">
            <el-input
              v-model="form.subscriptionUrl"
              type="password"
              show-password
              clearable
              autocomplete="off"
              :placeholder="
                config.configured
                  ? '输入新链接会覆盖当前订阅；留空保存则重新拉取当前订阅'
                  : 'https://example.com/clash-subscription'
              "
            />
          </el-form-item>
          <div class="proxy-subscription-footer">
            <span v-if="config.updated_at">
              最近更新：{{ config.updated_by || '系统' }} · {{ config.updated_at }}
            </span>
            <el-button
              type="primary"
              :loading="saving"
              @click="submitSubscription"
            >
              {{ config.configured && !form.subscriptionUrl ? '重新拉取并应用' : '保存并应用订阅' }}
            </el-button>
          </div>
        </el-form>
      </section>

      <section class="proxy-panel">
        <div class="proxy-panel-heading">
          <div>
            <strong>代理组</strong>
            <span>共 {{ config.groups.length }} 个，显示当前选中的节点。</span>
          </div>
        </div>
        <div v-if="config.groups.length" class="proxy-group-grid">
          <article
            v-for="group in config.groups"
            :key="group.name"
            class="proxy-group-card"
          >
            <header>
              <div>
                <strong>{{ group.name }}</strong>
                <el-tag size="small" effect="plain">
                  {{ group.type }}
                </el-tag>
              </div>
              <span>当前：{{ group.now || '-' }}</span>
            </header>
            <div class="proxy-members">
              <el-tag
                v-for="member in group.members"
                :key="member"
                size="small"
                :type="member === group.now ? 'success' : 'info'"
                effect="plain"
              >
                {{ member }}
              </el-tag>
            </div>
          </article>
        </div>
        <el-empty
          v-else
          :image-size="64"
          description="保存订阅后将在这里显示代理组"
        />
      </section>

      <section class="proxy-panel">
        <div class="proxy-panel-heading">
          <div>
            <strong>代理节点</strong>
            <span>共 {{ config.nodes.length }} 个节点。</span>
          </div>
        </div>
        <el-table
          v-if="config.nodes.length"
          :data="config.nodes"
          max-height="420"
          class="proxy-node-table"
        >
          <el-table-column prop="name" label="节点" min-width="260" show-overflow-tooltip />
          <el-table-column prop="type" label="协议" width="130" />
          <el-table-column label="状态" width="110">
            <template #default="{ row }">
              <el-tag :type="row.alive ? 'success' : 'danger'" size="small" effect="plain">
                {{ row.alive ? '可用' : '不可用' }}
              </el-tag>
            </template>
          </el-table-column>
          <el-table-column label="延迟" width="120" align="right">
            <template #default="{ row }">
              {{ delayLabel(row) }}
            </template>
          </el-table-column>
        </el-table>
        <el-empty
          v-else
          :image-size="64"
          description="保存订阅后将在这里显示代理节点"
        />
      </section>
    </el-card>
  </section>
</template>

<style scoped>
.proxy-config-page {
  min-height: 100%;
}

.proxy-config-card {
  display: flex;
  flex-direction: column;
  gap: 16px;
}

.proxy-header,
.proxy-panel-heading,
.proxy-subscription-footer,
.proxy-group-card header,
.proxy-group-card header div {
  display: flex;
  align-items: center;
  justify-content: space-between;
  gap: 12px;
}

.proxy-header h2 {
  margin: 0 0 5px;
  font-size: 18px;
}

.proxy-header p,
.proxy-panel-heading span,
.proxy-subscription-footer span,
.proxy-group-card header span {
  margin: 0;
  color: #7a8699;
  font-size: 12px;
  line-height: 1.6;
}

.proxy-header-actions {
  display: flex;
  align-items: center;
  gap: 10px;
}

.proxy-panel {
  padding: 16px;
  border: 1px solid #e5ebf3;
  border-radius: 10px;
  background: #fbfcfe;
}

.proxy-panel-heading {
  align-items: flex-start;
  margin-bottom: 14px;
}

.proxy-panel-heading > div {
  display: flex;
  flex-direction: column;
  gap: 4px;
}

.proxy-panel-heading strong {
  color: #24354d;
  font-size: 14px;
}

.proxy-subscription-footer {
  align-items: center;
}

.proxy-group-grid {
  display: grid;
  grid-template-columns: repeat(auto-fit, minmax(320px, 1fr));
  gap: 12px;
}

.proxy-group-card {
  min-width: 0;
  padding: 12px;
  border: 1px solid #dde6f1;
  border-radius: 9px;
  background: #fff;
}

.proxy-group-card header {
  align-items: flex-start;
  margin-bottom: 10px;
}

.proxy-group-card header div {
  justify-content: flex-start;
}

.proxy-group-card header strong {
  color: #26374d;
  font-size: 13px;
}

.proxy-members {
  display: flex;
  flex-wrap: wrap;
  gap: 6px;
  max-height: 150px;
  overflow-y: auto;
}

.proxy-node-table {
  border: 1px solid #e7edf5;
  border-radius: 8px;
}

@media (max-width: 760px) {
  .proxy-header,
  .proxy-panel-heading,
  .proxy-subscription-footer {
    align-items: stretch;
    flex-direction: column;
  }

  .proxy-header-actions {
    justify-content: space-between;
  }

  .proxy-group-grid {
    grid-template-columns: minmax(0, 1fr);
  }
}
</style>
