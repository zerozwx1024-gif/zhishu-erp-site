<script setup>
import {
  ArrowDown,
  CircleCheckFilled,
  CircleCloseFilled,
  Clock,
  WarningFilled,
} from "@element-plus/icons-vue";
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
import AmazonUploadStoreCell from "./AmazonUploadStoreCell.vue";
import OnlineFilterOptionsNotice from "./OnlineFilterOptionsNotice.vue";
import OnlineTableTools from "./OnlineTableTools.vue";
import { productFilterConfig } from "./filter-config";
import {
  AD_OPEN_CAMPAIGNS,
  adCampaignId,
  adOpenColumnGroupName,
  adOpenFeedbackMeta,
  adOpenFeedbackTime,
  adOpenKeywordsText,
  adStoreId,
  buildAdConfigLookup,
  buildAdOpenCondition,
  resolveAdOpenAsin,
} from "./ad-open";
import { buildFacetedFilterOptions } from "./filter-facets";
import { mergeFilterState } from "./filter-state";
import { useOnlineColumnControls } from "./online-column-controls";
import { useAuthStore } from "@/modules/auth/auth.store";
import { formatDateTime } from "@/shared/utils/date";
import { formatDateOnly } from "./online.date";
import {
  adOpenCampaignFeedbackMeta,
  businessResultMeta,
} from "./online-business-result";
import { ONLINE_ACTIONS } from "./online.permissions";
import {
  applyTableColumnOrder,
  useOnlineTableColumns,
} from "./online-table-columns";
import {
  fetchAllAmazonProductPages,
  fetchAmazonProductFilterOptions,
  resetAmazonProductAdOpenFeedback,
  updateAmazonProductAdOpenKeywords,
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
  totalRows: {
    type: Number,
    default: 0,
  },
});

const emit = defineEmits(["filterChange", "refresh"]);
const auth = useAuthStore();
const canUpdateAdOpen = computed(() =>
  auth.hasPermission(ONLINE_ACTIONS.adOpenUpdate),
);
const adAdvancedColumnsEnabled = AD_OPEN_CAMPAIGNS.some(
  (campaign) => campaign.key === "sb_video" && !campaign.disabled,
);
const canEditAdKeywords = computed(() =>
  adAdvancedColumnsEnabled &&
    auth.hasPermission(ONLINE_ACTIONS.adOpenKeywords),
);
const canResetAdOpen = computed(() =>
  auth.hasPermission(ONLINE_ACTIONS.adOpenReset),
);
const adCampaigns = AD_OPEN_CAMPAIGNS;

function adOpenCampaignColumnLabel(campaign, kind) {
  return `${campaign.label}-${kind === "switch" ? "开关" : "反馈"}`;
}

function adOpenCampaignColumnWidth(campaign, kind) {
  if (kind === "switch") return 120;
  return campaign.key === "sbVideo" ? 130 : 240;
}

function adOpenTimeText(value, format = "MM-DD HH:mm") {
  const raw = String(value || "").trim();
  if (!raw) return "";
  const formatted = formatDateTime(raw, format);
  return formatted === "-" ? raw : formatted;
}

function adOpenCampaignResultOptions(row) {
  return adCampaigns.map((campaign) => {
    const sourceMeta = adOpenCampaignFeedbackMeta(row, campaign);
    const time = adOpenFeedbackTime(row, campaign);
    if (!sourceMeta.hasValue) {
      return {
        campaign,
        label: campaign.disabled ? "禁用" : "未创建",
        reason: "",
        type: "info",
        hasValue: false,
        time,
      };
    }
    if (sourceMeta.type === "success") {
      return { ...sourceMeta, campaign, label: "创建成功", time };
    }
    if (sourceMeta.type === "danger") {
      return {
        ...sourceMeta,
        campaign,
        label: "创建失败",
        reason: sourceMeta.reason || "未提供具体原因",
        time,
      };
    }
    return { ...sourceMeta, campaign, time };
  });
}

function adOpenResultIcon(type) {
  return {
    success: CircleCheckFilled,
    danger: CircleCloseFilled,
    warning: WarningFilled,
    info: Clock,
  }[type] || null;
}

function adOpenFeedbackExportText(row) {
  const overall = adOpenBusinessMeta(row);
  const lines = adOpenCampaignResultOptions(row).map((item) => {
    const reason = item.reason ? `；失败原因：${item.reason}` : "";
    const time = item.time
      ? `；时间：${adOpenTimeText(item.time, "YYYY-MM-DD HH:mm:ss")}`
      : "";
    return `${item.campaign.label}-反馈：${item.label}${reason}${time}`;
  });
  return [overall.label, ...lines].filter(Boolean).join("\n");
}

