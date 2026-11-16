<script setup>
import { Operation, Search } from '@element-plus/icons-vue'
import { computed, ref, watch } from 'vue'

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
      { label: '新MSKU', value: 'msku' },
      { label: '品牌', value: 'brand' },
    ],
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
const batchCount = computed(
  () =>
    props.batchSearchApplied
      .split(/\r?\n/)
      .map((keyword) => keyword.trim())
      .filter(Boolean).length,
)
const batchActive = computed(() => batchCount.value > 0)
const placeholder = computed(() => {
  if (batchActive.value) {
    return `批量搜索已应用（${batchCount.value} 项）`
  }
  const selected = props.searchOptions.find(
    (option) => option.value === props.searchType,
  )
  return `搜索${selected?.label || '内容'}`
})

watch(visible, (isVisible) => {
  if (isVisible) {
    draft.value = props.batchSearchApplied || props.searchText
  }
})

function handleSearchInput(value) {
  emit('update:searchText', value)
  emit('searchInput', value)
}

function updateFilter(key, value) {
  emit('update:filters', { ...props.filters, [key]: value })
}

function applyBatchSearch() {
  emit('update:batchSearchApplied', draft.value.trim())
  visible.value = false
}

function resetFilters() {
  visible.value = false
  draft.value = ''
  emit('reset')
}
</script>

<template>
  <div class="ai-listing-toolbar">
    <template
      v-for="item in filterConfig"
      :key="item.key"
    >
      <el-date-picker
        v-if="item.type === 'date'"
        :model-value="filters[item.key]"
        :placeholder="item.label"
        :style="{ width: item.width }"
        type="date"
        value-format="YYYY-MM-DD"
        format="YYYY-MM-DD"
        clearable
        size="small"
        class="ai-listing-filter"
        @update:model-value="updateFilter(item.key, $event)"
      />
      <el-select
        v-else
        :model-value="filters[item.key]"
        :placeholder="item.label"
        :style="{ width: item.width }"
        clearable
        size="small"
        class="ai-listing-filter"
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
    <div class="ai-listing-search-group">
      <el-select
        :model-value="searchType"
        size="small"
        class="ai-listing-search-type"
        @update:model-value="emit('update:searchType', $event)"
      >
        <el-option
          v-for="option in searchOptions"
          :key="option.value"
          :label="option.label"
          :value="option.value"
        />
      </el-select>
      <div class="ai-listing-search-box">
        <el-input
          :model-value="searchText"
          :placeholder="placeholder"
          size="small"
          class="ai-listing-search-input"
          @update:model-value="handleSearchInput"
        />
        <div class="ai-listing-search-actions">
          <el-popover
            v-model:visible="visible"
            placement="bottom-end"
            :width="340"
            trigger="click"
          >
            <template #reference>
              <button
                type="button"
                class="ai-listing-batch-toggle"
                :class="{ 'is-active': batchActive || visible }"
              >
                <el-icon><Operation /></el-icon>
              </button>
            </template>
            <div class="ai-batch-search">
              <el-input
                v-model="draft"
                type="textarea"
                :rows="10"
                resize="none"
                placeholder="精确搜索，一行一项，最多支持100行"
              />
              <div class="ai-batch-search__footer">
                <el-button size="small" @click="draft = ''">
                  清空
                </el-button>
                <div class="ai-batch-search__actions">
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
          <el-icon class="ai-listing-search-icon">
            <Search />
          </el-icon>
        </div>
      </div>
    </div>
    <el-button
      size="small"
      class="ai-listing-reset-link"
      @click="resetFilters"
    >
      重置
    </el-button>
    <div v-if="$slots.actions" class="ai-listing-toolbar-actions">
      <slot name="actions" />
    </div>
  </div>
</template>

<style scoped>
.ai-listing-toolbar {
  display: flex;
  flex: none;
  flex-wrap: nowrap;
  align-items: center;
  gap: 8px;
  min-height: 28px;
  overflow-x: auto;
  padding: 0 0 10px;
}

.ai-listing-toolbar-actions {
  display: flex;
  flex: none;
  align-items: center;
  margin-left: auto;
}

.ai-listing-toolbar-actions :deep(.el-button) {
  height: 24px;
  margin-left: 0;
}

.ai-listing-search-group {
  display: flex;
  align-items: center;
  min-width: 0;
}

.ai-listing-search-type {
  flex: none;
  width: 132px;
}

.ai-listing-search-type :deep(.el-select__wrapper) {
  border-top-right-radius: 0;
  border-bottom-right-radius: 0;
}

.ai-listing-search-box {
  position: relative;
  min-width: 0;
}

.ai-listing-search-input {
  width: 180px;
}

.ai-listing-search-input :deep(.el-input__wrapper) {
  padding-right: 60px;
  border-top-left-radius: 0;
  border-bottom-left-radius: 0;
}

.ai-listing-search-actions {
  position: absolute;
  top: 50%;
  right: 8px;
  display: flex;
  align-items: center;
  gap: 6px;
  color: #8a94a6;
  transform: translateY(-50%);
}

.ai-listing-batch-toggle {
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

.ai-listing-batch-toggle:hover,
.ai-listing-batch-toggle.is-active {
  color: #34779f;
  background: #eef6fc;
}

.ai-listing-search-icon {
  font-size: 15px;
}

.ai-listing-reset-link {
  margin-left: 2px;
  padding: 0 10px;
  background: #f5f7fa;
  border-color: #e4e7ed;
}

.ai-batch-search {
  display: flex;
  flex-direction: column;
  gap: 12px;
}

.ai-batch-search :deep(.el-textarea__inner) {
  min-height: 200px;
  font-size: 12px;
  line-height: 1.6;
}

.ai-batch-search__footer {
  display: flex;
  align-items: center;
  justify-content: space-between;
}

.ai-batch-search__actions {
  display: flex;
  gap: 8px;
}

.ai-listing-toolbar :deep(.el-select__wrapper),
.ai-listing-toolbar :deep(.el-input__wrapper) {
  min-height: 30px;
}

.ai-listing-toolbar :deep(.el-button) {
  height: 30px;
}
</style>
