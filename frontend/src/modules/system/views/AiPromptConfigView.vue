<script setup>
import { ElMessage, ElMessageBox } from 'element-plus'
import { computed, onBeforeUnmount, onMounted, reactive, ref, watch } from 'vue'

import {
  fetchAiPromptConfig,
  previewAiPromptConfig,
  saveAiPromptConfig,
} from '../prompt-config.api'

const FALLBACK_STAGES = [
  { key: 'system', label: '系统约束', role: 'system' },
  { key: 'learning', label: '竞品学习', role: 'user' },
  { key: 'title', label: '标题生成', role: 'user' },
  { key: 'bullets', label: '五点生成', role: 'user' },
  { key: 'keywords', label: '关键词生成', role: 'user' },
]

const activeTab = ref('composer')
const activeStage = ref('system')
const previewMode = ref('stages')
const loading = ref(false)
const saving = ref(false)
const previewing = ref(false)
const previewError = ref('')
const form = reactive({
  banned_words: '',
  banned_brands: '',
  listing_prompt_schema: null,
})
const baseline = ref('')
const meta = reactive({
  banned_words: { updated_by: '', updated_at: '' },
  banned_brands: { updated_by: '', updated_at: '' },
  listing_prompt_schema: { updated_by: '', updated_at: '' },
})
const stageMeta = ref(FALLBACK_STAGES)
const blockCatalog = ref({})
const tokenCatalog = ref([])
const previewProducts = ref([])
const previewProductId = ref('')
const previewStages = ref([])
const previewDataValues = ref({})
const previewWarnings = ref([])
const defaultSchema = ref(null)
const canEdit = ref(true)
const editingBlock = ref(null)
const editingContent = ref('')
const editingVisible = ref(false)
const dragIndex = ref(-1)
const dragOverIndex = ref(-1)
let previewTimer = null
let previewRequestId = 0

const counts = computed(() => ({
  banned_words: countLines(form.banned_words),
  banned_brands: countLines(form.banned_brands),
}))
const TAB_DESCRIPTIONS = {
  composer: '完整展示五段 Prompt 的组合方式，规则可编辑，数据引用只读且可移动。',
  banned_words: '维护所有商品共用的违禁词清单。每行填写一个违禁词，保存后立即用于新建 AI Listing 任务。',
  banned_brands: '维护所有商品共用的违禁品牌清单。每行填写一个违禁品牌，保存后立即用于新建 AI Listing 任务。',
}
const activeTabDescription = computed(
  () => TAB_DESCRIPTIONS[activeTab.value] || TAB_DESCRIPTIONS.composer,
)
const currentStageMeta = computed(
  () =>
    stageMeta.value.find((stage) => stage.key === activeStage.value) ||
    FALLBACK_STAGES[0],
)
const currentBlocks = computed(() => {
  const schema = form.listing_prompt_schema
  if (!schema) return []
  if (activeStage.value === 'system') return schema.shared?.identity || []
  return schema.stages?.[activeStage.value] || []
})
const editingTokens = computed(() => {
  const tokens = new Set()
  for (const match of String(editingContent.value || '').matchAll(
    /\{\{\s*([\w.]+)\s*\}\}/g,
  )) {
    tokens.add(match[1])
  }
  return [...tokens]
})
const isDirty = computed(
  () => !loading.value && stateSnapshot() !== baseline.value,
)

function clone(value) {
  return value == null ? value : JSON.parse(JSON.stringify(value))
}

function normalizeSchema(value) {
  if (!value) return null
  if (typeof value === 'string') {
    try {
      return JSON.parse(value)
    } catch {
      return null
    }
  }
  return value
}

function stateSnapshot() {
  return JSON.stringify({
    banned_words: form.banned_words,
    banned_brands: form.banned_brands,
    listing_prompt_schema: form.listing_prompt_schema,
  })
}

function setBaseline() {
  baseline.value = stateSnapshot()
}

function countLines(value) {
  return String(value || '')
    .split(/\r?\n/)
    .map((line) => line.trim())
    .filter(Boolean).length
}

function formatMeta(item) {
  if (!item?.updated_by && !item?.updated_at) return '系统预置'
  return [item?.updated_by, item?.updated_at].filter(Boolean).join(' · ')
}

function stageCount(stageKey) {
  const schema = form.listing_prompt_schema
  if (!schema) return 0
  if (stageKey === 'system') return schema.shared?.identity?.length || 0
  return schema.stages?.[stageKey]?.length || 0
}

