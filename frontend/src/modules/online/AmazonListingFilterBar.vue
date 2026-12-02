<script setup>
import { Operation, Search } from '@element-plus/icons-vue'
import { ElMessage } from 'element-plus'
import { computed, ref, watch } from 'vue'

const MAX_BATCH_SEARCH_LINES = 1000

const props = defineProps({
  filters: {
    type: Object,
    required: true,
  },
  options: {
    type: Object,
    default: () => ({}),
  },
  searchType: {
    type: String,
    default: 'msku',
  },
  searchText: {
    type: String,
    default: '',
  },
  batchSearchApplied: {
    type: String,
    default: '',
  },
  filterConfig: {
    type: Array,
    default: () => [
      { key: 'importDate', label: '导入日期', width: '110px' },
      { key: 'ownerName', label: '归属人', width: '90px' },
      { key: 'groupName', label: '组名', width: '90px' },
      { key: 'store', label: '店铺', width: '90px' },
      { key: 'productType', label: '新/老品', width: '90px' },
      { key: 'aiListing', label: '生成开关', width: '90px' },
      { key: 'sampleStatus', label: '样本抓取', width: '90px' },
      { key: 'taskStatus', label: 'Listing生成', width: '90px' },
      { key: 'listingData', label: 'Listing数据', width: '90px' },
      { key: 'importStatus', label: '导入状态', width: '90px' },
    ],
  },
  searchOptions: {
    type: Array,
    default: () => [
      { label: '中文核心关键词', value: 'chinese_keyword' },
      { label: '英文核心关键词', value: 'english_keyword' },
      { label: 'MSKU', value: 'msku' },
      { label: '品牌', value: 'brand' },
    ],
  },
  stackedActions: {
    type: Boolean,
    default: false,
  },
})

const emit = defineEmits([
  'update:searchType',
  'update:searchText',
  'update:batchSearchApplied',
  'update:filters',
  'searchInput',
  'reset',
])

const visible = ref(false)
const draft = ref('')
const searchTypeDraft = ref(props.searchType)
const searchTextDraft = ref(props.searchText)
function parseBatchKeywords(value) {
  return String(value || '')
    .split(/\r?\n/)
    .map((keyword) => keyword.trim())
    .filter(Boolean)
}

const batchCount = computed(
  () => parseBatchKeywords(props.batchSearchApplied).length,
)
const batchActive = computed(() => batchCount.value > 0)
const activeFilterChips = computed(() => {
  const chips = props.filterConfig
    .map((item) => ({
      key: item.key,
      label: `${item.label}：${props.filters[item.key]}`,
      value: props.filters[item.key],
    }))
    .filter((item) => item.value !== "" && item.value != null)
  if (props.searchText.trim()) {
    const searchLabel =
      props.searchOptions.find(
        (option) => option.value === props.searchType,
      )?.label || "搜索"
    chips.push({
      key: "__search",
      label: `${searchLabel}：${props.searchText.trim()}`,
      value: props.searchText,
    })
  }
  if (batchCount.value) {
    chips.push({
      key: "__batch",
      label: `批量搜索：${batchCount.value} 项`,
      value: props.batchSearchApplied,
    })
  }
  return chips
})
const placeholder = computed(() => {
  if (batchActive.value) {
    return `批量搜索已应用（${batchCount.value} 项）`
  }
  const selected = props.searchOptions.find(
    (option) => option.value === searchTypeDraft.value,
  )
  return `搜索${selected?.label || '内容'}`
})

watch(
  [() => props.searchType, () => props.searchText],
  ([searchType, searchText]) => {
    searchTypeDraft.value = searchType
    searchTextDraft.value = searchText
  },
  { immediate: true },
)

watch(visible, (isVisible) => {
  if (isVisible) {
    draft.value = props.batchSearchApplied || props.searchText
  }
})

function handleSearchInput(value) {
  searchTextDraft.value = value
}

function applySearch() {
  emit('update:searchType', searchTypeDraft.value)
  emit('update:searchText', searchTextDraft.value)
  emit('searchInput', searchTextDraft.value)
}

function updateFilter(key, value) {
  emit('update:filters', { ...props.filters, [key]: value })
}

