<script setup>
import { ElMessage, ElMessageBox } from 'element-plus'
import { computed, onMounted, reactive, ref } from 'vue'

import {
  fetchAiPromptConfig,
  previewAiPromptConfig,
  saveAiPromptConfig,
} from '../prompt-config.api'

const props = defineProps({
  configScope: {
    type: String,
    default: 'generate',
    validator: (value) => ['generate', 'review'].includes(value),
  },
})

const FALLBACK_STAGES = [
  { key: 'learning', label: '竞品学习', role: 'user' },
  { key: 'title', label: '标题生成', role: 'user' },
  { key: 'bullets', label: '五点生成', role: 'user' },
  { key: 'keywords', label: '关键词生成', role: 'user' },
]
const FALLBACK_REVIEW_STAGES = [
  { key: 'review', label: 'Listing 风险审核', role: 'user' },
]
const MARKETPLACE_COMPLIANCE_GUIDANCE_KEY =
  'marketplace_compliance_guidance'
const MARKETPLACE_PROHIBITED_CONTENT_KEY =
  'marketplace_prohibited_content'
const REVIEW_PROHIBITED_CONTENT_KEY = 'review_prohibited_content'
const REVIEW_JUDGMENT_RULES_KEY = 'review_judgment_rules'

const FALLBACK_AI_PROVIDER_CATALOG = [
  {
    value: 'deepseek',
    label: 'DeepSeek',
    api_base: 'https://api.deepseek.com',
    default_extra_body: { thinking: { type: 'enabled' } },
    models: [
      { value: 'deepseek-flash', label: 'DeepSeek Flash' },
      { value: 'deepseek-v4-pro', label: 'DeepSeek V4 Pro' },
    ],
  },
  {
    value: 'chatgpt',
    label: 'ChatGPT',
    api_base: 'https://api.openai.com/v1',
    default_extra_body: {},
    models: [
      { value: 'gpt-6.3-astra', label: 'gpt-6.3-astra' },
    ],
  },
]
const FALLBACK_AI_REASONING_EFFORTS = [
  {
    value: 'low',
    label: '低',
    label_en: 'low',
    hint: '速度优先，推理开销最低',
  },
  {
    value: 'high',
    label: '高',
    label_en: 'high',
    hint: '推理更深入，耗时与费用更高',
  },
  {
    value: 'max',
    label: '最高',
    label_en: 'max',
    hint: '使用最大推理强度',
  },
]
const FALLBACK_API_KEY_ROTATION_RULE =
  '所有 Worker 共享同一个进程级游标；每次调用 AI 接口前按保存顺序取下一个 Key，' +
  '使用后游标后移，最后一个之后回到第一个。Key 列表或顺序变化后，下一条请求' +
  '从第一个 Key 重新开始。'
const DEFAULT_AI_MODEL_CONFIG = {
  provider: 'deepseek',
  model: 'deepseek-flash',
  base_url: 'https://api.deepseek.com',
  reasoning_effort: 'high',
  extra_body: { thinking: { type: 'enabled' } },
  api_keys: [],
}

const isReviewScope = computed(() => props.configScope === 'review')
const activeTab = ref('model')
const activeStage = ref(isReviewScope.value ? 'review' : 'learning')
const loading = ref(false)
const saving = ref(false)
const form = reactive({
  banned_words: '',
  banned_brands: '',
  [MARKETPLACE_COMPLIANCE_GUIDANCE_KEY]: '',
  [MARKETPLACE_PROHIBITED_CONTENT_KEY]: '',
  [REVIEW_PROHIBITED_CONTENT_KEY]: '',
  [REVIEW_JUDGMENT_RULES_KEY]: '',
  listing_prompt_schema: null,
  ai_model_config: clone(DEFAULT_AI_MODEL_CONFIG),
})
const baseline = ref('')
const meta = reactive({
  banned_words: { updated_by: '', updated_at: '' },
  banned_brands: { updated_by: '', updated_at: '' },
  [MARKETPLACE_COMPLIANCE_GUIDANCE_KEY]: {
    updated_by: '',
    updated_at: '',
  },
  [MARKETPLACE_PROHIBITED_CONTENT_KEY]: {
    updated_by: '',
    updated_at: '',
  },
  [REVIEW_PROHIBITED_CONTENT_KEY]: { updated_by: '', updated_at: '' },
  [REVIEW_JUDGMENT_RULES_KEY]: { updated_by: '', updated_at: '' },
  listing_prompt_schema: { updated_by: '', updated_at: '' },
  ai_model_config: { updated_by: '', updated_at: '' },
})
const stageMeta = ref(
  isReviewScope.value ? FALLBACK_REVIEW_STAGES : FALLBACK_STAGES,
)
const blockCatalog = ref({})
const tokenCatalog = ref([])
const aiProviderCatalog = ref(FALLBACK_AI_PROVIDER_CATALOG)
const aiReasoningEffortOptions = ref(FALLBACK_AI_REASONING_EFFORTS)
const apiKeyRotationRule = ref(FALLBACK_API_KEY_ROTATION_RULE)
const previewProducts = ref([])
const previewProductId = ref('')
const previewCopyStage = ref('')
const defaultSchema = ref(null)
const canEdit = ref(true)
const editingBlock = ref(null)
const editingContent = ref('')
const editingVisible = ref(false)
const apiKeyImportVisible = ref(false)
const apiKeyImportText = ref('')
const dragIndex = ref(-1)
const dragOverIndex = ref(-1)