function applySnapshot(data) {
  const nextDefault = clone(data?.default_listing_prompt_schema || null)
  if (nextDefault) defaultSchema.value = nextDefault
  form.banned_words = String(data?.banned_words?.value || '')
  form.banned_brands = String(data?.banned_brands?.value || '')
  form.listing_prompt_schema = clone(
    normalizeSchema(data?.listing_prompt_schema?.value) ||
      defaultSchema.value ||
      null,
  )
  for (const key of ['banned_words', 'banned_brands', 'listing_prompt_schema']) {
    const item = data?.[key] || {}
    meta[key] = {
      updated_by: item.updated_by || '',
      updated_at: item.updated_at || '',
    }
  }
  stageMeta.value = data?.stage_meta?.length ? data.stage_meta : FALLBACK_STAGES
  blockCatalog.value = Object.fromEntries(
    (data?.block_catalog || []).map((item) => [item.source, item]),
  )
  tokenCatalog.value = data?.token_catalog || []
  previewProducts.value = data?.preview_products || []
  canEdit.value = data?.permissions?.can_edit !== false
  if (!previewProducts.value.some((item) => item.id === previewProductId.value)) {
    previewProductId.value = previewProducts.value[0]?.id ?? ''
  }
  setBaseline()
  schedulePreview(0)
}

async function loadConfig() {
  loading.value = true
  try {
    const { data } = await fetchAiPromptConfig()
    applySnapshot(data)
  } catch (error) {
    ElMessage.error(
      error.response?.data?.detail || error.message || '读取 Prompt 配置失败',
    )
  } finally {
    loading.value = false
  }
}

async function saveConfig() {
  if (!isDirty.value || saving.value) return
  saving.value = true
  try {
    const { data } = await saveAiPromptConfig({
      banned_words: form.banned_words,
      banned_brands: form.banned_brands,
      listing_prompt_schema: form.listing_prompt_schema,
    })
    applySnapshot(data)
    ElMessage.success('Prompt 配置已保存')
  } catch (error) {
    ElMessage.error(
      error.response?.data?.detail || error.message || '保存 Prompt 配置失败',
    )
  } finally {
    saving.value = false
  }
}

function schedulePreview(delay = 350) {
  window.clearTimeout(previewTimer)
  previewTimer = window.setTimeout(runPreview, delay)
}

async function runPreview() {
  if (!form.listing_prompt_schema) return
  const requestId = ++previewRequestId
  previewing.value = true
  try {
    const { data } = await previewAiPromptConfig({
      listing_prompt_schema: form.listing_prompt_schema,
      banned_words: form.banned_words,
      banned_brands: form.banned_brands,
      product_id: previewProductId.value || null,
    })
    if (requestId !== previewRequestId) return
    previewStages.value = data.stages || []
    previewDataValues.value = data.data_values || {}
    previewWarnings.value = data.warnings || []
    previewError.value = ''
  } catch (error) {
    if (requestId !== previewRequestId) return
    previewError.value =
      error.response?.data?.detail || error.message || '生成 Prompt 预览失败'
  } finally {
    if (requestId === previewRequestId) previewing.value = false
  }
}

function blockMeta(block) {
  return blockCatalog.value[block.source] || {}
}

function blockTitle(block) {
  if (block.type === 'rule') {
    const firstLine = String(block.content || '')
      .split('\n')
      .find((line) => line.trim())
    return firstLine ? firstLine.replace(/^[0-9]+[、.]?\s*/, '').slice(0, 72) : block.id
  }
  if (block.type === 'data') return blockMeta(block).label || block.source
  return '共享身份约束'
}

function blockTypeLabel(block) {
  if (block.type === 'rule') return '生成规则'
  if (block.type === 'data') return blockMeta(block).editable_source ? '可编辑数据源' : '只读数据'
  return '只读引用'
}

function blockTagType(block) {
  if (block.type === 'rule') return 'info'
  if (block.type === 'data') return blockMeta(block).editable_source ? 'success' : 'primary'
  return 'warning'
}

function blockPreview(block) {
  const value = previewDataValues.value[block.source]
  if (!value) return ''
  return value.replace(/\s+/g, ' ').trim().slice(0, 180)
}

function blockClass(block) {
  return {
    'is-rule': block.type === 'rule',
    'is-data': block.type === 'data',
    'is-ref': block.type === 'ref',
    'is-editable-data': blockMeta(block).editable_source,
  }
}

function openRuleEditor(block) {
  if (block.type !== 'rule' || !canEdit.value) return
  editingBlock.value = block
  editingContent.value = block.content
  editingVisible.value = true
}

function saveRuleEdit() {
  if (!editingBlock.value) return
  if (!editingContent.value.trim()) {
    ElMessage.warning('规则内容不能为空')
    return
  }
  editingBlock.value.content = editingContent.value
  editingVisible.value = false
  schedulePreview()
}

function findBlockById(schema, blockId) {
  if (!schema) return null
  const groups = [schema.shared?.identity || [], ...Object.values(schema.stages || {})]
  for (const group of groups) {
    const found = group.find((block) => block.id === blockId)
    if (found) return found
  }
  return null
}