function applyBatchSearch() {
  const keywords = parseBatchKeywords(draft.value)
  if (keywords.length > MAX_BATCH_SEARCH_LINES) {
    ElMessage.warning(
      `多行搜索最多支持${MAX_BATCH_SEARCH_LINES}行`,
    )
    return
  }
  emit('update:batchSearchApplied', keywords.join('\n'))
  visible.value = false
}

function resetFilters() {
  visible.value = false
  draft.value = ''
  searchTypeDraft.value = props.searchOptions[0]?.value || props.searchType
  searchTextDraft.value = ''
  emit('reset')
}

function removeFilterChip(key) {
  if (key === '__search') {
    searchTextDraft.value = ''
    emit('update:searchText', '')
    return
  }
  if (key === '__batch') {
    draft.value = ''
    emit('update:batchSearchApplied', '')
    return
  }
  updateFilter(key, '')
}
</script>

<template>
  <div
    class="online-filter-bar"
    :class="{ 'is-stacked-actions': stackedActions }"
  >
    <div class="online-filter-row">
      <template
        v-for="item in filterConfig"
        :key="item.key"
      >
        <el-date-picker
          v-if="item.type === 'date'"
          :model-value="filters[item.key]"
          :placeholder="item.label"
          style="width: 90px"
          type="date"
          value-format="YYYY-MM-DD"
          format="YYYY-MM-DD"
          clearable
          size="small"
          class="online-filter-control"
          @update:model-value="updateFilter(item.key, $event)"
        />
        <el-select
          v-else
          :model-value="filters[item.key]"
          :placeholder="item.label"
          style="width: 90px"
          clearable
          size="small"
          class="online-filter-control"
          @update:model-value="updateFilter(item.key, $event)"
        >
          <el-option
            v-for="option in options[item.key] || []"
            :key="option"
            :label="option"
            :value="option"
          />
        </el-select>
      </template>
      <div class="online-filter-search-group">
        <el-select
          :model-value="searchTypeDraft"
          size="small"
          class="online-filter-search-type"
          @update:model-value="searchTypeDraft = $event"
        >
          <el-option
            v-for="option in searchOptions"
            :key="option.value"
            :label="option.label"
            :value="option.value"
          />
        </el-select>
        <div class="online-filter-search-box">
          <el-input
            :model-value="searchTextDraft"
            :placeholder="placeholder"
            size="small"
            class="online-filter-search-input"
            @update:model-value="handleSearchInput"
            @keyup.enter="applySearch"
          />
          <div class="online-filter-search-actions">
            <el-popover
              v-model:visible="visible"
              placement="bottom-end"
              :width="340"
              trigger="click"
            >
              <template #reference>
                <button
                  type="button"
                  class="online-filter-batch-toggle"
                  :class="{ 'is-active': batchActive || visible }"
                >
                  <el-icon><Operation /></el-icon>
                </button>
              </template>
              <div class="online-filter-batch-search">
                <el-input
                  v-model="draft"
                  type="textarea"
                  :rows="10"
                  resize="none"
                  :placeholder="`精确搜索，一行一项，最多支持${MAX_BATCH_SEARCH_LINES}行`"
                />
                <div class="online-filter-batch-search__footer">
                  <el-button size="small" @click="draft = ''">
                    清空
                  </el-button>
                  <div class="online-filter-batch-search__actions">
                    <el-button size="small" @click="visible = false">
                      关闭
                    </el-button>
                    <el-button
                      size="small"
                      type="primary"
                      @click="applyBatchSearch"
                    >
                      搜索
                    </el-button>
                  </div>
                </div>
              </div>
            </el-popover>
            <button
              type="button"
              class="online-filter-search-submit"
              aria-label="搜索"
              title="搜索"
              @click="applySearch"
            >
              <el-icon class="online-filter-search-icon">
                <Search />
              </el-icon>
            </button>
          </div>
        </div>
      </div>
      <el-button
        size="small"
        class="online-filter-reset"
        @click="resetFilters"
      >
        重置
      </el-button>
    </div>
    <div
      v-if="stackedActions"
      class="online-filter-chips"
      aria-label="当前筛选条件"
    >
      <span
        v-if="!activeFilterChips.length"
        class="online-filter-chip is-static"
      >
        全部数据
      </span>
      <button
        v-for="chip in activeFilterChips"
        :key="chip.key"
        type="button"
        class="online-filter-chip"
        :title="`移除筛选：${chip.label}`"
        @click="removeFilterChip(chip.key)"
      >
        <span>{{ chip.label }}</span>
        <i aria-hidden="true">×</i>
      </button>
    </div>
    <div v-if="$slots.actions" class="online-filter-actions">
      <slot name="actions" />
    </div>
  </div>
