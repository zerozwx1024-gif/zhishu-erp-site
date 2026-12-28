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

import AmazonListingFilterBar from "./AmazonListingFilterBar.vue";
import OnlineFilterOptionsNotice from "./OnlineFilterOptionsNotice.vue";
import OnlineTableTools from "./OnlineTableTools.vue";
import { productFilterConfig } from "./filter-config";
import AmazonUploadStoreCell from "./AmazonUploadStoreCell.vue";
import BusinessFailureReasonCell from "./BusinessFailureReasonCell.vue";
import BusinessResultCell from "./BusinessResultCell.vue";
import { buildFacetedFilterOptions } from "./filter-facets";
import { mergeFilterState } from "./filter-state";
import { formatDateOnly } from "./online.date";
import {
  businessResultFailureReason,
  businessResultMeta,
} from "./online-business-result";
import { onlineStatusMeta } from "./online.status";
import { ONLINE_ACTIONS } from "./online.permissions";
import {
  uploadVideoAutoOpenCondition,
  uploadVideoCondition,
} from "./upload-video-condition";
import { useOnlineColumnControls } from "./online-column-controls";
import {
  restockResultFilterCode as restockResultFilterCodeValue,
  restockResultMeta,
} from "./restock-test";
import {
  applyTableColumnOrder,
  readOnlineTableColumnPreferences,
  useOnlineTableColumns,
} from "./online-table-columns";
import {
  fetchAllAmazonProductPages,
  fetchAmazonProductFilterOptions,
  resetAmazonProductUploadVideo,
  updateAmazonProductUploadVideoData,
  updateAmazonProductUploadVideoSwitch,
} from "./online.api";
import { useAuthStore } from "@/modules/auth/auth.store";

const props = defineProps({
  products: {
    type: Array,
    default: () => [],
  },
  totalRows: {
    type: Number,
    default: 0,
  },
});

const emit = defineEmits(["filterChange", "refresh"]);
const auth = useAuthStore();
const canUpdateUploadVideo = computed(() =>
  auth.hasPermission(ONLINE_ACTIONS.uploadVideoUpdate),
);
const canResetUploadVideoPermission = computed(() =>
  auth.hasPermission(ONLINE_ACTIONS.uploadVideoReset),
);
const remoteFilterRows = shallowRef(null);
const filterOptionsLoadFailed = ref(false);
const filterOptionsLoading = ref(false);
const filterState = reactive(emptyFilters());
const searchType = ref("msku");
const searchText = ref("");
const batchSearchApplied = ref("");
const switchLoading = reactive({});
const resetLoading = reactive({});
const adjustDialogVisible = ref(false);
const adjustProduct = ref(null);
const adjustSaving = ref(false);
const adjustForm = reactive({
  englishKeyword: "",
  brand: "",
});