function resetEditingBlock() {
  if (!editingBlock.value) return
  const source = findBlockById(defaultSchema.value, editingBlock.value.id)
  if (!source) {
    ElMessage.warning('没有找到该块的默认文本')
    return
  }
  editingContent.value = source.content
}

function insertToken(tokenKey) {
  const suffix = editingContent.value.endsWith('\n') ? '' : ' '
  editingContent.value += `${suffix}{{${tokenKey}}}`
}

function tokenLabel(tokenKey) {
  return tokenCatalog.value.find((item) => item.key === tokenKey)?.label || tokenKey
}

function openBannedTab(source) {
  activeTab.value = source === 'banned.words' ? 'banned_words' : 'banned_brands'
}

function onDragStart(index, event) {
  if (!canEdit.value) return
  dragIndex.value = index
  dragOverIndex.value = index
  event.dataTransfer.effectAllowed = 'move'
  event.dataTransfer.setData('text/plain', String(index))
}

function onDragOver(index, event) {
  if (dragIndex.value < 0) return
  event.preventDefault()
  dragOverIndex.value = index
}

function onDrop(index, event) {
  event.preventDefault()
  const list = currentBlocks.value
  const from = dragIndex.value
  if (from < 0 || !list.length) return resetDrag()
  if (from !== index) {
    const [block] = list.splice(from, 1)
    list.splice(index, 0, block)
    schedulePreview()
  }
  resetDrag()
}

function resetDrag() {
  dragIndex.value = -1
  dragOverIndex.value = -1
}

function moveBlock(index, delta) {
  const list = currentBlocks.value
  const target = index + delta
  if (target < 0 || target >= list.length) return
  const [block] = list.splice(index, 1)
  list.splice(target, 0, block)
  schedulePreview()
}

function canMergeNext(index) {
  const list = currentBlocks.value
  const current = list[index]
  const next = list[index + 1]
  return Boolean(
    canEdit.value &&
      current?.type === 'rule' &&
      next?.type === 'rule' &&
      (current.when || null) === (next.when || null),
  )
}

function mergeWithNext(index) {
  if (!canMergeNext(index)) return
  const list = currentBlocks.value
  const current = list[index]
  const next = list[index + 1]
  current.content = `${String(current.content || '').replace(/\n+$/, '')}\n\n${String(
    next.content || '',
  ).replace(/^\n+/, '')}`
  list.splice(index + 1, 1)
  schedulePreview()
}

async function restoreDefaultSchema() {
  if (!defaultSchema.value) {
    ElMessage.warning('默认编排尚未加载')
    return
  }
  try {
    await ElMessageBox.confirm(
      '将恢复系统预置的完整 Prompt 编排，当前未保存的规则修改会丢失。是否继续？',
      '恢复默认编排',
      { type: 'warning', confirmButtonText: '恢复', cancelButtonText: '取消' },
    )
    form.listing_prompt_schema = clone(defaultSchema.value)
    activeStage.value = 'system'
    schedulePreview(0)
    ElMessage.success('已恢复默认编排，保存后生效')
  } catch {
    // 用户取消
  }
}

function previewSegmentClass(segment) {
  return {
    'preview-rule-text': segment.type === 'rule',
    'preview-data-text': segment.type === 'data',
    'preview-editable-data': segment.editable_source,
  }
}

watch(stateSnapshot, () => schedulePreview())
watch(previewProductId, () => schedulePreview(0))
onMounted(loadConfig)
onBeforeUnmount(() => window.clearTimeout(previewTimer))
</script>

