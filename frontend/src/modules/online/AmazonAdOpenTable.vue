<script setup>
import { ElMessage, ElMessageBox } from "element-plus";
import {
  computed,
  onMounted,
  reactive,
  ref,
  shallowRef,
  watch,
} from "vue";

import AmazonListingFilterBar from "./AmazonListingFilterBar.vue";
import AmazonUploadStoreCell from "./AmazonUploadStoreCell.vue";
import {
  AD_OPEN_CAMPAIGNS,
  adCampaignId,
  adOpenCanReset,
  adOpenCampaignNames,
  adOpenFeedbackMeta,
  adOpenFeedbackTime,
  adOpenResetBlockedReason,
  buildAdConfigLookup,
  buildAdOpenCondition,
  adStoreId,
  resolveAdOpenAsin,
} from "./ad-open";
import { buildFacetedFilterOptions } from "./filter-facets";
import { mergeFilterState } from "./filter-state";
import { useAuthStore } from "@/modules/auth/auth.store";
import { formatDateOnly, formatDateTimeSeconds } from "./online.date";
import {
  fetchAmazonProductFilterOptions,
  resetAmazonProductAdOpenFeedback,
  updateAmazonProductAdOpenSwitch,
} from "./online.api";

const props = defineProps({
  products: {
    type: Array,
    default: () => [],
  },
  adConfigs: {
    type: Array,
    default: () => [],
  },
});

const emit = defineEmits(["filterChange", "refresh"]);
const auth = useAuthStore();
const canManageOnline = computed(() => auth.hasPermission("online.update"));
const remoteFilterRows = shallowRef(null);
const filterState = reactive(emptyFilters());
const searchType = ref("asin");
const searchText = ref("");
const batchSearchApplied = ref("");
const switchLoading = reactive({});
const resetLoading = reactive({});

const filterConfig = [
  { key: "importDate", label: "导入日期", width: "110px" },
  { key: "ownerName", label: "归属人", width: "90px" },
  { key: "store", label: "店铺", width: "110px" },
  { key: "country", label: "国家", width: "82px" },
];
const searchOptions = [
  { label: "ASIN", value: "asin" },
];
const filterGetters = {
  importDate: (row) => formatDateOnly(row.date_time),
  ownerName: (row) => row.owner_name,
  store: (row) => row.store,
  country: (row) => row.country,
};
const filterOptionCache = reactive(
  Object.fromEntries(
    Object.keys(filterGetters).map((key) => [key, new Set()]),
  ),
);
const adConfigLookup = computed(() =>
  buildAdConfigLookup(props.adConfigs),
);
const adColumns = AD_OPEN_CAMPAIGNS.flatMap((campaign) => {
  const disabledSuffix = campaign.disabled ? "-禁用" : "";
  const columns = [
    {
      key: `${campaign.key}-campaign`,
      campaign,
      kind: "campaign",
      label: `${campaign.label}-广告活动${disabledSuffix}`,
    },
  ];
  if (campaign.hasCampaignId) {
    columns.push({
      key: `${campaign.key}-campaign-id`,
      campaign,
      kind: "campaignId",
      label: `${campaign.label}-广告活动ID${disabledSuffix}`,
    });
  }
  columns.push(
    {
      key: `${campaign.key}-group`,
      campaign,
      kind: "group",
      label: `${campaign.label}-广告组${disabledSuffix}`,
    },
    {
      key: `${campaign.key}-switch`,
      campaign,
      kind: "switch",
      label: `${campaign.label}-开关${disabledSuffix}`,
    },
    {
      key: `${campaign.key}-condition`,
      campaign,
      kind: "condition",
      label: `${campaign.label}-创建条件${disabledSuffix}`,
    },
    {
      key: `${campaign.key}-record`,
      campaign,
      kind: "record",
      label: `${campaign.label}-创建记录${disabledSuffix}`,
    },
    {
      key: `${campaign.key}-reset`,
      campaign,
      kind: "reset",
      label: `${campaign.label}-重新创建${disabledSuffix}`,
    },
  );
  if (campaign.key === "sbVideo") {
    return [
      { key: "keywords", kind: "keywords", label: "前五关键词-禁用" },
      { key: "brand", kind: "brand", label: "品牌-禁用" },
      ...columns,
    ];
  }
  return columns;
});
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
  return buildFacetedFilterOptions(
    remoteRows.map((row) => ({
      importDate: row.importDate,
      ownerName: row.ownerName,
      store: row.store,
      country: row.country,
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
    country: filterState.country || undefined,
    search_field: searchType.value,
    search: searchText.value.trim() || undefined,
    batch_search: batchSearchApplied.value.trim() || undefined,
  });
});

