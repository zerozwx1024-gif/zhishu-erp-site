<script setup>
import { ElMessage } from "element-plus";
import {
  computed,
  onBeforeUnmount,
  onMounted,
  reactive,
  ref,
  shallowRef,
  watch,
} from "vue";

import { useAuthStore } from "@/modules/auth/auth.store";
import AmazonListingFilterBar from "./AmazonListingFilterBar.vue";
import AmazonUploadStoreCell from "./AmazonUploadStoreCell.vue";
import { buildFacetedFilterOptions } from "./filter-facets";
import { mergeFilterState } from "./filter-state";
import { formatDateOnly, formatDateTimeSeconds } from "./online.date";
import {
  buildRestockCondition,
  canRestockRetest,
  restockLinkStatusText,
  restockResultFilterCode,
  restockResultMeta,
  restockRetestBlockedReason,
} from "./restock-test";
import {
  fetchAmazonProductFilterOptions,
  resetAmazonProductRestockTest,
  updateAmazonProductRestockTest,
} from "./online.api";

const props = defineProps({
  products: {
    type: Array,
    default: () => [],
  },
  currentPage: {
    type: Number,
    default: 1,
  },
  pageSize: {
    type: Number,
    default: 20,
  },
});

const emit = defineEmits([
  "update:currentPage",
  "refresh",
  "filterChange",
]);

const auth = useAuthStore();
const remoteFilterRows = shallowRef(null);
const loadingFilterRows = ref(false);
const toggleLoadingIds = reactive({});
const resetLoadingIds = reactive({});
const now = ref(Date.now());
const filterState = reactive(emptyFilters());
const searchType = ref("msku");
const searchText = ref("");
const batchSearchApplied = ref("");

const filterConfig = [
  { key: "importDate", label: "导入日期", width: "110px" },
  { key: "ownerName", label: "归属人", width: "90px" },
  { key: "store", label: "店铺", width: "90px" },
  { key: "storageType", label: "仓储类型", width: "104px" },
  { key: "testSwitch", label: "测试开关", width: "90px" },
  { key: "linkStatus", label: "链接状态", width: "94px" },
  { key: "testResult", label: "测试记录", width: "94px" },
];
const searchOptions = [
  { label: "MSKU", value: "msku" },
  { label: "ASIN", value: "asin" },
  { label: "FNSKU", value: "fnsku" },
];
const filterGetters = {
  importDate: (row) => formatDateOnly(row.date_time),
  ownerName: (row) => row.owner_name,
  store: (row) => row.store,
  testSwitch: (row) => row.restock_test || "关",
  linkStatus: (row) => restockLinkStatusText(row.restock_test_link_status),
  testResult: (row) => restockFilterResult(row.restock_test_result),
  storageType: (row) => row.restock_test_storage_type,
};
const filterOptionCache = reactive(
  Object.fromEntries(
    Object.keys(filterGetters).map((key) => [key, new Set()]),
  ),
);

const filterOptions = computed(() => {
  const remoteRows = remoteFilterRows.value;
  if (remoteRows === null) {
    return Object.fromEntries(
      Object.entries(filterOptionCache).map(([key, values]) => [
        key,
        Array.from(values)
          .filter(Boolean)
          .sort((left, right) =>
            String(left).localeCompare(String(right), "zh-CN", {
              numeric: true,
            }),
          ),
      ]),
    );
  }
  const normalizedRows = remoteRows.map((row) => ({
    importDate: row.importDate,
    ownerName: row.ownerName,
    store: row.store,
    testSwitch: row.restockTest || "关",
    linkStatus: restockLinkStatusText(row.restockLinkStatus),
    testResult: restockFilterResult(row.restockTestResult),
    storageType: row.restockStorageType,
  }));
  return buildFacetedFilterOptions(
    normalizedRows,
    filterState,
    Object.keys(filterGetters),
    {
      searchType: searchType.value,
      searchText: searchText.value,
    },
  );
});

const filterSignature = computed(() =>
  JSON.stringify({
    ...filterState,
    searchType: searchType.value,
    searchText: searchText.value,
    batchSearchApplied: batchSearchApplied.value,
  }),
);

const hasPendingRestockUpdates = computed(() =>
  props.products.some(
    (row) =>
      row.restock_test === "开" &&
      (row.upload_result !== "已上传" ||
        !restockResultMeta(row.restock_test_result).hasValue),
  ),
);

watch(
  () => props.products,
  (rows) => {
    for (const row of rows) {
      for (const [key, getter] of Object.entries(filterGetters)) {
        const value = String(getter(row) || "").trim();
        if (value) filterOptionCache[key].add(value);
      }
    }
  },
  { immediate: true },
);