<template>
  <section v-loading="loading" class="prompt-config-card">
    <header class="prompt-config-header">
      <p>{{ activeTabDescription }}</p>
      <div class="prompt-config-actions">
        <el-button :disabled="loading || saving" @click="loadConfig">
          重新加载
        </el-button>
        <el-button :disabled="saving || !canEdit" @click="restoreDefaultSchema">
          恢复默认编排
        </el-button>
        <el-button
          type="primary"
          :loading="saving"
          :disabled="!isDirty || !canEdit"
          @click="saveConfig"
        >
          保存配置
        </el-button>
      </div>
    </header>

    <el-alert
      title="拥有 Prompt 管理权限的账号可修改；规则保存后立即用于所有新建 AI Listing 任务，历史生成结果不会重算。"
      type="warning"
      :closable="false"
      show-icon
    />

    <el-tabs v-model="activeTab" class="prompt-config-tabs">
      <el-tab-pane label="Prompt 编排" name="composer">
        <div class="composer-layout">
          <section class="composer-main">
            <div class="stage-flow">
              <button
                v-for="(stage, index) in stageMeta"
                :key="stage.key"
                type="button"
                class="stage-pill"
                :class="{ active: activeStage === stage.key }"
                @click="activeStage = stage.key"
              >
                <span class="stage-index">{{ index + 1 }}</span>
                <span class="stage-label">{{ stage.label }}</span>
                <span class="stage-role">{{ stage.role }}</span>
                <span class="stage-count">{{ stageCount(stage.key) }}</span>
              </button>
            </div>

            <div class="composer-toolbar">
              <div class="composer-heading">
                <strong>{{ currentStageMeta.label }}</strong>
                <span>{{ currentStageMeta.role }} 消息 · {{ currentBlocks.length }} 个块 · 同阶段内拖动排序</span>
              </div>
              <div class="block-legend">
                <span class="legend-rule">规则块：可编辑</span>
                <span class="legend-data">数据块：只读可移动</span>
                <span class="legend-source">违禁数据源：可编辑词表</span>
              </div>
            </div>

            <div v-if="!form.listing_prompt_schema" class="empty-state">
              <el-empty description="Prompt 编排尚未加载" />
            </div>
            <div v-else class="block-list">
              <article
                v-for="(block, index) in currentBlocks"
                :key="block.id"
                class="prompt-block"
                :class="[
                  blockClass(block),
                  {
                    'is-dragging': dragIndex === index,
                    'is-drag-over': dragOverIndex === index,
                  },
                ]"
                :draggable="canEdit"
                @dragstart="onDragStart(index, $event)"
                @dragover="onDragOver(index, $event)"
                @drop="onDrop(index, $event)"
                @dragend="resetDrag"
              >
                <div class="block-handle" title="拖动排序">
                  ⋮⋮
                </div>
                <div class="block-body">
                  <div class="block-head">
                    <el-tag size="small" :type="blockTagType(block)" effect="plain">
                      {{ blockTypeLabel(block) }}
                    </el-tag>
                    <span class="block-title">{{ blockTitle(block) }}</span>
                    <el-tag
                      v-if="block.when"
                      size="small"
                      type="warning"
                      effect="plain"
                    >
                      仅重试时生效
                    </el-tag>
                    <code class="block-id">{{ block.id }}</code>
                    <div class="block-actions">
                      <el-button
                        v-if="block.type === 'rule'"
                        link
                        size="small"
                        :disabled="!canEdit"
                        @click="openRuleEditor(block)"
                      >
                        编辑规则
                      </el-button>
                      <el-button
                        v-if="block.type === 'rule' && canMergeNext(index)"
                        link
                        size="small"
                        @click="mergeWithNext(index)"
                      >
                        合并下块
                      </el-button>
                      <el-button
                        v-if="block.type === 'data' && blockMeta(block).editable_source"
                        link
                        size="small"
                        @click="openBannedTab(block.source)"
                      >
                        编辑词表
                      </el-button>
                      <el-button
                        link
                        size="small"
                        :disabled="!canEdit || index === 0"
                        @click="moveBlock(index, -1)"
                      >
                        上移
                      </el-button>
                      <el-button
                        link
                        size="small"
                        :disabled="!canEdit || index === currentBlocks.length - 1"
                        @click="moveBlock(index, 1)"
                      >
                        下移
                      </el-button>
                    </div>
                  </div>

                  <pre v-if="block.type === 'rule'" class="rule-text">{{ block.content }}</pre>
                  <div v-else-if="block.type === 'data'" class="data-block">
                    <div class="data-source">
                      <code>{{ block.source }}</code>
                      <span>{{ blockMeta(block).group }}</span>
                      <span class="lock-label">只读引用</span>
                    </div>
                    <div class="data-value">
                      {{ blockPreview(block) || '运行时注入' }}
                    </div>
                  </div>
                  <div v-else class="ref-block">
                    <strong>共享身份约束</strong>
                    <span>
                      在“系统约束”阶段编辑；此处是只读引用块，可移动，编辑一次两个阶段同步生效。
                    </span>
                  </div>
                </div>
              </article>
            </div>
          </section>

          <aside class="preview-panel">
            <div class="preview-head">
              <div>
                <strong>最终 Prompt 预览</strong>
                <span>{{ previewing ? '渲染中…' : '与真实任务使用同一渲染器' }}</span>
              </div>
              <el-radio-group v-model="previewMode" size="small">
                <el-radio-button value="stages">
                  分阶段
                </el-radio-button>
                <el-radio-button value="combined">
                  连续预览
                </el-radio-button>
              </el-radio-group>
            </div>
            <el-select
              v-model="previewProductId"
              class="preview-product"
              filterable
              clearable
              placeholder="使用演示商品数据"
            >
              <el-option
                v-for="item in previewProducts"
                :key="item.id"
                :label="`${item.msku || '未命名'} · ${item.store || '未填写店铺'}`"
                :value="item.id"
              />
            </el-select>
            <el-alert
              v-for="warning in previewWarnings"
              :key="warning"
              :title="warning"
              type="warning"
              :closable="false"
              show-icon
              class="preview-warning"
            />
            <el-alert
              v-if="previewError"
              :title="previewError"
              type="error"
              :closable="false"
              show-icon
              class="preview-warning"
            />

            <div class="preview-scroll">
              <template v-if="previewMode === 'stages'">
                <section
                  v-for="stage in previewStages"
                  :key="stage.key"
                  class="preview-stage"
                >
                  <h4>
                    {{ stage.label }}
                    <span>{{ stage.role }}</span>
                  </h4>
                  <pre class="preview-text"><span
                    v-for="(segment, index) in stage.segments"
                    :key="index"
                    :class="previewSegmentClass(segment)"
                  >{{ segment.text }}</span></pre>
                </section>
              </template>
              <template v-else>
                <section
                  v-for="stage in previewStages"
                  :key="stage.key"
                  class="preview-combined-stage"
                >
                  <div class="combined-divider">
                    ===== {{ stage.label }} · {{ stage.role }} =====
                  </div>
                  <pre class="preview-text"><span
                    v-for="(segment, index) in stage.segments"
                    :key="index"
                    :class="previewSegmentClass(segment)"
                  >{{ segment.text }}</span></pre>
                </section>
              </template>
            </div>
          </aside>
        </div>
      </el-tab-pane>

      <el-tab-pane label="违禁词" name="banned_words">
        <div class="banned-pane">
          <div class="banned-toolbar">
            <span>每行一个违禁词</span>
            <span>共 {{ counts.banned_words }} 个</span>
            <span>最近更新：{{ formatMeta(meta.banned_words) }}</span>
          </div>
          <el-input
            v-model="form.banned_words"
            type="textarea"
            class="banned-textarea"
            placeholder="每行填写一个违禁词"
          />
          <p class="banned-hint">
            该词表在 Prompt 中以只读数据块引用；引用位置不可改，只能在此处修改词表内容。
          </p>
        </div>
      </el-tab-pane>

      <el-tab-pane label="违禁品牌" name="banned_brands">
        <div class="banned-pane">
          <div class="banned-toolbar">
            <span>每行一个违禁品牌</span>
            <span>共 {{ counts.banned_brands }} 个</span>
            <span>最近更新：{{ formatMeta(meta.banned_brands) }}</span>
          </div>
          <el-input
            v-model="form.banned_brands"
            type="textarea"
            class="banned-textarea"
            placeholder="每行填写一个违禁品牌"
          />
          <p class="banned-hint">
            该词表在 Prompt 中以只读数据块引用；引用位置不可改，只能在此处修改词表内容。
          </p>
        </div>
      </el-tab-pane>
    </el-tabs>

    <footer class="prompt-config-footer">
      <span>保存后新任务立即使用最新配置；历史任务 Prompt 已单独保存，不会自动重算。</span>
      <div class="footer-meta">
        <span>最近更新：{{ formatMeta(meta.listing_prompt_schema) }}</span>
        <span v-if="isDirty" class="prompt-config-dirty">有未保存的修改</span>
      </div>
    </footer>

    <el-dialog
      v-model="editingVisible"
      title="编辑生成规则"
      width="760px"
      :close-on-click-modal="false"
    >
      <div v-if="editingBlock" class="rule-editor-wrap">
        <div class="rule-editor-meta">
          <span>块 ID：<code>{{ editingBlock.id }}</code></span>
          <el-tag v-if="editingBlock.when" size="small" type="warning" effect="plain">
            仅重试时生效
          </el-tag>
        </div>
        <el-input
          v-model="editingContent"
          type="textarea"
          :rows="18"
          class="rule-editor"
        />
        <div class="token-tools">
          <span>插入数据引用：</span>
          <el-button
            v-for="token in tokenCatalog"
            :key="token.key"
            size="small"
            @click="insertToken(token.key)"
          >
            {{ token.label }}
          </el-button>
        </div>
        <div v-if="editingTokens.length" class="token-chips">
          <span>当前规则引用：</span>
          <code v-for="token in editingTokens" :key="token">{{ tokenLabel(token) }}</code>
        </div>
      </div>
      <template #footer>
        <el-button @click="editingVisible = false">
          取消
        </el-button>
        <el-button @click="resetEditingBlock">
          恢复默认文本
        </el-button>
        <el-button type="primary" @click="saveRuleEdit">
          保存块
        </el-button>
      </template>
    </el-dialog>
  </section>