const counts = computed(() => ({
  banned_words: countLines(form.banned_words),
  banned_brands: countLines(form.banned_brands),
}))
const selectedProvider = computed(
  () =>
    aiProviderCatalog.value.find(
      (item) => item.value === form.ai_model_config.provider,
    ) || aiProviderCatalog.value[0],
)
const availableModels = computed(() => selectedProvider.value?.models || [])
const thinkingMode = computed({
  get() {
    return form.ai_model_config.extra_body?.thinking?.type === 'disabled'
      ? 'disabled'
      : 'enabled'
  },
  set(value) {
    form.ai_model_config.extra_body = {
      thinking: {
        type: value === 'disabled' ? 'disabled' : 'enabled',
      },
    }
  },
})
const thinkingEnabled = computed(() => thinkingMode.value === 'enabled')
const apiKeyCount = computed(
  () =>
    form.ai_model_config.api_keys.filter((item) => String(item || '').trim())
      .length,
)
const TAB_DESCRIPTIONS = {
  model:
    '配置 AI 厂商、模型、思考模式、思考强度和 Base URL，并按 Key 数量控制并发 Worker。',
  composer:
    '展示四个生成阶段的 Prompt 编排；相邻规则自动合并，数据引用只读且可移动。',
  banned_words:
    '维护所有商品共用的违禁词清单。每行填写一个违禁词，保存后立即用于新建 AI Listing 任务。',
  banned_brands:
    '维护所有商品共用的违禁品牌清单。每行填写一个违禁品牌，保存后立即用于新建 AI Listing 任务。',
  [MARKETPLACE_COMPLIANCE_GUIDANCE_KEY]:
    '维护中东站点 Listing 合规引导文本，内容会在竞品学习 Prompt 的学习引导之后注入。',
  [MARKETPLACE_PROHIBITED_CONTENT_KEY]:
    '维护中东站点违禁内容清单和营销禁用表达，内容会在竞品学习 Prompt 中直接供 AI 学习。',
  [REVIEW_PROHIBITED_CONTENT_KEY]:
    '维护审核 Listing 使用的违禁内容清单，作为风险筛查的数据源。',
  [REVIEW_JUDGMENT_RULES_KEY]:
    '维护审核 Listing 使用的判定原则、风险分级和输出格式。',
}
const RULE_BLOCK_SUMMARIES = {
  'learning.intro': '学习引导',
  'learning.rule': '学习输出',
  'title.rule': '标题规则',
  'bullets.rule': '五点规则',
  'keywords.rule': '关键词规则',
  'review.role_guardrails': '审核角色与边界',
}
const activeTabDescription = computed(() => {
  if (isReviewScope.value && activeTab.value === 'composer') {
    return '单个 Listing 风险审核 Prompt，一个会话只发送一次请求；角色规则可编辑，两个审核数据源只读引用。'
  }
  return TAB_DESCRIPTIONS[activeTab.value] || TAB_DESCRIPTIONS.model
})
const currentStageMeta = computed(
  () =>
    stageMeta.value.find((stage) => stage.key === activeStage.value) ||
    stageMeta.value[0] ||
    FALLBACK_STAGES[0],
)
const currentBlocks = computed(() => {
  const schema = form.listing_prompt_schema
  if (!schema) return []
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

function mergeAdjacentRuleBlocks(blocks) {
  if (!Array.isArray(blocks)) return false
  const merged = []
  let changed = false
  for (const block of blocks) {
    const previous = merged[merged.length - 1]
    const canMerge =
      block?.type === 'rule' &&
      previous?.type === 'rule' &&
      (block.when || null) === (previous.when || null)
    if (!canMerge) {
      merged.push({ ...block })
      continue
    }
    const previousContent = String(previous.content || '').replace(/\n+$/, '')
    const nextContent = String(block.content || '').replace(/^\n+/, '')
    previous.content = [previousContent, nextContent]
      .filter(Boolean)
      .join('\n\n')
    changed = true
  }
  if (changed) blocks.splice(0, blocks.length, ...merged)
  return changed
}

function mergeSchemaRuleRuns(schema) {
  if (!schema || typeof schema !== 'object') return schema
  Object.values(schema.stages || {}).forEach(mergeAdjacentRuleBlocks)
  return schema
}

function normalizeAiModelConfig(value) {
  let source = value
  if (typeof value === 'string') {
    try {
      source = JSON.parse(value)
    } catch {
      source = null
    }
  }
  const provider =
    aiProviderCatalog.value.find((item) => item.value === source?.provider) ||
    aiProviderCatalog.value[0]
  const models = provider?.models || []
  const model = models.find((item) => item.value === source?.model) || models[0]
  const reasoningEffort =
    aiReasoningEffortOptions.value.find(
      (item) => item.value === source?.reasoning_effort,
    )?.value || DEFAULT_AI_MODEL_CONFIG.reasoning_effort
  let extraBody =
    source && Object.prototype.hasOwnProperty.call(source, 'extra_body')
      ? source.extra_body
      : DEFAULT_AI_MODEL_CONFIG.extra_body
  if (typeof extraBody === 'string') {
    try {
      extraBody = JSON.parse(extraBody)
    } catch {
      extraBody = null
    }
  }
  if (!extraBody || typeof extraBody !== 'object' || Array.isArray(extraBody)) {
    extraBody = {}
  }
  const apiKeys = Array.isArray(source?.api_keys)
    ? source.api_keys.map((item) => String(item || '').trim()).filter(Boolean)
    : []
  return {
    provider: provider?.value || DEFAULT_AI_MODEL_CONFIG.provider,
    model: model?.value || DEFAULT_AI_MODEL_CONFIG.model,
    base_url: String(
      source?.base_url || provider?.api_base || DEFAULT_AI_MODEL_CONFIG.base_url,
    ).trim(),
    reasoning_effort: reasoningEffort,
    extra_body: extraBody,
    api_keys: apiKeys,
  }
}

function stateSnapshot() {
  const state = {
    [REVIEW_PROHIBITED_CONTENT_KEY]:
      form[REVIEW_PROHIBITED_CONTENT_KEY],
    [REVIEW_JUDGMENT_RULES_KEY]: form[REVIEW_JUDGMENT_RULES_KEY],
    listing_prompt_schema: form.listing_prompt_schema,
    ai_model_config: form.ai_model_config,
  }
  if (!isReviewScope.value) {
    Object.assign(state, {
      banned_words: form.banned_words,
      banned_brands: form.banned_brands,
      [MARKETPLACE_COMPLIANCE_GUIDANCE_KEY]:
        form[MARKETPLACE_COMPLIANCE_GUIDANCE_KEY],
      [MARKETPLACE_PROHIBITED_CONTENT_KEY]:
        form[MARKETPLACE_PROHIBITED_CONTENT_KEY],
    })
  }
  return JSON.stringify(state)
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
  return (schema.stages?.[stageKey] || []).length
}

function applySnapshot(data) {
  const nextDefault = clone(data?.default_listing_prompt_schema || null)
  if (nextDefault) defaultSchema.value = mergeSchemaRuleRuns(nextDefault)
  aiProviderCatalog.value = data?.ai_provider_catalog?.length
    ? data.ai_provider_catalog
    : FALLBACK_AI_PROVIDER_CATALOG
  aiReasoningEffortOptions.value = data?.ai_reasoning_effort_options?.length
    ? data.ai_reasoning_effort_options
    : FALLBACK_AI_REASONING_EFFORTS
  apiKeyRotationRule.value =
    data?.ai_api_key_rotation_rule || FALLBACK_API_KEY_ROTATION_RULE
  form.banned_words = String(data?.banned_words?.value || '')
  form.banned_brands = String(data?.banned_brands?.value || '')
  form[MARKETPLACE_COMPLIANCE_GUIDANCE_KEY] = String(
    data?.[MARKETPLACE_COMPLIANCE_GUIDANCE_KEY]?.value || '',
  )
  form[MARKETPLACE_PROHIBITED_CONTENT_KEY] = String(
    data?.[MARKETPLACE_PROHIBITED_CONTENT_KEY]?.value || '',
  )
  form[REVIEW_PROHIBITED_CONTENT_KEY] = String(
    data?.[REVIEW_PROHIBITED_CONTENT_KEY]?.value || '',
  )
  form[REVIEW_JUDGMENT_RULES_KEY] = String(
    data?.[REVIEW_JUDGMENT_RULES_KEY]?.value || '',
  )
  form.ai_model_config = normalizeAiModelConfig(
    data?.ai_model_config?.value || DEFAULT_AI_MODEL_CONFIG,
  )
  form.listing_prompt_schema = mergeSchemaRuleRuns(
    clone(
      normalizeSchema(data?.listing_prompt_schema?.value) ||
        defaultSchema.value ||
        null,
    ),
  )
  for (const key of [
    'banned_words',
    'banned_brands',
    MARKETPLACE_COMPLIANCE_GUIDANCE_KEY,
    MARKETPLACE_PROHIBITED_CONTENT_KEY,
    REVIEW_PROHIBITED_CONTENT_KEY,
    REVIEW_JUDGMENT_RULES_KEY,
    'listing_prompt_schema',
    'ai_model_config',
  ]) {
    const item = data?.[key] || {}
    meta[key] = {
      updated_by: item.updated_by || '',
      updated_at: item.updated_at || '',
    }
  }
  stageMeta.value = data?.stage_meta?.length
    ? data.stage_meta
    : isReviewScope.value
      ? FALLBACK_REVIEW_STAGES
      : FALLBACK_STAGES
  blockCatalog.value = Object.fromEntries(
    (data?.block_catalog || []).map((item) => [item.source, item]),
  )
  tokenCatalog.value = data?.token_catalog || []
  previewProducts.value = data?.preview_products || []
  canEdit.value = data?.permissions?.can_edit !== false
  previewProductId.value = previewProducts.value[0]?.id ?? ''
  if (!stageMeta.value.some((stage) => stage.key === activeStage.value)) {
    activeStage.value =
      stageMeta.value[0]?.key ||
      (isReviewScope.value ? 'review' : FALLBACK_STAGES[0].key)
  }
  setBaseline()
}

async function loadConfig() {
  loading.value = true
  try {
    const { data } = await fetchAiPromptConfig(props.configScope)
    applySnapshot(data)
  } catch (error) {
    ElMessage.error(
      error.response?.data?.detail || error.message || '读取 AI 配置失败',
    )
  } finally {
    loading.value = false
  }
}

function cleanApiKeys() {
  return [
    ...new Set(
      form.ai_model_config.api_keys
        .map((item) => String(item || '').trim())
        .filter(Boolean),
    ),
  ]
}

function validateAiModelConfig() {
  if (!form.ai_model_config.provider) {
    ElMessage.warning('请选择 AI 厂商')
    return false
  }
  if (
    !availableModels.value.some(
      (item) => item.value === form.ai_model_config.model,
    )
  ) {
    ElMessage.warning('请选择当前厂商支持的模型')
    return false
  }
  if (!form.ai_model_config.reasoning_effort) {
    ElMessage.warning('请选择思考强度')
    return false
  }
  const baseUrl = String(form.ai_model_config.base_url || '').trim()
  if (!baseUrl) {
    ElMessage.warning('请填写 Base URL')
    return false
  }
  try {
    const parsed = new URL(baseUrl)
    if (
      !['http:', 'https:'].includes(parsed.protocol) ||
      !parsed.hostname ||
      parsed.username ||
      parsed.password ||
      parsed.search ||
      parsed.hash
    ) {
      throw new Error('invalid base url')
    }
  } catch {
    ElMessage.warning('Base URL 必须是有效的 HTTP 或 HTTPS 地址')
    return false
  }
  if (!cleanApiKeys().length) {
    ElMessage.warning('请至少填写一个 API Key')
    return false
  }
  return true
}

async function saveConfig() {
  if (!isDirty.value || saving.value) return
  if (!validateAiModelConfig()) return
  form.ai_model_config.api_keys = cleanApiKeys()
  saving.value = true
  try {
    mergeSchemaRuleRuns(form.listing_prompt_schema)
    const payload = {
      listing_prompt_schema: form.listing_prompt_schema,
      ai_model_config: form.ai_model_config,
    }
    if (isReviewScope.value) {
      Object.assign(payload, {
        [REVIEW_PROHIBITED_CONTENT_KEY]:
          form[REVIEW_PROHIBITED_CONTENT_KEY],
        [REVIEW_JUDGMENT_RULES_KEY]: form[REVIEW_JUDGMENT_RULES_KEY],
      })
    } else {
      Object.assign(payload, {
        banned_words: form.banned_words,
        banned_brands: form.banned_brands,
        [MARKETPLACE_COMPLIANCE_GUIDANCE_KEY]:
          form[MARKETPLACE_COMPLIANCE_GUIDANCE_KEY],
        [MARKETPLACE_PROHIBITED_CONTENT_KEY]:
          form[MARKETPLACE_PROHIBITED_CONTENT_KEY],
      })
    }
    const { data } = await saveAiPromptConfig(
      payload,
      props.configScope,
    )
    applySnapshot(data)
    ElMessage.success('AI 配置已保存')
  } catch (error) {
    ElMessage.error(
      error.response?.data?.detail || error.message || '保存配置失败',
    )
  } finally {
    saving.value = false
  }
}

function onProviderChange() {
  const provider = aiProviderCatalog.value.find(
    (item) => item.value === form.ai_model_config.provider,
  )
  if (provider) {
    form.ai_model_config.base_url = provider.api_base || ''
    form.ai_model_config.extra_body = clone(
      provider.default_extra_body || {},
    )
  }
  if (
    !availableModels.value.some(
      (item) => item.value === form.ai_model_config.model,
    )
  ) {
    form.ai_model_config.model = availableModels.value[0]?.value || ''
  }
}

function addApiKey() {
  form.ai_model_config.api_keys.push('')
}

function removeApiKey(index) {
  form.ai_model_config.api_keys.splice(index, 1)
}

function openApiKeyImport() {
  apiKeyImportText.value = ''
  apiKeyImportVisible.value = true
}

async function loadApiKeyFile(uploadFile) {
  const file = uploadFile?.raw
  if (!file) return
  try {
    apiKeyImportText.value = await file.text()
    ElMessage.success(`已读取 ${file.name}`)
  } catch {
    ElMessage.error('读取 API Key 文件失败')
  }
}

function importApiKeys() {
  const incoming = apiKeyImportText.value
    .split(/[\r\n,]+/)
    .map((item) => item.trim())
    .filter(Boolean)
  if (!incoming.length) {
    ElMessage.warning('请至少粘贴一个 API Key')
    return
  }
  const next = new Set(
    form.ai_model_config.api_keys
      .map((item) => String(item || '').trim())
      .filter(Boolean),
  )
  let added = 0
  for (const key of incoming) {
    if (next.has(key)) continue
    next.add(key)
    added += 1
  }
  form.ai_model_config.api_keys = [...next]
  apiKeyImportVisible.value = false
  ElMessage.success(
    added
      ? `已导入 ${added} 个 API Key`
      : '没有新增 API Key，列表中的 Key 已存在',
  )
}

function blockMeta(block) {
  return blockCatalog.value[block.source] || {}
}

function stageHasPreviewData(stageKey) {
  return (form.listing_prompt_schema?.stages?.[stageKey] || []).some(
    (block) => block.type === 'data',
  )
}

async function writeClipboard(text) {
  if (navigator.clipboard?.writeText) {
    await navigator.clipboard.writeText(text)
    return
  }
  const textarea = document.createElement('textarea')
  textarea.value = text
  textarea.setAttribute('readonly', '')
  textarea.style.position = 'fixed'
  textarea.style.opacity = '0'
  document.body.appendChild(textarea)
  textarea.select()
  document.execCommand('copy')
  textarea.remove()
}

async function copyStagePreview(stageKey) {
  if (previewCopyStage.value) return
  previewCopyStage.value = stageKey
  try {
    const previewPayload = {
      listing_prompt_schema: form.listing_prompt_schema,
      product_id: previewProductId.value || null,
    }
    if (isReviewScope.value) {
      Object.assign(previewPayload, {
        [REVIEW_PROHIBITED_CONTENT_KEY]:
          form[REVIEW_PROHIBITED_CONTENT_KEY],
        [REVIEW_JUDGMENT_RULES_KEY]: form[REVIEW_JUDGMENT_RULES_KEY],
      })
    } else {
      Object.assign(previewPayload, {
        banned_words: form.banned_words,
        banned_brands: form.banned_brands,
        [MARKETPLACE_COMPLIANCE_GUIDANCE_KEY]:
          form[MARKETPLACE_COMPLIANCE_GUIDANCE_KEY],
        [MARKETPLACE_PROHIBITED_CONTENT_KEY]:
          form[MARKETPLACE_PROHIBITED_CONTENT_KEY],
      })
    }
    const { data } = await previewAiPromptConfig(
      previewPayload,
      props.configScope,
    )
    const previewStage = data?.stages?.find((item) => item.key === stageKey)
    const previewText = String(
      previewStage?.text ??
        (previewStage?.segments || [])
          .map((segment) => segment?.text || '')
          .join(''),
    ).trim()
    if (!previewText) throw new Error('该阶段暂无可复制内容')
    await writeClipboard(previewText)
    const label =
      stageMeta.value.find((stage) => stage.key === stageKey)?.label || stageKey
    ElMessage.success(`已复制“${label}”预览`)
  } catch (error) {
    ElMessage.error(
      error.response?.data?.detail || error.message || '复制预览失败',
    )
  } finally {
    previewCopyStage.value = ''
  }
}

function blockTitle(block) {
  if (block.type === 'rule') {
    return (
      RULE_BLOCK_SUMMARIES[block.id] ||
      (isReviewScope.value ? '审核规则' : '生成规则')
    )
  }
  if (block.type === 'data') return blockMeta(block).label || block.source
  return '未知块'
}

function blockTypeLabel(block) {
  if (block.type === 'rule') {
    return isReviewScope.value ? '审核规则' : '生成规则'
  }
  if (block.type === 'data')
    return blockMeta(block).editable_source ? '可编辑数据源' : '只读数据'
  return '未知块'
}

function blockTagType(block) {
  if (block.type === 'rule') return 'info'
  if (block.type === 'data')
    return blockMeta(block).editable_source ? 'success' : 'primary'
  return 'warning'
}

function blockClass(block) {
  return {
    'is-rule': block.type === 'rule',
    'is-data': block.type === 'data',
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
  mergeSchemaRuleRuns(form.listing_prompt_schema)
  editingVisible.value = false
}

function findBlockById(schema, blockId) {
  if (!schema) return null
  const groups = Object.values(schema.stages || {})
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
  return (
    tokenCatalog.value.find((item) => item.key === tokenKey)?.label || tokenKey
  )
}

const EDITABLE_SOURCE_TABS = {
  'banned.words': 'banned_words',
  'banned.brands': 'banned_brands',
  'marketplace.compliance_guidance': MARKETPLACE_COMPLIANCE_GUIDANCE_KEY,
  'marketplace.prohibited_content': MARKETPLACE_PROHIBITED_CONTENT_KEY,
  [REVIEW_PROHIBITED_CONTENT_KEY]: REVIEW_PROHIBITED_CONTENT_KEY,
  [REVIEW_JUDGMENT_RULES_KEY]: REVIEW_JUDGMENT_RULES_KEY,
}

function openEditableSourceTab(source) {
  activeTab.value = EDITABLE_SOURCE_TABS[source] || 'composer'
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
  const visibleBlocks = currentBlocks.value
  const from = dragIndex.value
  if (from < 0 || !visibleBlocks.length) return resetDrag()
  if (from !== index) {
    const block = visibleBlocks[from]
    const targetBlock = visibleBlocks[index]
    const list = form.listing_prompt_schema?.stages?.[activeStage.value] || []
    const fromIndex = list.indexOf(block)
    const targetIndex = list.indexOf(targetBlock)
    if (fromIndex >= 0 && targetIndex >= 0) {
      list.splice(fromIndex, 1)
      list.splice(targetIndex, 0, block)
      mergeAdjacentRuleBlocks(list)
    }
  }
  resetDrag()
}

function resetDrag() {
  dragIndex.value = -1
  dragOverIndex.value = -1
}

function moveBlock(index, delta) {
  const visibleBlocks = currentBlocks.value
  const target = index + delta
  if (target < 0 || target >= visibleBlocks.length) return
  const list = form.listing_prompt_schema?.stages?.[activeStage.value] || []
  const block = visibleBlocks[index]
  const targetBlock = visibleBlocks[target]
  const blockIndex = list.indexOf(block)
  const targetIndex = list.indexOf(targetBlock)
  if (blockIndex < 0 || targetIndex < 0) return
  ;[list[blockIndex], list[targetIndex]] = [list[targetIndex], list[blockIndex]]
  mergeAdjacentRuleBlocks(list)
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
    form.listing_prompt_schema = mergeSchemaRuleRuns(clone(defaultSchema.value))
    activeStage.value = isReviewScope.value ? 'review' : 'learning'
    ElMessage.success('已恢复默认编排，保存后生效')
  } catch {
    // 用户取消
  }
}

onMounted(loadConfig)
</script>

<template>
  <section v-loading="loading" class="page prompt-config-page">
    <el-card shadow="never" class="table-card prompt-config-card">
      <header class="workspace-toolbar prompt-config-header">
        <div class="workspace-toolbar-main">
          <p>{{ activeTabDescription }}</p>
        </div>
        <div class="workspace-toolbar-actions prompt-config-actions">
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

      <el-tabs v-model="activeTab" class="prompt-config-tabs">
        <el-tab-pane label="模型选择" name="model">
          <div class="model-config-pane">
            <div class="model-config-intro">
              <div>
                <strong>AI Worker 模型配置</strong>
              </div>
              <el-tag type="success" effect="plain">
                {{ apiKeyCount }} /
                {{ form.ai_model_config.api_keys.length }} 个有效 Key
              </el-tag>
            </div>

            <el-form
              class="model-config-grid"
              label-position="top"
              @submit.prevent
            >
              <el-form-item label="厂商">
                <el-select
                  v-model="form.ai_model_config.provider"
                  class="model-full-control"
                  placeholder="请选择厂商"
                  :disabled="!canEdit"
                  @change="onProviderChange"
                >
                  <el-option
                    v-for="provider in aiProviderCatalog"
                    :key="provider.value"
                    :label="provider.label"
                    :value="provider.value"
                  />
                </el-select>
              </el-form-item>

              <el-form-item label="模型">
                <el-select
                  v-model="form.ai_model_config.model"
                  class="model-full-control"
                  placeholder="请选择当前厂商支持的模型"
                  :disabled="!canEdit"
                >
                  <el-option
                    v-for="model in availableModels"
                    :key="model.value"
                    :label="model.label"
                    :value="model.value"
                  />
                </el-select>
              </el-form-item>

              <el-form-item label="思考模式">
                <el-radio-group
                  v-model="thinkingMode"
                  class="model-full-control thinking-mode-group"
                  :disabled="!canEdit"
                >
                  <el-radio-button value="enabled">
                    <span class="thinking-mode-option">
                      <span>enabled</span>
                      <small>开</small>
                    </span>
                  </el-radio-button>
                  <el-radio-button value="disabled">
                    <span class="thinking-mode-option">
                      <span>disabled</span>
                      <small>关</small>
                    </span>
                  </el-radio-button>
                </el-radio-group>
              </el-form-item>

              <el-form-item>
                <template #label>
                  <span class="model-label-line">
                    <span>思考强度</span>
                    <span v-if="!thinkingEnabled" class="model-field-warning">
                      请先开启思考模式
                    </span>
                  </span>
                </template>
                <el-select
                  v-model="form.ai_model_config.reasoning_effort"
                  class="model-full-control"
                  placeholder="请选择思考强度"
                  :disabled="!canEdit || !thinkingEnabled"
                >
                  <el-option
                    v-for="effort in aiReasoningEffortOptions"
                    :key="effort.value"
                    :label="effort.label"
                    :value="effort.value"
                  >
                    <div class="reasoning-option">
                      <span>{{ effort.label }}</span>
                      <small>{{ effort.label_en || effort.value }}</small>
                    </div>
                  </el-option>
                </el-select>
              </el-form-item>

              <el-form-item label="Base URL">
                <el-input
                  id="ai-model-base-url"
                  v-model="form.ai_model_config.base_url"
                  class="model-full-control"
                  type="url"
                  clearable
                  autocomplete="off"
                  spellcheck="false"
                  :disabled="!canEdit"
                  :placeholder="selectedProvider?.api_base || 'https://api.openai.com/v1'"
                />
              </el-form-item>
            </el-form>

            <section class="workspace-panel api-key-panel">
              <div class="api-key-head">
                <div>
                  <strong>API Key 并发池</strong>
                  <p>每个 Key 对应一个并发 Worker，同一商品固定使用同一个 Key。</p>
                </div>
                <div class="api-key-actions">
                  <el-button :disabled="!canEdit" @click="openApiKeyImport">
                    批量导入
                  </el-button>
                  <el-button
                    type="primary"
                    plain
                    :disabled="!canEdit"
                    @click="addApiKey"
                  >
                    新增 Key
                  </el-button>
                </div>
              </div>

              <div
                v-if="form.ai_model_config.api_keys.length"
                class="api-key-list"
              >
                <div
                  v-for="(_, index) in form.ai_model_config.api_keys"
                  :key="index"
                  class="api-key-row"
                >
                  <span class="api-key-index">Key #{{ index + 1 }}</span>
                  <el-input
                    v-model="form.ai_model_config.api_keys[index]"
                    class="api-key-input"
                    type="password"
                    show-password
                    autocomplete="new-password"
                    :placeholder="`填写 ${selectedProvider?.label || 'AI'} API Key`"
                    :disabled="!canEdit"
                  />
                  <el-button
                    link
                    type="danger"
                    :disabled="!canEdit"
                    @click="removeApiKey(index)"
                  >
                    删除
                  </el-button>
                </div>
              </div>
              <el-empty v-else :image-size="64" description="还没有 API Key">
                <el-button type="primary" :disabled="!canEdit" @click="addApiKey">
                  添加第一个 Key
                </el-button>
              </el-empty>

              <div class="rotation-rule">
                <div class="rotation-rule-title">
                  <el-tag type="warning" effect="plain">
                    并发规则
                  </el-tag>
                  <span>Key Worker · 并发度约等于 Key 数量</span>
                </div>
                <p>{{ apiKeyRotationRule }}</p>
                <div v-if="apiKeyCount" class="rotation-sequence">
                  <code
                    v-for="index in Math.min(apiKeyCount + 1, 8)"
                    :key="index"
                  >
                    Key #{{ ((index - 1) % apiKeyCount) + 1 }}
                  </code>
                  <span>…</span>
                </div>
              </div>

              <el-alert
                title="API Key 会以明文保存在服务端配置表中，仅拥有 AI 配置管理权限的账号可读取。建议使用独立、可随时吊销的 Key。"
                type="info"
                :closable="false"
                show-icon
              />
            </section>
          </div>
        </el-tab-pane>

        <el-tab-pane id="tab-composer" label="Prompt 编排" name="composer">
          <div class="composer-layout">
            <section class="composer-main">
              <div class="stage-flow">
                <div
                  v-for="(stage, index) in stageMeta"
                  :key="stage.key"
                  class="stage-item"
                >
                  <button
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
                  <button
                    v-if="stageHasPreviewData(stage.key)"
                    type="button"
                    class="stage-preview-copy"
                    :disabled="Boolean(previewCopyStage)"
                    title="复制包含实际注入数据的该阶段完整预览"
                    @click="copyStagePreview(stage.key)"
                  >
                    {{ previewCopyStage === stage.key ? '复制中…' : '复制预览' }}
                  </button>
                </div>
              </div>

              <div class="composer-toolbar">
                <div class="composer-heading">
                  <strong>{{ currentStageMeta.label }}</strong>
                  <span v-if="isReviewScope">
                    单会话 · 仅 1 个 Prompt · {{ currentBlocks.length }} 个块
                  </span>
                  <span v-else>
                    {{ currentStageMeta.role }} 消息 ·
                    {{ currentBlocks.length }} 个块 · 相邻规则自动合并
                  </span>
                </div>
                <div class="block-legend">
                  <span class="legend-rule">规则块：可编辑</span>
                  <span class="legend-data">
                    数据块：只读{{ isReviewScope ? '引用' : '可移动' }}
                  </span>
                  <span class="legend-source">
                    绿色数据源：内容在对应页签编辑
                  </span>
                </div>
              </div>

              <div v-if="!form.listing_prompt_schema" class="empty-state">
                <el-empty description="Prompt 编排尚未加载" />
              </div>
              <div
                v-else
                class="block-list"
                :class="{
                  'is-learning-stage': activeStage === 'learning',
                  'is-review-stage': isReviewScope,
                }"
              >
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
                  :draggable="canEdit && !isReviewScope"
                  @dragstart="onDragStart(index, $event)"
                  @dragover="onDragOver(index, $event)"
                  @drop="onDrop(index, $event)"
                  @dragend="resetDrag"
                >
                  <div
                    v-if="!isReviewScope"
                    class="block-handle"
                    title="拖动排序"
                  >
                    ⋮⋮
                  </div>
                  <div class="block-body">
                    <div class="block-head">
                      <el-tag
                        size="small"
                        :type="blockTagType(block)"
                        effect="plain"
                      >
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
                      <code class="block-id" :title="block.id">
                        {{ block.id }}
                      </code>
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
                          v-if="!isReviewScope"
                          link
                          size="small"
                          :disabled="!canEdit || index === 0"
                          @click="moveBlock(index, -1)"
                        >
                          上移
                        </el-button>
                        <el-button
                          v-if="!isReviewScope"
                          link
                          size="small"
                          :disabled="
                            !canEdit || index === currentBlocks.length - 1
                          "
                          @click="moveBlock(index, 1)"
                        >
                          下移
                        </el-button>
                      </div>
                    </div>

                    <pre v-if="block.type === 'rule'" class="rule-text">{{
                    block.content
                    }}</pre>
                    <div v-else class="data-block">
                      <div class="data-source">
                        <code :title="block.source">{{ block.source }}</code>
                        <span>{{ blockMeta(block).group }}</span>
                        <button
                          v-if="blockMeta(block).editable_source"
                          type="button"
                          class="lock-label data-source-edit"
                          @click="openEditableSourceTab(block.source)"
                        >
                          编辑数据源
                        </button>
                        <span v-else class="lock-label">只读引用</span>
                      </div>
                    </div>
                  </div>
                </article>
              </div>
            </section>
          </div>
        </el-tab-pane>

        <el-tab-pane
          v-if="!isReviewScope"
          label="违禁词"
          name="banned_words"
        >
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
              该词表在 Prompt
              中以只读数据块引用；引用位置不可改，只能在此处修改词表内容。
            </p>
          </div>
        </el-tab-pane>

        <el-tab-pane
          v-if="!isReviewScope"
          label="违禁品牌"
          name="banned_brands"
        >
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
              该词表在 Prompt
              中以只读数据块引用；引用位置不可改，只能在此处修改词表内容。
            </p>
          </div>
        </el-tab-pane>

        <el-tab-pane
          v-if="!isReviewScope"
          label="中东合规引导"
          :name="MARKETPLACE_COMPLIANCE_GUIDANCE_KEY"
        >
          <div class="banned-pane">
            <div class="banned-toolbar">
              <span>竞品学习阶段的可编辑引导内容</span>
              <span>
                共
                {{ form[MARKETPLACE_COMPLIANCE_GUIDANCE_KEY].length }}
                字
              </span>
              <span>
                最近更新：{{
                  formatMeta(meta[MARKETPLACE_COMPLIANCE_GUIDANCE_KEY])
                }}
              </span>
            </div>
            <el-input
              v-model="form[MARKETPLACE_COMPLIANCE_GUIDANCE_KEY]"
              type="textarea"
              class="banned-textarea"
              placeholder="填写中东站点 Listing 合规引导"
            />
            <p class="banned-hint">
              该数据源固定在竞品学习 Prompt
              的学习引导之后注入，可直接修改语气、范围和限制说明。
            </p>
          </div>
        </el-tab-pane>

        <el-tab-pane
          v-if="!isReviewScope"
          label="中东违禁内容"
          :name="MARKETPLACE_PROHIBITED_CONTENT_KEY"
        >
          <div class="banned-pane">
            <div class="banned-toolbar">
              <span>中东违禁类别与营销禁用表达</span>
              <span>
                共
                {{ form[MARKETPLACE_PROHIBITED_CONTENT_KEY].length }}
                字
              </span>
              <span>
                最近更新：{{
                  formatMeta(meta[MARKETPLACE_PROHIBITED_CONTENT_KEY])
                }}
              </span>
            </div>
            <el-input
              v-model="form[MARKETPLACE_PROHIBITED_CONTENT_KEY]"
              type="textarea"
              class="banned-textarea"
              placeholder="填写中东站点违禁内容与禁用营销表达"
            />
            <p class="banned-hint">
              该数据源紧接中东合规引导后注入竞品学习 Prompt，保存后用于新建的
              AI Listing 任务。
            </p>
          </div>
        </el-tab-pane>

        <template v-if="isReviewScope">
          <el-tab-pane
            id="tab-review-prohibited-content"
            label="违禁内容清单"
            :name="REVIEW_PROHIBITED_CONTENT_KEY"
          >
            <div class="banned-pane">
              <div class="banned-toolbar">
                <span>审核 Listing 使用的可编辑违禁内容数据源</span>
                <span>
                  共
                  {{ form[REVIEW_PROHIBITED_CONTENT_KEY].length }}
                  字
                </span>
                <span>
                  最近更新：{{
                    formatMeta(meta[REVIEW_PROHIBITED_CONTENT_KEY])
                  }}
                </span>
              </div>
              <el-input
                v-model="form[REVIEW_PROHIBITED_CONTENT_KEY]"
                type="textarea"
                class="banned-textarea"
                :disabled="!canEdit"
                placeholder="填写审核使用的违禁内容清单"
              />
            </div>
          </el-tab-pane>

          <el-tab-pane
            id="tab-review-judgment-rules"
            label="判定与输出规则"
            :name="REVIEW_JUDGMENT_RULES_KEY"
          >
            <div class="banned-pane">
              <div class="banned-toolbar">
                <span>审核 Listing 使用的可编辑判定与输出规则</span>
                <span>
                  共 {{ form[REVIEW_JUDGMENT_RULES_KEY].length }} 字
                </span>
                <span>
                  最近更新：{{
                    formatMeta(meta[REVIEW_JUDGMENT_RULES_KEY])
                  }}
                </span>
              </div>
              <el-input
                v-model="form[REVIEW_JUDGMENT_RULES_KEY]"
                type="textarea"
                class="banned-textarea"
                :disabled="!canEdit"
                placeholder="填写审核使用的判定原则与输出规则"
              />
            </div>
          </el-tab-pane>
        </template>
      </el-tabs>

      <footer class="workspace-footer prompt-config-footer">
        <span>保存后新任务立即使用最新的模型、Key 并发池和 Prompt
          配置；历史任务不会自动重算。</span>
        <div class="footer-meta">
          <span>模型配置：{{ formatMeta(meta.ai_model_config) }}</span>
          <span>Prompt：{{ formatMeta(meta.listing_prompt_schema) }}</span>
          <span v-if="isDirty" class="prompt-config-dirty">有未保存的修改</span>
        </div>
      </footer>

      <el-dialog
        v-model="editingVisible"
        :title="isReviewScope ? '编辑审核规则' : '编辑生成规则'"
        width="760px"
        :close-on-click-modal="false"
      >
        <div v-if="editingBlock" class="rule-editor-wrap">
          <div class="rule-editor-meta">
            <span>块 ID：<code>{{ editingBlock.id }}</code></span>
            <el-tag
              v-if="editingBlock.when"
              size="small"
              type="warning"
              effect="plain"
            >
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
            <code v-for="token in editingTokens" :key="token">{{
              tokenLabel(token)
            }}</code>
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

      <el-dialog
        v-model="apiKeyImportVisible"
        title="批量导入 API Key"
        width="560px"
        :close-on-click-modal="false"
      >
        <p class="api-key-import-hint">
          每行一个 API Key，也支持用英文逗号分隔。重复 Key 会自动跳过。
        </p>
        <div class="api-key-file-picker">
          <el-upload
            :auto-upload="false"
            :show-file-list="false"
            accept=".txt,.csv"
            :on-change="loadApiKeyFile"
          >
            <el-button>从 TXT / CSV 文件读取</el-button>
          </el-upload>
          <span>文件内容会先读取到下方文本框，确认后再导入。</span>
        </div>
        <el-input
          v-model="apiKeyImportText"
          type="textarea"
          :rows="9"
          placeholder="sk-key-1&#10;sk-key-2&#10;sk-key-3"
        />
        <template #footer>
          <el-button @click="apiKeyImportVisible = false">
            取消
          </el-button>
          <el-button type="primary" @click="importApiKeys">
            导入到并发池
          </el-button>
        </template>
      </el-dialog>
    </el-card>
  </section>
</template>

<style scoped>
.prompt-config-card {
  min-width: 0;
  color: var(--erp-color-text);
}

.prompt-config-page {
  width: 100%;
  height: 100%;
  min-height: 0;
}

.prompt-config-header {
  flex: 0 0 auto;
  margin-bottom: var(--erp-space-3);
}

.prompt-config-header p {
  margin: 0;
  color: var(--erp-color-text-secondary);
  font-size: var(--erp-font-size-sm);
  line-height: var(--erp-line-height-base);
}

.prompt-config-actions {
  flex: none;
}

.prompt-config-tabs {
  display: flex;
  flex: 1 1 auto;
  min-height: 0;
  flex-direction: column;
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

.prompt-config-tabs :deep(.el-tab-pane[aria-hidden='false']) {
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

.model-config-pane {
  display: flex;
  height: 100%;
  min-height: 0;
  flex-direction: column;
  gap: 14px;
  padding: 2px 0 4px;
  overflow: auto;
}

.model-config-intro {
  display: flex;
  flex: 0 0 auto;
  align-items: center;
  justify-content: space-between;
  gap: 16px;
  padding: 14px 16px;
  border: 1px solid #dbeafe;
  border-radius: 10px;
  background: linear-gradient(135deg, #f8fbff 0%, #eff6ff 100%);
}

.model-config-intro > div {
  display: flex;
  min-width: 0;
  flex-direction: column;
  gap: 5px;
}

.model-config-intro strong {
  color: #1e3a8a;
  font-size: 15px;
}

.model-config-intro p,
.api-key-head p,
.api-key-import-hint {
  margin: 0;
  color: #7a8699;
  font-size: 12px;
  line-height: 1.6;
}

.model-config-grid {
  display: grid;
  flex: 0 0 auto;
  width: 100%;
  grid-template-columns:
    minmax(0, 1fr)
    minmax(0, 1fr)
    minmax(0, 1fr)
    minmax(0, 1fr)
    minmax(0, 4fr);
  gap: 12px;
}

.model-config-grid :deep(.el-form-item) {
  min-width: 0;
  margin-bottom: 0;
}

.model-config-grid :deep(.el-form-item__label) {
  padding: 0 0 8px;
  color: #334155;
  font-size: 13px;
  font-weight: 600;
  line-height: 1.4;
}

.model-full-control {
  width: 100%;
}

.reasoning-option {
  display: flex;
  align-items: center;
  justify-content: space-between;
  gap: 18px;
}

.reasoning-option small {
  color: #94a3b8;
  font-size: 10px;
  font-weight: 500;
  letter-spacing: 0.02em;
}

.thinking-mode-group {
  display: grid;
  grid-template-columns: repeat(2, minmax(0, 1fr));
}

.thinking-mode-group :deep(.el-radio-button),
.thinking-mode-group :deep(.el-radio-button__inner) {
  width: 100%;
}

.thinking-mode-option {
  display: flex;
  align-items: center;
  justify-content: space-between;
  gap: 8px;
}

.thinking-mode-option small {
  font-size: 10px;
  font-weight: 400;
}

.model-label-line {
  display: inline-flex;
  align-items: baseline;
  gap: 8px;
  white-space: nowrap;
}

.model-field-warning {
  color: #d97706;
  font-size: 11px;
  font-weight: 400;
  line-height: 1.4;
}

.api-key-panel {
  display: flex;
  flex: 0 0 auto;
  flex-direction: column;
  gap: 12px;
  padding: 16px;
}

.api-key-head {
  display: flex;
  align-items: flex-start;
  justify-content: space-between;
  gap: 16px;
}

.api-key-head > div:first-child {
  display: flex;
  flex-direction: column;
  gap: 4px;
}

.api-key-head strong {
  color: #1f2d3d;
  font-size: 14px;
}

.api-key-actions {
  display: flex;
  flex: none;
  gap: 8px;
}

.api-key-list {
  display: flex;
  flex-direction: column;
  gap: 8px;
}

.api-key-row {
  display: grid;
  grid-template-columns: 72px minmax(0, 1fr) auto;
  align-items: center;
  gap: 9px;
  padding: 8px;
  border: 1px solid #eef2f7;
  border-radius: 8px;
  background: #fbfcfe;
}

.api-key-index {
  color: #64748b;
  font-family: Consolas, monospace;
  font-size: 11px;
  font-weight: 600;
}

.api-key-input {
  width: 100%;
}

.api-key-input :deep(.el-input__inner) {
  font-family: Consolas, monospace;
}

.rotation-rule {
  padding: 12px;
  border: 1px solid #fde68a;
  border-radius: 8px;
  background: #fffbeb;
}

.rotation-rule-title {
  display: flex;
  align-items: center;
  gap: 9px;
  color: #92400e;
  font-size: 12px;
  font-weight: 600;
}

.rotation-rule p {
  margin: 8px 0 0;
  color: #785a28;
  font-size: 12px;
  line-height: 1.7;
}

.rotation-sequence {
  display: flex;
  align-items: center;
  flex-wrap: wrap;
  gap: 6px;
  margin-top: 9px;
}

.rotation-sequence code {
  padding: 3px 7px;
  border: 1px solid #fcd34d;
  border-radius: 5px;
  background: #fff;
  color: #92400e;
  font-family: Consolas, monospace;
  font-size: 11px;
}

.rotation-sequence span {
  color: #b45309;
}

.api-key-import-hint {
  margin: -4px 0 10px;
}

.api-key-file-picker {
  display: flex;
  align-items: center;
  gap: 10px;
  margin-bottom: 10px;
  color: #94a3b8;
  font-size: 11px;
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
  margin-top: var(--erp-space-3);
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

  .model-config-intro,
  .api-key-head {
    flex-direction: column;
    align-items: stretch;
  }

  .api-key-actions {
    flex-wrap: wrap;
  }

  .api-key-row {
    grid-template-columns: 62px minmax(0, 1fr) auto;
  }
}

.prompt-config-actions {
  flex-wrap: wrap;
}

.prompt-config-tabs :deep(.el-tabs__header) {
  margin-bottom: 10px;
}

.composer-layout {
  display: block;
  height: 100%;
  min-height: 0;
}

.composer-main {
  display: flex;
  height: 100%;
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

.stage-item {
  display: inline-flex;
  align-items: center;
  gap: 6px;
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
  transition:
    border-color 0.15s ease,
    background 0.15s ease,
    color 0.15s ease;
}

.stage-preview-copy {
  padding: 6px 9px;
  border: 1px dashed #93c5fd;
  border-radius: 7px;
  background: #f8fbff;
  color: #1d4ed8;
  cursor: pointer;
  font: inherit;
  font-size: 12px;
  transition:
    border-color 0.15s ease,
    background 0.15s ease,
    color 0.15s ease;
}

.stage-preview-copy:hover {
  border-style: solid;
  border-color: #60a5fa;
  background: #eff6ff;
}

.stage-preview-copy:disabled {
  cursor: wait;
  opacity: 0.6;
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
  display: flex;
  flex: 1 1 auto;
  min-height: 0;
  flex-direction: column;
  gap: 9px;
  padding: 10px 4px 10px 0;
  overflow-x: hidden;
  overflow-y: auto;
  scrollbar-gutter: stable;
  scrollbar-width: thin;
  scrollbar-color: #b8c0cb #f1f3f5;
}

.block-list.is-learning-stage {
  display: grid;
  grid-template-columns: repeat(auto-fit, minmax(320px, 1fr));
  grid-auto-rows: max-content;
  align-content: start;
  align-items: stretch;
  gap: 8px;
  padding: 10px;
  border: 1px solid #e8eef6;
  border-radius: 10px;
  background: #f8fafc;
}

.block-list.is-review-stage {
  flex: 0 1 auto;
  min-height: auto;
}

.block-list.is-review-stage .prompt-block.is-rule {
  flex: none;
  min-height: 0;
}

.block-list.is-review-stage .prompt-block.is-rule .block-body {
  flex: none;
  width: 100%;
}

.block-list.is-review-stage .prompt-block.is-rule .rule-text {
  height: auto;
  max-height: none;
  flex: none;
  overflow: visible;
}

.prompt-block {
  display: flex;
  flex: none;
  gap: 8px;
  min-height: 0;
  margin: 0;
  padding: 10px 11px 10px 7px;
  border: 1px solid #e2e8f0;
  border-radius: 9px;
  background: #fff;
  transition:
    border-color 0.15s ease,
    box-shadow 0.15s ease,
    opacity 0.15s ease;
}

.prompt-block.is-data {
  border-color: #bfdbfe;
  background: #f8fbff;
  min-height: 64px;
  overflow: hidden;
}

.block-list.is-learning-stage .prompt-block.is-data {
  height: 104px;
  min-height: 104px;
  max-height: 104px;
  padding: 8px 10px 8px 6px;
}

.block-list.is-learning-stage .prompt-block.is-data .block-head {
  flex-wrap: nowrap;
}

.block-list.is-learning-stage .prompt-block.is-data .block-title {
  flex: 0 1 auto;
  overflow: hidden;
  text-overflow: ellipsis;
  white-space: nowrap;
}

.block-list.is-learning-stage .prompt-block.is-data .block-id {
  min-width: 0;
  flex: 1 1 auto;
  overflow: hidden;
  text-overflow: ellipsis;
  white-space: nowrap;
}

.block-list.is-learning-stage .prompt-block.is-data .block-actions {
  flex: 0 0 auto;
  flex-wrap: nowrap;
}

.prompt-block.is-rule {
  flex: 1 1 0;
  min-height: 120px;
  overflow: hidden;
}

.block-list.is-learning-stage .prompt-block.is-rule {
  grid-column: 1 / -1;
  height: 160px;
  min-height: 160px;
  max-height: 160px;
}

.prompt-block.is-editable-data {
  border-color: #bbf7d0;
  background: #f7fff9;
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
  display: flex;
  min-width: 0;
  min-height: 0;
  flex: 1 1 0;
  flex-direction: column;
}

.block-head {
  flex: none;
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
  height: 0;
  max-height: 100%;
  flex: 1 1 0;
  min-height: 0;
  margin: 8px 0 0;
  padding: 8px 10px;
  overflow-x: hidden;
  overflow-y: auto;
  overscroll-behavior: contain;
  scrollbar-gutter: stable;
  scrollbar-width: thin;
  scrollbar-color: #aeb8c5 #eef2f6;
  border-radius: 6px;
  background: #fbfcfe;
  color: #334155;
  font-family: 'Microsoft YaHei', sans-serif;
  font-size: 12px;
  line-height: 1.7;
  white-space: pre-wrap;
  word-break: break-word;
}

.block-list::-webkit-scrollbar,
.rule-text::-webkit-scrollbar {
  width: 8px;
  height: 8px;
}

.block-list::-webkit-scrollbar-track,
.rule-text::-webkit-scrollbar-track {
  border-radius: 999px;
  background: #eef2f6;
}

.block-list::-webkit-scrollbar-thumb,
.rule-text::-webkit-scrollbar-thumb {
  border: 2px solid #eef2f6;
  border-radius: 999px;
  background: #aeb8c5;
}

.data-block {
  flex: none;
  margin-top: 8px;
  padding: 8px 10px;
  border-radius: 6px;
  background: #eff6ff;
}

.data-source {
  display: flex;
  align-items: center;
  flex-wrap: nowrap;
  gap: 8px;
  min-width: 0;
  color: #64748b;
  font-size: 11px;
}

.data-source code {
  min-width: 0;
  flex: 1 1 auto;
  overflow: hidden;
  padding: 1px 5px;
  border-radius: 4px;
  background: #dbeafe;
  color: #1d4ed8;
  font-family: Consolas, monospace;
  text-overflow: ellipsis;
  white-space: nowrap;
}

.data-source > span:not(.lock-label) {
  flex: 0 0 auto;
  white-space: nowrap;
}

.data-source .lock-label {
  flex: 0 0 auto;
  margin-left: auto;
  color: #60a5fa;
  font-weight: 600;
  white-space: nowrap;
}

.data-source-edit {
  padding: 0;
  border: 0;
  background: transparent;
  cursor: pointer;
  font: inherit;
  font-weight: 600;
}

.data-source-edit:hover {
  text-decoration: underline;
}

.data-source-edit:focus-visible {
  outline: 2px solid rgba(22, 163, 74, 0.3);
  outline-offset: 2px;
}

.prompt-block.is-editable-data .data-source code {
  background: #dcfce7;
  color: #15803d;
}

.prompt-block.is-editable-data .data-source .lock-label {
  color: #16a34a;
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