watch(filterSignature, () => {
  emit("filterChange", {
    import_date: filterState.importDate || undefined,
    owner_name: filterState.ownerName || undefined,
    store: filterState.store || undefined,
    restock_test: filterState.testSwitch || undefined,
    restock_link_status: filterState.linkStatus || undefined,
    restock_test_result:
      restockResultFilterCode(filterState.testResult) || undefined,
    restock_storage_type: filterState.storageType || undefined,
    search_field: searchType.value,
    search: searchText.value.trim() || undefined,
    batch_search: batchSearchApplied.value.trim() || undefined,
  });
});

function emptyFilters() {
  return {
    importDate: "",
    ownerName: "",
    store: "",
    testSwitch: "",
    linkStatus: "",
    testResult: "",
    storageType: "",
  };
}

function restockTestMeta(row) {
  return restockResultMeta(row.restock_test_result);
}

function restockCondition(row) {
  return buildRestockCondition(row, now.value);
}

function restockFilterResult(value) {
  const meta = restockResultMeta(value);
  return meta.hasValue ? meta.label : "";
}

function cellText(value) {
  return value === null || value === undefined ? "" : String(value).trim();
}

async function changeRestockTest(row, enabled) {
  const previous = row.restock_test || "关";
  const next = enabled ? "开" : "关";
  row.restock_test = next;
  toggleLoadingIds[row.id] = true;
  try {
    await updateAmazonProductRestockTest(row.id, next);
    ElMessage.success(next === "开" ? "已开启发补货测试" : "已关闭发补货测试");
    emit("refresh");
  } catch (error) {
    row.restock_test = previous;
    ElMessage.error(
      error?.response?.data?.detail || "修改发补货测试开关失败",
    );
  } finally {
    delete toggleLoadingIds[row.id];
  }
}

async function resetRestockTest(row) {
  if (resetLoadingIds[row.id]) return;
  resetLoadingIds[row.id] = true;
  try {
    await resetAmazonProductRestockTest(row.id);
    ElMessage.success("已清空测试结果，可以重新测试");
    emit("refresh");
  } catch (error) {
    ElMessage.error(
      error?.response?.data?.detail || "重新测试操作失败",
    );
  } finally {
    delete resetLoadingIds[row.id];
  }
}

function handleSearchInput(value) {
  if (value) batchSearchApplied.value = "";
}

function replaceFilterState(next) {
  mergeFilterState(filterState, next, emptyFilters());
}

function resetFilters() {
  Object.assign(filterState, emptyFilters());
  searchType.value = "msku";
  searchText.value = "";
  batchSearchApplied.value = "";
}

async function loadFilterRows() {
  if (!auth.hasPermission("online.view")) return;
  loadingFilterRows.value = true;
  try {
    remoteFilterRows.value = await fetchAmazonProductFilterOptions();
  } catch {
    remoteFilterRows.value = [];
  } finally {
    loadingFilterRows.value = false;
  }
}

let clockTimer = null;
let refreshTimer = null;

watch(
  hasPendingRestockUpdates,
  (pending) => {
    if (refreshTimer) {
      window.clearInterval(refreshTimer);
      refreshTimer = null;
    }
    if (pending) {
      refreshTimer = window.setInterval(() => {
        if (document.visibilityState !== "hidden") emit("refresh");
      }, 5000);
    }
  },
  { immediate: true },
);

onMounted(() => {
  void loadFilterRows();
  clockTimer = window.setInterval(() => {
    now.value = Date.now();
  }, 60000);
});

onBeforeUnmount(() => {
  if (clockTimer) window.clearInterval(clockTimer);
  if (refreshTimer) window.clearInterval(refreshTimer);
});
</script>