</template>

<style scoped>
.prompt-config-card {
  display: flex;
  width: 100%;
  height: 100%;
  margin: 0;
  min-height: 0;
  flex-direction: column;
  padding: 20px 22px;
  overflow: hidden;
  border: 1px solid #e6ebf2;
  border-radius: 12px;
  background: #fff;
}

.prompt-config-header {
  display: flex;
  flex: 0 0 auto;
  align-items: center;
  justify-content: space-between;
  gap: 24px;
  margin-bottom: 14px;
}

.prompt-config-header p {
  margin: 0;
  color: #7a8699;
  font-size: 13px;
}

.prompt-config-actions {
  display: flex;
  flex: none;
  gap: 8px;
}

.prompt-config-card > .el-alert {
  flex: 0 0 auto;
}

.prompt-config-tabs {
  display: flex;
  flex: 1 1 auto;
  min-height: 0;
  flex-direction: column;
  margin-top: 12px;
  overflow: hidden;
}

.prompt-config-tabs :deep(.el-tabs__header) {
  flex: 0 0 auto;
}

.prompt-config-tabs :deep(.el-tabs__content) {
  flex: 1 1 auto;
  min-height: 0;
  overflow: hidden;
}

.prompt-config-tabs :deep(.el-tab-pane[aria-hidden="false"]) {
  display: flex;
  height: 100%;
  min-height: 0;
  flex-direction: column;
}

