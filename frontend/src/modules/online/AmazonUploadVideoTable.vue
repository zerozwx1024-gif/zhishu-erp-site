<script setup>
import { ElMessage, ElMessageBox } from "element-plus";
import {
  computed,
  onActivated,
  onBeforeUnmount,
  onDeactivated,
  onMounted,
  reactive,
  ref,
  shallowRef,
  watch,
} from "vue";

import AmazonListingFilterBar from "./AmazonListingFilterBar.vue";
import OnlineTableTools from "./OnlineTableTools.vue";
import { productFilterConfig } from "./filter-config";
import AmazonUploadStoreCell from "./AmazonUploadStoreCell.vue";
import { buildFacetedFilterOptions } from "./filter-facets";
import { mergeFilterState } from "./filter-state";
import { formatDateOnly, formatDateTimeSeconds } from "./online.date";
import { onlineStatusMeta } from "./online.status";
import { ONLINE_ACTIONS } from "./online.permissions";
import { adOpenPrerequisite } from "./ad-open";
import {
  applyTableColumnOrder,
  useOnlineTableColumns,
} from "./online-table-columns";
import {
  fetchAllAmazonProductPages,
  fetchAmazonProductFilterOptions,
  resetAmazonProductUploadVideo,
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
const filterState = reactive(emptyFilters());
const searchType = ref("msku");
const searchText = ref("");
const batchSearchApplied = ref("");
const switchLoading = reactive({});
const resetLoading = reactive({});
const componentActive = ref(true);
let refreshTimer = null;

const filterConfig = productFilterConfig([
  { key: "productType", label: "新/老品", width: "90px" },
  { key: "uploadVideo", label: "上传视频开关", width: "112px" },
  { key: "m3u8Status", label: "视频链接", width: "88px" },
  { key: "restockResult", label: "发补货结果", width: "105px" },
]);
const searchOptions = [
  { label: "MSKU", value: "msku" },
  { label: "ASIN", value: "asin" },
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
  const result = text(row.restock_test_result).replace(
    /\s+\d{4}[-/.]\d{1,2}[-/.]\d{1,2}(?:\s+\d{1,2}:\d{2}(?::\d{2})?)?$/,
    "",
  );
  const normalized = result.toLowerCase();
  if (!result || normalized === "idle") return "未测试";
  if (["success", "成功", "测试成功"].includes(normalized)) {
    return "成功";
  }
  return "失败";
}

function restockResultFilterCode(label) {
  if (label === "成功") return "success";
  if (label === "失败") return "failed";
  return "";
}

function uploadVideoRecordMeta(row) {
  const result = text(row.upload_video_result);
  const normalized = result.toLowerCase();
  if (!result || result === "未上传" || normalized === "idle") {
    return { label: "未上传", type: "info" };
  }
  if (
    ["已上传", "上传成功", "success"].includes(normalized) ||
    result.includes("成功")
  ) {
    return { label: "已上传", type: "success" };
  }
  if (normalized === "partial") {
    return { label: "部分成功", type: "warning" };
  }
  if (result.includes("失败") || normalized === "failed") {
    return {
      label: normalized === "failed" ? "上传失败" : result,
      type: "danger",
    };
  }
  return { label: result, type: "info" };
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

function videoCondition(row) {
  if (row.product_type !== "老品") {
    return {
      allowed: false,
      permanent: true,
      reason:
        row.product_type === "新品"
          ? "新品没有视频来源，无法开启开关"
          : "非老品没有视频来源，无法开启开关",
    };
  }
  if (
    (!text(row.original_asin) || !text(row.original_country)) &&
    !text(row.m3u8_url)
  ) {
    return {
      allowed: false,
      permanent: true,
      reason: "老品缺少原链接网址，无法抓取视频来源",
    };
  }
  if (
    row.image_scrape_status === "success" &&
    !text(row.m3u8_url)
  ) {
    return {
      allowed: false,
      permanent: true,
      reason: "原链接没有视频，开关无法开启",
    };
  }

  const reasons = [];
  if (!text(row.m3u8_url)) {
    reasons.push(
      {
        pending: "等待原链接抓取视频链接",
        running: "正在原链接抓取视频链接",
        failed: "原链接抓取失败，无法确认视频来源",
      }[row.image_scrape_status] || "原链接抓取尚未完成",
    );
  }
  const prerequisite = adOpenPrerequisite(row);
  if (prerequisite) {
    return {
      allowed: false,
      permanent: false,
      reason: prerequisite.detail,
    };
  }
  return {
    allowed: reasons.length === 0,
    permanent: false,
    reason: reasons.join("；"),
  };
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
  const check = videoCondition(row);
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

function canResetUploadVideo(row) {
  return (
    canResetUploadVideoPermission.value &&
    uploadVideoRecordMeta(row).label !== "未上传" &&
    videoCondition(row).allowed
  );
}

function resetUploadVideoBlockedReason(row) {
  if (!canResetUploadVideoPermission.value) {
    return "当前账号没有重新上传视频的权限";
  }
  if (uploadVideoRecordMeta(row).label === "未上传") {
    return "当前商品尚未上传视频，无需重新上传";
  }
  const check = videoCondition(row);
  if (!check.allowed) {
    return `当前数据不可上传视频：${check.reason}`;
  }
  return "清空本次上传视频记录并重新进入待上传状态";
}

async function resetUploadVideo(row) {
  if (!canResetUploadVideo(row) || resetLoading[row.id]) return;
  try {
    await ElMessageBox.confirm(
      "将清空该商品当前的上传视频结果、上传时间和文件名。确认后商品会重新进入待上传状态，是否继续？",
      "重新上传视频",
      {
        type: "warning",
        confirmButtonText: "确认重新上传",
        cancelButtonText: "取消",
      },
    );
  } catch {
    return;
  }
  resetLoading[row.id] = true;
  try {
    await resetAmazonProductUploadVideo(row.id);
    ElMessage.success("已重置为待上传视频");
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
  searchType.value = "msku";
  searchText.value = "";
  batchSearchApplied.value = "";
}

function handleSearchInput(value) {
  if (value) batchSearchApplied.value = "";
}

const uploadVideoGroupRanks = {
  "基础数据": 0,
  "原链接数据": 1,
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
    return ["原链接数据", "运行反馈"];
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
  { key: "upload_result", label: "上传结果" },
  { key: "reupload", label: "重新上传" },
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

const {
  hiddenKeys: uploadVideoHiddenColumns,
  exportHiddenKeys: uploadVideoExportHiddenColumns,
  pinnedKeys: uploadVideoPinnedColumns,
  rightPinnedKeys: uploadVideoRightPinnedColumns,
  columnOrder: uploadVideoColumnOrder,
  defaultPinnedKeys: uploadVideoDefaultPinnedColumns,
  defaultRightPinnedKeys: uploadVideoDefaultRightPinnedColumns,
  defaultColumnOrder: uploadVideoDefaultColumnOrder,
  isVisible: isUploadVideoColumnVisible,
  fixedPosition: isUploadVideoColumnFixed,
} = useOnlineTableColumns("upload-video", uploadVideoColumnOptions, {
  defaultPinnedKeys: ["id", "date_time", "msku", "owner_name"],
});

const tableRef = ref(null);
watch(
  [
    uploadVideoColumnOrder,
    uploadVideoHiddenColumns,
    uploadVideoPinnedColumns,
    uploadVideoRightPinnedColumns,
    () => props.products,
  ],
  () => {
    void applyTableColumnOrder(
      tableRef,
      uploadVideoColumnOptions,
      uploadVideoColumnOrder.value,
    );
  },
  { deep: true },
);

function uploadVideoExportValue(row, column) {
  return {
    date_time: formatDateOnly(row.date_time),
    asin: row.restock_test_asin,
    original_link: originalLinkOf(row),
    image_scrape: imageScrapeLabel(row.image_scrape_status),
    video_link: row.m3u8_url,
    restock_result: restockResultLabel(row),
    condition: videoCondition(row).allowed
      ? "已满足"
      : videoCondition(row).reason,
    upload_switch: row.upload_video,
    upload_result: uploadVideoRecordMeta(row).label,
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

watch(
  [() => props.products, componentActive],
  ([rows, isActive]) => {
    if (refreshTimer) {
      clearInterval(refreshTimer);
      refreshTimer = null;
    }
    const waiting = rows.some(
      (row) =>
        ["pending", "running"].includes(row.image_scrape_status) ||
        (row.restock_test === "开" &&
          restockResultLabel(row) === "未测试"),
    );
    if (isActive && waiting) {
      refreshTimer = setInterval(() => {
        if (document.visibilityState !== "hidden") emit("refresh");
      }, 10000);
    }
  },
  { immediate: true },
);

onActivated(() => {
  componentActive.value = true;
});

onDeactivated(() => {
  componentActive.value = false;
});

onMounted(async () => {
  try {
    remoteFilterRows.value = await fetchAmazonProductFilterOptions();
  } catch {
    remoteFilterRows.value = [];
  }
});

onBeforeUnmount(() => {
  if (refreshTimer) clearInterval(refreshTimer);
});
</script>

<template>
  <div class="upload-video-sheet">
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
    >
      <template #actions>
        <OnlineTableTools
          v-model:hidden-keys="uploadVideoHiddenColumns"
          v-model:export-hidden-keys="uploadVideoExportHiddenColumns"
          v-model:pinned-keys="uploadVideoPinnedColumns"
          v-model:right-pinned-keys="uploadVideoRightPinnedColumns"
          v-model:column-order="uploadVideoColumnOrder"
          :default-pinned-keys="uploadVideoDefaultPinnedColumns"
          :default-right-pinned-keys="
            uploadVideoDefaultRightPinnedColumns
          "
          :default-column-order="uploadVideoDefaultColumnOrder"
          :columns="uploadVideoColumnOptions"
          :rows="products"
          :total-rows="totalRows"
          :get-value="uploadVideoExportValue"
          :load-rows="loadExportRows"
          template-key="upload-video"
          file-name="上传视频"
          sheet-name="上传视频"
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
      class="upload-video-table"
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
            :type="
              restockResultLabel(row) === '成功'
                ? 'success'
                : restockResultLabel(row) === '失败'
                  ? 'danger'
                  : 'info'
            "
            effect="plain"
          >
            {{ restockResultLabel(row) }}
          </el-tag>
        </template>
      </el-table-column>
      <el-table-column
        v-if="isUploadVideoColumnVisible('condition')"
        label="自动开启条件"
        width="300"
        :fixed="isUploadVideoColumnFixed('condition')"
      >
        <template #default="{ row }">
          <div class="upload-video-condition">
            <el-tag
              :type="
                videoCondition(row).allowed
                  ? 'success'
                  : videoCondition(row).permanent
                    ? 'warning'
                    : 'info'
              "
              effect="plain"
            >
              {{
                videoCondition(row).allowed
                  ? "已满足"
                  : videoCondition(row).permanent
                    ? "无法开启"
                    : "未满足"
              }}
            </el-tag>
            <AmazonUploadStoreCell
              v-if="!videoCondition(row).allowed"
              class="upload-video-condition-reason"
              :text="videoCondition(row).reason"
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
                (row.upload_video !== '开' && !videoCondition(row).allowed)
            "
            :before-change="() => beforeUploadVideoChange(row)"
            size="small"
            style="--el-switch-on-color: #3f9c5a"
            @change="(value) => changeUploadVideo(row, value)"
          />
        </template>
      </el-table-column>
      <el-table-column
        v-if="isUploadVideoColumnVisible('upload_result')"
        label="上传结果"
        width="140"
        :fixed="isUploadVideoColumnFixed('upload_result')"
      >
        <template #default="{ row }">
          <div class="upload-video-record-cell">
            <el-tag
              :type="uploadVideoRecordMeta(row).type"
              effect="plain"
            >
              {{ uploadVideoRecordMeta(row).label }}
            </el-tag>
            <time
              v-if="row.upload_video_time"
              class="upload-video-record-time"
              :datetime="row.upload_video_time"
            >
              {{ formatDateTimeSeconds(row.upload_video_time) }}
            </time>
          </div>
        </template>
      </el-table-column>
      <el-table-column
        v-if="isUploadVideoColumnVisible('reupload')"
        label="重新上传"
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