onMounted(async () => {
  try {
    remoteFilterRows.value = await fetchAmazonProductFilterOptions();
  } catch {
    remoteFilterRows.value = [];
  }
});

function emptyFilters() {
  return {
    importDate: "",
    ownerName: "",
    store: "",
    country: "",
  };
}

function campaignIdFor(row, campaign) {
  if (!campaign.hasCampaignId) return "";
  return adCampaignId(
    adConfigLookup.value,
    row.store,
    campaign.campaignType,
  );
}

function campaignNames(row, campaign) {
  return adOpenCampaignNames(row, campaign);
}

function headerClassFor(item) {
  return item.campaign
    ? `ad-open-header-${item.campaign.key}`
    : "ad-open-header-sbVideo";
}

function headerFieldFor(item) {
  if (item.kind === "keywords" || item.kind === "brand") {
    return item.label;
  }
  const field = {
    campaign: "广告活动",
    campaignId: "广告活动ID",
    group: "广告组",
    switch: "开关",
    condition: "创建条件",
    record: "创建记录",
    reset: "重新创建",
  }[item.kind];
  return `${field}${item.campaign?.disabled ? "-禁用" : ""}`;
}

function storeIdFor(row) {
  return adStoreId(props.adConfigs, row.store);
}

function createdCondition(row, campaign) {
  return buildAdOpenCondition(
    row,
    campaign,
    campaignIdFor(row, campaign),
  );
}

function feedbackRecord(row, campaign) {
  return adOpenFeedbackMeta(row, campaign);
}

function feedbackTime(row, campaign) {
  return adOpenFeedbackTime(row, campaign);
}

function canReset(row, campaign) {
  return (
    !campaign.disabled &&
    adOpenCanReset(row, campaign) &&
    canManageOnline.value
  );
}

function resetBlockedReason(row, campaign) {
  if (!canManageOnline.value) return "当前账号没有修改开广告记录的权限";
  return (
    adOpenResetBlockedReason(row, campaign) ||
    "清空本次创建结果，由 RPA 重新创建"
  );
}

async function changeAdOpenSwitch(row, campaign, enabled) {
  if (campaign.disabled) return;
  const previous = row[campaign.switchField] || "";
  const next = enabled ? "开" : "关";
  const key = `${row.id}:${campaign.key}`;
  if (previous === next || switchLoading[key]) return;
  row[campaign.switchField] = next;
  switchLoading[key] = true;
  try {
    await updateAmazonProductAdOpenSwitch(
      row.id,
      campaign.campaignType,
      next,
    );
    ElMessage.success(
      `${campaign.label}已${next === "开" ? "开启" : "关闭"}`,
    );
    emit("refresh");
  } catch (error) {
    row[campaign.switchField] = previous;
    ElMessage.error(
      error?.response?.data?.detail || "修改开广告开关失败",
    );
  } finally {
    delete switchLoading[key];
  }
}