.prompt-config-toolbar {
  display: flex;
  flex: 0 0 auto;
  flex-wrap: wrap;
  align-items: center;
  gap: 18px;
  margin: 2px 0 10px;
  color: #7a8699;
  font-size: 12px;
}

.prompt-config-textarea {
  display: flex;
  flex: 1 1 auto;
  min-height: 0;
  flex-direction: column;
}

.prompt-config-textarea :deep(.el-textarea__inner) {
  flex: 1 1 auto;
  width: 100%;
  height: auto;
  min-height: 0 !important;
  overflow-y: auto;
  resize: none;
  font-family: Consolas, 'Microsoft YaHei', monospace;
  font-size: 13px;
  line-height: 1.75;
}

.prompt-config-footer {
  display: flex;
  flex: 0 0 auto;
  align-items: center;
  justify-content: space-between;
  gap: 16px;
  margin-top: 14px;
  padding-top: 12px;
  border-top: 1px solid #eef2f7;
  color: #9aa5b5;
  font-size: 12px;
}

.prompt-config-dirty {
  color: #d48806;
}

@media (max-width: 900px) {
  .prompt-config-header,
  .prompt-config-footer {
    flex-direction: column;
    align-items: stretch;
  }
}

.prompt-config-actions {
  flex-wrap: wrap;
}

.prompt-config-tabs :deep(.el-tabs__header) {
  margin-bottom: 10px;
}

.composer-layout {
  display: grid;
  grid-template-columns: minmax(0, 1.18fr) minmax(380px, 0.82fr);
  gap: 16px;
  height: 100%;
  min-height: 0;
}

.composer-main {
  display: flex;
  min-height: 0;
  flex-direction: column;
  overflow: hidden;
}

.stage-flow {
  display: flex;
  flex: 0 0 auto;
  flex-wrap: wrap;
  gap: 8px;
  padding-bottom: 10px;
}

.stage-pill {
  display: inline-flex;
  align-items: center;
  gap: 7px;
  padding: 7px 10px;
  border: 1px solid #dfe6ef;
  border-radius: 8px;
  background: #fff;
  color: #4b5563;
  cursor: pointer;
  font: inherit;
  font-size: 13px;
  transition: border-color 0.15s ease, background 0.15s ease, color 0.15s ease;
}

.stage-pill:hover {
  border-color: #93c5fd;
  color: #1d4ed8;
}

.stage-pill.active {
  border-color: #3b82f6;
  background: #eff6ff;
  color: #1d4ed8;
  font-weight: 600;
}

.stage-index {
  display: inline-flex;
  align-items: center;
  justify-content: center;
  width: 18px;
  height: 18px;
  border-radius: 50%;
  background: #eef2f7;
  color: #64748b;
  font-size: 11px;
}

.stage-pill.active .stage-index {
  background: #3b82f6;
  color: #fff;
}

.stage-role {
  padding: 1px 5px;
  border-radius: 4px;
  background: #f1f5f9;
  color: #64748b;
  font-family: Consolas, monospace;
  font-size: 10px;
  text-transform: uppercase;
}

.stage-count {
  color: #94a3b8;
  font-size: 11px;
}

.composer-toolbar {
  display: flex;
  flex: 0 0 auto;
  align-items: center;
  justify-content: space-between;
  gap: 12px;
  padding: 10px 0;
  border-top: 1px solid #eef2f7;
  border-bottom: 1px solid #eef2f7;
}

.composer-heading {
  display: flex;
  min-width: 0;
  flex-direction: column;
  gap: 3px;
}

.composer-heading strong {
  color: #1f2d3d;
  font-size: 14px;
}

.composer-heading span {
  color: #94a3b8;
  font-size: 11px;
}

