<script setup>
import { ElMessage } from "element-plus";
import {
  computed,
  onMounted,
  reactive,
  ref,
  shallowRef,
  watch,
} from "vue";

import { useAuthStore } from "@/modules/auth/auth.store";
import AmazonListingFilterBar from "./AmazonListingFilterBar.vue";
import OnlineTableTools from "./OnlineTableTools.vue";
import BusinessFailureReasonCell from "./BusinessFailureReasonCell.vue";
import BusinessResultCell from "./BusinessResultCell.vue";
import { productFilterConfig } from "./filter-config";
import AmazonUploadStoreCell from "./AmazonUploadStoreCell.vue";
import { buildFacetedFilterOptions } from "./filter-facets";
import { mergeFilterState } from "./filter-state";
import { useOnlineColumnControls } from "./online-column-controls";
import { formatDateOnly } from "./online.date";
import {
  businessResultFailureReason,
  businessResultMeta,
} from "./online-business-result";
import { ONLINE_ACTIONS } from "./online.permissions";
import {
  applyTableColumnOrder,
  readOnlineTableColumnPreferences,
  useOnlineTableColumns,
} from "./online-table-columns";
import {
  buildRestockCondition,
  canRestockRetest,
  restockLinkStatusText,
  restockResultFilterCode,
  restockResultMeta,
  restockRetestBlockedReason,
} from "./restock-test";
import {
  fetchAllAmazonProductPages,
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
  totalRows: {
    type: Number,
    default: 0,
  },
});

const emit = defineEmits([
  "update:currentPage",
  "refresh",
  "filterChange",
]);

const auth = useAuthStore();
const canUpdateRestock = computed(() =>
  auth.hasPermission(ONLINE_ACTIONS.restockTestUpdate),
);
const canResetRestock = computed(() =>
  auth.hasPermission(ONLINE_ACTIONS.restockTestReset),
);
const remoteFilterRows = shallowRef(null);
const loadingFilterRows = ref(false);
const filterOptionRows = computed(() =>
  remoteFilterRows.value === null
    ? props.products
    : remoteFilterRows.value,
);
const toggleLoadingIds = reactive({});
const resetLoadingIds = reactive({});
const filterState = reactive(emptyFilters());
const searchType = ref("msku");
const searchMode = ref("fuzzy");
const searchText = ref("");
const batchSearchApplied = ref("");

const filterConfig = productFilterConfig([
  { key: "storageType", label: "仓储类型", width: "104px" },
  { key: "testSwitch", label: "发补货开关", width: "104px" },
  { key: "linkStatus", label: "链接状态", width: "94px" },
  { key: "testResult", label: "测试结果", width: "108px" },
]);
const searchOptions = [
  { label: "MSKU", value: "msku" },
  { label: "ASIN", value: "asin" },
  { label: "FNSKU", value: "fnsku" },
  { label: "中文核心关键词", value: "chinese_keyword" },
  { label: "英文核心关键词", value: "english_keyword" },
  { label: "品牌", value: "brand" },
];
const filterGetters = {
  importDate: (row) => formatDateOnly(row.date_time),
  ownerName: (row) => row.owner_name,
  department: (row) => row.department,
  groupName: (row) => row.group_name,
  store: (row) => row.store,
  country: (row) => row.country,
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
    department: row.department,
    groupName: row.groupName,
    store: row.store,
    country: row.country,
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
    searchMode: searchMode.value,
    searchText: searchText.value,
    batchSearchApplied: batchSearchApplied.value,
  }),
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

function buildFilterQuery() {
  return {
    ...columnFilterQuery.value,
    import_date: filterState.importDate || undefined,
    owner_name: filterState.ownerName || undefined,
    department: filterState.department || undefined,
    group_name: filterState.groupName || undefined,
    store: filterState.store || undefined,
    country: filterState.country || undefined,
    restock_test: filterState.testSwitch || undefined,
    restock_link_status: filterState.linkStatus || undefined,
    restock_test_result:
      restockResultFilterCode(filterState.testResult) || undefined,
    restock_storage_type: filterState.storageType || undefined,
    search_mode: searchMode.value,
    search_field: searchType.value,
    search: searchText.value.trim() || undefined,
    batch_search: batchSearchApplied.value.trim() || undefined,
  };
}

