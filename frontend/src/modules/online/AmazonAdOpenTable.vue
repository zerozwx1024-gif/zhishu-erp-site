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
import AmazonUploadStoreCell from "./AmazonUploadStoreCell.vue";
import OnlineTableTools from "./OnlineTableTools.vue";
import { productFilterConfig } from "./filter-config";
import {
  AD_OPEN_CAMPAIGNS,
  adCampaignId,
  adOpenFeedbackMeta,
  adOpenFeedbackTime,
  adOpenKeywordsText,
  buildAdConfigLookup,
  buildAdOpenCondition,
  resolveAdOpenAsin,
} from "./ad-open";
import { buildFacetedFilterOptions } from "./filter-facets";
import { mergeFilterState } from "./filter-state";
import { useAuthStore } from "@/modules/auth/auth.store";
import { formatDateOnly, formatDateTimeSeconds } from "./online.date";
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
const canEditAdKeywords = computed(() =>
  auth.hasPermission(ONLINE_ACTIONS.adOpenKeywords),
);
const canResetAdOpen = computed(() =>
  auth.hasPermission(ONLINE_ACTIONS.adOpenReset),
);
const adCampaigns = AD_OPEN_CAMPAIGNS;
const remoteFilterRows = shallowRef(null);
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

const filterConfig = productFilterConfig(
  adCampaigns.map((campaign) => ({
    key: adResultFilterKey(campaign),
    label: `${campaign.label}-创建结果`,
  })),
);
const searchOptions = [
  { label: "MSKU", value: "msku" },
  { label: "产品中文名", value: "chinese_keyword" },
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
adCampaigns.forEach((campaign) => {
  filterGetters[adResultFilterKey(campaign)] = (row) =>
    adOpenResultFilterLabel(row, campaign);
});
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
      ...Object.fromEntries(
        adCampaigns.map((campaign) => [
          adResultFilterKey(campaign),
          adOpenResultFilterLabel(
            {
              [campaign.feedbackField]:
                row.adFeedback?.[campaign.switchField] || "",
            },
            campaign,
          ),
        ]),
      ),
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
    import_date: filterState.importDate || undefined,
    owner_name: filterState.ownerName || undefined,
    department: filterState.department || undefined,
    group_name: filterState.groupName || undefined,
    store: filterState.store || undefined,
    country: filterState.country || undefined,
    ...Object.fromEntries(
      adCampaigns.map((campaign) => [
        `ad_result_${campaign.switchField}`,
        filterState[adResultFilterKey(campaign)] || undefined,
      ]),
    ),
    search_field: searchType.value,
    search: searchText.value.trim() || undefined,
    batch_search: batchSearchApplied.value.trim() || undefined,
  };
}

watch(filterSignature, () => {
  emit("filterChange", buildFilterQuery());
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
    department: "",
    groupName: "",
    store: "",
    country: "",
    ...Object.fromEntries(
      adCampaigns.map((campaign) => [
        adResultFilterKey(campaign),
        "",
      ]),
    ),
  };
}

function adResultFilterKey(campaign) {
  return `adResult_${campaign.key}`;
}