.block-legend {
  display: flex;
  flex-wrap: wrap;
  justify-content: flex-end;
  gap: 8px;
  font-size: 11px;
}

.block-legend span {
  padding: 3px 7px;
  border-radius: 5px;
}

.legend-rule {
  border: 1px solid #dfe6ef;
  background: #fff;
  color: #64748b;
}

.legend-data {
  border: 1px solid #bfdbfe;
  background: #eff6ff;
  color: #1d4ed8;
}

.legend-source {
  border: 1px solid #bbf7d0;
  background: #f0fdf4;
  color: #15803d;
}

.block-list {
  flex: 1 1 auto;
  min-height: 0;
  padding: 10px 4px 10px 0;
  overflow: auto;
}

.prompt-block {
  display: flex;
  gap: 8px;
  margin-bottom: 9px;
  padding: 10px 11px 10px 7px;
  border: 1px solid #e2e8f0;
  border-radius: 9px;
  background: #fff;
  transition: border-color 0.15s ease, box-shadow 0.15s ease, opacity 0.15s ease;
}

.prompt-block.is-data {
  border-color: #bfdbfe;
  background: #f8fbff;
}

.prompt-block.is-editable-data {
  border-color: #bbf7d0;
  background: #f7fff9;
}

.prompt-block.is-ref {
  border-style: dashed;
  border-color: #fcd34d;
  background: #fffbeb;
}

.prompt-block.is-dragging {
  opacity: 0.45;
}

.prompt-block.is-drag-over {
  border-color: #3b82f6;
  box-shadow: 0 0 0 2px rgba(59, 130, 246, 0.16);
}

.block-handle {
  flex: 0 0 auto;
  padding: 2px 1px;
  color: #b6c2d2;
  cursor: grab;
  font-size: 16px;
  line-height: 1.2;
  user-select: none;
}

.block-handle:active {
  cursor: grabbing;
}

.block-body {
  min-width: 0;
  flex: 1 1 auto;
}

.block-head {
  display: flex;
  align-items: center;
  flex-wrap: wrap;
  gap: 7px;
}

.block-title {
  min-width: 0;
  color: #334155;
  font-size: 13px;
  font-weight: 600;
}

.block-id {
  padding: 1px 5px;
  border-radius: 4px;
  background: #f1f5f9;
  color: #94a3b8;
  font-family: Consolas, monospace;
  font-size: 10px;
}

.block-actions {
  display: flex;
  flex-wrap: wrap;
  align-items: center;
  gap: 2px;
  margin-left: auto;
}

.block-actions :deep(.el-button) {
  margin-left: 0;
  font-size: 11px;
}

.rule-text {
  margin: 8px 0 0;
  padding: 8px 10px;
  max-height: 210px;
  overflow: auto;
  border-radius: 6px;
  background: #fbfcfe;
  color: #334155;
  font-family: 'Microsoft YaHei', sans-serif;
  font-size: 12px;
  line-height: 1.7;
  white-space: pre-wrap;
  word-break: break-word;
}

.data-block {
  margin-top: 8px;
  padding: 8px 10px;
  border-radius: 6px;
  background: #eff6ff;
}

.data-source {
  display: flex;
  align-items: center;
  flex-wrap: wrap;
  gap: 8px;
  color: #64748b;
  font-size: 11px;
}

.data-source code {
  padding: 1px 5px;
  border-radius: 4px;
  background: #dbeafe;
  color: #1d4ed8;
  font-family: Consolas, monospace;
}

.data-source .lock-label {
  margin-left: auto;
  color: #60a5fa;
  font-weight: 600;
}

.prompt-block.is-editable-data .data-source code {
  background: #dcfce7;
  color: #15803d;
}

.prompt-block.is-editable-data .data-source .lock-label {
  color: #16a34a;
}

.data-value {
  margin-top: 5px;
  color: #1e3a8a;
  font-family: Consolas, 'Microsoft YaHei', monospace;
  font-size: 11px;
  line-height: 1.6;
  word-break: break-word;
}

.prompt-block.is-editable-data .data-value {
  color: #166534;
}

.ref-block {
  display: flex;
  align-items: baseline;
  flex-wrap: wrap;
  gap: 8px;
  margin-top: 8px;
  padding: 8px 10px;
  border-radius: 6px;
  background: #fffbeb;
  color: #92400e;
  font-size: 11px;
  line-height: 1.6;
}

.empty-state {
  flex: 1 1 auto;
  min-height: 0;
}

.banned-pane {
  display: flex;
  height: 100%;
  min-height: 0;
  flex-direction: column;
}

.banned-toolbar {
  display: flex;
  flex: 0 0 auto;
  flex-wrap: wrap;
  align-items: center;
  gap: 18px;
  margin: 0 0 10px;
  color: #7a8699;
  font-size: 12px;
}