const filterConfig = productFilterConfig([
  { key: "productType", label: "新/老品", width: "90px" },
  { key: "uploadVideo", label: "上传视频开关", width: "112px" },
  { key: "m3u8Status", label: "视频链接", width: "88px" },
  { key: "restockResult", label: "发补货结果", width: "105px" },
]);
const searchOptions = [
  { label: "MSKU", value: "msku" },
  { label: "ASIN", value: "asin" },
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
  productType: (row) => row.product_type,
  uploadVideo: (row) => row.upload_video || "关",
  m3u8Status: (row) => (text(row.m3u8_url) ? "有" : "无"),
  restockResult: (row) => restockResultLabel(row),
};
const filterOptionCache = reactive(
  Object.fromEntries(
    Object.keys(filterGetters).map((key) => [key, new Set()]),
  ),
);
const filterOptions = computed(() => {
  const rows = remoteFilterRows.value;
  if (rows === null) {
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
  return buildFacetedFilterOptions(
    rows.map((row) => ({
      importDate: row.importDate,
      ownerName: row.ownerName,
      department: row.department,
      groupName: row.groupName,
      store: row.store,
      country: row.country,
      productType: row.productType,
      uploadVideo: row.uploadVideo || "关",
      m3u8Status: row.m3u8Status || "无",
      restockResult: restockResultLabel({
        restock_test_result: row.restockTestResult,
      }),
    })),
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

function emptyFilters() {
  return {
    importDate: "",
    ownerName: "",
    department: "",
    groupName: "",
    store: "",
    country: "",
    productType: "",
    uploadVideo: "",
    m3u8Status: "",
    restockResult: "",
  };
}

function text(value) {
  return value === null || value === undefined
    ? ""
    : String(value).trim();
}

function restockResultLabel(row) {
  return restockResultDisplayMeta(row).label;
}

function restockResultFilterCode(label) {
  return restockResultFilterCodeValue(label);
}

function restockResultDisplayMeta(row) {
  const meta = restockResultMeta(row.restock_test_result);
  return meta.hasValue ? meta : { ...meta, label: "未测试" };
}

function uploadVideoRecordMeta(row) {
  return businessResultMeta(row, "uploadVideo");
}

function imageScrapeLabel(value) {
  const status = text(value).toLowerCase();
  return (
    {
      idle: "未抓取",
      pending: "待抓取",
      running: "抓取中",
      success: "成功",
      partial: "部分成功",
      failed: "失败",
    }[status] || status || "未抓取"
  );
}

const videoAutoOpenConditionCache = computed(() => {
  const cache = new Map();
  for (const row of props.products) {
    cache.set(row.id, uploadVideoAutoOpenCondition(row));
  }
  return cache;
});

function resolvedVideoAutoOpenCondition(row) {
  return (
    videoAutoOpenConditionCache.value.get(row.id) ||
    uploadVideoAutoOpenCondition(row)
  );
}

const videoConditionCache = computed(() => {
  const cache = new Map();
  for (const row of props.products) {
    cache.set(row.id, uploadVideoCondition(row));
  }
  return cache;
});

function resolvedVideoCondition(row) {
  return (
    videoConditionCache.value.get(row.id) ||
    uploadVideoCondition(row)
  );
}

function originalLinkOf(row) {
  const asin = text(row.original_asin);
  if (!asin) return "";
  const country = text(row.original_country);
  const domain =
    country === "沙特"
      ? "amazon.sa"
      : country === "阿联酋"
        ? "amazon.ae"
        : country === "美国"
          ? "amazon.com"
          : "";
  return domain ? `https://www.${domain}/dp/${asin}` : asin;
}

async function beforeUploadVideoChange(row) {
  if (row.upload_video === "开") return true;
  const check = resolvedVideoAutoOpenCondition(row);
  if (!check.allowed) {
    ElMessage.warning(`当前数据不可上传视频：${check.reason}`);
    return false;
  }
  return true;
}

async function changeUploadVideo(row, value) {
  if (!canUpdateUploadVideo.value) return;
  const previous = row.upload_video || "关";
  const next = value ? "开" : "关";
  if (previous === next || switchLoading[row.id]) return;
  switchLoading[row.id] = true;
  row.upload_video = next;
  try {
    await updateAmazonProductUploadVideoSwitch(row.id, next);
    ElMessage.success(
      next === "开" ? "已开启上传视频" : "已关闭上传视频",
    );
    emit("refresh");
  } catch (error) {
    row.upload_video = previous;
    ElMessage.error(
      error?.response?.data?.detail || "修改上传视频开关失败",
    );
  } finally {
    delete switchLoading[row.id];
  }
}

function openUploadVideoAdjust(row) {
  if (!canUpdateUploadVideo.value) return;
  adjustProduct.value = row;
  adjustForm.englishKeyword = text(row.english_keyword);
  adjustForm.brand = text(row.brand);
  adjustDialogVisible.value = true;
}

async function saveUploadVideoAdjust() {
  if (!canUpdateUploadVideo.value) return;
  const row = adjustProduct.value;
  if (!row || adjustSaving.value) return;
  const englishKeyword = text(adjustForm.englishKeyword);
  const brand = text(adjustForm.brand);
  if (!englishKeyword) {
    ElMessage.warning("英文核心关键词不能为空");
    return;
  }
  if (!brand) {
    ElMessage.warning("品牌不能为空");
    return;
  }

  adjustSaving.value = true;
  try {
    const payload = {
      english_keyword: englishKeyword,
      brand,
    };
    await updateAmazonProductUploadVideoData(row.id, payload);
    row.english_keyword = englishKeyword;
    row.brand = brand;
    adjustDialogVisible.value = false;
    ElMessage.success("上传视频数据已保存");
    emit("refresh");
  } catch (error) {
    ElMessage.error(
      error?.response?.data?.detail ||
        error?.message ||
        "保存上传视频数据失败",
    );
  } finally {
    adjustSaving.value = false;
  }
}

function canResetUploadVideo(row) {
  return (
    canResetUploadVideoPermission.value &&
    uploadVideoRecordMeta(row).label !== "未上传"
  );
}

function resetUploadVideoBlockedReason(row) {
  if (!canResetUploadVideoPermission.value) {
    return "当前账号没有重新上传视频的权限";
  }
  if (uploadVideoRecordMeta(row).label === "未上传") {
    return "当前商品尚未上传视频，无需重新上传";
  }
  return "立即清空本次上传视频结果，重新进入待上传状态";
}

async function resetUploadVideo(row) {
  if (!canResetUploadVideo(row) || resetLoading[row.id]) return;
  resetLoading[row.id] = true;
  try {
    await resetAmazonProductUploadVideo(row.id);
    ElMessage.success("上传视频结果已清空，等待 RPA 重新上传");
    emit("refresh");
  } catch (error) {
    ElMessage.error(
      error?.response?.data?.detail || "重置上传视频记录失败",
    );
  } finally {
    delete resetLoading[row.id];
  }
}

function replaceFilterState(next) {
  mergeFilterState(filterState, next, emptyFilters());
}

function resetFilters() {
  Object.assign(filterState, emptyFilters());
  searchType.value = effectiveSearchOptions.value[0]?.value || "";
  searchText.value = "";
  batchSearchApplied.value = "";
}

function handleSearchInput(value) {
  if (value) batchSearchApplied.value = "";
}

const uploadVideoGroupRanks = {
  "基础数据": 0,
  "流程开关": 2,
  "运行反馈": 3,
};

const uploadVideoBaseKeys = new Set([
  "id",
  "date_time",
  "msku",
  "owner_name",
  "department",
  "group_name",
  "store",
  "country",
  "english_keyword",
  "brand",
  "product_type",
  "asin",
]);

const uploadVideoSourceKeys = new Set([
  "original_link",
  "image_scrape",
  "video_link",
]);

function uploadVideoColumnGroups(column) {
  const key = String(column.key || "");
  if (uploadVideoBaseKeys.has(key)) return ["基础数据"];
  if (uploadVideoSourceKeys.has(key)) {
    return ["运行反馈"];
  }
  if (key === "upload_switch") return ["流程开关"];
  return ["运行反馈"];
}

const uploadVideoColumnOptions = [
  { key: "id", label: "ID" },
  { key: "date_time", label: "导入日期" },
  { key: "msku", label: "MSKU" },
  { key: "owner_name", label: "归属人" },
  { key: "department", label: "部门" },
  { key: "group_name", label: "组名" },
  { key: "store", label: "店铺" },
  { key: "country", label: "国家" },
  { key: "english_keyword", label: "英文核心关键词" },
  { key: "brand", label: "品牌" },
  { key: "product_type", label: "新/老品" },
  { key: "asin", label: "ASIN" },
  { key: "original_link", label: "原链接网址" },
  { key: "image_scrape", label: "原链接抓取" },
  { key: "video_link", label: "视频链接" },
  { key: "restock_result", label: "发补货结果" },
  { key: "condition", label: "自动开启条件" },
  { key: "upload_switch", label: "上传视频开关" },
  { key: "data_adjust", label: "数据调整" },
  { key: "upload_condition", label: "上传视频条件" },
  { key: "upload_result", label: "上传视频结果" },
  { key: "failure_reason", label: "失败原因" },
  { key: "reupload", label: "重试" },
].map((column) => {
  const groups = uploadVideoColumnGroups(column);
  return {
    ...column,
    groups,
    groupRanks: Object.fromEntries(
      groups.map((group) => [group, uploadVideoGroupRanks[group]]),
    ),
  };
});

const uploadVideoColumnWidthDefaults = {
  id: 45,
  date_time: 85,
  msku: 150,
  owner_name: 70,
  department: 80,
  group_name: 70,
  store: 90,
  country: 70,
  english_keyword: 120,
  brand: 70,
  product_type: 70,
  asin: 90,
  original_link: 140,
  image_scrape: 90,
  video_link: 140,
  restock_result: 90,
  condition: 270,
  upload_switch: 100,
  data_adjust: 70,
  upload_condition: 270,
  upload_result: 180,
  failure_reason: 200,
  reupload: 90,
};

const {
  hiddenKeys: uploadVideoHiddenColumns,
  exportHiddenKeys: uploadVideoExportHiddenColumns,
  pinnedKeys: uploadVideoPinnedColumns,
  rightPinnedKeys: uploadVideoRightPinnedColumns,
  columnOrder: uploadVideoColumnOrder,
  columnWidths: uploadVideoColumnWidths,
  defaultPinnedKeys: uploadVideoDefaultPinnedColumns,
  defaultRightPinnedKeys: uploadVideoDefaultRightPinnedColumns,
  defaultColumnOrder: uploadVideoDefaultColumnOrder,
  isVisible: isUploadVideoColumnVisible,
  fixedPosition: isUploadVideoColumnFixed,
  setColumnOrder: setUploadVideoColumnOrder,
} = useOnlineTableColumns("upload-video", uploadVideoColumnOptions, {
  defaultPinnedKeys: ["id", "date_time", "msku", "owner_name"],
  defaultColumnWidths: uploadVideoColumnWidthDefaults,
});
const {
  columnControls,
  columnControlColumns,
  defaultColumnControls,
  effectiveFilterConfig,
  effectiveSearchOptions,
  columnFilterOptions,
  columnFilterQuery,
  setColumnControls,
} = useOnlineColumnControls({
  tableKey: "upload-video",
  columns: uploadVideoColumnOptions,
  columnOrder: uploadVideoColumnOrder,
  filterConfig,
  searchOptions,
  rows: () => props.products,
  getValue: (row, key) =>
    uploadVideoExportValue(row, { key }),
  knownFilterOptions: () => filterOptions.value,
  filterState,
  searchType,
  searchText,
  batchSearchApplied,
});
const storedUploadVideoPreferences =
  readOnlineTableColumnPreferences("upload-video");
if (
  Array.isArray(storedUploadVideoPreferences.columnOrder) &&
  !storedUploadVideoPreferences.columnOrder.includes("failure_reason")
) {
  const migratedOrder = uploadVideoColumnOrder.value.filter(
    (key) => key !== "failure_reason",
  );
  const resultIndex = migratedOrder.indexOf("upload_result");
  migratedOrder.splice(
    resultIndex >= 0 ? resultIndex + 1 : migratedOrder.length,
    0,
    "failure_reason",
  );
  setUploadVideoColumnOrder(migratedOrder);
}
if (
  Array.isArray(storedUploadVideoPreferences.columnOrder) &&
  (!storedUploadVideoPreferences.columnOrder.includes("data_adjust") ||
    !storedUploadVideoPreferences.columnOrder.includes("upload_condition"))
) {
  const migratedOrder = uploadVideoColumnOrder.value.filter(
    (key) => !["data_adjust", "upload_condition"].includes(key),
  );
  const switchIndex = migratedOrder.indexOf("upload_switch");
  migratedOrder.splice(
    switchIndex >= 0 ? switchIndex + 1 : migratedOrder.length,
    0,
    "data_adjust",
    "upload_condition",
  );
  setUploadVideoColumnOrder(migratedOrder);
}

const tableRef = ref(null);
watch(
  [
    uploadVideoColumnOrder,
    uploadVideoHiddenColumns,
    uploadVideoPinnedColumns,
    uploadVideoRightPinnedColumns,
    uploadVideoColumnWidths,
    () => props.products,
  ],
  () => {
    void applyTableColumnOrder(
      tableRef,
      uploadVideoColumnOptions,
      uploadVideoColumnOrder.value,
      uploadVideoColumnWidths.value,
    );
  },
  { deep: true },
);

function uploadVideoExportValue(row, column) {
  const condition = resolvedVideoCondition(row);
  const autoCondition = resolvedVideoAutoOpenCondition(row);
  return {
    date_time: formatDateOnly(row.date_time),
    asin: row.restock_test_asin,
    original_link: originalLinkOf(row),
    image_scrape: imageScrapeLabel(row.image_scrape_status),
    video_link: row.m3u8_url,
    restock_result: restockResultLabel(row),
    condition: autoCondition.allowed
      ? "已满足"
      : autoCondition.reason,
    upload_switch: row.upload_video,
    data_adjust: "",
    upload_condition:
      row.upload_video !== "开"
        ? "开关未开启"
        : condition.allowed
          ? "可以上传"
          : `不可以上传：${condition.reason}`,
    upload_result: uploadVideoRecordMeta(row).label,
    failure_reason: businessResultFailureReason(row, "uploadVideo"),
  }[column.key] ?? row[column.key];
}

function loadExportRows(onProgress) {
  return fetchAllAmazonProductPages({
    filters: buildFilterQuery(),
    view: "upload-video",
    onProgress,
  });
}

watch(
  () => props.products,
  (rows) => {
    for (const row of rows) {
      for (const [key, getter] of Object.entries(filterGetters)) {
        const value = text(getter(row));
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
    product_type: filterState.productType || undefined,
    upload_video: filterState.uploadVideo || undefined,
    m3u8_status: filterState.m3u8Status || undefined,
    restock_test_result:
      restockResultFilterCode(filterState.restockResult) || undefined,
    search_field: searchType.value,
    search: searchText.value.trim() || undefined,
    batch_search: batchSearchApplied.value.trim() || undefined,
  };
}

watch(filterSignature, () => {
  emit("filterChange", buildFilterQuery());
});

async function loadFilterRows() {
  if (filterOptionsLoading.value) return;
  filterOptionsLoading.value = true;
  try {
    remoteFilterRows.value = await fetchAmazonProductFilterOptions();
    filterOptionsLoadFailed.value = false;
  } catch {
    remoteFilterRows.value = [];
    filterOptionsLoadFailed.value = true;
  } finally {
    filterOptionsLoading.value = false;
  }
}

onMounted(loadFilterRows);

</script>

<template>
  <div class="upload-video-sheet">
    <AmazonListingFilterBar
      :filters="filterState"
      :filter-config="effectiveFilterConfig"
      :options="columnFilterOptions"
      :search-options="effectiveSearchOptions"
      :search-type="searchType"
      :search-text="searchText"
      :batch-search-applied="batchSearchApplied"
      @update:search-type="searchType = $event"
      @update:search-text="searchText = $event"
      @update:batch-search-applied="batchSearchApplied = $event"
      @update:filters="replaceFilterState"
      @search-input="handleSearchInput"
      @reset="resetFilters"
    >
      <template #filter-options-error>
        <OnlineFilterOptionsNotice
          v-if="filterOptionsLoadFailed"
          :loading="filterOptionsLoading"
          @retry="loadFilterRows"
        />
      </template>
      <template #actions>
        <OnlineTableTools
          v-model:hidden-keys="uploadVideoHiddenColumns"
          v-model:export-hidden-keys="uploadVideoExportHiddenColumns"
          v-model:pinned-keys="uploadVideoPinnedColumns"
          v-model:right-pinned-keys="uploadVideoRightPinnedColumns"
          v-model:column-order="uploadVideoColumnOrder"
          v-model:column-widths="uploadVideoColumnWidths"
          :column-controls="columnControls"
          :column-control-columns="columnControlColumns"
          :default-column-controls="defaultColumnControls"
          :default-pinned-keys="uploadVideoDefaultPinnedColumns"
          :default-right-pinned-keys="
            uploadVideoDefaultRightPinnedColumns
          "
          :default-column-order="uploadVideoDefaultColumnOrder"
          :default-column-widths="uploadVideoColumnWidthDefaults"
          :columns="uploadVideoColumnOptions"
          :rows="products"
          :total-rows="totalRows"
          :get-value="uploadVideoExportValue"
          :load-rows="loadExportRows"
          template-key="upload-video"
          file-name="上传视频"
          sheet-name="上传视频"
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
      class="upload-video-table online-data-table"
      empty-text="暂无上传视频数据"
    >
      <el-table-column
        v-if="isUploadVideoColumnVisible('id')"
        label="ID"
        width="72"
        align="center"
        :fixed="isUploadVideoColumnFixed('id')"
      >
        <template #default="{ row }">
          {{ row.id }}
        </template>
      </el-table-column>
      <el-table-column
        v-if="isUploadVideoColumnVisible('date_time')"
        label="导入日期"
        width="110"
        :fixed="isUploadVideoColumnFixed('date_time')"
      >
        <template #default="{ row }">
          {{ formatDateOnly(row.date_time) || "-" }}
        </template>
      </el-table-column>
      <el-table-column
        v-if="isUploadVideoColumnVisible('msku')"
        label="MSKU"
        width="220"
        :fixed="isUploadVideoColumnFixed('msku')"
      >
        <template #default="{ row }">
          <AmazonUploadStoreCell :text="row.msku" :width="360" />
        </template>
      </el-table-column>
      <el-table-column
        v-if="isUploadVideoColumnVisible('owner_name')"
        label="归属人"
        width="110"
        :fixed="isUploadVideoColumnFixed('owner_name')"
      >
        <template #default="{ row }">
          <AmazonUploadStoreCell :text="row.owner_name" :width="220" />
        </template>
      </el-table-column>
      <el-table-column
        v-if="isUploadVideoColumnVisible('department')"
        label="部门"
        width="130"
        :fixed="isUploadVideoColumnFixed('department')"
      >
        <template #default="{ row }">
          <AmazonUploadStoreCell :text="row.department" :width="220" />
        </template>
      </el-table-column>
      <el-table-column
        v-if="isUploadVideoColumnVisible('group_name')"
        label="组名"
        width="80"
        align="center"
        :fixed="isUploadVideoColumnFixed('group_name')"
      >
        <template #default="{ row }">
          {{ row.group_name || "-" }}
        </template>
      </el-table-column>
      <el-table-column
        v-if="isUploadVideoColumnVisible('store')"
        label="店铺"
        width="140"
        :fixed="isUploadVideoColumnFixed('store')"
      >
        <template #default="{ row }">
          <AmazonUploadStoreCell :text="row.store" :width="300" />
        </template>
      </el-table-column>
      <el-table-column
        v-if="isUploadVideoColumnVisible('country')"
        label="国家"
        width="90"
        :fixed="isUploadVideoColumnFixed('country')"
      >
        <template #default="{ row }">
          <AmazonUploadStoreCell :text="row.country" :width="180" />
        </template>
      </el-table-column>
      <el-table-column
        v-if="isUploadVideoColumnVisible('english_keyword')"
        label="英文核心关键词"
        width="220"
        :fixed="isUploadVideoColumnFixed('english_keyword')"
      >
        <template #default="{ row }">
          <AmazonUploadStoreCell
            :text="row.english_keyword"
            :width="420"
          />
        </template>
      </el-table-column>
      <el-table-column
        v-if="isUploadVideoColumnVisible('brand')"
        label="品牌"
        width="130"
        :fixed="isUploadVideoColumnFixed('brand')"
      >
        <template #default="{ row }">
          <AmazonUploadStoreCell :text="row.brand" :width="260" />
        </template>
      </el-table-column>
      <el-table-column
        v-if="isUploadVideoColumnVisible('product_type')"
        label="新/老品"
        width="90"
        :fixed="isUploadVideoColumnFixed('product_type')"
      >
        <template #default="{ row }">
          {{ row.product_type || "-" }}
        </template>
      </el-table-column>
      <el-table-column
        v-if="isUploadVideoColumnVisible('asin')"
        label="ASIN"
        width="130"
        :fixed="isUploadVideoColumnFixed('asin')"
      >
        <template #default="{ row }">
          <AmazonUploadStoreCell
            :text="row.restock_test_asin"
            :width="260"
            mono
          />
        </template>
      </el-table-column>
      <el-table-column
        v-if="isUploadVideoColumnVisible('original_link')"
        label="原链接网址"
        width="360"
        :fixed="isUploadVideoColumnFixed('original_link')"
      >
        <template #default="{ row }">
          <AmazonUploadStoreCell
            :text="originalLinkOf(row)"
            :href="originalLinkOf(row)"
            :width="420"
            mono
          />
        </template>
      </el-table-column>
      <el-table-column
        v-if="isUploadVideoColumnVisible('image_scrape')"
        label="原链接抓取"
        width="130"
        :fixed="isUploadVideoColumnFixed('image_scrape')"
      >
        <template #default="{ row }">
          <el-tag
            :type="onlineStatusMeta(row.image_scrape_status).type"
            effect="plain"
          >
            {{ imageScrapeLabel(row.image_scrape_status) }}
          </el-tag>
        </template>
      </el-table-column>
      <el-table-column
        v-if="isUploadVideoColumnVisible('video_link')"
        label="视频链接"
        width="320"
        :fixed="isUploadVideoColumnFixed('video_link')"
      >
        <template #default="{ row }">
          <AmazonUploadStoreCell
            :text="row.m3u8_url"
            :href="row.m3u8_url"
            :width="620"
            mono
          />
        </template>
      </el-table-column>
      <el-table-column
        v-if="isUploadVideoColumnVisible('restock_result')"
        label="发补货结果"
        width="130"
        :fixed="isUploadVideoColumnFixed('restock_result')"
      >
        <template #default="{ row }">
          <el-tag
            :type="restockResultDisplayMeta(row).type"
            effect="plain"
          >
            {{ restockResultDisplayMeta(row).label }}
          </el-tag>
        </template>
      </el-table-column>
      <el-table-column
        v-if="isUploadVideoColumnVisible('condition')"
        label="自动开启条件"
        width="270"
        :fixed="isUploadVideoColumnFixed('condition')"
      >
        <template #default="{ row }">
          <div class="upload-video-condition">
            <el-tag
              :type="
                resolvedVideoAutoOpenCondition(row).allowed
                  ? 'success'
                  : resolvedVideoAutoOpenCondition(row).permanent
                    ? 'warning'
                    : 'info'
              "
              effect="plain"
            >
              {{
                resolvedVideoAutoOpenCondition(row).allowed
                  ? "已满足"
                  : resolvedVideoAutoOpenCondition(row).permanent
                    ? "无法开启"
                    : "未满足"
              }}
            </el-tag>
            <AmazonUploadStoreCell
              v-if="!resolvedVideoAutoOpenCondition(row).allowed"
              class="upload-video-condition-reason"
              :text="resolvedVideoAutoOpenCondition(row).reason"
              :width="520"
            />
          </div>
        </template>
      </el-table-column>
      <el-table-column
        v-if="isUploadVideoColumnVisible('upload_switch')"
        label="上传视频开关"
        width="140"
        align="center"
        :fixed="isUploadVideoColumnFixed('upload_switch')"
      >
        <template #default="{ row }">
          <el-switch
            :model-value="row.upload_video === '开'"
            :loading="Boolean(switchLoading[row.id])"
            :disabled="
              Boolean(switchLoading[row.id]) ||
                !canUpdateUploadVideo ||
                (row.upload_video !== '开' &&
                  !resolvedVideoAutoOpenCondition(row).allowed)
            "
            :before-change="() => beforeUploadVideoChange(row)"
            size="small"
            style="--el-switch-on-color: #3f9c5a"
            @change="(value) => changeUploadVideo(row, value)"
          />
        </template>
      </el-table-column>
      <el-table-column
        v-if="canUpdateUploadVideo && isUploadVideoColumnVisible('data_adjust')"
        label="数据调整"
        width="70"
        align="center"
        :fixed="isUploadVideoColumnFixed('data_adjust')"
      >
        <template #default="{ row }">
          <el-button
            link
            type="primary"
            size="small"
            @click="openUploadVideoAdjust(row)"
          >
            调整
          </el-button>
        </template>
      </el-table-column>
      <el-table-column
        v-if="isUploadVideoColumnVisible('upload_condition')"
        label="上传视频条件"
        width="270"
        :fixed="isUploadVideoColumnFixed('upload_condition')"
      >
        <template #default="{ row }">
          <div class="upload-video-condition">
            <el-tag
              :type="
                resolvedVideoCondition(row).allowed
                  ? 'success'
                  : resolvedVideoCondition(row).permanent
                    ? 'warning'
                    : 'info'
              "
              effect="plain"
            >
              {{
                row.upload_video === "开"
                  ? resolvedVideoCondition(row).allowed
                    ? "可以上传"
                    : "不可以上传"
                  : "开关未开启"
              }}
            </el-tag>
            <AmazonUploadStoreCell
              v-if="row.upload_video === '开' && !resolvedVideoCondition(row).allowed"
              class="upload-video-condition-reason"
              :text="resolvedVideoCondition(row).reason"
              :width="520"
            />
          </div>
        </template>
      </el-table-column>
      <el-table-column
        v-if="isUploadVideoColumnVisible('upload_result')"
        label="上传视频结果"
        width="200"
        :fixed="isUploadVideoColumnFixed('upload_result')"
      >
        <template #default="{ row }">
          <BusinessResultCell :row="row" kind="uploadVideo" />
        </template>
      </el-table-column>
      <el-table-column
        v-if="isUploadVideoColumnVisible('failure_reason')"
        label="失败原因"
        width="300"
        :fixed="isUploadVideoColumnFixed('failure_reason')"
      >
        <template #default="{ row }">
          <BusinessFailureReasonCell :row="row" kind="uploadVideo" />
        </template>
      </el-table-column>
      <el-table-column
        v-if="isUploadVideoColumnVisible('reupload')"
        label="重试"
        width="110"
        align="center"
        :fixed="isUploadVideoColumnFixed('reupload')"
      >
        <template #default="{ row }">
          <el-tooltip
            :content="resetUploadVideoBlockedReason(row)"
            placement="top"
          >
            <span>
              <el-button
                link
                :type="canResetUploadVideo(row) ? 'warning' : 'info'"
                :loading="Boolean(resetLoading[row.id])"
                :disabled="
                  Boolean(resetLoading[row.id]) ||
                    !canResetUploadVideo(row)
                "
                @click="resetUploadVideo(row)"
              >
                重新上传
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
    <el-dialog
      v-model="adjustDialogVisible"
      :title="`数据调整 · ${adjustProduct?.msku || ''}`"
      width="620px"
      class="upload-video-adjust-dialog"
      align-center
      :close-on-click-modal="false"
    >
      <el-form label-width="120px" class="upload-video-adjust-form">
        <el-form-item label="英文核心关键词" required>
          <el-input
            v-model="adjustForm.englishKeyword"
            type="textarea"
            :rows="3"
            maxlength="500"
            show-word-limit
          />
        </el-form-item>
        <el-form-item label="品牌" required>
          <el-input
            v-model="adjustForm.brand"
            maxlength="100"
            show-word-limit
          />
        </el-form-item>
      </el-form>
      <template #footer>
        <el-button @click="adjustDialogVisible = false">
          取消
        </el-button>
        <el-button
          type="primary"
          :loading="adjustSaving"
          @click="saveUploadVideoAdjust"
        >
          保存调整
        </el-button>
      </template>
    </el-dialog>
  </div>
</template>

<style scoped>
.upload-video-sheet {
  display: flex;
  flex: 1 1 auto;
  flex-direction: column;
  min-width: 0;
  min-height: 0;
}

.upload-video-table {
  flex: 1 1 auto;
  min-height: 360px;
}

.upload-video-condition {
  display: flex;
  min-width: 0;
  align-items: center;
  gap: 8px;
}

.upload-video-condition-reason {
  min-width: 0;
  flex: 1 1 auto;
  overflow: hidden;
}

.upload-video-adjust-form :deep(.el-form-item:last-child) {
  margin-bottom: 0;
}

.upload-video-record-cell {
  display: flex;
  min-width: 0;
  align-items: center;
  gap: 8px;
  color: #697586;
  font-size: 12px;
  white-space: nowrap;
}

.upload-video-record-time {
  font-variant-numeric: tabular-nums;
}
</style>