function adOpenResultFilterLabel(row, campaign) {
  if (campaign.disabled) return "禁用";
  const meta = adOpenFeedbackMeta(row, campaign);
  return meta.hasValue ? meta.label : "未创建";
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
      status = "创建成功，可重新生成";
      type = "success";
    } else if (meta.type === "warning") {
      status = "创建中，可重新生成";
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
  searchType.value = "msku";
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

const adOpenBaseKeys = new Set([
  "id",
  "date_time",
  "msku",
  "owner_name",
  "department",
  "group_name",
  "store",
  "country",
  "chinese_keyword",
  "brand",
  "keywords",
  "asin",
]);

function adOpenColumnGroup(column) {
  const key = String(column.key || "");
  if (adOpenBaseKeys.has(key)) return "商品基础";
  if (key.startsWith("switch:")) return "流程开关";
  if (key.startsWith("condition:")) return "创建条件";
  if (key.startsWith("result:")) return "创建反馈";
  return "操作";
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
  { key: "brand", label: "品牌" },
  { key: "keywords", label: "关键词" },
  ...adCampaigns.flatMap((campaign) => [
    { key: `switch:${campaign.key}`, label: `${campaign.label}-广告开关` },
    { key: `condition:${campaign.key}`, label: `${campaign.label}-广告创建条件` },
    { key: `result:${campaign.key}`, label: `${campaign.label}-广告创建结果` },
  ]),
  { key: "generation_count", label: "生成次数" },
  { key: "reset", label: "重新生成" },
].map((column) => {
  const group = adOpenColumnGroup(column);
  return {
    ...column,
    groups: [group],
    groupRanks: { [group]: adOpenGroupRanks[group] },
  };
});

const adOpenDialogKeyOrder = [
  "id",
  "date_time",
  "msku",
  "owner_name",
  "department",
  "group_name",
  "store",
  "country",
  "chinese_keyword",
  "brand",
  "keywords",
  "asin",
  ...adCampaigns.map((campaign) => `switch:${campaign.key}`),
  ...adCampaigns.map((campaign) => `condition:${campaign.key}`),
  ...adCampaigns.map((campaign) => `result:${campaign.key}`),
  "generation_count",
  "reset",
];

const adOpenDialogColumnOptions = adOpenDialogKeyOrder
  .map((key) => adOpenColumnOptions.find((column) => column.key === key))
  .filter(Boolean);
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
  ...adCampaigns.map((campaign) => `result:${campaign.key}`),
  "generation_count",
  "reset",
];

const {
  hiddenKeys: adOpenHiddenColumns,
  exportHiddenKeys: adOpenExportHiddenColumns,
  pinnedKeys: adOpenPinnedColumns,
  rightPinnedKeys: adOpenRightPinnedColumns,
  columnOrder: adOpenColumnOrder,
  defaultPinnedKeys: adOpenDefaultPinnedColumns,
  defaultRightPinnedKeys: adOpenDefaultRightPinnedColumns,
  defaultColumnOrder: adOpenDefaultColumnOrder,
  isVisible: isAdOpenColumnVisible,
  fixedPosition: isAdOpenColumnFixed,
} = useOnlineTableColumns("ad-open-compact-v2", adOpenColumnOptions, {
  defaultPinnedKeys: ["id", "date_time", "msku", "owner_name"],
  defaultColumnOrder: adOpenDefaultColumnOrderSeed,
});