async function resetAdOpen(row, campaign) {
  if (!canReset(row, campaign)) return;
  try {
    await ElMessageBox.confirm(
      `将清空“${campaign.label}”本次创建结果，由 RPA 重新创建，是否继续？`,
      "重新创建广告",
      {
        type: "warning",
        confirmButtonText: "确认重新创建",
        cancelButtonText: "取消",
      },
    );
  } catch {
    return;
  }
  const key = `${row.id}:${campaign.key}`;
  resetLoading[key] = true;
  try {
    await resetAmazonProductAdOpenFeedback(
      row.id,
      campaign.campaignType,
    );
    row[campaign.feedbackField] = "";
    row[campaign.feedbackTimeField] = "";
    ElMessage.success("已清空创建记录，等待 RPA 重新创建");
    emit("refresh");
  } catch (error) {
    ElMessage.error(
      error?.response?.data?.detail || "重新创建操作失败",
    );
  } finally {
    delete resetLoading[key];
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
  searchType.value = "asin";
  searchText.value = "";
  batchSearchApplied.value = "";
}
</script>

<template>
  <div class="ad-open-sheet">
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
      class="ad-open-table"
      empty-text="暂无开广告数据"
    >
      <el-table-column label="导入日期" fixed="left">
        <template #default="{ row }">
          <AmazonUploadStoreCell
            :text="formatDateOnly(row.date_time)"
            :width="180"
            mono
          />
        </template>
      </el-table-column>
      <el-table-column label="归属人" fixed="left">
        <template #default="{ row }">
          <AmazonUploadStoreCell :text="row.owner_name" :width="220" />
        </template>
      </el-table-column>
      <el-table-column label="ASIN" fixed="left">
        <template #default="{ row }">
          <AmazonUploadStoreCell
            :text="resolveAdOpenAsin(row)"
            :width="240"
            mono
          />
        </template>
      </el-table-column>
      <el-table-column label="店铺">
        <template #default="{ row }">
          <AmazonUploadStoreCell :text="row.store" :width="300" />
        </template>
      </el-table-column>
      <el-table-column label="店铺ID">
        <template #default="{ row }">
          <AmazonUploadStoreCell
            :text="storeIdFor(row)"
            :width="300"
            mono
          />
        </template>
      </el-table-column>
      <el-table-column label="国家">
        <template #default="{ row }">
          <AmazonUploadStoreCell :text="row.country" :width="180" />
        </template>
      </el-table-column>
      <el-table-column label="产品中文名">
        <template #default="{ row }">
          <AmazonUploadStoreCell
            :text="row.chinese_keyword"
            :width="320"
          />
        </template>
      </el-table-column>

      <el-table-column
        v-for="item in adColumns"
        :key="item.key"
        :label="item.label"
        :align="item.kind === 'switch' || item.kind === 'reset' ? 'center' : undefined"
        :label-class-name="headerClassFor(item)"
      >
        <template #header>
          <span
            class="ad-open-two-line-header upload-store-cell-text"
          >
            <span class="ad-open-header-type">
              {{ item.campaign?.label || item.label }}
            </span>
            <span
              v-if="item.campaign"
              class="ad-open-header-field"
            >
              {{ headerFieldFor(item) }}
            </span>
          </span>
        </template>
        <template #default="{ row }">
          <el-tag
            v-if="item.campaign?.disabled || ['keywords', 'brand'].includes(item.kind)"
            type="info"
            effect="plain"
          >
            禁用
          </el-tag>
          <AmazonUploadStoreCell
            v-else-if="item.kind === 'campaign'"
            :text="campaignNames(row, item.campaign).campaignName"
            :width="540"
          />
          <AmazonUploadStoreCell
            v-else-if="item.kind === 'campaignId'"
            :text="campaignIdFor(row, item.campaign)"
            :width="340"
            mono
          />
          <AmazonUploadStoreCell
            v-else-if="item.kind === 'group'"
            :text="campaignNames(row, item.campaign).adGroupName"
            :width="520"
          />
          <el-switch
            v-else-if="item.kind === 'switch'"
            :model-value="row[item.campaign.switchField] === '开'"
            :loading="
              Boolean(switchLoading[`${row.id}:${item.campaign.key}`])
            "
            :disabled="
              Boolean(switchLoading[`${row.id}:${item.campaign.key}`]) ||
                !canManageOnline
            "
            size="small"
            style="--el-switch-on-color: #3f9c5a"
            @change="
              (value) =>
                changeAdOpenSwitch(row, item.campaign, value)
            "
          />
          <span
            v-else-if="item.kind === 'condition'"
            class="table-status-cell ad-open-condition-cell"
          >
            <el-tag
              :type="createdCondition(row, item.campaign).type"
              effect="plain"
            >
              {{ createdCondition(row, item.campaign).label }}
            </el-tag>
          </span>
          <div
            v-else-if="item.kind === 'record'"
            class="ad-open-record-cell"
          >
            <span
              v-if="feedbackRecord(row, item.campaign).hasValue"
              class="ad-open-record-result upload-store-cell-text"
              :class="`is-${feedbackRecord(row, item.campaign).type}`"
            >
              {{ feedbackRecord(row, item.campaign).label }}
            </span>
            <span v-else class="ad-open-empty">-</span>
            <time
              v-if="feedbackTime(row, item.campaign)"
              class="ad-open-record-time"
              :datetime="feedbackTime(row, item.campaign)"
            >
              {{ formatDateTimeSeconds(feedbackTime(row, item.campaign)) }}
            </time>
          </div>
          <el-tooltip
            v-else-if="item.kind === 'reset'"
            :content="resetBlockedReason(row, item.campaign)"
            placement="top"
          >
            <span>
              <el-button
                link
                :type="
                  canReset(row, item.campaign) ? 'warning' : 'info'
                "
                :loading="
                  Boolean(resetLoading[`${row.id}:${item.campaign.key}`])
                "
                :disabled="!canReset(row, item.campaign)"
                @click="resetAdOpen(row, item.campaign)"
              >
                重新创建
              </el-button>
            </span>
          </el-tooltip>
        </template>
      </el-table-column>
    </el-table>
  </div>
</template>

<style scoped>
.ad-open-sheet {
  display: flex;
  flex: 1 1 auto;
  flex-direction: column;
  min-width: 0;
  min-height: 0;
}

.ad-open-table {
  flex: 1 1 auto;
  min-height: 360px;
}

.ad-open-two-line-header {
  display: flex;
  flex-direction: column;
  align-items: center;
  justify-content: center;
  width: 100%;
  height: 32px;
  overflow: hidden;
  line-height: 15px;
}

.ad-open-header-type,
.ad-open-header-field {
  display: block;
  width: 100%;
  overflow: hidden;
  text-overflow: ellipsis;
  white-space: nowrap;
}

.ad-open-header-type {
  color: inherit;
  font: inherit;
}

.ad-open-header-field {
  color: inherit;
  font: inherit;
}

.ad-open-table
  :deep(.ad-open-header-spAutoFixed .ad-open-two-line-header) {
  color: rgb(42, 78, 128);
}

.ad-open-table
  :deep(.ad-open-header-spAutoPick .ad-open-two-line-header) {
  color: rgb(138, 69, 39);
}

.ad-open-table
  :deep(.ad-open-header-spManualAsin .ad-open-two-line-header) {
  color: rgb(42, 78, 128);
}

.ad-open-table
  :deep(.ad-open-header-spManualKeyword .ad-open-two-line-header) {
  color: rgb(138, 69, 39);
}

.ad-open-table
  :deep(.ad-open-header-sbVideo .ad-open-two-line-header) {
  color: rgb(42, 78, 128);
}

.ad-open-table
  :deep(.ad-open-header-sdAsin .ad-open-two-line-header) {
  color: rgb(138, 69, 39);
}

.ad-open-table
  :deep(.ad-open-header-sdAudience .ad-open-two-line-header) {
  color: rgb(42, 78, 128);
}

.ad-open-record-cell {
  display: flex;
  flex-direction: row;
  align-items: center;
  gap: 6px;
  max-height: 24px;
  overflow: hidden;
}

.ad-open-record-result {
  flex: 1 1 auto;
  min-width: 0;
  overflow: hidden;
  text-overflow: ellipsis;
  white-space: nowrap;
}

.ad-open-record-result.is-success {
  color: #3f9c5a;
}

.ad-open-record-result.is-danger {
  color: #d9534f;
}

.ad-open-record-result.is-warning {
  color: #b88230;
}

.ad-open-record-time {
  flex: 0 0 auto;
  overflow: hidden;
  color: #8b96a7;
  font-size: 11px;
  line-height: 16px;
  text-overflow: ellipsis;
  white-space: nowrap;
}

.ad-open-empty {
  color: #b4bdc9;
}
</style>

<style>
.ad-open-cell-popper {
  max-width: calc(100vw - 32px);
}

.ad-open-cell-popover-text {
  max-height: 360px;
  overflow-y: auto;
  color: #1f2d3d;
  line-height: 1.65;
  overflow-wrap: anywhere;
  white-space: pre-wrap;
}

.ad-open-cell-popover-text.is-mono {
  font-family: Consolas, "Courier New", monospace;
  font-size: 12px;
}
</style>