const remoteFilterRows = shallowRef(null);
const filterOptionsLoadFailed = ref(false);
const filterOptionsLoading = ref(false);
const filterState = reactive(emptyFilters());
const searchType = ref("msku");
const searchText = ref("");
const batchSearchApplied = ref("");
const switchLoading = reactive({});
const resetLoading = reactive({});
const keywordDialogVisible = ref(false);
const keywordProduct = ref(null);
const keywordText = ref("");
const keywordSaving = ref(false);
const resetDialogVisible = ref(false);
const resetProduct = ref(null);
const resetCampaignTypes = ref([]);
const resetSaving = ref(false);

const filterConfig = productFilterConfig();
const searchOptions = [
  { label: "MSKU", value: "msku" },
  { label: "产品中文名", value: "chinese_keyword" },
  { label: "英文核心关键词", value: "english_keyword" },
  { label: "品牌", value: "brand" },
  { label: "ASIN", value: "asin" },
];
const filterGetters = {
  importDate: (row) => formatDateOnly(row.date_time),
  ownerName: (row) => row.owner_name,
  department: (row) => row.department,
  groupName: (row) => row.group_name,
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
      department: row.department,
      groupName: row.groupName,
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

function buildFilterQuery() {
  return {
    ...columnFilterQuery.value,
    import_date: filterState.importDate || undefined,
    owner_name: filterState.ownerName || undefined,
    department: filterState.department || undefined,
    group_name: filterState.groupName || undefined,
    store: filterState.store || undefined,
    country: filterState.country || undefined,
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

function emptyFilters() {
  return {
    importDate: "",
    ownerName: "",
    department: "",
    groupName: "",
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
    row.owner_name,
  );
}

const adConditionCache = computed(() => {
  const cache = new Map();
  for (const row of props.products) {
    const storeId = adStoreId(props.adConfigs, row.store);
    for (const campaign of AD_OPEN_CAMPAIGNS) {
      cache.set(
        `${row.id}:${campaign.key}`,
        buildAdOpenCondition(
          row,
          campaign,
          campaignIdFor(row, campaign),
          storeId,
        ),
      );
    }
  }
  return cache;
});

const adBusinessMetaCache = computed(() => {
  const cache = new Map();
  for (const row of props.products) {
    cache.set(row.id, businessResultMeta(row, "adOpen"));
  }
  return cache;
});

function adOpenBusinessMeta(row) {
  return (
    adBusinessMetaCache.value.get(row.id) ||
    businessResultMeta(row, "adOpen")
  );
}

function createdCondition(row, campaign) {
  return (
    adConditionCache.value.get(`${row.id}:${campaign.key}`) ||
    buildAdOpenCondition(
      row,
      campaign,
      campaignIdFor(row, campaign),
      adStoreId(props.adConfigs, row.store),
    )
  );
}

function adOpenConditionReason(row, campaign) {
  if (createdCondition(row, campaign).label !== "创建失败") return "";
  return (
    adOpenCampaignFeedbackMeta(row, campaign).reason ||
    "未提供具体原因"
  );
}

function adKeywordValues(row) {
  const raw = row?.ad_open_keywords;
  if (Array.isArray(raw)) {
    return raw.map((item) => String(item || "").trim()).filter(Boolean);
  }
  if (typeof raw === "string") {
    return raw
      .split(/\r?\n|、|，|,/)
      .map((item) => item.trim())
      .filter(Boolean);
  }
  return [];
}

function openKeywordDialog(row) {
  if (!canEditAdKeywords.value) return;
  keywordProduct.value = row;
  keywordText.value = adKeywordValues(row).join("\n");
  keywordDialogVisible.value = true;
}

async function saveListingKeywords() {
  if (!canEditAdKeywords.value) return;
  if (!keywordProduct.value || keywordSaving.value) return;
  const keywords = keywordText.value
    .split(/\r?\n|、|，|,/)
    .map((item) => item.trim())
    .filter(Boolean);
  keywordSaving.value = true;
  try {
    const response = await updateAmazonProductAdOpenKeywords(
      keywordProduct.value.id,
      keywords,
    );
    keywordProduct.value.ad_open_keywords =
      response.data?.keywords || keywords;
    keywordDialogVisible.value = false;
    ElMessage.success("广告关键词已保存");
    emit("refresh");
  } catch (error) {
    ElMessage.error(
      error.response?.data?.detail ||
        error.message ||
        "保存广告关键词失败",
    );
  } finally {
    keywordSaving.value = false;
  }
}

function canResetRow(row) {
  return (
    canResetAdOpen.value &&
    !resetLoading[row.id]
  );
}

function resetBlockedReason(row) {
  if (!canResetAdOpen.value) return "当前账号没有重新生成广告的权限";
  if (resetLoading[row.id]) return "正在清空当前行的创建结果";
  return "选择需要重新生成的广告，可立即清空对应结果";
}

async function changeAdOpenSwitch(row, campaign, enabled) {
  if (!canUpdateAdOpen.value) return;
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

const resetCampaignOptions = computed(() => {
  const row = resetProduct.value;
  if (!row) return [];
  return adCampaigns.map((campaign) => {
    const meta = adOpenFeedbackMeta(row, campaign);
    const resettable = meta.hasValue;
    let status = "未创建";
    let type = "info";
    if (campaign.disabled && !meta.hasValue) {
      status = "禁用";
      type = "info";
    } else if (meta.type === "success") {
      status = "创建成功，可重新创建";
      type = "success";
    } else if (meta.type === "warning") {
      status = "创建中，可重新创建";
      type = "warning";
    } else if (meta.hasValue) {
      status = meta.label || "创建失败";
      type = meta.type || "danger";
    }
    return { campaign, meta, resettable, status, type };
  });
});

function toggleResetCampaign(campaignType, checked) {
  const current = new Set(resetCampaignTypes.value);
  if (checked) current.add(campaignType);
  else current.delete(campaignType);
  resetCampaignTypes.value = Array.from(current);
}

function openResetDialog(row) {
  if (!canResetRow(row)) return;
  resetProduct.value = row;
  resetCampaignTypes.value = adCampaigns
    .filter((campaign) => {
      const meta = adOpenFeedbackMeta(row, campaign);
      return meta.hasValue && meta.type === "danger";
    })
    .map((campaign) => campaign.campaignType);
  resetDialogVisible.value = true;
}

async function submitAdOpenReset() {
  if (!canResetAdOpen.value) return;
  const row = resetProduct.value;
  if (!row || !resetCampaignTypes.value.length || resetSaving.value) return;
  resetLoading[row.id] = true;
  resetSaving.value = true;
  try {
    const selectedTypes = [...resetCampaignTypes.value];
    for (const campaignType of selectedTypes) {
      await resetAmazonProductAdOpenFeedback(row.id, [campaignType]);
    }
    const selected = new Set(selectedTypes);
    adCampaigns.forEach((campaign) => {
      if (!selected.has(campaign.campaignType)) return;
      row[campaign.feedbackField] = "";
      row[campaign.feedbackTimeField] = "";
    });
    resetDialogVisible.value = false;
    ElMessage.success(`已清空 ${selectedTypes.length} 项广告结果`);
    emit("refresh");
  } catch (error) {
    ElMessage.error(
      error?.response?.data?.detail || "重新生成操作失败",
    );
    // A multi-campaign reset is not atomic. Refresh from the server after a
    // partial failure so the table cannot keep showing stale pre-reset values.
    emit("refresh");
  } finally {
    delete resetLoading[row.id];
    resetSaving.value = false;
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
  searchText.value = "";
  batchSearchApplied.value = "";
}

const adOpenGroupRanks = {
  "商品基础": 0,
  "流程开关": 1,
  "创建条件": 2,
  "创建反馈": 3,
  "操作": 4,
};

function adOpenColumnGroup(column) {
  return adOpenColumnGroupName(column);
}

const adOpenColumnOptions = [
  { key: "id", label: "ID" },
  { key: "date_time", label: "导入日期" },
  { key: "msku", label: "MSKU" },
  { key: "owner_name", label: "归属人" },
  { key: "department", label: "部门" },
  { key: "group_name", label: "组名" },
  { key: "store", label: "店铺" },
  { key: "country", label: "国家" },
  { key: "asin", label: "ASIN" },
  { key: "chinese_keyword", label: "产品中文名" },
  {
    key: "brand",
    label: adAdvancedColumnsEnabled ? "品牌" : "品牌（暂禁用）",
  },
  {
    key: "keywords",
    label: adAdvancedColumnsEnabled ? "关键词" : "关键词（暂禁用）",
  },
  ...adCampaigns.flatMap((campaign) => [
    {
      key: `switch:${campaign.key}`,
      label: adOpenCampaignColumnLabel(campaign, "switch"),
    },
    {
      key: `condition:${campaign.key}`,
      label: adOpenCampaignColumnLabel(campaign, "feedback"),
    },
  ]),
  { key: "result", label: "广告创建结果" },
  { key: "reset", label: "重试" },
].map((column) => {
  const group = adOpenColumnGroup(column);
  return {
    ...column,
    groups: [group],
    groupRanks: { [group]: adOpenGroupRanks[group] },
  };
});

const adOpenColumnWidthDefaults = {
  id: 45,
  date_time: 85,
  msku: 150,
  owner_name: 70,
  department: 80,
  group_name: 70,
  store: 90,
  country: 70,
  asin: 130,
  chinese_keyword: 120,
  brand: 70,
  keywords: 100,
  ...Object.fromEntries(
    adCampaigns.flatMap((campaign) => [
      [
        `switch:${campaign.key}`,
        adOpenCampaignColumnWidth(campaign, "switch"),
      ],
      [
        `condition:${campaign.key}`,
        adOpenCampaignColumnWidth(campaign, "feedback"),
      ],
    ]),
  ),
  result: 180,
  reset: 90,
};

const adOpenDefaultColumnOrderSeed = [
  "id",
  "date_time",
  "msku",
  "owner_name",
  "department",
  "group_name",
  "store",
  "country",
  "asin",
  "chinese_keyword",
  "brand",
  "keywords",
  ...adCampaigns.map((campaign) => `switch:${campaign.key}`),
  ...adCampaigns.map((campaign) => `condition:${campaign.key}`),
  "result",
  "reset",
];

const {
  hiddenKeys: adOpenHiddenColumns,
  exportHiddenKeys: adOpenExportHiddenColumns,
  pinnedKeys: adOpenPinnedColumns,
  rightPinnedKeys: adOpenRightPinnedColumns,
  columnOrder: adOpenColumnOrder,
  columnWidths: adOpenColumnWidths,
  defaultPinnedKeys: adOpenDefaultPinnedColumns,
  defaultRightPinnedKeys: adOpenDefaultRightPinnedColumns,
  defaultColumnOrder: adOpenDefaultColumnOrder,
  isVisible: isAdOpenColumnVisible,
  fixedPosition: isAdOpenColumnFixed,
} = useOnlineTableColumns("ad-open-compact-v2", adOpenColumnOptions, {
  defaultPinnedKeys: ["id", "date_time", "msku", "owner_name"],
  defaultColumnOrder: adOpenDefaultColumnOrderSeed,
  defaultColumnWidths: adOpenColumnWidthDefaults,
  columnWidthMigrations: {
    "condition:sbVideo": { from: 240, to: 130 },
  },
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
  tableKey: "ad-open",
  columns: adOpenColumnOptions,
  columnOrder: adOpenColumnOrder,
  filterConfig,
  searchOptions,
  rows: () => props.products,
  getValue: (row, key) =>
    adOpenExportValue(row, { key }),
  knownFilterOptions: () => filterOptions.value,
  filterState,
  searchType,
  searchText,
  batchSearchApplied,
});

const tableRef = ref(null);
watch(
  [
    adOpenColumnOrder,
    adOpenHiddenColumns,
    adOpenPinnedColumns,
    adOpenRightPinnedColumns,
    adOpenColumnWidths,
    () => props.products,
  ],
  () => {
    void applyTableColumnOrder(
      tableRef,
      adOpenColumnOptions,
      adOpenColumnOrder.value,
      adOpenColumnWidths.value,
    );
  },
  { deep: true, immediate: true, flush: "post" },
);

function visibleAdCampaigns(kind) {
  return adCampaigns.filter((campaign) =>
    isAdOpenColumnVisible(`${kind}:${campaign.key}`),
  );
}

function adOpenExportValue(row, column) {
  if (column.key === "result") {
    return adOpenFeedbackExportText(row)
  }
  if (column.key.includes(":")) {
    const [kind, campaignKey] = column.key.split(":")
    const campaign = adCampaigns.find((item) => item.key === campaignKey)
    if (!campaign) return ""
    if (kind === "switch") return row[campaign.switchField]
    if (kind === "condition") {
      const condition = createdCondition(row, campaign);
      if (condition.label !== "创建失败") return condition.label;
      return `${condition.label}：${adOpenConditionReason(row, campaign)}`;
    }
  }
  return {
    date_time: formatDateOnly(row.date_time),
    asin: resolveAdOpenAsin(row),
    keywords: adOpenKeywordsText(row),
  }[column.key] ?? row[column.key];
}

function loadExportRows(onProgress) {
  return fetchAllAmazonProductPages({
    filters: buildFilterQuery(),
    view: "ad-open",
    onProgress,
  })
}
</script>

<template>
  <div class="ad-open-sheet">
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
          v-model:hidden-keys="adOpenHiddenColumns"
          v-model:export-hidden-keys="adOpenExportHiddenColumns"
          v-model:pinned-keys="adOpenPinnedColumns"
          v-model:right-pinned-keys="adOpenRightPinnedColumns"
          v-model:column-order="adOpenColumnOrder"
          v-model:column-widths="adOpenColumnWidths"
          :column-controls="columnControls"
          :column-control-columns="columnControlColumns"
          :default-column-controls="defaultColumnControls"
          :default-pinned-keys="adOpenDefaultPinnedColumns"
          :default-right-pinned-keys="adOpenDefaultRightPinnedColumns"
          :default-column-order="adOpenDefaultColumnOrder"
          :default-column-widths="adOpenColumnWidthDefaults"
          :columns="adOpenColumnOptions"
          :rows="products"
          :total-rows="totalRows"
          :get-value="adOpenExportValue"
          :load-rows="loadExportRows"
          template-key="ad-open"
          file-name="开广告"
          sheet-name="开广告"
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
      class="ad-open-table online-data-table"
      empty-text="暂无开广告数据"
    >
      <el-table-column
        v-if="isAdOpenColumnVisible('id')"
        label="ID"
        width="72"
        align="center"
        :fixed="isAdOpenColumnFixed('id')"
      >
        <template #default="{ row }">
          {{ row.id }}
        </template>
      </el-table-column>
      <el-table-column
        v-if="isAdOpenColumnVisible('date_time')"
        label="导入日期"
        width="110"
        :fixed="isAdOpenColumnFixed('date_time')"
      >
        <template #default="{ row }">
          <AmazonUploadStoreCell
            :text="formatDateOnly(row.date_time)"
            :width="180"
            mono
          />
        </template>
      </el-table-column>
      <el-table-column
        v-if="isAdOpenColumnVisible('msku')"
        label="MSKU"
        width="220"
        :fixed="isAdOpenColumnFixed('msku')"
      >
        <template #default="{ row }">
          <AmazonUploadStoreCell :text="row.msku" :width="360" />
        </template>
      </el-table-column>
      <el-table-column
        v-if="isAdOpenColumnVisible('owner_name')"
        label="归属人"
        width="110"
        :fixed="isAdOpenColumnFixed('owner_name')"
      >
        <template #default="{ row }">
          <AmazonUploadStoreCell :text="row.owner_name" :width="220" />
        </template>
      </el-table-column>
      <el-table-column
        v-if="isAdOpenColumnVisible('department')"
        label="部门"
        width="130"
        :fixed="isAdOpenColumnFixed('department')"
      >
        <template #default="{ row }">
          <AmazonUploadStoreCell :text="row.department" :width="220" />
        </template>
      </el-table-column>
      <el-table-column
        v-if="isAdOpenColumnVisible('group_name')"
        label="组名"
        width="80"
        align="center"
        :fixed="isAdOpenColumnFixed('group_name')"
      >
        <template #default="{ row }">
          {{ row.group_name || "-" }}
        </template>
      </el-table-column>
      <el-table-column
        v-if="isAdOpenColumnVisible('store')"
        label="店铺"
        width="140"
        :fixed="isAdOpenColumnFixed('store')"
      >
        <template #default="{ row }">
          <AmazonUploadStoreCell :text="row.store" :width="300" />
        </template>
      </el-table-column>
      <el-table-column
        v-if="isAdOpenColumnVisible('country')"
        label="国家"
        width="90"
        :fixed="isAdOpenColumnFixed('country')"
      >
        <template #default="{ row }">
          <AmazonUploadStoreCell :text="row.country" :width="180" />
        </template>
      </el-table-column>
      <el-table-column
        v-if="isAdOpenColumnVisible('asin')"
        label="ASIN"
        width="130"
        :fixed="isAdOpenColumnFixed('asin')"
      >
        <template #default="{ row }">
          <AmazonUploadStoreCell
            :text="resolveAdOpenAsin(row)"
            :width="240"
            mono
          />
        </template>
      </el-table-column>
      <el-table-column
        v-if="isAdOpenColumnVisible('chinese_keyword')"
        label="产品中文名"
        width="200"
        :fixed="isAdOpenColumnFixed('chinese_keyword')"
      >
        <template #default="{ row }">
          <AmazonUploadStoreCell
            :text="row.chinese_keyword"
            :width="320"
          />
        </template>
      </el-table-column>
      <el-table-column
        v-if="isAdOpenColumnVisible('brand')"
        :label="adAdvancedColumnsEnabled ? '品牌' : '品牌（暂禁用）'"
        width="120"
        class-name="ad-open-column-disabled"
        :fixed="isAdOpenColumnFixed('brand')"
      >
        <template #default="{ row }">
          <AmazonUploadStoreCell
            :text="row.brand"
            :width="220"
          />
        </template>
      </el-table-column>
      <el-table-column
        v-if="isAdOpenColumnVisible('keywords')"
        :label="
          adAdvancedColumnsEnabled ? '关键词' : '关键词（暂禁用）'
        "
        width="320"
        class-name="ad-open-column-disabled"
        :fixed="isAdOpenColumnFixed('keywords')"
      >
        <template #default="{ row }">
          <button
            v-if="canEditAdKeywords"
            type="button"
            class="ad-open-keyword-trigger"
            :title="adOpenKeywordsText(row) || '填写关键词'"
            @click="openKeywordDialog(row)"
          >
            {{ adOpenKeywordsText(row) || "填写关键词" }}
          </button>
          <AmazonUploadStoreCell
            v-else
            :text="adOpenKeywordsText(row)"
            :width="620"
          />
        </template>
      </el-table-column>

      <el-table-column
        v-for="campaign in visibleAdCampaigns('switch')"
        :key="`${campaign.key}-switch-column`"
        :label="adOpenCampaignColumnLabel(campaign, 'switch')"
        :width="adOpenCampaignColumnWidth(campaign, 'switch')"
        header-cell-class-name="ad-open-nowrap-header"
        align="center"
        :fixed="
          isAdOpenColumnFixed(`switch:${campaign.key}`)
        "
      >
        <template #default="{ row }">
          <el-switch
            :model-value="row[campaign.switchField] === '开'"
            :loading="
              Boolean(switchLoading[`${row.id}:${campaign.key}`])
            "
            :disabled="
              Boolean(campaign.disabled) ||
                Boolean(switchLoading[`${row.id}:${campaign.key}`]) ||
                !canUpdateAdOpen
            "
            size="small"
            style="--el-switch-on-color: #3f9c5a"
            @change="
              (value) =>
                changeAdOpenSwitch(row, campaign, value)
            "
          />
        </template>
      </el-table-column>

      <el-table-column
        v-for="campaign in visibleAdCampaigns('condition')"
        :key="`${campaign.key}-condition-column`"
        :label="adOpenCampaignColumnLabel(campaign, 'feedback')"
        :width="adOpenCampaignColumnWidth(campaign, 'feedback')"
        header-cell-class-name="ad-open-nowrap-header"
        align="center"
        :fixed="
          isAdOpenColumnFixed(`condition:${campaign.key}`)
        "
      >
        <template #default="{ row }">
          <div
            class="ad-open-condition-cell"
            :title="
              createdCondition(row, campaign).label === '创建失败'
                ? `创建失败：${adOpenConditionReason(row, campaign)}`
                : createdCondition(row, campaign).detail || ''
            "
          >
            <span
              class="ad-open-condition-tag"
              :class="`is-${createdCondition(row, campaign).type}`"
            >
              {{ createdCondition(row, campaign).label }}
            </span>
            <span
              v-if="createdCondition(row, campaign).label === '创建失败'"
              class="ad-open-condition-reason"
            >
              {{ adOpenConditionReason(row, campaign) }}
            </span>
          </div>
        </template>
      </el-table-column>

      <el-table-column
        v-if="isAdOpenColumnVisible('result')"
        label="广告创建结果"
        width="230"
        :fixed="isAdOpenColumnFixed('result')"
      >
        <template #default="{ row }">
          <el-popover
            placement="bottom"
            :width="420"
            trigger="click"
            popper-class="ad-open-feedback-popover"
          >
            <template #reference>
              <button
                type="button"
                class="ad-open-feedback-trigger"
                :class="`is-${adOpenBusinessMeta(row).type}`"
                :title="adOpenBusinessMeta(row).reason || ''"
                @click.stop
              >
                <el-icon
                  v-if="
                    adOpenResultIcon(
                      adOpenBusinessMeta(row).type,
                    )
                  "
                  class="ad-open-feedback-icon"
                >
                  <component
                    :is="
                      adOpenResultIcon(
                        adOpenBusinessMeta(row).type,
                      )
                    "
                  />
                </el-icon>
                <span class="ad-open-feedback-label">
                  {{ adOpenBusinessMeta(row).label }}
                </span>
                <span
                  v-if="adOpenBusinessMeta(row).time"
                  class="ad-open-feedback-time"
                  :title="
                    adOpenTimeText(
                      adOpenBusinessMeta(row).time,
                      'YYYY-MM-DD HH:mm:ss',
                    )
                  "
                >
                  {{
                    adOpenTimeText(
                      adOpenBusinessMeta(row).time,
                      "MM-DD HH:mm",
                    )
                  }}
                </span>
                <el-icon class="ad-open-feedback-arrow">
                  <ArrowDown />
                </el-icon>
              </button>
            </template>
            <div class="ad-open-feedback-panel" @click.stop>
              <header>
                <div>
                  <strong>广告创建结果</strong>
                  <span>{{ adOpenBusinessMeta(row).label }}</span>
                </div>
                <small>6 种广告类型的具体创建结果</small>
              </header>
              <div
                v-for="item in adOpenCampaignResultOptions(row)"
                :key="`ad-result-${item.campaign.key}`"
                class="ad-open-feedback-row"
                :class="`is-${item.type}`"
              >
                <span>{{ item.campaign.label }}</span>
                <strong>{{ item.label }}</strong>
                <time
                  class="ad-open-feedback-row-time"
                  :datetime="item.time"
                  :title="
                    adOpenTimeText(
                      item.time,
                      'YYYY-MM-DD HH:mm:ss',
                    ) || '暂无时间'
                  "
                >
                  {{
                    adOpenTimeText(
                      item.time,
                      "YYYY-MM-DD HH:mm:ss",
                    ) || "-"
                  }}
                </time>
                <p v-if="item.reason">
                  失败原因：{{ item.reason }}
                </p>
              </div>
            </div>
          </el-popover>
        </template>
      </el-table-column>

      <el-table-column
        v-if="isAdOpenColumnVisible('reset')"
        label="重试"
        width="96"
        align="center"
        fixed="right"
      >
        <template #default="{ row }">
          <el-tooltip
            :content="resetBlockedReason(row)"
            placement="top"
          >
            <span>
              <el-button
                link
                :type="canResetRow(row) ? 'warning' : 'info'"
                :loading="Boolean(resetLoading[row.id])"
                :disabled="!canResetRow(row)"
                @click="openResetDialog(row)"
              >
                重新创建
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
      v-model="resetDialogVisible"
      title="重新创建广告"
      width="560px"
      class="ad-open-reset-dialog"
      align-center
      :close-on-click-modal="false"
    >
      <el-alert
        title="只清理勾选广告的结果；重新创建后由 RPA 再次创建，未勾选的广告保持不变。"
        type="warning"
        :closable="false"
        show-icon
        class="ad-open-reset-alert"
      />
      <div class="ad-open-reset-list">
        <div
          v-for="option in resetCampaignOptions"
          :key="option.campaign.key"
          class="ad-open-reset-item"
        >
          <el-checkbox
            :model-value="
              resetCampaignTypes.includes(
                option.campaign.campaignType,
              )
            "
            :disabled="!option.resettable"
            @change="
              toggleResetCampaign(
                option.campaign.campaignType,
                $event,
              )
            "
          >
            {{ option.campaign.label }}
          </el-checkbox>
          <el-tag
            :type="option.type"
            effect="plain"
            size="small"
          >
            {{ option.status }}
          </el-tag>
        </div>
      </div>
      <template #footer>
        <el-button @click="resetDialogVisible = false">
          取消
        </el-button>
        <el-button
          type="primary"
          :loading="resetSaving"
          :disabled="!resetCampaignTypes.length"
          @click="submitAdOpenReset"
        >
          确定重新创建
        </el-button>
      </template>
    </el-dialog>
    <el-dialog
      v-model="keywordDialogVisible"
      :title="`广告关键词 · ${keywordProduct?.msku || ''}`"
      width="640px"
      class="ad-open-keyword-dialog"
      align-center
      :close-on-click-modal="false"
    >
      <el-alert
        title="请粘贴运营通过西柚找词等工具筛选后的关键词，一行一个。"
        type="info"
        :closable="false"
        show-icon
        class="ad-open-keyword-alert"
      />
      <el-input
        v-model="keywordText"
        type="textarea"
        :rows="12"
        resize="vertical"
        placeholder="每行填写一个广告关键词"
      />
      <template #footer>
        <el-button @click="keywordDialogVisible = false">
          取消
        </el-button>
        <el-button
          type="primary"
          :loading="keywordSaving"
          @click="saveListingKeywords"
        >
          保存关键词
        </el-button>
      </template>
    </el-dialog>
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

.ad-open-table :deep(.ad-open-nowrap-header .cell) {
  overflow: hidden;
  text-align: center;
  text-overflow: ellipsis;
  white-space: nowrap;
  word-break: normal;
}

.ad-open-table :deep(.ad-open-column-disabled) {
  background: #f8fafc !important;
  color: #98a2b3 !important;
}

.ad-open-table :deep(.ad-open-column-disabled .cell) {
  color: #98a2b3 !important;
}

.ad-open-condition-cell {
  display: flex;
  width: 100%;
  min-width: 0;
  align-items: center;
  gap: 6px;
}

.ad-open-condition-tag {
  display: inline-flex;
  flex: 0 0 auto;
  max-width: 100%;
  height: 22px;
  align-items: center;
  justify-content: center;
  padding: 0 8px;
  overflow: hidden;
  border: 1px solid #d7dde5;
  border-radius: 4px;
  background: #f8fafc;
  color: #64748b;
  font-size: 11px;
  font-weight: 500;
  line-height: 20px;
  text-overflow: ellipsis;
  white-space: nowrap;
}

.ad-open-condition-reason {
  min-width: 0;
  flex: 1 1 auto;
  overflow: hidden;
  color: #b42318;
  font-size: 11px;
  line-height: 20px;
  text-overflow: ellipsis;
  white-space: nowrap;
}

.ad-open-condition-tag.is-primary {
  border-color: #bfd4f8;
  background: #f3f7ff;
  color: #2f6fed;
}

.ad-open-condition-tag.is-success {
  border-color: #b7e2c7;
  background: #f3fbf6;
  color: #25834e;
}

.ad-open-condition-tag.is-warning {
  border-color: #f3d19e;
  background: #fff9ef;
  color: #b86e12;
}

.ad-open-condition-tag.is-danger {
  border-color: #f3b8b8;
  background: #fff4f4;
  color: #c43c3c;
}

.ad-open-feedback-trigger {
  display: inline-flex;
  width: 100%;
  max-width: 100%;
  align-items: center;
  justify-content: flex-start;
  gap: 5px;
  padding: 2px 5px;
  border: 0;
  border-radius: 5px;
  background: transparent;
  color: #64748b;
  font: inherit;
  font-size: 11px;
  line-height: 1.3;
  white-space: nowrap;
  cursor: pointer;
}

.ad-open-feedback-trigger:hover {
  background: var(--erp-color-primary-soft);
}

.ad-open-feedback-trigger.is-success {
  color: #15803d;
}

.ad-open-feedback-trigger.is-danger {
  color: #dc2626;
}

.ad-open-feedback-trigger.is-warning {
  color: #b45309;
}

.ad-open-feedback-trigger.is-info {
  color: #64748b;
}

.ad-open-feedback-icon {
  flex: 0 0 auto;
  font-size: 14px;
}

.ad-open-feedback-label {
  min-width: 0;
  overflow: hidden;
  text-overflow: ellipsis;
  white-space: nowrap;
}

.ad-open-feedback-time {
  min-width: 0;
  flex: 0 0 auto;
  margin-left: auto;
  color: #64748b !important;
  font-size: 10px;
  font-variant-numeric: tabular-nums;
}

.ad-open-feedback-arrow {
  flex: 0 0 auto;
  margin-left: auto;
  color: currentColor;
  font-size: 11px;
}

.ad-open-feedback-time + .ad-open-feedback-arrow {
  margin-left: 0;
}

.ad-open-feedback-panel {
  display: flex;
  flex-direction: column;
  gap: 4px;
}

.ad-open-feedback-panel header {
  display: flex;
  align-items: flex-start;
  justify-content: space-between;
  gap: 12px;
  margin-bottom: 4px;
  padding-bottom: 8px;
  border-bottom: 1px solid var(--erp-color-border-soft);
}

.ad-open-feedback-panel header > div {
  display: flex;
  min-width: 0;
  flex-direction: column;
  gap: 2px;
}

.ad-open-feedback-panel header strong {
  color: var(--erp-color-text);
  font-size: 13px;
}

.ad-open-feedback-panel header span {
  color: var(--erp-color-text-secondary);
  font-size: 11px;
}

.ad-open-feedback-panel header small {
  max-width: 150px;
  color: var(--erp-color-text-muted);
  font-size: 10px;
  line-height: 1.4;
  text-align: right;
}

.ad-open-feedback-row {
  display: grid;
  grid-template-columns: minmax(0, 1fr) auto auto;
  align-items: center;
  gap: 5px 12px;
  min-height: 30px;
  padding: 5px 6px;
  border-radius: 5px;
  color: var(--erp-color-text-secondary);
  font-size: 11px;
}

.ad-open-feedback-row:hover {
  background: var(--erp-color-surface-subtle);
}

.ad-open-feedback-row > span {
  min-width: 0;
  overflow: hidden;
  text-overflow: ellipsis;
  white-space: nowrap;
}

.ad-open-feedback-row > strong {
  font-size: 11px;
  font-weight: 600;
  white-space: nowrap;
}

.ad-open-feedback-row-time {
  color: var(--erp-color-text-muted);
  font-size: 10px;
  font-variant-numeric: tabular-nums;
  white-space: nowrap;
}

.ad-open-feedback-row.is-success > strong {
  color: #15803d;
}

.ad-open-feedback-row.is-danger > strong {
  color: #dc2626;
}

.ad-open-feedback-row.is-warning > strong {
  color: #b45309;
}

.ad-open-feedback-row.is-info > strong {
  color: #7b8798;
}

.ad-open-feedback-row > p {
  grid-column: 1 / -1;
  margin: 0;
  padding: 5px 7px;
  border-radius: 4px;
  background: #fff5f5;
  color: #b91c1c;
  font-size: 11px;
  line-height: 1.55;
  overflow-wrap: anywhere;
  white-space: normal;
}

.ad-open-keyword-trigger {
  display: block;
  width: 100%;
  overflow: hidden;
  padding: 0;
  color: #2f6f9f;
  font: inherit;
  text-align: left;
  text-overflow: ellipsis;
  white-space: nowrap;
  background: transparent;
  border: 0;
  cursor: pointer;
}

.ad-open-keyword-trigger:hover {
  color: #1f5d8a;
  text-decoration: underline;
}

.ad-open-keyword-alert {
  margin-bottom: 12px;
}

.ad-open-reset-alert {
  margin-bottom: 14px;
}

.ad-open-reset-list {
  display: flex;
  max-height: 360px;
  flex-direction: column;
  gap: 8px;
  overflow-y: auto;
}

.ad-open-reset-item {
  display: flex;
  min-height: 36px;
  align-items: center;
  justify-content: space-between;
  gap: 12px;
  padding: 6px 10px;
  border: 1px solid #eaecf0;
  border-radius: 6px;
  background: #fafbfc;
}

.ad-open-reset-item :deep(.el-checkbox) {
  min-width: 0;
  flex: 1;
}

.ad-open-reset-item :deep(.el-checkbox__label) {
  min-width: 0;
  overflow: hidden;
  text-overflow: ellipsis;
  white-space: nowrap;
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

.ad-open-record-result.is-disabled {
  color: #9099a8;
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
