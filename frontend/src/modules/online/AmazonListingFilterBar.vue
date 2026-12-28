<script setup>
import { Delete, Operation, Search } from '@element-plus/icons-vue'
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
  searchMode: {
    type: String,
    default: 'fuzzy',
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
})

const emit = defineEmits([
  'update:searchType',
  'update:searchMode',
  'update:searchText',
  'update:batchSearchApplied',
  'update:filters',
  'searchInput',
  'reset',
])

const visible = ref(false)
const draft = ref('')
const searchTypeDraft = ref(props.searchType)
const searchModeDraft = ref(props.searchMode)
const searchTextDraft = ref(props.searchText)
const searchModeOptions = [
  { label: '模糊搜索', value: 'fuzzy' },
  { label: '精准搜索', value: 'exact' },
]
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
    .filter((item) => props.filters[item.key] !== '' && props.filters[item.key] != null)
    .map((item) => ({
      key: item.key,
      label: item.label,
      value: Array.isArray(props.filters[item.key])
        ? props.filters[item.key].join('、')
        : String(props.filters[item.key]),
    }))
  if (props.searchType && props.searchText.trim()) {
    const searchModeLabel =
      searchModeDraft.value === 'exact' ? '精准搜索' : '模糊搜索'
    chips.push({
      key: '__search',
      label: `${searchModeLabel}·${
        props.searchOptions.find(
          (option) => option.value === props.searchType,
        )?.label || '搜索'
      }`,
      value: props.searchText.trim(),
    })
  }
  if (batchCount.value) {
    chips.push({
      key: '__batch',
      label: '批量搜索',
      value: `${batchCount.value} 项`,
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
  [() => props.searchType, () => props.searchMode, () => props.searchText],
  ([searchType, searchMode, searchText]) => {
    searchTypeDraft.value = searchType
    searchModeDraft.value = searchMode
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
  emit('update:searchMode', searchModeDraft.value)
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
  searchModeDraft.value = 'fuzzy'
  searchTextDraft.value = ''
  emit('reset')
}

function removeFilter(key) {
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
  <div class="online-filter-bar">
    <div class="search-wrapper">
      <div class="online-filter-controls">
        <template
          v-for="item in filterConfig"
          :key="item.key"
        >
          <el-date-picker
            v-if="item.type === 'date'"
            :model-value="filters[item.key]"
            :placeholder="item.label"
            type="date"
            value-format="YYYY-MM-DD"
            format="YYYY-MM-DD"
            clearable
            size="small"
            class="online-filter-control"
            popper-class="online-filter-select-popper"
            @update:model-value="updateFilter(item.key, $event)"
          />
          <el-select
            v-else
            :model-value="filters[item.key]"
            :placeholder="item.label"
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
        <div
          v-if="searchOptions.length"
          class="online-filter-search-group"
        >
          <el-select
            :model-value="searchModeDraft"
            size="small"
            class="online-filter-search-mode"
            popper-class="online-filter-select-popper"
            @update:model-value="searchModeDraft = $event"
          >
            <el-option
              v-for="option in searchModeOptions"
              :key="option.value"
              :label="option.label"
              :value="option.value"
            />
          </el-select>
          <el-select
            :model-value="searchTypeDraft"
            size="small"
            class="online-filter-search-type"
            popper-class="online-filter-select-popper"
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
                    :placeholder="`${searchModeDraft === 'exact' ? '精准匹配' : '模糊匹配'}，一行一项，最多支持${MAX_BATCH_SEARCH_LINES}行`"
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
        v-if="activeFilterChips.length"
        class="filter-section"
      >
        <span
          v-for="chip in activeFilterChips"
          :key="chip.key"
          class="filter-chip"
        >
          <span>{{ chip.label }}：{{ chip.value }}</span>
          <button
            type="button"
            class="filter-chip__remove"
            :aria-label="`删除筛选 ${chip.label}`"
            @click="removeFilter(chip.key)"
          >
            ×
          </button>
        </span>
        <button
          type="button"
          class="filter-section__clear"
          aria-label="删除全部筛选"
          title="删除全部筛选"
          @click="resetFilters"
        >
          <el-icon><Delete /></el-icon>
        </button>
      </div>
    </div>
    <slot name="filter-options-error" />
    <div
      v-if="$slots.actions"
      class="operate-wrapper online-filter-actions"
    >
      <slot name="actions" />
    </div>
  </div>
</template>

<style scoped>
.online-filter-bar {
  display: flex;
  flex: none;
  flex-wrap: wrap;
  align-items: flex-start;
  gap: 10px 16px;
  min-height: 46px;
  margin: 0 0 4px;
  padding: 10px 10px 12px;
  border-bottom: 0;
  background: #fff;
}

.search-wrapper {
  display: flex;
  flex: 4 1 680px;
  min-width: 0;
  flex-direction: column;
  gap: 12px;
}

.online-filter-controls {
  display: flex;
  min-width: 0;
  flex-wrap: wrap;
  align-items: center;
  gap: 6px;
}

.online-filter-controls :deep(.online-filter-control) {
  width: 120px !important;
}

.operate-wrapper {
  display: flex;
  flex: 1 1 180px;
  min-width: max-content;
  flex-wrap: wrap;
  align-items: center;
  justify-content: flex-end;
  gap: 6px;
  margin-left: auto;
}

.online-filter-actions {
  display: flex;
  flex: none;
  align-items: center;
}

.online-filter-actions :deep(.el-button) {
  width: 28px;
  height: 28px;
  min-height: 28px;
  padding: 0;
  margin-left: 0;
}

.online-filter-search-group {
  display: flex;
  align-items: center;
  min-width: 0;
}

.search-wrapper :deep(.el-select__selected-item),
.search-wrapper :deep(.el-select__placeholder) {
  font-size: 12px;
}

.search-wrapper :deep(.el-input__inner),
.search-wrapper :deep(.el-date-editor .el-input__inner),
.search-wrapper :deep(.el-date-editor .el-input__inner::placeholder) {
  font-size: 12px !important;
}

.search-wrapper :deep(.el-select__caret) {
  width: 12px;
  font-size: 12px;
}

.online-filter-search-mode {
  flex: none;
  width: 84px;
}

.online-filter-search-mode :deep(.el-select__wrapper) {
  border-top-right-radius: 0;
  border-bottom-right-radius: 0;
}

.online-filter-search-type {
  flex: none;
  width: 90px;
  margin-left: -1px;
}

.online-filter-search-type :deep(.el-select__wrapper) {
  border-radius: 0;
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
  display: inline-flex;
  height: 28px;
  align-items: center;
  justify-content: center;
  margin-left: 2px;
  padding: 0 12px;
  background: #f5f7fa;
  border-color: #e4e7ed;
  line-height: 1;
}

.filter-section {
  display: flex;
  min-width: 0;
  flex-wrap: wrap;
  align-items: center;
  gap: 6px;
  min-height: 28px;
}

.filter-chip {
  display: inline-flex;
  min-width: 0;
  height: 28px;
  align-items: center;
  gap: 5px;
  padding: 0 7px 0 9px;
  border: 1px solid #a9c7fb;
  border-radius: 4px;
  background: #f2f7ff;
  color: #2563eb;
  font-size: 12px;
}

.filter-chip > span {
  overflow: hidden;
  text-overflow: ellipsis;
  white-space: nowrap;
}

.filter-chip__remove,
.filter-section__clear {
  display: inline-flex;
  flex: none;
  align-items: center;
  justify-content: center;
  padding: 0;
  border: 0;
  background: transparent;
  color: #7d8794;
  cursor: pointer;
}

.filter-chip__remove {
  width: 16px;
  height: 16px;
  border-radius: 3px;
  font-size: 15px;
  line-height: 15px;
}

.filter-section__clear {
  width: 28px;
  height: 28px;
  margin-left: 2px;
  border-radius: 4px;
  font-size: 15px;
}

.filter-chip__remove:hover {
  background: #dbe8ff;
  color: #1d4ed8;
}

.filter-section__clear:hover {
  background: #eef2f7;
  color: #475569;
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

:global(.online-filter-select-popper) {
  min-width: 100px !important;
}

:global(.online-filter-select-popper .el-select-dropdown__item) {
  min-width: 100px;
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

@media (max-width: 900px) {
  .search-wrapper,
  .operate-wrapper {
    flex-basis: 100%;
  }

  .operate-wrapper {
    justify-content: flex-start;
  }
}
</style>