watch(filterSignature, () => {
  emit("filterChange", buildFilterQuery());
});

function emptyFilters() {
  return {
    importDate: "",
    ownerName: "",
    department: "",
    groupName: "",
    store: "",
    country: "",
    testSwitch: "",
    linkStatus: "",
    testResult: "",
    storageType: "",
  };
}

function restockTestMeta(row) {
  return businessResultMeta(row, "restockTest");
}

const restockConditionCache = computed(() => {
  const cache = new Map();
  for (const row of props.products) {
    cache.set(row.id, buildRestockCondition(row));
  }
  return cache;
});

function restockConditionMeta(row) {
  return (
    restockConditionCache.value.get(row.id) ||
    buildRestockCondition(row)
  );
}

function restockFilterResult(value) {
  const meta = restockResultMeta(value);
  return meta.hasValue ? meta.label : "";
}

async function changeRestockTest(row, enabled) {
  if (!canUpdateRestock.value) return;
  const previous = row.restock_test || "关";
  const next = enabled ? "开" : "关";
  row.restock_test = next;
  toggleLoadingIds[row.id] = true;
  try {
    await updateAmazonProductRestockTest(row.id, next);
    ElMessage.success(next === "开" ? "已开启发补货" : "已关闭发补货");
    emit("refresh");
  } catch (error) {
    row.restock_test = previous;
    ElMessage.error(
      error?.response?.data?.detail || "修改发补货开关失败",
    );
  } finally {
    delete toggleLoadingIds[row.id];
  }
}