.banned-textarea {
  display: flex;
  flex: 1 1 auto;
  min-height: 0;
  flex-direction: column;
}

.banned-textarea :deep(.el-textarea__inner) {
  flex: 1 1 auto;
  width: 100%;
  height: 100%;
  min-height: 0 !important;
  overflow-y: auto;
  resize: none;
  font-family: Consolas, 'Microsoft YaHei', monospace;
  font-size: 13px;
  line-height: 1.75;
}

.banned-hint {
  flex: 0 0 auto;
  margin: 9px 0 0;
  color: #94a3b8;
  font-size: 11px;
}

.footer-meta {
  display: flex;
  flex-wrap: wrap;
  justify-content: flex-end;
  gap: 12px;
}

@media (max-width: 1180px) {
  .composer-layout {
    grid-template-columns: 1fr;
  }

  .preview-panel {
    min-height: 420px;
  }
}

@media (max-width: 900px) {
  .composer-toolbar {
    flex-direction: column;
    align-items: stretch;
  }

  .prompt-config-actions,
  .block-legend,
  .footer-meta {
    justify-content: flex-start;
  }
}

.preview-panel {
  display: flex;
  min-height: 0;
  flex-direction: column;
  padding: 12px;
  overflow: hidden;
  border: 1px solid #e2e8f0;
  border-radius: 10px;
  background: #f8fafc;
}

.preview-head {
  display: flex;
  flex: 0 0 auto;
  align-items: flex-start;
  justify-content: space-between;
  gap: 10px;
}

.preview-head > div:first-child {
  display: flex;
  flex-direction: column;
  gap: 3px;
}

.preview-head strong {
  color: #1f2d3d;
  font-size: 14px;
}

.preview-head span {
  color: #94a3b8;
  font-size: 11px;
}

.preview-product {
  flex: 0 0 auto;
  margin-top: 9px;
}

.preview-warning {
  flex: 0 0 auto;
  margin-top: 8px;
}

.preview-scroll {
  flex: 1 1 auto;
  min-height: 0;
  margin-top: 10px;
  overflow: auto;
}

.preview-stage {
  padding: 0 0 14px;
  margin-bottom: 14px;
  border-bottom: 1px solid #e2e8f0;
}

.preview-stage:last-child {
  margin-bottom: 0;
  border-bottom: 0;
}

.preview-stage h4 {
  display: flex;
  align-items: center;
  gap: 8px;
  margin: 0 0 7px;
  color: #334155;
  font-size: 12px;
}

.preview-stage h4 span {
  padding: 1px 5px;
  border-radius: 4px;
  background: #e2e8f0;
  color: #64748b;
  font-family: Consolas, monospace;
  font-size: 10px;
  font-weight: 400;
  text-transform: uppercase;
}

.preview-text {
  margin: 0;
  color: #334155;
  font-family: Consolas, 'Microsoft YaHei', monospace;
  font-size: 11.5px;
  line-height: 1.65;
  white-space: pre-wrap;
  word-break: break-word;
}

.preview-rule-text {
  color: #334155;
}

.preview-data-text {
  border-radius: 3px;
  background: #dbeafe;
  color: #1d4ed8;
  box-decoration-break: clone;
  -webkit-box-decoration-break: clone;
}

.preview-editable-data {
  background: #dcfce7;
  color: #166534;
}

.preview-combined-stage + .preview-combined-stage {
  margin-top: 14px;
}

.combined-divider {
  margin-bottom: 6px;
  color: #94a3b8;
  font-family: Consolas, monospace;
  font-size: 10px;
  letter-spacing: 0.02em;
}

.rule-editor-wrap {
  display: flex;
  flex-direction: column;
  gap: 10px;
}

.rule-editor-meta {
  display: flex;
  align-items: center;
  gap: 10px;
  color: #64748b;
  font-size: 12px;
}

.rule-editor-meta code {
  padding: 1px 5px;
  border-radius: 4px;
  background: #f1f5f9;
  font-family: Consolas, monospace;
}

.rule-editor :deep(.el-textarea__inner) {
  font-family: Consolas, 'Microsoft YaHei', monospace;
  font-size: 13px;
  line-height: 1.7;
}

.token-tools {
  display: flex;
  align-items: center;
  flex-wrap: wrap;
  gap: 7px;
  color: #64748b;
  font-size: 12px;
}

.token-tools :deep(.el-button) {
  margin-left: 0;
}

.token-chips {
  display: flex;
  align-items: center;
  flex-wrap: wrap;
  gap: 6px;
  color: #64748b;
  font-size: 11px;
}

.token-chips code {
  padding: 2px 6px;
  border-radius: 4px;
  background: #dbeafe;
  color: #1d4ed8;
  font-family: Consolas, monospace;
}
</style>