const tableRef = ref(null);
watch(
  [
    adOpenColumnOrder,
    adOpenHiddenColumns,
    adOpenPinnedColumns,
    adOpenRightPinnedColumns,
    () => props.products,
  ],
  () => {
    void applyTableColumnOrder(
      tableRef,
      adOpenColumnOptions,
      adOpenColumnOrder.value,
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
  if (column.key.includes(":")) {
    const [kind, campaignKey] = column.key.split(":")
    const campaign = adCampaigns.find((item) => item.key === campaignKey)
    if (!campaign) return ""
    if (kind === "switch") return row[campaign.switchField]
    if (kind === "condition") return createdCondition(row, campaign).label
    if (kind === "result") return feedbackRecord(row, campaign).label
  }
  return {
    date_time: formatDateOnly(row.date_time),
    asin: resolveAdOpenAsin(row),
    keywords: adOpenKeywordsText(row),
    generation_count: row.ad_open_count || 0,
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
          v-model:hidden-keys="adOpenHiddenColumns"
          v-model:export-hidden-keys="adOpenExportHiddenColumns"
          v-model:pinned-keys="adOpenPinnedColumns"
          v-model:right-pinned-keys="adOpenRightPinnedColumns"
          v-model:column-order="adOpenColumnOrder"
          :default-pinned-keys="adOpenDefaultPinnedColumns"
          :default-right-pinned-keys="adOpenDefaultRightPinnedColumns"
          :default-column-order="adOpenDefaultColumnOrder"
          :columns="adOpenDialogColumnOptions"
          :rows="products"
          :total-rows="totalRows"
          :get-value="adOpenExportValue"
          :load-rows="loadExportRows"
          template-key="ad-open"
          file-name="开广告"
          sheet-name="开广告"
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
      class="ad-open-table"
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
        label="品牌"
        width="120"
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
        label="关键词"
        width="320"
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
        :label="`${campaign.label}-广告开关`"
        width="130"
        align="center"
        :fixed="
          isAdOpenColumnFixed(`switch:${campaign.key}`)
        "
      >
        <template #header>
          <span class="ad-open-column-header">
            <span>{{ campaign.label }}</span>
            <span class="ad-open-column-field">广告开关</span>
            <span
              v-if="campaign.disabled"
              class="ad-open-column-header-note"
            >
              禁用
            </span>
          </span>
        </template>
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
        :label="`${campaign.label}-广告创建条件`"
        width="150"
        align="center"
        :fixed="
          isAdOpenColumnFixed(`condition:${campaign.key}`)
        "
      >
        <template #header>
          <span class="ad-open-column-header">
            <span>{{ campaign.label }}</span>
            <span class="ad-open-column-field">广告创建条件</span>
            <span
              v-if="campaign.disabled"
              class="ad-open-column-header-note"
            >
              禁用
            </span>
          </span>
        </template>
        <template #default="{ row }">
          <el-tooltip
            :content="createdCondition(row, campaign).detail"
            :disabled="!createdCondition(row, campaign).detail"
            placement="top"
          >
            <el-tag
              :type="createdCondition(row, campaign).type"
              effect="plain"
            >
              {{ createdCondition(row, campaign).label }}
            </el-tag>
          </el-tooltip>
        </template>
      </el-table-column>

      <el-table-column
        v-for="campaign in visibleAdCampaigns('result')"
        :key="`${campaign.key}-record-column`"
        :label="`${campaign.label}-广告创建结果`"
        width="190"
        :fixed="
          isAdOpenColumnFixed(`result:${campaign.key}`)
        "
      >
        <template #header>
          <span class="ad-open-column-header">
            <span>{{ campaign.label }}</span>
            <span class="ad-open-column-field">广告创建结果</span>
            <span
              v-if="campaign.disabled"
              class="ad-open-column-header-note"
            >
              禁用
            </span>
          </span>
        </template>
        <template #default="{ row }">
          <div class="ad-open-record-cell">
            <span
              v-if="campaign.disabled"
              class="ad-open-record-result is-disabled"
            >
              禁用
            </span>
            <span
              v-else-if="feedbackRecord(row, campaign).hasValue"
              class="ad-open-record-result upload-store-cell-text"
              :class="`is-${feedbackRecord(row, campaign).type}`"
            >
              {{ feedbackRecord(row, campaign).label }}
            </span>
            <span v-else class="ad-open-empty">-</span>
            <time
              v-if="!campaign.disabled && feedbackTime(row, campaign)"
              class="ad-open-record-time"
              :datetime="feedbackTime(row, campaign)"
            >
              {{ formatDateTimeSeconds(feedbackTime(row, campaign)) }}
            </time>
          </div>
        </template>
      </el-table-column>

      <el-table-column
        v-if="isAdOpenColumnVisible('generation_count')"
        label="生成次数"
        width="96"
        align="center"
        :fixed="isAdOpenColumnFixed('generation_count')"
      >
        <template #default="{ row }">
          {{ row.ad_open_count || 0 }}
        </template>
      </el-table-column>
      <el-table-column
        v-if="isAdOpenColumnVisible('reset')"
        label="重新生成"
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
                重新生成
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
      title="重新生成广告"
      width="560px"
      class="ad-open-reset-dialog"
      align-center
      :close-on-click-modal="false"
    >
      <el-alert
        title="只清理勾选广告的结果；重新生成后由 RPA 重新创建，未勾选的广告保持不变。"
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
          确定重新生成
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

.ad-open-column-header {
  display: flex;
  flex-direction: column;
  gap: 1px;
  align-items: center;
  color: #3c4b5f;
  font-size: 12px;
  line-height: 16px;
  text-align: center;
  white-space: normal;
  word-break: break-word;
}

.ad-open-column-header-note {
  color: #a0a8b5;
  font-size: 11px;
  line-height: 14px;
}

.ad-open-column-field {
  color: #7b8798;
  font-size: 11px;
  font-weight: 500;
  line-height: 14px;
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