<template>
  <div class="restock-test-sheet">
    <AmazonListingFilterBar
      :filters="filterState"
      :filter-config="filterConfig"
      :options="filterOptions"
      :search-options="searchOptions"
      :search-type="searchType"
      :search-text="searchText"
      :batch-search-applied="batchSearchApplied"
      @update:search-type="searchType = $event"
      @update:search-text="searchText = $event"
      @update:batch-search-applied="batchSearchApplied = $event"
      @update:filters="replaceFilterState"
      @search-input="handleSearchInput"
      @reset="resetFilters"
    />

    <el-table
      :data="products"
      row-key="id"
      height="100%"
      scrollbar-always-on
      border
      table-layout="fixed"
      class="restock-test-table"
      empty-text="暂无发补货测试数据"
    >
      <el-table-column label="导入日期" fixed="left">
        <template #default="{ row }">
          {{ formatDateOnly(row.date_time) || "-" }}
        </template>
      </el-table-column>
      <el-table-column label="MSKU" fixed="left">
        <template #default="{ row }">
          <AmazonUploadStoreCell :text="row.msku" :width="360" />
        </template>
      </el-table-column>
      <el-table-column label="归属人" fixed="left">
        <template #default="{ row }">
          <AmazonUploadStoreCell :text="row.owner_name" :width="220" />
        </template>
      </el-table-column>
      <el-table-column label="店铺">
        <template #default="{ row }">
          <AmazonUploadStoreCell :text="row.store" :width="300" />
        </template>
      </el-table-column>
      <el-table-column label="ASIN">
        <template #default="{ row }">
          <AmazonUploadStoreCell
            :text="row.restock_test_asin"
            :width="240"
            mono
          />
        </template>
      </el-table-column>
      <el-table-column label="FNSKU">
        <template #default="{ row }">
          <AmazonUploadStoreCell
            :text="row.restock_test_fnsku"
            :width="260"
            mono
          />
        </template>
      </el-table-column>
      <el-table-column label="仓储类型">
        <template #default="{ row }">
          <AmazonUploadStoreCell
            :text="row.restock_test_storage_type"
            :width="260"
          />
        </template>
      </el-table-column>
      <el-table-column label="测试开关" align="center">
        <template #default="{ row }">
          <el-switch
            :model-value="row.restock_test === '开'"
            :loading="Boolean(toggleLoadingIds[row.id])"
            :disabled="Boolean(toggleLoadingIds[row.id]) || !auth.hasPermission('online.update')"
            size="small"
            style="--el-switch-on-color: #3f9c5a"
            @change="(value) => changeRestockTest(row, value)"
          />
        </template>
      </el-table-column>
      <el-table-column label="测试进度" align="center">
        <template #default="{ row }">
          <span class="table-status-cell">
            <el-tag :type="restockCondition(row).type" effect="plain">
              {{ restockCondition(row).label }}
            </el-tag>
          </span>
        </template>
      </el-table-column>
      <el-table-column label="链接状态" align="center">
        <template #default="{ row }">
          {{ restockLinkStatusText(row.restock_test_link_status) || "-" }}
        </template>
      </el-table-column>
      <el-table-column label="测试记录">
        <template #default="{ row }">
          <div class="restock-test-record-cell">
            <el-tag
              v-if="restockTestMeta(row).hasValue"
              :type="restockTestMeta(row).type"
              effect="plain"
            >
              {{ restockTestMeta(row).label }}
            </el-tag>
            <span v-else class="restock-test-empty">-</span>
            <time
              v-if="row.restock_test_time"
              class="restock-test-record-time"
              :datetime="row.restock_test_time"
            >
              {{ formatDateTimeSeconds(row.restock_test_time) }}
            </time>
          </div>
        </template>
      </el-table-column>
      <el-table-column label="失败原因">
        <template #default="{ row }">
          <span
            v-if="cellText(row.restock_test_error)"
            class="restock-test-error-text"
          >
            {{ row.restock_test_error }}
          </span>
          <span v-else class="restock-test-empty">-</span>
        </template>
      </el-table-column>
      <el-table-column label="测试次数" align="center">
        <template #default="{ row }">
          {{ row.restock_test_count || 0 }}
        </template>
      </el-table-column>
      <el-table-column label="重新测试" align="center">
        <template #default="{ row }">
          <el-tooltip
            :content="
              restockRetestBlockedReason(row) ||
                '清空本次测试结果并保留测试次数'
            "
            placement="top"
          >
            <span class="restock-retest-button-wrap">
              <el-button
                link
                :type="canRestockRetest(row) ? 'warning' : 'info'"
                :class="{
                  'restock-retest-disabled':
                    !canRestockRetest(row) ||
                    !auth.hasPermission('online.update'),
                }"
                :loading="Boolean(resetLoadingIds[row.id])"
                :disabled="
                  Boolean(resetLoadingIds[row.id]) ||
                    !canRestockRetest(row) ||
                    !auth.hasPermission('online.update')
                "
                @click="resetRestockTest(row)"
              >
                重新测试
              </el-button>
            </span>
          </el-tooltip>
        </template>
      </el-table-column>
    </el-table>
  </div>
</template>

<style scoped>
.restock-test-sheet {
  display: flex;
  flex: 1 1 auto;
  flex-direction: column;
  min-width: 0;
  min-height: 0;
}

.restock-test-table {
  flex: 1;
  min-height: 0;
}

.restock-test-record-cell {
  display: flex;
  min-width: 0;
  align-items: center;
  gap: 8px;
  color: #697586;
  font-size: 12px;
  white-space: nowrap;
}

.restock-test-record-time {
  font-variant-numeric: tabular-nums;
}

.restock-test-empty {
  color: #c0c4cc;
}

.restock-test-error-text {
  display: block;
  width: 100%;
  overflow: hidden;
  color: #697586;
  line-height: 22px;
  text-overflow: ellipsis;
  white-space: nowrap;
  cursor: default;
}

.restock-test-error-popover {
  max-height: 320px;
  overflow-y: auto;
  color: #1f2d3d;
  font-size: 12px;
  line-height: 1.65;
  overflow-wrap: anywhere;
  white-space: pre-wrap;
}

:global(.restock-test-error-popper) {
  max-width: calc(100vw - 32px);
}

.restock-retest-button-wrap {
  display: inline-flex;
}

.restock-retest-disabled {
  color: #a8abb2 !important;
}
</style>