</template>

<style scoped>
.online-filter-bar {
  display: flex;
  flex: none;
  flex-wrap: wrap;
  align-items: center;
  gap: 6px 8px;
  min-height: 32px;
  padding: 0 0 6px;
}

.online-filter-row {
  display: flex;
  flex: 1 1 auto;
  align-items: center;
  gap: 6px;
  min-width: 0;
  overflow-x: auto;
  scrollbar-width: none;
}

.online-filter-row::-webkit-scrollbar {
  display: none;
}

.online-filter-actions {
  display: flex;
  flex: none;
  align-items: center;
  margin-left: auto;
}

.online-filter-bar.is-stacked-actions .online-filter-actions {
  flex: 0 0 100%;
  width: 100%;
  min-height: 32px;
  margin-left: 0;
  padding-top: 2px;
  border-top: 1px solid #eceff3;
}

.online-filter-chips {
  display: flex;
  flex: 0 0 100%;
  width: 100%;
  min-height: 32px;
  align-items: center;
  gap: 6px;
  overflow-x: auto;
  scrollbar-width: none;
}

.online-filter-chips::-webkit-scrollbar {
  display: none;
}

.online-filter-chip {
  display: inline-flex;
  flex: 0 0 auto;
  max-width: 280px;
  height: 24px;
  align-items: center;
  gap: 5px;
  padding: 0 7px;
  border: 0;
  border-radius: 4px;
  background: #f1f3f6;
  color: #303133;
  font-size: 12px;
  line-height: 24px;
}

.online-filter-chip span {
  overflow: hidden;
  text-overflow: ellipsis;
  white-space: nowrap;
}

.online-filter-chip i {
  color: #858b95;
  font-size: 14px;
  font-style: normal;
}

button.online-filter-chip {
  cursor: pointer;
}

button.online-filter-chip:hover {
  background: #e8ebef;
}

.online-filter-actions :deep(.el-button) {
  height: 24px;
  margin-left: 0;
}

.online-filter-search-group {
  display: flex;
  align-items: center;
  min-width: 0;
}

.online-filter-search-type {
  flex: none;
  width: 90px;
}

.online-filter-search-type :deep(.el-select__wrapper) {
  border-top-right-radius: 0;
  border-bottom-right-radius: 0;
}

.online-filter-search-box {
  position: relative;
  min-width: 0;
}

.online-filter-search-input {
  width: 180px;
}

.online-filter-search-input :deep(.el-input__wrapper) {
  padding-right: 56px;
  border-top-left-radius: 0;
  border-bottom-left-radius: 0;
}

.online-filter-search-actions {
  position: absolute;
  top: 50%;
  right: 6px;
  display: flex;
  align-items: center;
  gap: 6px;
  color: #8a94a6;
  transform: translateY(-50%);
}

.online-filter-search-submit,
.online-filter-batch-toggle {
  display: inline-flex;
  align-items: center;
  justify-content: center;
  width: 20px;
  height: 20px;
  padding: 0;
  color: #8a94a6;
  background: transparent;
  border: 0;
  border-radius: 4px;
  cursor: pointer;
}

.online-filter-search-submit:hover,
.online-filter-batch-toggle:hover,
.online-filter-batch-toggle.is-active {
  color: #34779f;
  background: #eef6fc;
}

.online-filter-search-icon {
  font-size: 15px;
}

.online-filter-reset {
  margin-left: 2px;
  padding: 0 8px;
  background: #f5f7fa;
  border-color: #e4e7ed;
}

.online-filter-batch-search {
  display: flex;
  flex-direction: column;
  gap: 12px;
}

.online-filter-batch-search :deep(.el-textarea__inner) {
  min-height: 200px;
  font-size: 12px;
  line-height: 1.6;
}

.online-filter-batch-search__footer {
  display: flex;
  align-items: center;
  justify-content: space-between;
}

.online-filter-batch-search__actions {
  display: flex;
  gap: 8px;
}

.online-filter-bar :deep(.el-select__wrapper),
.online-filter-bar :deep(.el-input__wrapper) {
  min-height: 28px;
}

.online-filter-bar :deep(.el-button) {
  height: 28px;
}
</style>