async function resetRestockTest(row) {
  if (!canResetRestock.value) return;
  if (resetLoadingIds[row.id]) return;
  resetLoadingIds[row.id] = true;
  try {
    await resetAmazonProductRestockTest(row.id);
    ElMessage.success("测试结果已清空，等待 RPA 重新生成");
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
  clearColumnFilters();
  searchType.value = effectiveSearchOptions.value[0]?.value || "";
  searchMode.value = "fuzzy";
  searchText.value = "";
  batchSearchApplied.value = "";
}

const restockGroupRanks = {
  "基础数据": 0,
  "流程开关": 1,
  "运行反馈": 2,
};

const restockBaseKeys = new Set([
  "id",
  "date_time",
  "msku",
  "owner_name",
  "department",
  "group_name",
  "store",
  "country",
]);

function restockColumnGroup(column) {
  const key = String(column.key || "");
  if (restockBaseKeys.has(key)) return "基础数据";
  if (key === "restock_switch" || key === "restock_condition") {
    return "流程开关";
  }
  return "运行反馈";
}

const restockColumnOptions = [
  { key: "id", label: "ID" },
  { key: "date_time", label: "导入日期" },
  { key: "msku", label: "MSKU" },
  { key: "owner_name", label: "归属人" },
  { key: "department", label: "部门" },
  { key: "group_name", label: "组名" },
  { key: "store", label: "店铺" },
  { key: "country", label: "国家" },
  { key: "restock_switch", label: "发补货开关" },
  { key: "restock_condition", label: "发补货条件" },
  { key: "link_status", label: "链接状态" },
  { key: "asin", label: "ASIN" },
  { key: "fnsku", label: "FNSKU" },
  { key: "storage_type", label: "仓储类型" },
  { key: "restock_result", label: "测试结果" },
  { key: "failure_reason", label: "失败原因" },
  { key: "retest", label: "重试" },
].map((column) => {
  const group = restockColumnGroup(column);
  return {
    ...column,
    groups: [group],
    groupRanks: { [group]: restockGroupRanks[group] },
  };
});

const restockColumnWidthDefaults = {
  id: 45,
  date_time: 85,
  msku: 150,
  owner_name: 70,
  department: 80,
  group_name: 70,
  store: 90,
  country: 70,
  restock_switch: 90,
  restock_condition: 140,
  link_status: 132,
  asin: 100,
  fnsku: 100,
  storage_type: 100,
  restock_result: 180,
  failure_reason: 200,
  retest: 90,
};

const restockDefaultColumnOrderSeed = restockColumnOptions.map(
  (column) => column.key,
);
const storedRestockPreferences =
  readOnlineTableColumnPreferences("restock-test");

const {
  hiddenKeys: restockHiddenColumns,
  exportHiddenKeys: restockExportHiddenColumns,
  pinnedKeys: restockPinnedColumns,
  rightPinnedKeys: restockRightPinnedColumns,
  columnOrder: restockColumnOrder,
  columnWidths: restockColumnWidths,
  defaultPinnedKeys: restockDefaultPinnedColumns,
  defaultRightPinnedKeys: restockDefaultRightPinnedColumns,
  defaultColumnOrder: restockDefaultColumnOrder,
  isVisible: isRestockColumnVisible,
  fixedPosition: isRestockColumnFixed,
  setColumnOrder: setRestockColumnOrder,
} = useOnlineTableColumns("restock-test", restockColumnOptions, {
  defaultPinnedKeys: ["id", "date_time", "msku", "owner_name"],
  defaultColumnOrder: restockDefaultColumnOrderSeed,
  defaultColumnWidths: restockColumnWidthDefaults,
});

const {
  columnControls,
  columnControlColumns,
  defaultColumnControls,
  effectiveFilterConfig,
  effectiveSearchOptions,
  columnFilterOptions,
  columnFilterQuery,
  clearColumnFilters,
  setColumnControls,
} = useOnlineColumnControls({
  tableKey: "restock-test",
  columns: restockColumnOptions,
  columnOrder: restockColumnOrder,
  filterConfig,
  searchOptions,
  rows: filterOptionRows,
  getValue: (row, key) =>
    restockExportValue(row, { key }),
  knownFilterOptions: () => filterOptions.value,
  filterState,
  searchType,
  searchText,
  batchSearchApplied,
});

if (Array.isArray(storedRestockPreferences.columnOrder)) {
  const migratedOrder = [...restockColumnOrder.value];
  let changed = false;
  for (const [key, afterKey] of [
    ["restock_condition", "restock_switch"],
    ["failure_reason", "restock_result"],
  ]) {
    if (storedRestockPreferences.columnOrder.includes(key)) continue;
    const nextOrder = migratedOrder.filter((item) => item !== key);
    const afterIndex = nextOrder.indexOf(afterKey);
    nextOrder.splice(
      afterIndex >= 0 ? afterIndex + 1 : nextOrder.length,
      0,
      key,
    );
    migratedOrder.splice(0, migratedOrder.length, ...nextOrder);
    changed = true;
  }
  if (changed) setRestockColumnOrder(migratedOrder);
}

const tableRef = ref(null);
watch(
  [
    restockColumnOrder,
    restockHiddenColumns,
    restockPinnedColumns,
    restockRightPinnedColumns,
    restockColumnWidths,
    () => props.products,
  ],
  () => {
    void applyTableColumnOrder(
      tableRef,
      restockColumnOptions,
      restockColumnOrder.value,
      restockColumnWidths.value,
    );
  },
  { deep: true },
);

function restockExportValue(row, column) {
  return {
    date_time: formatDateOnly(row.date_time),
    asin: row.restock_test_asin,
    fnsku: row.restock_test_fnsku,
    storage_type: row.restock_test_storage_type,
    restock_switch: row.restock_test,
    restock_condition: restockConditionMeta(row).label,
    link_status: restockLinkStatusText(row.restock_test_link_status),
    restock_result: restockTestMeta(row).label,
    failure_reason: businessResultFailureReason(row, "restockTest"),
  }[column.key] ?? row[column.key];
}

function loadExportRows(onProgress) {
  return fetchAllAmazonProductPages({
    filters: buildFilterQuery(),
    view: "restock-test",
    onProgress,
  });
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

onMounted(() => {
  void loadFilterRows();
});
</script>

<template>
  <div class="restock-test-sheet">
    <AmazonListingFilterBar
      :filters="filterState"
      :filter-config="effectiveFilterConfig"
      :options="columnFilterOptions"
      :search-options="effectiveSearchOptions"
      :search-type="searchType"
      :search-mode="searchMode"
      :search-text="searchText"
      :batch-search-applied="batchSearchApplied"
      @update:search-type="searchType = $event"
      @update:search-mode="searchMode = $event"
      @update:search-text="searchText = $event"
      @update:batch-search-applied="batchSearchApplied = $event"
      @update:filters="replaceFilterState"
      @search-input="handleSearchInput"
      @reset="resetFilters"
    >
      <template #actions>
        <OnlineTableTools
          v-model:hidden-keys="restockHiddenColumns"
          v-model:export-hidden-keys="restockExportHiddenColumns"
          v-model:pinned-keys="restockPinnedColumns"
          v-model:right-pinned-keys="restockRightPinnedColumns"
          v-model:column-order="restockColumnOrder"
          v-model:column-widths="restockColumnWidths"
          :column-controls="columnControls"
          :column-control-columns="columnControlColumns"
          :default-column-controls="defaultColumnControls"
          :default-pinned-keys="restockDefaultPinnedColumns"
          :default-right-pinned-keys="restockDefaultRightPinnedColumns"
          :default-column-order="restockDefaultColumnOrder"
          :default-column-widths="restockColumnWidthDefaults"
          :columns="restockColumnOptions"
          :rows="products"
          :total-rows="totalRows"
          :get-value="restockExportValue"
          :load-rows="loadExportRows"
          template-key="restock-test"
          file-name="发补货测试"
          sheet-name="发补货测试"
          @update:column-controls="setColumnControls"
        />
      </template>
    </AmazonListingFilterBar>

    <el-table
      ref="tableRef"
      v-online-row-selection
      v-online-column-resize
      :data="products"
      row-key="id"
      height="100%"
      scrollbar-always-on
      border
      table-layout="fixed"
      class="restock-test-table online-data-table"
      empty-text="暂无发补货测试数据"
    >
      <el-table-column
        v-if="isRestockColumnVisible('id')"
        label="ID"
        width="72"
        align="center"
        :fixed="isRestockColumnFixed('id')"
      >
        <template #default="{ row }">
          {{ row.id }}
        </template>
      </el-table-column>
      <el-table-column
        v-if="isRestockColumnVisible('date_time')"
        label="导入日期"
        width="110"
        :fixed="isRestockColumnFixed('date_time')"
      >
        <template #default="{ row }">
          {{ formatDateOnly(row.date_time) || "-" }}
        </template>
      </el-table-column>
      <el-table-column
        v-if="isRestockColumnVisible('msku')"
        label="MSKU"
        width="220"
        :fixed="isRestockColumnFixed('msku')"
      >
        <template #default="{ row }">
          <AmazonUploadStoreCell :text="row.msku" :width="360" />
        </template>
      </el-table-column>
      <el-table-column
        v-if="isRestockColumnVisible('owner_name')"
        label="归属人"
        width="110"
        :fixed="isRestockColumnFixed('owner_name')"
      >
        <template #default="{ row }">
          <AmazonUploadStoreCell :text="row.owner_name" :width="220" />
        </template>
      </el-table-column>
      <el-table-column
        v-if="isRestockColumnVisible('department')"
        label="部门"
        width="130"
        :fixed="isRestockColumnFixed('department')"
      >
        <template #default="{ row }">
          <AmazonUploadStoreCell :text="row.department" :width="220" />
        </template>
      </el-table-column>
      <el-table-column
        v-if="isRestockColumnVisible('group_name')"
        label="组名"
        width="80"
        align="center"
        :fixed="isRestockColumnFixed('group_name')"
      >
        <template #default="{ row }">
          {{ row.group_name || "-" }}
        </template>
      </el-table-column>
      <el-table-column
        v-if="isRestockColumnVisible('store')"
        label="店铺"
        width="140"
        :fixed="isRestockColumnFixed('store')"
      >
        <template #default="{ row }">
          <AmazonUploadStoreCell :text="row.store" :width="300" />
        </template>
      </el-table-column>
      <el-table-column
        v-if="isRestockColumnVisible('country')"
        label="国家"
        width="90"
        :fixed="isRestockColumnFixed('country')"
      >
        <template #default="{ row }">
          <AmazonUploadStoreCell :text="row.country" :width="180" />
        </template>
      </el-table-column>
      <el-table-column
        v-if="isRestockColumnVisible('asin')"
        label="ASIN"
        width="130"
        :fixed="isRestockColumnFixed('asin')"
      >
        <template #default="{ row }">
          <AmazonUploadStoreCell
            :text="row.restock_test_asin"
            :width="240"
            mono
          />
        </template>
      </el-table-column>
      <el-table-column
        v-if="isRestockColumnVisible('fnsku')"
        label="FNSKU"
        width="150"
        :fixed="isRestockColumnFixed('fnsku')"
      >
        <template #default="{ row }">
          <AmazonUploadStoreCell
            :text="row.restock_test_fnsku"
            :width="260"
            mono
          />
        </template>
      </el-table-column>
      <el-table-column
        v-if="isRestockColumnVisible('storage_type')"
        label="仓储类型"
        width="130"
        :fixed="isRestockColumnFixed('storage_type')"
      >
        <template #default="{ row }">
          <AmazonUploadStoreCell
            :text="row.restock_test_storage_type"
            :width="260"
          />
        </template>
      </el-table-column>
      <el-table-column
        v-if="isRestockColumnVisible('restock_switch')"
        label="发补货开关"
        width="130"
        align="center"
        :fixed="isRestockColumnFixed('restock_switch')"
      >
        <template #default="{ row }">
          <el-switch
            :model-value="row.restock_test === '开'"
            :loading="Boolean(toggleLoadingIds[row.id])"
            :disabled="Boolean(toggleLoadingIds[row.id]) || !canUpdateRestock"
            size="small"
            style="--el-switch-on-color: #3f9c5a"
            @change="(value) => changeRestockTest(row, value)"
          />
        </template>
      </el-table-column>
      <el-table-column
        v-if="isRestockColumnVisible('restock_condition')"
        label="发补货条件"
        width="190"
        align="center"
        :fixed="isRestockColumnFixed('restock_condition')"
      >
        <template #default="{ row }">
          <el-tooltip
            :content="restockConditionMeta(row).detail"
            placement="top"
          >
            <el-tag
              :type="restockConditionMeta(row).type"
              effect="plain"
              class="restock-condition-tag"
            >
              {{ restockConditionMeta(row).label }}
            </el-tag>
          </el-tooltip>
        </template>
      </el-table-column>
      <el-table-column
        v-if="isRestockColumnVisible('link_status')"
        label="链接状态"
        width="110"
        align="center"
        :fixed="isRestockColumnFixed('link_status')"
      >
        <template #default="{ row }">
          {{ restockLinkStatusText(row.restock_test_link_status) || "-" }}
        </template>
      </el-table-column>
      <el-table-column
        v-if="isRestockColumnVisible('restock_result')"
        label="测试结果"
        width="210"
        :fixed="isRestockColumnFixed('restock_result')"
      >
        <template #default="{ row }">
          <BusinessResultCell :row="row" kind="restockTest" />
        </template>
      </el-table-column>
      <el-table-column
        v-if="isRestockColumnVisible('failure_reason')"
        label="失败原因"
        width="300"
        :fixed="isRestockColumnFixed('failure_reason')"
      >
        <template #default="{ row }">
          <BusinessFailureReasonCell :row="row" kind="restockTest" />
        </template>
      </el-table-column>
      <el-table-column
        v-if="isRestockColumnVisible('retest')"
        label="重试"
        width="110"
        align="center"
        :fixed="isRestockColumnFixed('retest')"
      >
        <template #default="{ row }">
          <el-tooltip
            :content="
              restockRetestBlockedReason(row) ||
                '立即清空本次测试结果'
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
                    !canResetRestock,
                }"
                :loading="Boolean(resetLoadingIds[row.id])"
                :disabled="
                  Boolean(resetLoadingIds[row.id]) ||
                    !canRestockRetest(row) ||
                    !canResetRestock
                "
                @click="resetRestockTest(row)"
              >
                重新测试
              </el-button>
            </span>
          </el-tooltip>
        </template>
      </el-table-column>
      <el-table-column
        label=""
        min-width="1"
        class-name="online-table-flex-spacer"
      />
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
