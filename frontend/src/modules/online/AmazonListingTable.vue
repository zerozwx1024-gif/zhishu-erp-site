<script setup>
import { WarningFilled } from "@element-plus/icons-vue";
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

import { useAuthStore } from "@/modules/auth/auth.store";
import AmazonListingFilterBar from "./AmazonListingFilterBar.vue";
import OnlineTableTools from "./OnlineTableTools.vue";
import { productFilterConfig } from "./filter-config";
import { buildFacetedFilterOptions } from "./filter-facets";
import { mergeFilterState } from "./filter-state";
import { onlineStatusMeta } from "./online.status";
import { ONLINE_ACTIONS } from "./online.permissions";
import { manualListingEnabled } from "./product-flow-rules";
import { listingBasicRequired } from "./rpa-product-edit";
import {
  fetchAiProviderBalance,
  fetchAllAmazonProductPages,
  fetchAmazonProductFilterOptions,
  fetchAmazonProductPrompt,
  fetchAmazonListingValidationConfig,
  retryAmazonListing,
  selectAmazonListing,
  updateAmazonProductAiListing,
  updateAmazonProductSampleSource,
} from "./online.api";
import { translateEnglishLines } from "./google-translate";
import {
  characterCount,
  DEFAULT_LISTING_VALIDATION_CONFIG,
  parseKeywordText,
  validateListingCandidate,
} from "./listing-validation";
import {
  composeListingMix,
  createListingMixSelection,
  listingMixSelectionLabel,
} from "./listing-mix-selection";
import {
  applyTableColumnOrder,
  useOnlineTableColumns,
} from "./online-table-columns";
import { formatDateOnly } from "./online.date";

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

const emit = defineEmits(["refresh", "update:currentPage", "filterChange"]);
const auth = useAuthStore();

const canViewPrompt = computed(() => {
  return auth.hasPermission("online.field.prompt");
});
const canUpdateAiSwitch = computed(() =>
  auth.hasPermission(ONLINE_ACTIONS.aiListingUpdate),
);
const canSelectListing = computed(() =>
  auth.hasPermission(ONLINE_ACTIONS.aiListingSelect),
);
const canEditSampleSource = computed(() =>
  auth.hasPermission(ONLINE_ACTIONS.aiListingSampleSource),
);
const canGenerateAi = computed(() => auth.hasPermission("online.ai_generate"));
const canViewSample = computed(() =>
  auth.hasPermission("online.field.sample"),
);
const canViewListing = computed(() =>
  auth.hasPermission("online.field.listing"),
);
const validationConfig = ref(DEFAULT_LISTING_VALIDATION_CONFIG);
const remoteFilterRows = shallowRef(null);
const promptPreviewCache = reactive({});
const promptPreviewLoading = reactive({});
const localState = ref({});
const samplePreview = ref({});
const tableRef = ref(null);
const listingPopoverPlacement = ref("left");
const dialogVisible = ref(false);
const dialogProduct = ref(null);
const dialogCandidates = ref([]);
const dialogSelection = reactive({
  titleIndex: 1,
  bulletsIndex: 1,
  keywordsIndex: 1,
});
const dialogLoading = ref(false);
const dialogError = ref("");
const editingCandidate = ref(null);
const sampleDialogVisible = ref(false);
const sampleDialogProduct = ref(null);
const sampleSaving = ref(false);
const sampleSlots = [
  { index: 1, marketplace: "com" },
  { index: 2, marketplace: "com" },
  { index: 3, marketplace: "com" },
  { index: 4, marketplace: "sa" },
  { index: 5, marketplace: "sa" },
  { index: 6, marketplace: "ae" },
  { index: 7, marketplace: "ae" },
];
const sampleForm = reactive({
  source: "样本ASIN处抓取",
  asins: { 1: "", 2: "", 3: "", 4: "", 5: "", 6: "", 7: "" },
  brand: "",
  title: "",
  points: ["", "", "", "", ""],
});
const samplePointsText = computed({
  get: () => sampleForm.points.join("\n"),
  set: (value) => {
    const lines = String(value ?? "")
      .replace(/\r\n?/g, "\n")
      .split("\n")
      .slice(0, 5);
    sampleForm.points = Array.from(
      { length: 5 },
      (_, index) => lines[index] || "",
    );
  },
});
let balanceTimer = null;
let filterRowsLoadTimer = null;
let filterOptionsTimer = null;
let dialogTranslationRunId = 0;
const componentActive = ref(true);
const aiProviderBalance = ref(null);

const aiBalanceAlert = computed(() => {
  const balance = aiProviderBalance.value;
  if (!balance || !["warning", "critical", "unavailable"].includes(balance.level)) {
    return null;
  }
  return {
    type:
      balance.level === "warning"
        ? "warning"
        : "error",
    title: balance.message,
    description: `警告阈值 ${balance.warningThreshold?.toFixed?.(0) || balance.warningThreshold}，严重阈值 ${balance.criticalThreshold?.toFixed?.(0) || balance.criticalThreshold}；余额最多每 15 分钟刷新一次。`,
  };
});

async function loadValidationConfig() {
  try {
    const { data } = await fetchAmazonListingValidationConfig();
    validationConfig.value = {
      ...DEFAULT_LISTING_VALIDATION_CONFIG,
      ...(data || {}),
      limits: {
        ...DEFAULT_LISTING_VALIDATION_CONFIG.limits,
        ...(data?.limits || {}),
      },
    };
  } catch {
    validationConfig.value = DEFAULT_LISTING_VALIDATION_CONFIG;
  }
}

async function loadFilterRows() {
  try {
    remoteFilterRows.value = await fetchAmazonProductFilterOptions();
  } catch {
    remoteFilterRows.value = null;
  }
}

function scheduleFilterRowsLoad() {
  filterRowsLoadTimer = window.setTimeout(() => {
    filterRowsLoadTimer = null;
    void loadFilterRows();
  }, 200);
}

async function loadAiProviderBalance() {
  if (!canGenerateAi.value) return;
  try {
    aiProviderBalance.value = await fetchAiProviderBalance();
  } catch {
    aiProviderBalance.value = null;
  }
}

onMounted(() => {
  void loadValidationConfig();
  scheduleFilterRowsLoad();
  void loadAiProviderBalance();
  if (componentActive.value) {
    balanceTimer = window.setInterval(
      loadAiProviderBalance,
      15 * 60 * 1000,
    );
  }
});

onActivated(() => {
  componentActive.value = true;
});

onDeactivated(() => {
  componentActive.value = false;
});

const productAttributeColumns = [
  { prop: "quantity", label: "数量", align: "center", width: 100 },
  { prop: "color", label: "颜色", width: 110 },
  { prop: "capacity", label: "容量", width: 110 },
  { prop: "size", label: "尺寸", width: 110 },
  { prop: "product_weight", label: "产品重量", width: 120 },
  { prop: "power", label: "功率", width: 110 },
  { prop: "other", label: "其他", width: 220 },
];

const listingGroupRanks = {
  "商品基础": 0,
  "产品属性": 1,
  "流程开关": 2,
  "样本数据": 3,
  "其他信息": 4,
  "运行反馈": 5,
};

function listingColumnGroup(column) {
  const key = String(column.key || "");
  if (key.startsWith("attribute:")) return "产品属性";
  if (key.startsWith("sample_")) return "样本数据";
  if (["result_selection", "result_preview", "confirmed"].includes(key)) {
    return "运行反馈";
  }
  if (["decision", "prompt_preview", "generation_status"].includes(key)) {
    return "其他信息";
  }
  if (key === "ai_listing") return "流程开关";
  return "商品基础";
}

const listingColumnOptions = [
  { key: "id", label: "ID" },
  { key: "date_time", label: "导入日期" },
  { key: "msku", label: "MSKU" },
  { key: "owner_name", label: "归属人" },
  { key: "department", label: "部门" },
  { key: "group_name", label: "组名" },
  { key: "store", label: "店铺" },
  { key: "country", label: "国家" },
  { key: "product_type", label: "新/老品" },
  { key: "chinese_keyword", label: "中文核心关键词" },
  { key: "english_keyword", label: "英文核心关键词" },
  { key: "brand", label: "品牌" },
  ...productAttributeColumns.map((column) => ({
    key: `attribute:${column.prop}`,
    label: column.label,
  })),
  { key: "ai_listing", label: "生成开关" },
  { key: "sample_status", label: "样本抓取" },
  { key: "sample_preview", label: "样本预览" },
  { key: "sample_source", label: "样本来源调整" },
  { key: "decision", label: "判断说明" },
  { key: "prompt_preview", label: "Prompt预览" },
  { key: "generation_status", label: "AI生成结果" },
  { key: "result_selection", label: "结果选择" },
  { key: "result_preview", label: "结果预览" },
  { key: "confirmed", label: "确认结果" },
].map((column) => {
  const group = listingColumnGroup(column);
  return {
    ...column,
    groups: [group],
    groupRanks: { [group]: listingGroupRanks[group] },
  };
});

const aiListingExportColumnOptions = Array.from(
  { length: 2 },
  (_, candidateIndex) =>
    [
      ["title", "标题", "流程开关"],
      ["bullets", "五点", "流程开关"],
      ["keywords", "ST", "流程开关"],
      ["validation", "校验结果", "运行反馈"],
    ].map(([field, label, group]) => ({
      key: `ai_result_${candidateIndex + 1}_${field}`,
      label: `结果选择${candidateIndex + 1}${label}`,
      groups: [group],
      groupRanks: { [group]: listingGroupRanks[group] },
    })),
).flat();

const listingExportColumnOptions = [
  ...listingColumnOptions,
  ...aiListingExportColumnOptions,
];

const listingExportPresets = [
  {
    id: "all-ai-results",
    name: "下载全部 AI 结果",
    keys: [
      "msku",
      "owner_name",
      "store",
      ...aiListingExportColumnOptions.map((column) => column.key),
    ],
  },
];

const {
  hiddenKeys: listingHiddenColumns,
  exportHiddenKeys: listingExportHiddenColumns,
  pinnedKeys: listingPinnedColumns,
  rightPinnedKeys: listingRightPinnedColumns,
  columnOrder: listingColumnOrder,
  defaultPinnedKeys: listingDefaultPinnedColumns,
  defaultRightPinnedKeys: listingDefaultRightPinnedColumns,
  defaultColumnOrder: listingDefaultColumnOrder,
  isVisible: isListingColumnVisible,
  fixedPosition: isListingColumnFixed,
} = useOnlineTableColumns("temp-sheet", listingExportColumnOptions, {
  defaultPinnedKeys: ["id", "date_time", "msku", "owner_name"],
});

const visibleProductAttributeColumns = computed(() =>
  productAttributeColumns.filter((column) =>
    isListingColumnVisible(`attribute:${column.prop}`),
  ),
);

function aiExportCandidate(row, candidateIndex) {
  let candidates = row?.ai_listing_candidates;
  if (typeof candidates === "string") {
    try {
      candidates = JSON.parse(candidates);
    } catch {
      candidates = [];
    }
  }
  if (!Array.isArray(candidates)) {
    try {
      candidates = JSON.parse(row?.ai_listing_candidates_json || "[]");
    } catch {
      candidates = [];
    }
  }
  if (!Array.isArray(candidates)) candidates = [];
  return (
    candidates.find(
      (candidate, index) =>
        Number(candidate?.index || index + 1) === candidateIndex,
    ) || null
  );
}

function aiResultExportValue(row, key) {
  const match = /^ai_result_(\d+)_(title|bullets|keywords|validation)$/.exec(
    key,
  );
  if (!match) return "";
  const candidate = aiExportCandidate(row, Number(match[1]));
  if (!candidate) return "";
  const title = String(candidate.title || "").trim();
  const bullets = Array.isArray(candidate.bullets)
    ? candidate.bullets.map((item) => String(item || "").trim())
    : [];
  const keywords = Array.isArray(candidate.keywords)
    ? candidate.keywords
        .map((item) => String(item || "").trim())
        .filter(Boolean)
    : parseKeywordText(candidate.keywords);
  if (!title && !bullets.filter(Boolean).length && !keywords.length) {
    return "";
  }
  if (match[2] === "title") return title;
  if (match[2] === "bullets") return bullets.filter(Boolean).join("\n");
  if (match[2] === "keywords") return keywords.join("\n");
  const validation = candidateValidation({
    ...candidate,
    bullets,
    keywords,
  });
  return validation.valid
    ? "通过"
    : `不通过：${validation.issues
        .map((issue) => issue.message)
        .join("；")}`;
}

function listingExportValue(row, column) {
  if (column.key.startsWith("ai_result_")) {
    return aiResultExportValue(row, column.key);
  }
  if (column.key.startsWith("attribute:")) {
    return row[column.key.slice("attribute:".length)];
  }
  return {
    date_time: formatDateOnly(row.date_time),
    sample_status: onlineStatusMeta(row.sample_scrape_status).label,
    sample_preview: rowSamples(row)
      .map((sample) => sample.title || sample.brand || sample.asin)
      .filter(Boolean)
      .join("\n"),
    sample_source: productSampleSourceLabel(row),
    decision: getDecision(row).reason,
    prompt_preview: promptSections(row)
      .map((section) => `${section.label}\n${section.text}`)
      .join("\n\n"),
    generation_status: generationStatusMeta(row).label,
    result_selection: selectionCellState(row).label,
    result_preview: displayListing(row)?.title || "",
    confirmed: listingDataLabel(row),
  }[column.key] ?? row[column.key];
}

function enrichListingProduct(product) {
  const preview = samplePreview.value[product.id] || {};
  return {
    ...product,
    ...(localState.value[product.id] || {}),
    ...preview,
    ai_listing_task_status:
      preview.ai_listing_task_status ?? product.ai_listing_task_status,
    ai_listing_task_error:
      preview.ai_listing_task_error ?? product.ai_listing_task_error,
  };
}

const tableRows = computed(() =>
  props.products.map(enrichListingProduct),
);

watch(
  [
    listingColumnOrder,
    listingHiddenColumns,
    listingPinnedColumns,
    listingRightPinnedColumns,
    tableRows,
  ],
  () => {
    void applyTableColumnOrder(
      tableRef,
      listingColumnOptions,
      listingColumnOrder.value,
    );
  },
  { deep: true },
);

const dialogEmptyText = computed(() => {
  if (dialogLoading.value) return "正在创建生成任务";
  if (dialogError.value) return "暂无可用结果";
  const status = dialogProduct.value?.ai_listing_task_status;
  if (["pending", "running"].includes(status)) {
    return "后台正在生成 Listing，请稍候";
  }
  if (status === "failed") return "生成失败，请点击重新生成";
  return "暂无 AI 生成结果";
});

const dialogComposedSelection = computed(() =>
  composeListingMix(dialogCandidates.value, dialogSelection),
);

const dialogMixedValidation = computed(() =>
  validateListingCandidate(
    dialogComposedSelection.value,
    validationConfig.value,
  ),
);

const dialogSelectionLabel = computed(() =>
  listingMixSelectionLabel(dialogSelection),
);

const dialogSelectionCandidates = computed(() => ({
  title: dialogCandidates.value.find(
    (candidate) => candidate.index === dialogSelection.titleIndex,
  ),
  bullets: dialogCandidates.value.find(
    (candidate) => candidate.index === dialogSelection.bulletsIndex,
  ),
  keywords: dialogCandidates.value.find(
    (candidate) => candidate.index === dialogSelection.keywordsIndex,
  ),
}));

watch(componentActive, (isActive) => {
  if (!isActive) {
    if (balanceTimer) clearInterval(balanceTimer);
    balanceTimer = null;
    return;
  }
  void loadAiProviderBalance();
  if (!balanceTimer) {
    balanceTimer = window.setInterval(
      loadAiProviderBalance,
      15 * 60 * 1000,
    );
  }
});

watch(dialogVisible, (visible) => {
  if (!visible) dialogTranslationRunId += 1;
});

watch(
  () => props.products,
  (products) => {
    if (!products?.length) return;
    if (Object.keys(samplePreview.value).length) samplePreview.value = {};
    let changed = false;
    const next = { ...localState.value };
    for (const product of products) {
      const local = next[product.id];
      if (!local || local._ai_listing_saving) continue;
      if (!Object.prototype.hasOwnProperty.call(local, "ai_listing")) continue;
      if (local.ai_listing !== product.ai_listing) continue;
      const rest = { ...local };
      delete rest.ai_listing;
      delete rest._ai_listing_saving;
      if (Object.keys(rest).length) next[product.id] = rest;
      else delete next[product.id];
      changed = true;
    }
    if (changed) localState.value = next;
  },
);

onBeforeUnmount(() => {
  if (balanceTimer) clearInterval(balanceTimer);
  if (filterRowsLoadTimer) clearTimeout(filterRowsLoadTimer);
  if (filterOptionsTimer) clearTimeout(filterOptionsTimer);
});

const decisionCache = new WeakMap();
const selectionStateCache = new WeakMap();

function computeDecision(row) {
  if (row.import_status !== "可导入") {
    return {
      canStart: "否",
      reason: "导入校验未通过，不能继续处理",
      canContinue: "否",
    };
  }
  if (manualListingEnabled(row)) {
    const listing = listingForUpload(row);
    const points = Array.isArray(listing?.bullets)
      ? listing.bullets
      : Array.isArray(listing?.points)
        ? listing.points
        : [];
    const keywords = Array.isArray(listing?.keywords)
      ? listing.keywords.filter(Boolean)
      : String(listing?.keywords || "")
          .split(/\r?\n/)
          .filter(Boolean);
    const complete =
      Boolean(String(listing?.title || "").trim()) &&
      points.slice(0, 5).filter(Boolean).length === 5 &&
      keywords.length > 0;
    return {
      canStart: "否",
      canContinue: complete ? "是" : "否",
      reason: complete
        ? "已使用手动 Listing 数据，可进入上传流程"
        : "手动 Listing 数据不完整（需标题、5 个五点、ST 词）",
    };
  }
  if (row.ai_listing !== "开") {
    let reason = "生成开关未开启，无法继续";
    if (row.sample_source === "样本ASIN处抓取") {
      reason =
        Array.isArray(row.sample_asins) && row.sample_asins.length
          ? "样本 ASIN 已填写，开启生成开关后将抓取样本"
          : "生成开关未开启，且未填写样本 ASIN";
    } else if (row.sample_source === "直接提供样本数据") {
      reason = manualSample(row)
        ? "手动样本已提供，开启生成开关后将创建 AI 任务"
        : "生成开关未开启，且未填写样本数据";
    } else if (row.sample_source) {
      reason = `生成开关未开启，当前样本来源为${row.sample_source}`;
    }
    return {
      canStart: "否",
      reason,
      canContinue: "否",
    };
  }

  const listingRequirements = listingBasicRequired(row);
  const missingGenerationFields = [
    ["chinese_keyword", "中文核心关键词"],
    ["english_keyword", "英文核心关键词"],
    ["brand", "品牌"],
  ]
    .filter(
      ([field]) =>
        listingRequirements[field] &&
        !String(row[field] || "").trim(),
    )
    .map(([, label]) => label);
  if (missingGenerationFields.length) {
    return {
      canStart: "否",
      reason: `缺少：${missingGenerationFields.join("、")}`,
      canContinue: "否",
    };
  }
  if (!row.sample_source) {
    return {
      canStart: "否",
      reason: "缺少：样本来源",
      canContinue: "否",
    };
  }
  if (
    row.sample_source === "样本ASIN处抓取" &&
    !(Array.isArray(row.sample_asins) && row.sample_asins.length)
  ) {
    return {
      canStart: "否",
      reason: "样本来源为 ASIN 抓取，至少填写 1 个样本 ASIN",
      canContinue: "否",
    };
  }
  if (
    row.sample_source === "直接提供样本数据" &&
    !sampleContentComplete(row)
  ) {
    return {
      canStart: "否",
      reason: "直接提供样本时，需完整填写样本品牌、标题和5个五点",
      canContinue: "否",
    };
  }

  const taskStatus = row.ai_listing_task_status;
  const candidateCount = Array.isArray(row.ai_listing_candidates)
    ? row.ai_listing_candidates.length
    : 0;

  if (["pending", "running"].includes(taskStatus)) {
    return {
      canStart: "否",
      reason: "AI Listing 正在后台生成，请等待",
      canContinue: "是",
    };
  }
  if (taskStatus === "failed") {
    return {
      canStart: "是",
      reason: "AI Listing 生成失败，可重新生成",
      canContinue: "否",
    };
  }
  if (selectedListing(row)) {
    return {
      canStart: "否",
      reason: "已选择 AI Listing 结果，可进入后续流程",
      canContinue: "是",
    };
  }
  if (candidateCount) {
    return {
      canStart: "否",
      reason: `AI Listing 已生成 ${candidateCount} 份候选，请选择结果`,
      canContinue: "是",
    };
  }
  if (taskStatus === "success") {
    return {
      canStart: "是",
      reason: "AI Listing 任务已完成，但没有可用结果，可重新生成",
      canContinue: "否",
    };
  }

  if (row.sample_scrape_status === "failed") {
    return {
      canStart: "否",
      reason: "样本抓取失败，请检查样本 ASIN",
      canContinue: "否",
    };
  }
  if (["pending", "running"].includes(row.sample_scrape_status)) {
    return {
      canStart: "否",
      reason: "正在抓取样本，完成后才能生成 AI Listing",
      canContinue: "是",
    };
  }
  if (["success", "partial"].includes(row.sample_scrape_status)) {
    return {
      canStart: "是",
      reason: "样本已就绪，可以生成 AI Listing",
      canContinue: "是",
    };
  }
  return {
    canStart: "否",
    reason: "缺少可用的样本数据，无法生成 AI Listing",
    canContinue: "否",
  };
}

function getDecision(row) {
  let decision = decisionCache.get(row);
  if (!decision) {
    decision = computeDecision(row);
    decisionCache.set(row, decision);
  }
  return decision;
}

function productSampleSourceLabel(row) {
  if (row.sample_source === "样本ASIN处抓取") return "ASIN 抓取";
  if (row.sample_source === "直接提供样本数据") return "手动提供";
  return "未设置";
}

function openSampleDialog(row) {
  if (!canEditSampleSource.value) return;
  sampleDialogProduct.value = row;
  sampleForm.source = row.sample_source || "样本ASIN处抓取";
  for (const slot of sampleSlots) {
    sampleForm.asins[slot.index] = "";
  }
  const sampleAsins = Array.isArray(row.sample_asins)
    ? row.sample_asins
    : [];
  for (const item of sampleAsins) {
    const sampleIndex = Number(item.sample_index);
    if (sampleForm.asins[sampleIndex] !== undefined) {
      sampleForm.asins[sampleIndex] = String(item.asin || "");
    }
  }
  const samples = Array.isArray(row.sample_data) ? row.sample_data : [];
  const manual = samples.find((item) => item.source_type === "manual");
  sampleForm.brand = manual?.brand || "";
  sampleForm.title = manual?.title || "";
  const points = Array.isArray(manual?.points) ? manual.points : [];
  sampleForm.points = Array.from(
    { length: 5 },
    (_, index) => String(points[index] || ""),
  );
  sampleDialogVisible.value = true;
}

async function saveSampleSource() {
  const row = sampleDialogProduct.value;
  if (!row) return;

  const payload = { sample_source: sampleForm.source };
  if (sampleForm.source === "样本ASIN处抓取") {
    const seen = new Set();
    const sampleAsins = [];
    for (const slot of sampleSlots) {
      const asin = String(sampleForm.asins[slot.index] || "")
        .trim()
        .toUpperCase();
      if (!asin) continue;
      if (!/^B[0-9A-Z]{9}$/.test(asin)) {
        ElMessage.warning(`样本 ASIN${slot.index} 应为10位且以 B 开头`);
        return;
      }
      if (seen.has(asin)) {
        ElMessage.warning(`样本 ASIN ${asin} 重复填写`);
        return;
      }
      seen.add(asin);
      sampleAsins.push({ sample_index: slot.index, asin });
    }
    if (!sampleAsins.length) {
      ElMessage.warning("请至少填写 1 个样本 ASIN");
      return;
    }
    payload.sample_asins = sampleAsins;
  } else {
    const brand = String(sampleForm.brand || "").trim();
    const title = String(sampleForm.title || "").trim();
    const points = sampleForm.points
      .map((item) => String(item || "").trim())
      .filter(Boolean);
    if (!brand && !title && !points.length) {
      ElMessage.warning("请至少填写样本品牌、样本标题或样本五点");
      return;
    }
    payload.sample_brand = brand;
    payload.sample_title = title;
    payload.sample_points = points;
  }

  const preview = {
    sample_source: payload.sample_source,
    sample_scrape_status:
      payload.sample_source === "样本ASIN处抓取" ? "idle" : "success",
    ai_listing_task_status: null,
    ai_listing_task_error: "",
    ai_listing_candidates: [],
    ai_listing_selected: null,
    ai_listing_selected_variant: null,
    has_manual_sample: payload.sample_source === "直接提供样本数据",
  };
  if (payload.sample_source === "样本ASIN处抓取") {
    const marketplaceByIndex = Object.fromEntries(
      sampleSlots.map((slot) => [slot.index, slot.marketplace]),
    );
    preview.sample_asins = payload.sample_asins.map((slot) => ({
      ...slot,
      marketplace: marketplaceByIndex[slot.sample_index] || "",
    }));
    preview.sample_data = [];
  } else {
    preview.sample_asins = [];
    preview.sample_data = [
      {
        sample_index: 0,
        source_type: "manual",
        asin: "",
        marketplace: "manual",
        brand: payload.sample_brand,
        title: payload.sample_title,
        points: payload.sample_points,
        status: "success",
        error_message: "",
      },
    ];
  }
  samplePreview.value = {
    ...samplePreview.value,
    [row.id]: preview,
  };

  sampleSaving.value = true;
  try {
    await updateAmazonProductSampleSource(row.id, payload);
    ElMessage.success("样本来源已更新，旧样本和旧 AI Listing 结果已失效");
    sampleDialogVisible.value = false;
    emit("refresh");
  } catch (error) {
    const nextPreview = { ...samplePreview.value };
    delete nextPreview[row.id];
    samplePreview.value = nextPreview;
    ElMessage.error(
      error.response?.data?.detail || error.message || "修改样本来源失败",
    );
  } finally {
    sampleSaving.value = false;
  }
}

async function beforeAiListingChange(row) {
  if (row.ai_listing === "开") return true;
  if (manualListingEnabled(row)) {
    ElMessage.warning("手动 Listing 数据模式下不能开启 AI Listing");
    return false;
  }
  if (
    row.sample_source === "样本ASIN处抓取" &&
    !(Array.isArray(row.sample_asins) && row.sample_asins.length)
  ) {
    ElMessage.warning("请先填写至少 1 个样本 ASIN，再开启 AI Listing 生成");
    return false;
  }
  if (
    row.sample_source === "直接提供样本数据" &&
    !row.has_manual_sample &&
    !manualSample(row)
  ) {
    ElMessage.warning("请先填写样本数据，再开启 AI Listing 生成");
    return false;
  }
  return true;
}

async function changeAiListing(row, value) {
  const previous = row.ai_listing || "";
  if (previous === value || row._ai_listing_saving) return;
  if (
    value === "开" &&
    row.sample_source === "样本ASIN处抓取" &&
    !(Array.isArray(row.sample_asins) && row.sample_asins.length)
  ) {
    ElMessage.warning("请先填写至少 1 个样本 ASIN，再开启 AI Listing 生成");
    return;
  }
  if (
    value === "开" &&
    row.sample_source === "直接提供样本数据" &&
    !row.has_manual_sample &&
    !manualSample(row)
  ) {
    ElMessage.warning("请先填写样本数据，再开启 AI Listing 生成");
    return;
  }
  localState.value = {
    ...localState.value,
    [row.id]: {
      ...(localState.value[row.id] || {}),
      ai_listing: value,
      _ai_listing_saving: true,
    },
  };
  try {
    const { data } = await updateAmazonProductAiListing(row.id, value);
    localState.value = {
      ...localState.value,
      [row.id]: {
        ...(localState.value[row.id] || {}),
        ai_listing: data?.ai_listing || value,
        ...(data?.ai_tasks_queued
          ? { ai_listing_task_status: "pending" }
          : {}),
        _ai_listing_saving: false,
      },
    };
    ElMessage.success(
      value === "开"
        ? data?.ai_tasks_queued
          ? `已开启 AI Listing 生成，并创建 ${data.ai_tasks_queued} 个任务`
          : "已开启 AI Listing 生成，等待样本就绪后创建任务"
        : "已关闭 AI Listing 生成",
    );
    emit("refresh");
  } catch (error) {
    localState.value = {
      ...localState.value,
      [row.id]: {
        ...(localState.value[row.id] || {}),
        ai_listing: previous,
        _ai_listing_saving: false,
      },
    };
    ElMessage.error(
      error.response?.data?.detail || error.message || "修改生成开关失败",
    );
  }
}

function generationStatusMeta(row) {
  return onlineStatusMeta(row.ai_listing_task_status);
}

function manualSample(row) {
  const samples = Array.isArray(row.sample_data) ? row.sample_data : [];
  return (
    samples.find(
      (sample) =>
        sample.source_type === "manual" &&
        (sample.brand || sample.title || (sample.points || []).length),
    ) || null
  );
}

function sampleContentComplete(row) {
  const sample = manualSample(row);
  if (!sample) return false;
  const points = Array.isArray(sample.points) ? sample.points : [];
  return (
    Boolean(String(sample.brand || "").trim()) &&
    Boolean(String(sample.title || "").trim()) &&
    Array.from({ length: 5 }, (_, index) =>
      String(points[index] || "").trim(),
    ).every(Boolean)
  );
}

function selectedListing(row) {
  return row.ai_listing_selected || null;
}

function listingForUpload(row) {
  return row.upload_listing || null;
}

function computeSelectionCellState(row) {
  if (["pending", "running"].includes(row.ai_listing_task_status)) {
    return {
      label: "等待中",
      type: "warning",
      disabled: true,
      action: "",
    };
  }
  if (selectedListing(row)) {
    return {
      label: "更换结果",
      type: "primary",
      disabled: false,
      action: "open",
    };
  }
  if (row.ai_listing_candidates?.length) {
    return {
      label: "选择结果",
      type: "primary",
      disabled: false,
      action: "open",
    };
  }
  if (row.ai_listing_task_status === "failed") {
    return {
      label: "查看并重试",
      type: "danger",
      disabled: false,
      action: "open",
    };
  }
  if (getDecision(row).canStart === "是") {
    return {
      label: "待创建",
      type: "info",
      disabled: true,
      action: "",
    };
  }
  return {
    label: "-",
    type: "info",
    disabled: true,
    action: "",
  };
}

function selectionCellState(row) {
  let state = selectionStateCache.get(row);
  if (!state) {
    state = computeSelectionCellState(row);
    selectionStateCache.set(row, state);
  }
  return state;
}

function handleSelectionAction(row) {
  if (selectionCellState(row).action === "open") {
    openListingDialog(row);
  }
}

function displayListing(row) {
  return selectedListing(row) || null;
}

const promptSectionMeta = [
  ["learning", "竞品学习"],
  ["title", "标题生成"],
  ["bullets", "五点生成"],
  ["keywords", "关键词生成"],
];

function promptObject(row) {
  const raw = promptPreviewCache[row.id] ?? row.ai_listing_prompt;
  if (!raw) return null;
  if (typeof raw === "object") return raw;
  try {
    return JSON.parse(raw);
  } catch {
    return null;
  }
}

async function loadPromptPreview(row) {
  if (
    !row?.id ||
    promptPreviewCache[row.id] ||
    promptPreviewLoading[row.id]
  ) {
    return;
  }
  promptPreviewLoading[row.id] = true;
  try {
    promptPreviewCache[row.id] = await fetchAmazonProductPrompt(row.id);
  } catch {
    promptPreviewCache[row.id] = {};
  } finally {
    promptPreviewLoading[row.id] = false;
  }
}

function promptSections(row) {
  const prompt = promptObject(row);
  if (!prompt || typeof prompt !== "object") return [];
  return promptSectionMeta
    .map(([key, label]) => ({
      key,
      label,
      text: String(prompt[key] || "")
        .replace(/\n{3,}/g, "\n\n")
        .trim(),
    }))
    .filter((section) => section.text);
}

function listingPoints(listing) {
  if (!listing) return [];
  if (Array.isArray(listing.points)) return listing.points;
  if (Array.isArray(listing.bullets)) return listing.bullets;
  return [];
}

function previewKeywordsText(listing) {
  const keywords = listing?.keywords;
  if (Array.isArray(keywords)) {
    return keywords
      .map((keyword) => String(keyword || "").trim())
      .filter(Boolean)
      .join("\n");
  }
  return String(keywords || "")
    .split(/\r?\n|、|，|,/)
    .map((keyword) => keyword.trim())
    .filter(Boolean)
    .join("\n");
}

const listingExportExpansions = {
  result_preview: [
    {
      key: "title",
      label: "标题",
      getValue: (row) => displayListing(row)?.title || "",
    },
    ...Array.from({ length: 5 }, (_, index) => ({
      key: `point_${index + 1}`,
      label: `五点${index + 1}`,
      getValue: (row) =>
        listingPoints(displayListing(row))[index] || "",
    })),
    {
      key: "keywords",
      label: "ST",
      getValue: (row) => previewKeywordsText(displayListing(row)),
    },
  ],
};

function rowSamples(row) {
  const samples = Array.isArray(row.sample_data) ? row.sample_data : [];
  return samples
    .filter(
      (sample) =>
        sample &&
        (sample.brand ||
          sample.title ||
          (Array.isArray(sample.points) && sample.points.length)),
    )
    .slice(0, 8);
}

function sampleSourceLabel(sample) {
  if (sample?.source_type === "manual") return "运营提供";
  if (sample?.source_type === "asin") {
    return sample.marketplace
      ? `ASIN 抓取（${String(sample.marketplace).toUpperCase()}）`
      : "ASIN 抓取";
  }
  return sample?.source_type || "样本";
}

const sampleTranslations = reactive({});
const sampleTranslationStates = reactive({});

function sampleTranslationKey(row, sample, index) {
  const sampleKey = sample?.sample_index ?? sample?.asin ?? index;
  return `${row.id}:${sampleKey}`;
}

function sampleTranslationOf(row, sample, index) {
  return sampleTranslations[sampleTranslationKey(row, sample, index)] || null;
}

function sampleTranslationStateOf(row) {
  return sampleTranslationStates[row.id] || null;
}

function sampleTranslationLabel(row) {
  const state = sampleTranslationStateOf(row)?.state;
  if (state === "success") return "重新翻译";
  if (state === "error") return "重试翻译";
  return "谷歌翻译";
}

async function translateRowSamples(row) {
  const samples = rowSamples(row);
  if (!samples.length) return;
  if (sampleTranslationStateOf(row)?.state === "loading") return;

  sampleTranslationStates[row.id] = { state: "loading" };
  const results = await Promise.allSettled(
    samples.map(async (sample, index) => {
      const points = Array.isArray(sample.points) ? sample.points : [];
      const [title, translatedPoints] = await Promise.all([
        translateEnglishLines([sample.title || ""]),
        translateEnglishLines(points),
      ]);
      return {
        key: sampleTranslationKey(row, sample, index),
        title: title[0] || "",
        points: translatedPoints.filter(Boolean),
      };
    }),
  );

  let successCount = 0;
  let firstError = null;
  results.forEach((result) => {
    if (result.status === "fulfilled") {
      sampleTranslations[result.value.key] = result.value;
      successCount += 1;
    } else if (!firstError) {
      firstError = result.reason;
    }
  });

  if (successCount) {
    sampleTranslationStates[row.id] = { state: "success" };
    return;
  }
  sampleTranslationStates[row.id] = { state: "error" };
  ElMessage.error(
    firstError?.message || "谷歌翻译暂时不可用，请稍后重试",
  );
}

function updateListingPopoverPlacement(event) {
  const reference = event?.currentTarget;
  const tableBody = reference
    ?.closest(".ai-listing-table")
    ?.querySelector(".el-table__body-wrapper");
  const row = reference?.closest("tr");
  if (!tableBody || !row) return;

  const bodyRect = tableBody.getBoundingClientRect();
  const rowRect = row.getBoundingClientRect();
  const relativeY =
    (rowRect.top + rowRect.height / 2 - bodyRect.top) / bodyRect.height;
  if (relativeY < 1 / 3) {
    listingPopoverPlacement.value = "left-start";
  } else if (relativeY > 2 / 3) {
    listingPopoverPlacement.value = "left-end";
  } else {
    listingPopoverPlacement.value = "left";
  }
}

function hasListingData(row) {
  return Boolean(listingForUpload(row));
}

function listingDataLabel(row) {
  return hasListingData(row) ? "已确认" : "未确认";
}

function onlineStatusFilterCode(label) {
  return {
    未开始: "idle",
    等待中: "pending",
    进行中: "running",
    成功: "success",
    部分成功: "partial",
    失败: "failed",
  }[label] || "";
}

const listingFilterConfig = productFilterConfig([
  { key: "productType", label: "新/老品", width: "100px" },
  { key: "sampleStatus", label: "样本抓取", width: "120px" },
  { key: "taskStatus", label: "AI生成结果", width: "130px" },
  { key: "listingData", label: "确认结果", width: "120px" },
]);
const listingSearchOptions = [
  { label: "MSKU", value: "msku" },
  { label: "中文核心关键词", value: "chinese_keyword" },
  { label: "英文核心关键词", value: "english_keyword" },
  { label: "品牌", value: "brand" },
];

const filterState = reactive({
  importDate: "",
  ownerName: "",
  department: "",
  groupName: "",
  store: "",
  country: "",
  productType: "",
  sampleStatus: "",
  taskStatus: "",
  listingData: "",
});

const searchType = ref("msku");
const searchText = ref("");
const batchSearchApplied = ref("");

function handleSearchInput(value) {
  if (value) batchSearchApplied.value = "";
}

function filterLabel(value) {
  const text = String(value ?? "").trim();
  return text || "-";
}

function filterOptionsOf(values) {
  return Array.from(new Set(values.map(filterLabel))).sort((a, b) =>
    a.localeCompare(b, "zh-CN", { numeric: true }),
  );
}

const filterGetters = {
  importDate: (row) => formatDateOnly(row.date_time),
  ownerName: (row) => row.owner_name,
  department: (row) => row.department,
  groupName: (row) => row.group_name,
  store: (row) => row.store,
  country: (row) => row.country,
  productType: (row) => row.product_type,
  sampleStatus: (row) => onlineStatusMeta(row.sample_scrape_status).label,
  taskStatus: (row) => generationStatusMeta(row).label,
  listingData: (row) => listingDataLabel(row),
};

const filterOptionCache = reactive(
  Object.fromEntries(Object.keys(filterGetters).map((key) => [key, new Set()])),
);

function replaceFilterState(nextFilters) {
  mergeFilterState(filterState, nextFilters);
}

watch(
  tableRows,
  (rows) => {
    for (const row of rows) {
      for (const [key, getter] of Object.entries(filterGetters)) {
        filterOptionCache[key].add(filterLabel(getter(row)));
      }
    }
  },
  { immediate: true },
);

const filterFacetSignature = computed(() =>
  JSON.stringify({
    ...filterState,
    searchType: searchType.value,
    searchText: searchText.value,
  }),
);
const filterOptions = shallowRef({});

function rebuildFilterOptions() {
  const remoteRows = remoteFilterRows.value;
  if (remoteRows === null) {
    filterOptions.value = Object.fromEntries(
      Object.entries(filterOptionCache).map(([key, values]) => [
        key,
        filterOptionsOf(
          Array.from(values).filter((value) => value !== "-"),
        ),
      ]),
    );
    return;
  }
  const normalizedRows = remoteRows.map((row) => ({
    ...row,
    department: row.department,
    groupName: row.groupName,
    country: row.country,
    sampleStatus: onlineStatusMeta(row.sampleStatus).label,
    taskStatus: onlineStatusMeta(row.taskStatus).label,
  }));
  filterOptions.value = buildFacetedFilterOptions(
    normalizedRows,
    filterState,
    Object.keys(filterGetters),
    {
      searchType: searchType.value,
      searchText: searchText.value,
    },
  );
}

function scheduleFilterOptionsRebuild() {
  if (filterOptionsTimer) clearTimeout(filterOptionsTimer);
  filterOptionsTimer = window.setTimeout(
    () => {
      filterOptionsTimer = null;
      rebuildFilterOptions();
    },
    String(searchText.value || "").trim() ? 180 : 40,
  );
}

watch(
  [remoteFilterRows, filterFacetSignature],
  scheduleFilterOptionsRebuild,
  { immediate: true },
);
watch(tableRows, () => {
  if (remoteFilterRows.value === null) scheduleFilterOptionsRebuild();
});

const pagedRows = computed(() => {
  return tableRows.value;
});

const filterSignature = computed(() =>
  JSON.stringify({
    ...filterState,
    searchType: searchType.value,
    searchText: searchText.value,
    batchSearchApplied: batchSearchApplied.value,
  }),
);

function buildFilterQuery() {
  return Object.fromEntries(
    Object.entries({
      import_date: filterState.importDate || undefined,
      owner_name: filterState.ownerName || undefined,
      department: filterState.department || undefined,
      group_name: filterState.groupName || undefined,
      store: filterState.store || undefined,
      country: filterState.country || undefined,
      product_type: filterState.productType || undefined,
      brand: filterState.brand || undefined,
      sample_status:
        onlineStatusFilterCode(filterState.sampleStatus) || undefined,
      task_status:
        onlineStatusFilterCode(filterState.taskStatus) || undefined,
      listing_data: filterState.listingData || undefined,
      search_field: searchType.value,
      search: searchText.value.trim() || undefined,
      batch_search: batchSearchApplied.value.trim() || undefined,
    }).filter(([, value]) => value !== undefined),
  );
}

watch(filterSignature, () => {
  tableRef.value?.setScrollTop?.(0);
  emit("filterChange", buildFilterQuery());
});

async function loadExportRows(onProgress) {
  const result = await fetchAllAmazonProductPages({
    filters: buildFilterQuery(),
    view: "temp-sheet",
    onProgress,
  });
  return {
    ...result,
    rows: result.rows.map(enrichListingProduct),
  };
}

watch(
  () => props.currentPage,
  () => tableRef.value?.setScrollTop?.(0),
);

function resetFilters() {
  Object.keys(filterState).forEach((key) => {
    filterState[key] = "";
  });
  searchType.value = "msku";
  batchSearchApplied.value = "";
  searchText.value = "";
}

function normalizeCandidates(candidates) {
  if (!Array.isArray(candidates)) return [];
  return candidates.map((candidate, index) => {
    const keywords = Array.isArray(candidate.keywords)
      ? candidate.keywords.map((keyword) => String(keyword).trim()).filter(Boolean)
      : [];
    const bullets = Array.isArray(candidate.bullets)
      ? candidate.bullets
          .slice(0, 5)
          .map((bullet) => String(bullet ?? "").trim())
      : [];
    const bulletsText = Array.from(
      { length: 5 },
      (_, bulletIndex) => bullets[bulletIndex] ?? "",
    ).join("\n");
    return {
      index: Number(candidate.index) || index + 1,
      title: candidate.title || "",
      bullets,
      bulletsText,
      keywords,
      keywordText: keywords.join("\n"),
      needsManualAdjustment: Boolean(
        candidate.needs_manual_adjustment,
      ),
      generationIssues: Array.isArray(candidate.generation_issues)
        ? candidate.generation_issues
            .map((issue) =>
              typeof issue === "string"
                ? {
                    section: "生成校验",
                    kind: "generation-validation",
                    message: issue,
                  }
                : issue,
            )
            .filter((issue) => issue?.message)
        : [],
      chineseTitle: "",
      chineseBullets: [],
      chineseKeywords: [],
      translationState: "idle",
      translationError: "",
    };
  });
}

function candidateKeywords(candidate) {
  if (editingCandidate.value === candidate?.index) {
    return parseKeywordText(candidate?.keywordText)
  }
  return Array.isArray(candidate?.keywords) ? candidate.keywords : []
}

function candidateValidation(candidate) {
  return validateListingCandidate(
    {
      title: candidate?.title,
      bullets: candidate?.bullets,
      keywords: candidateKeywords(candidate),
      needs_manual_adjustment: Boolean(
        candidate?.needsManualAdjustment,
      ),
      generation_issues: candidate?.generationIssues || [],
    },
    validationConfig.value,
  )
}

function syncCandidateKeywords(candidate) {
  if (!candidate) return;
  const keywords = parseKeywordText(candidate.keywordText);
  candidate.keywords = keywords;
  candidate.keywordText = keywords.join("\n");
}

function syncCandidateBullets(candidate, value = candidate?.bulletsText) {
  if (!candidate) return;
  const lines = String(value ?? "")
    .replace(/\r\n?/g, "\n")
    .split("\n")
    .slice(0, 5);
  candidate.bullets = Array.from({ length: 5 }, (_, index) =>
    String(lines[index] ?? "").trim(),
  );
  candidate.bulletsText = lines.join("\n");
}

function setLocalListing(productId, patch) {
  localState.value = {
    ...localState.value,
    [productId]: {
      ...(localState.value[productId] || {}),
      ...patch,
    },
  };
}

function openListingDialog(row) {
  dialogProduct.value = row;
  dialogVisible.value = true;
  dialogError.value = row.ai_listing_task_error || "";
  editingCandidate.value = null;
  dialogCandidates.value = normalizeCandidates(row.ai_listing_candidates);
  Object.assign(
    dialogSelection,
    createListingMixSelection(
      dialogCandidates.value,
      row.ai_listing_selected,
      row.ai_listing_selected_variant,
    ),
  );
  void loadValidationConfig();
  requestDialogTranslations();
}

function selectListingComponent(component, candidateIndex) {
  const key = {
    title: "titleIndex",
    bullets: "bulletsIndex",
    keywords: "keywordsIndex",
  }[component];
  if (key) dialogSelection[key] = candidateIndex;
}

function selectedCandidateParts(candidate) {
  return [
    dialogSelection.titleIndex === candidate.index ? "标题" : "",
    dialogSelection.bulletsIndex === candidate.index ? "五点" : "",
    dialogSelection.keywordsIndex === candidate.index ? "ST 词" : "",
  ].filter(Boolean);
}

function translationButtonLabel(candidate) {
  if (candidate.translationState === "success") return "重新翻译";
  if (candidate.translationState === "error") return "重试翻译";
  return "谷歌翻译";
}

async function translateCandidate(candidate, { silent = false, runId = dialogTranslationRunId } = {}) {
  if (!candidate || candidate.translationState === "loading") return;

  candidate.translationState = "loading";
  candidate.translationError = "";
  try {
    const [title, bullets, keywords] = await Promise.all([
      translateEnglishLines([candidate.title]),
      translateEnglishLines(candidate.bullets),
      translateEnglishLines(candidate.keywords, { required: false }),
    ]);
    if (runId !== dialogTranslationRunId || !dialogVisible.value) return;

    candidate.chineseTitle = title[0] || "";
    candidate.chineseBullets = bullets;
    candidate.chineseKeywords = keywords.filter(Boolean);
    candidate.translationState = "success";
  } catch (error) {
    if (runId !== dialogTranslationRunId) return;

    candidate.translationState = "error";
    candidate.translationError = "谷歌翻译暂时不可用";
    if (!silent) {
      ElMessage.error(
        error.message || "谷歌翻译暂时不可用，请稍后重试",
      );
    }
  }
}

function requestDialogTranslations() {
  const runId = ++dialogTranslationRunId;
  dialogCandidates.value.forEach((candidate) => {
    void translateCandidate(candidate, { silent: true, runId });
  });
}

function toggleCandidateEdit(index) {
  const currentIndex = editingCandidate.value;
  if (currentIndex !== null) {
    const currentCandidate = dialogCandidates.value.find(
      (candidate) => candidate.index === currentIndex,
    );
    syncCandidateKeywords(currentCandidate);
    syncCandidateBullets(currentCandidate);
  }
  editingCandidate.value = editingCandidate.value === index ? null : index;
}

async function retryGeneration() {
  if (!canGenerateAi.value) return;
  const row = dialogProduct.value;
  if (!row || dialogLoading.value) return;
  dialogLoading.value = true;
  dialogError.value = "";
  try {
    await retryAmazonListing(row.id);
    dialogVisible.value = false;
    ElMessage.success("已重新创建生成任务，请稍候");
    emit("refresh");
  } catch (error) {
    dialogError.value =
      error.response?.data?.detail ||
      error.response?.data?.message ||
      error.message ||
      "创建生成任务失败";
  } finally {
    dialogLoading.value = false;
  }
}

async function applyListingSelection() {
  if (!canSelectListing.value) return;
  const row = dialogProduct.value;
  if (!row) return;
  dialogCandidates.value.forEach((candidate) => {
    syncCandidateKeywords(candidate);
    syncCandidateBullets(candidate);
  });
  const selection = composeListingMix(
    dialogCandidates.value,
    dialogSelection,
  );
  if (!selection.title || !selection.bullets.length || !selection.keywords.length) {
    ElMessage.warning("当前组合缺少标题、五点描述或 ST 词");
    return;
  }

  const validation = validateListingCandidate(
    selection,
    validationConfig.value,
  );
  if (!validation.valid) {
    const preview = validation.issues
      .slice(0, 6)
      .map((issue) => `• ${issue.message}`)
      .join("\n");
    const remaining = validation.issues.length - 6;
    try {
      await ElMessageBox.confirm(
        `${preview}${remaining > 0 ? `\n• 另有 ${remaining} 项` : ""}`,
        "当前混选 Listing 仍有校验提示",
        {
          confirmButtonText: "仍然写入",
          cancelButtonText: "继续微调",
          type: "warning",
        },
      );
    } catch {
      return;
    }
  }

  try {
    const variantIndex =
      selection.component_sources.title ||
      dialogCandidates.value[0]?.index ||
      1;
    const response = await selectAmazonListing(
      row.id,
      variantIndex,
      selection,
    );
    setLocalListing(row.id, {
      ai_listing_selected: response.data.selected,
      ai_listing_selected_variant:
        response.data.selected?.component_sources?.title || variantIndex,
    });
    dialogVisible.value = false;
    ElMessage.success("已写入混选 AI Listing 结果");
    emit("refresh");
  } catch (error) {
    dialogError.value =
      error.response?.data?.detail ||
      error.response?.data?.message ||
      error.message ||
      "保存选择结果失败";
  }
}
</script>

<template>
  <div class="ai-listing-sheet">
    <AmazonListingFilterBar
      :filters="filterState"
      :filter-config="listingFilterConfig"
      :options="filterOptions"
      :search-options="listingSearchOptions"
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
        <div class="listing-toolbar-actions">
          <OnlineTableTools
            v-model:hidden-keys="listingHiddenColumns"
            v-model:export-hidden-keys="listingExportHiddenColumns"
            v-model:pinned-keys="listingPinnedColumns"
            v-model:right-pinned-keys="listingRightPinnedColumns"
            v-model:column-order="listingColumnOrder"
            :default-pinned-keys="listingDefaultPinnedColumns"
            :default-right-pinned-keys="
              listingDefaultRightPinnedColumns
            "
            :default-column-order="listingDefaultColumnOrder"
            :columns="listingColumnOptions"
            :export-columns="listingExportColumnOptions"
            :export-presets="listingExportPresets"
            :export-expansions="listingExportExpansions"
            :rows="tableRows"
            :total-rows="totalRows"
            :get-value="listingExportValue"
            :load-rows="loadExportRows"
            template-key="temp-sheet"
            file-name="AI-Listing生成"
            sheet-name="AI Listing 生成"
          />
        </div>
      </template>
    </AmazonListingFilterBar>

    <el-alert
      v-if="aiBalanceAlert"
      :title="aiBalanceAlert.title"
      :description="aiBalanceAlert.description"
      :type="aiBalanceAlert.type"
      :closable="false"
      show-icon
      class="ai-balance-alert"
    />

    <el-table
      ref="tableRef"
      v-online-row-selection
      v-online-column-resize
      :data="pagedRows"
      row-key="id"
      height="100%"
      scrollbar-always-on
      border
      table-layout="fixed"
      class="ai-listing-table"
      empty-text="暂无商品数据"
    >
      <el-table-column
        v-if="isListingColumnVisible('id')"
        prop="id"
        label="ID"
        width="72"
        align="center"
        :fixed="isListingColumnFixed('id')"
      />
      <el-table-column
        v-if="isListingColumnVisible('date_time')"
        label="导入日期"
        width="110"
        align="center"
        :fixed="isListingColumnFixed('date_time')"
      >
        <template #default="{ row }">
          {{ formatDateOnly(row.date_time) || "-" }}
        </template>
      </el-table-column>
      <el-table-column
        v-if="isListingColumnVisible('msku')"
        label="MSKU"
        width="220"
        :fixed="isListingColumnFixed('msku')"
      >
        <template #default="{ row }">
          <div class="import-status-msku-cell">
            <span class="import-status-msku-text">
              {{ row.msku || "-" }}
            </span>
            <el-tooltip
              v-if="row.import_status !== '可导入'"
              :content="`导入状态：${row.import_status || '异常'}`"
              placement="top"
            >
              <el-icon class="import-status-warning">
                <WarningFilled />
              </el-icon>
            </el-tooltip>
          </div>
        </template>
      </el-table-column>
      <el-table-column
        v-if="isListingColumnVisible('owner_name')"
        prop="owner_name"
        label="归属人"
        width="110"
        :fixed="isListingColumnFixed('owner_name')"
      />
      <el-table-column
        v-if="isListingColumnVisible('department')"
        prop="department"
        label="部门"
        width="130"
        :fixed="isListingColumnFixed('department')"
      />
      <el-table-column
        v-if="isListingColumnVisible('group_name')"
        prop="group_name"
        label="组名"
        width="80"
        align="center"
        :fixed="isListingColumnFixed('group_name')"
      />
      <el-table-column
        v-if="isListingColumnVisible('store')"
        prop="store"
        label="店铺"
        width="140"
        :fixed="isListingColumnFixed('store')"
      />
      <el-table-column
        v-if="isListingColumnVisible('country')"
        prop="country"
        label="国家"
        width="90"
        align="center"
        :fixed="isListingColumnFixed('country')"
      />
      <el-table-column
        v-if="isListingColumnVisible('product_type')"
        prop="product_type"
        label="新/老品"
        width="90"
        align="center"
        :fixed="isListingColumnFixed('product_type')"
      />
      <el-table-column
        v-if="isListingColumnVisible('chinese_keyword')"
        prop="chinese_keyword"
        label="中文核心关键词"
        width="170"
        :fixed="isListingColumnFixed('chinese_keyword')"
      />
      <el-table-column
        v-if="isListingColumnVisible('english_keyword')"
        prop="english_keyword"
        label="英文核心关键词"
        width="220"
        :fixed="isListingColumnFixed('english_keyword')"
      />
      <el-table-column
        v-if="isListingColumnVisible('brand')"
        prop="brand"
        label="品牌"
        width="120"
        :fixed="isListingColumnFixed('brand')"
      />
      <el-table-column
        v-for="attribute in visibleProductAttributeColumns"
        :key="attribute.prop"
        :prop="attribute.prop"
        :label="attribute.label"
        :align="attribute.align"
        :width="attribute.width"
        :fixed="
          isListingColumnFixed(`attribute:${attribute.prop}`)
        "
      >
        <template #default="{ row }">
          {{ row[attribute.prop] ?? "" }}
        </template>
      </el-table-column>
      <el-table-column
        v-if="isListingColumnVisible('ai_listing')"
        prop="ai_listing"
        label="生成开关"
        width="150"
        align="center"
        :fixed="isListingColumnFixed('ai_listing')"
      >
        <template #default="{ row }">
          <div class="ai-listing-switch-cell">
            <el-switch
              :model-value="row.ai_listing === '开'"
              :loading="Boolean(row._ai_listing_saving)"
              :disabled="
                Boolean(row._ai_listing_saving) ||
                  !canUpdateAiSwitch ||
                  manualListingEnabled(row)
              "
              :before-change="() => beforeAiListingChange(row)"
              size="small"
              style="--el-switch-on-color: #3f9c5a"
              @change="(value) => changeAiListing(row, value ? '开' : '关')"
            />
            <span
              class="ai-listing-switch-text"
              :class="{ 'is-on': row.ai_listing === '开' }"
            >
              {{ row.ai_listing || "-" }}
            </span>
          </div>
        </template>
      </el-table-column>
      <el-table-column
        v-if="isListingColumnVisible('sample_status')"
        prop="sample_scrape_status"
        label="样本抓取"
        width="120"
        align="center"
        :fixed="isListingColumnFixed('sample_status')"
      >
        <template #default="{ row }">
          <span class="table-status-cell">
            <el-tag
              :type="onlineStatusMeta(row.sample_scrape_status).type"
              effect="plain"
            >
              {{ onlineStatusMeta(row.sample_scrape_status).label }}
            </el-tag>
          </span>
        </template>
      </el-table-column>

      <el-table-column
        v-if="canViewSample && isListingColumnVisible('sample_preview')"
        label="样本预览"
        width="300"
        :fixed="isListingColumnFixed('sample_preview')"
      >
        <template #default="{ row }">
          <el-popover
            v-if="rowSamples(row).length"
            :placement="listingPopoverPlacement"
            :width="620"
            trigger="hover"
            :show-after="200"
            popper-class="ai-listing-detail-popover"
          >
            <template #reference>
              <div
                class="listing-preview"
                data-rich-preview
                @mouseenter="updateListingPopoverPlacement"
              >
                <span class="listing-preview-brand">
                  {{
                    rowSamples(row)[0].brand ||
                      `样本 ${rowSamples(row)[0].sample_index || 1}`
                  }}
                </span>
                <span class="listing-preview-title">
                  {{
                    rowSamples(row)[0].title ||
                      `共 ${rowSamples(row).length} 条样本，悬停查看`
                  }}
                </span>
              </div>
            </template>

            <div class="listing-popover-content">
              <div class="listing-popover-heading sample-preview-heading">
                <span>样本数据（{{ rowSamples(row).length }} 条）</span>
                <span
                  v-if="row.sample_scrape_status === 'success'"
                  class="sample-preview-translate"
                >
                  <span
                    v-if="sampleTranslationStateOf(row)?.state === 'success'"
                    class="sample-preview-translation-status"
                  >
                    已翻译
                  </span>
                  <span
                    v-else-if="sampleTranslationStateOf(row)?.state === 'error'"
                    class="sample-preview-translation-status is-error"
                  >
                    翻译失败
                  </span>
                  <el-button
                    link
                    type="primary"
                    size="small"
                    :loading="sampleTranslationStateOf(row)?.state === 'loading'"
                    @click="translateRowSamples(row)"
                  >
                    {{ sampleTranslationLabel(row) }}
                  </el-button>
                </span>
              </div>
              <div class="sample-preview-list">
                <section
                  v-for="(sample, sampleIndex) in rowSamples(row)"
                  :key="`${sample.sample_index || sampleIndex}-${sample.asin || ''}`"
                  class="sample-preview-item"
                >
                  <div class="listing-popover-line">
                    <span>样本 {{ sampleIndex + 1 }}：</span>
                    {{ sampleSourceLabel(sample) }}
                    <template v-if="sample.asin">
                      · {{ sample.asin }}
                    </template>
                  </div>
                  <div class="listing-popover-line">
                    <span>品牌：</span>{{ sample.brand || "-" }}
                  </div>
                  <div class="listing-popover-line">
                    <span>标题：</span>{{ sample.title || "-" }}
                  </div>
                  <div
                    v-if="sampleTranslationOf(row, sample, sampleIndex)?.title"
                    class="listing-popover-line sample-preview-translated"
                  >
                    <span>中文标题：</span>
                    {{ sampleTranslationOf(row, sample, sampleIndex).title }}
                  </div>
                  <div class="listing-popover-line listing-popover-bullets">
                    <span>五点：</span>
                    <ol v-if="sample.points?.length">
                      <li
                        v-for="(point, pointIndex) in sample.points"
                        :key="`${sampleIndex}-${pointIndex}`"
                      >
                        {{ point }}
                        <div
                          v-if="sampleTranslationOf(row, sample, sampleIndex)?.points?.[pointIndex]"
                          class="sample-preview-point-translation"
                        >
                          {{
                            sampleTranslationOf(row, sample, sampleIndex).points[
                              pointIndex
                            ]
                          }}
                        </div>
                      </li>
                    </ol>
                    <em v-else>暂无五点描述</em>
                  </div>
                  <div
                    v-if="sample.error_message"
                    class="sample-preview-error"
                  >
                    {{ sample.error_message }}
                  </div>
                </section>
              </div>
            </div>
          </el-popover>

          <span
            v-else-if="['pending', 'running'].includes(row.sample_scrape_status)"
            class="listing-result-waiting"
          >
            正在抓取样本…
          </span>
          <span
            v-else-if="row.sample_scrape_status === 'failed'"
            class="listing-result-error"
          >
            样本抓取失败
          </span>
          <span v-else class="listing-result-empty">-</span>
        </template>
      </el-table-column>

      <el-table-column
        v-if="
          canEditSampleSource &&
            canViewSample &&
            isListingColumnVisible('sample_source')
        "
        label="样本来源调整"
        width="180"
        align="center"
        :fixed="isListingColumnFixed('sample_source')"
      >
        <template #default="{ row }">
          <div class="sample-source-actions">
            <span class="sample-source-label">{{ productSampleSourceLabel(row) }}</span>
            <el-button
              v-if="canEditSampleSource"
              link
              type="primary"
              @click="openSampleDialog(row)"
            >
              调整
            </el-button>
          </div>
        </template>
      </el-table-column>

      <el-table-column
        v-if="isListingColumnVisible('decision')"
        label="判断说明"
        width="320"
        :fixed="isListingColumnFixed('decision')"
      >
        <template #default="{ row }">
          <span
            :class="{
              'decision-reason-error': getDecision(row).canContinue !== '是',
            }"
          >
            {{ getDecision(row).reason }}
          </span>
        </template>
      </el-table-column>

      <el-table-column
        v-if="canViewPrompt && isListingColumnVisible('prompt_preview')"
        label="Prompt预览"
        width="120"
        align="center"
        :fixed="isListingColumnFixed('prompt_preview')"
      >
        <template #default="{ row }">
          <el-popover
            :placement="listingPopoverPlacement"
            :width="620"
            trigger="hover"
            :show-after="200"
            popper-class="ai-listing-detail-popover"
          >
            <template #reference>
              <div
                class="prompt-preview-trigger"
                data-rich-preview
                @mouseenter="
                  updateListingPopoverPlacement($event);
                  loadPromptPreview(row);
                "
              >
                查看 Prompt
              </div>
            </template>
            <div
              v-loading="promptPreviewLoading[row.id]"
              class="listing-popover-content prompt-preview-content"
            >
              <div class="listing-popover-heading">
                AI Listing Prompt
              </div>
              <section
                v-for="section in promptSections(row)"
                :key="section.key"
                class="prompt-preview-section"
              >
                <h4>{{ section.label }}</h4>
                <pre class="prompt-preview-text">{{ section.text }}</pre>
              </section>
              <em
                v-if="!promptPreviewLoading[row.id] && !promptSections(row).length"
              >
                暂无 Prompt
              </em>
            </div>
          </el-popover>
        </template>
      </el-table-column>
      <el-table-column
        v-if="isListingColumnVisible('generation_status')"
        label="AI生成结果"
        width="130"
        align="center"
        :fixed="isListingColumnFixed('generation_status')"
      >
        <template #default="{ row }">
          <span class="table-status-cell">
            <el-tag :type="generationStatusMeta(row).type" effect="plain">
              {{ generationStatusMeta(row).label }}
            </el-tag>
          </span>
        </template>
      </el-table-column>
      <el-table-column
        v-if="canViewListing && isListingColumnVisible('result_selection')"
        label="结果选择"
        width="120"
        align="center"
        :fixed="isListingColumnFixed('result_selection')"
      >
        <template #default="{ row }">
          <div class="listing-selection-cell">
            <el-button
              link
              class="listing-selection-button"
              :type="selectionCellState(row).type"
              :disabled="
                selectionCellState(row).disabled ||
                  !canSelectListing
              "
              @click="handleSelectionAction(row)"
            >
              {{ selectionCellState(row).label }}
            </el-button>
          </div>
        </template>
      </el-table-column>

      <el-table-column
        v-if="canViewListing && isListingColumnVisible('result_preview')"
        label="结果预览"
        width="360"
        :fixed="isListingColumnFixed('result_preview')"
      >
        <template #default="{ row }">
          <el-popover
            v-if="displayListing(row)"
            :placement="listingPopoverPlacement"
            :width="620"
            trigger="hover"
            :show-after="200"
            popper-class="ai-listing-detail-popover"
          >
            <template #reference>
              <div
                class="listing-preview"
                data-rich-preview
                @mouseenter="updateListingPopoverPlacement"
              >
                <span class="listing-preview-title">
                  {{ displayListing(row).title || "暂无标题" }}
                </span>
              </div>
            </template>

            <div class="listing-popover-content">
              <div class="listing-popover-heading">
                AI 生成结果
              </div>
              <div class="listing-popover-line">
                <span>当前产品标题：</span>
                {{ displayListing(row).title || "-" }}
              </div>
              <div class="listing-popover-line listing-popover-bullets">
                <span>当前产品五点：</span>
                <ol v-if="listingPoints(displayListing(row)).length">
                  <li
                    v-for="point in listingPoints(displayListing(row))"
                    :key="point"
                  >
                    {{ point }}
                  </li>
                </ol>
                <em v-else>暂无五点描述</em>
              </div>
              <div class="listing-popover-line">
                <span>当前产品 ST 词：</span>
                {{
                  (displayListing(row).keywords || []).join("、") ||
                    "暂无 ST 词"
                }}
              </div>
            </div>
          </el-popover>

          <template v-else-if="row.ai_listing_candidates?.length">
            <span class="listing-result-hint">
              已生成 {{ row.ai_listing_candidates.length }} 份候选，待选择
            </span>
          </template>

          <span
            v-else-if="['pending', 'running'].includes(row.ai_listing_task_status)"
            class="listing-result-waiting"
          >
            后台生成中，请稍候…
          </span>

          <span
            v-else-if="row.ai_listing_task_status === 'failed'"
            class="listing-result-error"
          >
            生成失败
          </span>

          <span
            v-else-if="getDecision(row).canStart === '是'"
            class="listing-result-hint"
          >
            等待创建生成任务
          </span>

          <span v-else class="listing-result-empty">-</span>
        </template>
      </el-table-column>

      <el-table-column
        v-if="canViewListing && isListingColumnVisible('confirmed')"
        label="确认结果"
        width="130"
        align="center"
        :fixed="isListingColumnFixed('confirmed')"
      >
        <template #default="{ row }">
          <span class="table-status-cell">
            <el-tag
              :type="hasListingData(row) ? 'success' : 'info'"
              effect="plain"
            >
              {{ listingDataLabel(row) }}
            </el-tag>
          </span>
        </template>
      </el-table-column>
      <el-table-column
        label=""
        min-width="1"
        class-name="online-table-flex-spacer"
      />
    </el-table>

    <el-dialog
      v-model="dialogVisible"
      :title="`AI Listing 生成 · ${dialogProduct?.msku || ''}`"
      width="min(1220px, 92vw)"
      class="ai-listing-dialog"
      align-center
      :close-on-click-modal="false"
    >
      <div v-loading="dialogLoading" class="ai-listing-dialog-body">
        <div class="ai-dialog-toolbar">
          <div>
            <strong>自由组合标题、五点和 ST 词</strong>
            <span>每个区块都可独立选择来源，例如第 1 份标题 + 第 2 份五点 + 第 1 份 ST 词。</span>
          </div>
          <el-button
            v-if="
              canGenerateAi &&
                ['success', 'failed'].includes(dialogProduct?.ai_listing_task_status)
            "
            :loading="dialogLoading"
            @click="retryGeneration"
          >
            重新生成
          </el-button>
        </div>

        <el-alert
          v-if="dialogError"
          :title="dialogError"
          type="error"
          :closable="false"
          show-icon
        />

        <div v-if="dialogCandidates.length" class="ai-candidate-grid">
          <article
            v-for="candidate in dialogCandidates"
            :key="candidate.index"
            class="ai-candidate-card"
          >
            <header>
              <div>
                <strong>第 {{ candidate.index }} 份</strong>
                <el-tag
                  v-for="part in selectedCandidateParts(candidate)"
                  :key="`${candidate.index}-${part}`"
                  type="success"
                  effect="plain"
                  size="small"
                >
                  {{ part }}已选
                </el-tag>
                <el-tag
                  :type="
                    candidateValidation(candidate).valid
                      ? 'success'
                      : candidateValidation(candidate).hasErrors
                        ? 'warning'
                        : 'info'
                  "
                  effect="plain"
                  size="small"
                >
                  {{
                    candidateValidation(candidate).valid
                      ? "校验通过"
                      : candidateValidation(candidate).hasErrors
                        ? "需微调"
                        : "轻微提示"
                  }}
                </el-tag>
                <span
                  :class="{
                    'is-invalid':
                      candidateValidation(candidate).title.hasErrors,
                    'is-notice':
                      !candidateValidation(candidate).title.hasErrors &&
                      candidateValidation(candidate).title.notices.length,
                  }"
                >
                  标题 {{ candidateValidation(candidate).title.length }}/{{
                    validationConfig.limits.title_min_chars
                  }}–{{ validationConfig.limits.title_max_chars }}
                </span>
                <span
                  :class="{
                    'is-invalid':
                      candidateValidation(candidate).keywords.hasErrors,
                    'is-notice':
                      !candidateValidation(candidate).keywords.hasErrors &&
                      candidateValidation(candidate).keywords.notices.length,
                  }"
                >
                  ST {{ candidateKeywords(candidate).length }} 个 ·
                  {{ candidateValidation(candidate).keywords.totalCharacters }}/{{
                    validationConfig.limits.st_total_min_chars
                  }}–{{
                    validationConfig.limits.st_total_max_chars
                  }} 字符
                </span>
                <span
                  :class="{
                    'is-invalid':
                      candidateValidation(candidate).bullets.hasErrors,
                    'is-notice':
                      !candidateValidation(candidate).bullets.hasErrors &&
                      candidateValidation(candidate).bullets.notices.length,
                  }"
                >
                  五点合计
                  {{ candidateValidation(candidate).bullets.totalCharacters }}/{{
                    validationConfig.limits.bullet_total_min_chars
                  }}–{{ validationConfig.limits.bullet_total_max_chars }} 字符
                </span>
              </div>
              <div class="ai-candidate-card-actions">
                <span
                  v-if="candidate.translationState === 'success'"
                  class="ai-candidate-translation-status"
                >
                  谷歌翻译
                </span>
                <span
                  v-else-if="candidate.translationState === 'error'"
                  class="ai-candidate-translation-status is-error"
                >
                  翻译失败
                </span>
                <el-button
                  link
                  type="primary"
                  :loading="candidate.translationState === 'loading'"
                  @click="translateCandidate(candidate)"
                >
                  {{ translationButtonLabel(candidate) }}
                </el-button>
                <el-button link type="primary" @click="toggleCandidateEdit(candidate.index)">
                  {{ editingCandidate === candidate.index ? "完成微调" : "微调" }}
                </el-button>
              </div>
            </header>

            <div
              class="ai-candidate-validation"
              :class="{
                'is-valid': candidateValidation(candidate).valid,
                'is-invalid':
                  candidateValidation(candidate).hasErrors,
                'is-notice':
                  !candidateValidation(candidate).valid &&
                  !candidateValidation(candidate).hasErrors,
              }"
            >
              <div class="ai-candidate-validation-heading">
                <strong>
                  {{
                    candidateValidation(candidate).valid
                      ? "字符数与违禁项校验通过"
                      : "发现需要微调的项目"
                  }}
                </strong>
                <span>
                  已检查 {{ validationConfig.banned_words.length }} 个违禁词、{{
                    validationConfig.banned_brands.length
                  }} 个违禁品牌；提示不会阻止保存。
                </span>
              </div>
              <ul v-if="candidateValidation(candidate).issues.length">
                <li
                  v-for="(issue, issueIndex) in candidateValidation(candidate).issues"
                  :key="`${candidate.index}-${issueIndex}`"
                  :class="`is-${issue.severity || 'error'}`"
                >
                  {{ issue.message }}
                </li>
              </ul>
            </div>

            <div
              class="ai-candidate-section"
              :class="{
                'is-selected':
                  dialogSelection.titleIndex === candidate.index,
              }"
            >
              <div class="ai-candidate-section-heading">
                <label>标题</label>
                <el-button
                  link
                  type="primary"
                  @click="selectListingComponent('title', candidate.index)"
                >
                  {{
                    dialogSelection.titleIndex === candidate.index
                      ? "已选此标题"
                      : "选择此标题"
                  }}
                </el-button>
              </div>
              <el-input
                v-if="editingCandidate === candidate.index"
                v-model="candidate.title"
                type="textarea"
                :autosize="{ minRows: 2 }"
                resize="none"
              />
              <p v-else>
                {{ candidate.title || "未生成标题" }}
              </p>
              <p
                v-if="candidate.chineseTitle"
                class="ai-candidate-translation"
              >
                {{ candidate.chineseTitle }}
              </p>
            </div>

            <div
              class="ai-candidate-section"
              :class="{
                'is-selected':
                  dialogSelection.bulletsIndex === candidate.index,
              }"
            >
              <div class="ai-candidate-section-heading">
                <label>五点描述</label>
                <el-button
                  link
                  type="primary"
                  @click="selectListingComponent('bullets', candidate.index)"
                >
                  {{
                    dialogSelection.bulletsIndex === candidate.index
                      ? "已选此组五点"
                      : "选择此组五点"
                  }}
                </el-button>
              </div>
              <el-input
                v-if="editingCandidate === candidate.index"
                v-model="candidate.bulletsText"
                type="textarea"
                :autosize="{ minRows: 5 }"
                resize="none"
                placeholder="每行填写一条五点，最多5行"
                @input="syncCandidateBullets(candidate, $event)"
              />
              <div v-else class="ai-candidate-bullets">
                <div
                  v-for="(point, pointIndex) in candidate.bullets"
                  :key="pointIndex"
                  class="ai-candidate-bullet"
                >
                  <span
                    class="ai-candidate-bullet-index"
                  >
                    {{ pointIndex + 1 }}
                    <em>{{ characterCount(point) }}字</em>
                  </span>
                  <div class="ai-candidate-bullet-copy">
                    <p>{{ point }}</p>
                    <p
                      v-if="candidate.chineseBullets?.[pointIndex]"
                      class="ai-candidate-translation"
                    >
                      {{ candidate.chineseBullets[pointIndex] }}
                    </p>
                  </div>
                </div>
              </div>
            </div>

            <div
              class="ai-candidate-section"
              :class="{
                'is-selected':
                  dialogSelection.keywordsIndex === candidate.index,
              }"
            >
              <div class="ai-candidate-section-heading">
                <label>ST 词（搜索关键词）</label>
                <el-button
                  link
                  type="primary"
                  @click="selectListingComponent('keywords', candidate.index)"
                >
                  {{
                    dialogSelection.keywordsIndex === candidate.index
                      ? "已选此组 ST 词"
                      : "选择此组 ST 词"
                  }}
                </el-button>
              </div>
              <el-input
                v-if="editingCandidate === candidate.index"
                v-model="candidate.keywordText"
                type="textarea"
                :autosize="{ minRows: 5 }"
                resize="none"
                placeholder="每行填写一个 ST 词"
                @input="syncCandidateKeywords(candidate)"
              />
              <div v-else>
                <div class="ai-candidate-keywords">
                  <el-tag
                    v-for="keyword in candidate.keywords"
                    :key="keyword"
                    effect="plain"
                    type="info"
                  >
                    {{ keyword }}
                  </el-tag>
                  <em v-if="!candidate.keywords.length">未生成 ST 词</em>
                </div>
                <div
                  v-if="candidate.chineseKeywords?.length"
                  class="ai-candidate-keywords ai-candidate-keywords-translation"
                >
                  <span class="ai-candidate-translation-label">中译</span>
                  <el-tag
                    v-for="keyword in candidate.chineseKeywords"
                    :key="keyword"
                    effect="plain"
                    type="success"
                  >
                    {{ keyword }}
                  </el-tag>
                </div>
              </div>
            </div>
          </article>

          <section class="ai-mix-preview">
            <header>
              <div>
                <strong>最终组合预览</strong>
                <span>{{ dialogSelectionLabel }}</span>
              </div>
              <el-tag
                :type="dialogMixedValidation.valid ? 'success' : 'warning'"
                effect="plain"
              >
                {{
                  dialogMixedValidation.valid
                    ? "组合校验通过"
                    : `有 ${dialogMixedValidation.issues.length} 项提示`
                }}
              </el-tag>
            </header>

            <div class="ai-mix-preview-block">
              <span>标题 · 第 {{ dialogSelection.titleIndex }} 份</span>
              <p>{{ dialogComposedSelection.title || "未生成标题" }}</p>
              <p
                v-if="dialogSelectionCandidates.title?.chineseTitle"
                class="ai-candidate-translation"
              >
                {{ dialogSelectionCandidates.title.chineseTitle }}
              </p>
            </div>
            <div class="ai-mix-preview-block">
              <span>五点 · 第 {{ dialogSelection.bulletsIndex }} 份</span>
              <ol>
                <li
                  v-for="(point, pointIndex) in dialogComposedSelection.bullets"
                  :key="pointIndex"
                >
                  {{ point }}
                  <span
                    v-if="dialogSelectionCandidates.bullets?.chineseBullets?.[pointIndex]"
                    class="ai-mix-preview-translation"
                  >
                    {{ dialogSelectionCandidates.bullets.chineseBullets[pointIndex] }}
                  </span>
                </li>
              </ol>
            </div>
            <div class="ai-mix-preview-block">
              <span>ST 词 · 第 {{ dialogSelection.keywordsIndex }} 份</span>
              <div class="ai-candidate-keywords">
                <el-tag
                  v-for="keyword in dialogComposedSelection.keywords"
                  :key="keyword"
                  effect="plain"
                  type="info"
                >
                  {{ keyword }}
                </el-tag>
              </div>
            </div>
          </section>
        </div>

        <el-empty
          v-else-if="!dialogLoading"
          :description="dialogEmptyText"
          :image-size="72"
        />
      </div>

      <template #footer>
        <div class="ai-listing-dialog-footer">
          <div class="ai-candidate-select">
            <span>当前组合</span>
            <strong>{{ dialogSelectionLabel }}</strong>
          </div>
          <div>
            <el-button @click="dialogVisible = false">
              取消
            </el-button>
            <el-button
              type="primary"
              :disabled="
                !canSelectListing ||
                  !dialogCandidates.length ||
                  dialogLoading
              "
              @click="applyListingSelection"
            >
              写入当前商品
            </el-button>
          </div>
        </div>
      </template>
    </el-dialog>

    <el-dialog
      v-model="sampleDialogVisible"
      :title="`调整样本来源 · ${sampleDialogProduct?.msku || ''}`"
      width="760px"
      class="sample-source-dialog"
      :close-on-click-modal="false"
    >
      <el-alert
        title="保存后会取消旧样本任务和旧 AI Listing 结果，并按新样本重新处理。"
        type="warning"
        :closable="false"
        show-icon
        class="sample-source-alert"
      />
      <el-form label-width="104px" class="sample-source-form">
        <el-form-item label="样本来源">
          <el-radio-group v-model="sampleForm.source">
            <el-radio-button value="样本ASIN处抓取">
              样本 ASIN 抓取
            </el-radio-button>
            <el-radio-button value="直接提供样本数据">
              手动提供样本
            </el-radio-button>
          </el-radio-group>
        </el-form-item>

        <template v-if="sampleForm.source === '样本ASIN处抓取'">
          <div class="sample-asin-grid">
            <div
              v-for="slot in sampleSlots"
              :key="slot.index"
              class="sample-asin-item"
            >
              <span class="sample-asin-label">
                样本 {{ slot.index }} · {{ slot.marketplace }}
              </span>
              <el-input
                v-model="sampleForm.asins[slot.index]"
                maxlength="10"
                clearable
                placeholder="B0XXXXXXXX"
              />
            </div>
          </div>
        </template>

        <template v-else>
          <el-form-item label="样本品牌">
            <el-input
              v-model="sampleForm.brand"
              maxlength="100"
              show-word-limit
              placeholder="例如 Arabest"
            />
          </el-form-item>
          <el-form-item label="样本标题">
            <el-input
              v-model="sampleForm.title"
              type="textarea"
              :autosize="{ minRows: 2 }"
              resize="none"
              maxlength="500"
              show-word-limit
              placeholder="填写竞品或参考 Listing 标题"
            />
          </el-form-item>
          <el-form-item label="样本五点">
            <el-input
              v-model="samplePointsText"
              type="textarea"
              :autosize="{ minRows: 5 }"
              resize="none"
              placeholder="每行填写一条样本五点，最多5行"
            />
          </el-form-item>
        </template>
      </el-form>

      <template #footer>
        <div class="sample-source-dialog-footer">
          <el-button @click="sampleDialogVisible = false">
            取消
          </el-button>
          <el-button
            type="primary"
            :loading="sampleSaving"
            @click="saveSampleSource"
          >
            保存样本来源
          </el-button>
        </div>
      </template>
    </el-dialog>
  </div>
</template>

<style scoped>
.ai-listing-sheet {
  display: flex;
  flex: 1 1 auto;
  flex-direction: column;
  min-width: 0;
  min-height: 0;
}

.ai-listing-table {
  flex: 1;
  min-height: 0;
}

.ai-balance-alert {
  flex: 0 0 auto;
  margin-bottom: 8px;
}

.listing-toolbar-actions {
  display: flex;
  align-items: center;
  gap: 6px;
}

.listing-result-cell {
  display: flex;
  flex-direction: column;
  gap: 4px;
  min-width: 0;
  padding: 2px 0;
}

.ai-listing-switch-cell {
  display: flex;
  align-items: center;
  justify-content: center;
  gap: 6px;
}

.ai-listing-switch-text {
  min-width: 12px;
  font-size: 12px;
  color: #8a94a6;
}

.ai-listing-switch-text.is-on {
  color: #3f9c5a;
}

.listing-selection-cell {
  display: flex;
  align-items: center;
  justify-content: center;
  width: 100%;
  height: 24px;
  overflow: hidden;
}

.listing-selection-button {
  min-width: 72px;
  height: 22px;
  padding: 0 4px;
  font-size: 12px;
  line-height: 22px;
}

.listing-preview {
  display: flex;
  align-items: center;
  gap: 6px;
  min-width: 0;
  height: 20px;
  overflow: hidden;
  white-space: nowrap;
  cursor: default;
}

.listing-preview-brand {
  flex: none;
  max-width: 96px;
  overflow: hidden;
  color: #7a8699;
  font-size: 11px;
  line-height: 20px;
  text-overflow: ellipsis;
  white-space: nowrap;
}

.listing-preview-title {
  flex: 1;
  min-width: 0;
  overflow: hidden;
  color: #334155;
  font-size: 12px;
  line-height: 20px;
  text-overflow: ellipsis;
  white-space: nowrap;
}

.prompt-preview-trigger {
  color: #4384ad;
  font-size: 12px;
  line-height: 20px;
  cursor: default;
}

.prompt-preview-trigger:hover {
  color: #1f6fa8;
}

.listing-result-title {
  display: flex;
  align-items: center;
  gap: 8px;
  color: #1f2d3d;
  font-size: 13px;
  font-weight: 600;
}

.listing-result-line {
  color: #526071;
  font-size: 12px;
  line-height: 1.55;
  overflow-wrap: anywhere;
}

.listing-result-line > span {
  color: #7a8699;
  font-weight: 500;
}

.listing-bullets-line {
  display: flex;
  gap: 4px;
  align-items: flex-start;
}

.listing-bullets-line ol {
  flex: 1;
  min-width: 0;
  margin: 0;
  padding-left: 18px;
}

.listing-bullets-line li + li {
  margin-top: 2px;
}

.listing-bullets-line em {
  color: #a3adbb;
  font-style: normal;
}

.listing-result-hint {
  margin: 0;
  color: #98a3b2;
  font-size: 12px;
}

.listing-result-empty {
  color: #b5bdc8;
}

.listing-result-waiting {
  color: #b8860b;
  font-size: 12px;
}

.listing-result-error {
  color: #d93025;
  font-size: 12px;
  line-height: 1.5;
  overflow-wrap: anywhere;
}

.decision-reason-error {
  color: #d93025;
}

.ai-listing-dialog-body {
  display: flex;
  flex-direction: column;
  gap: 14px;
  max-height: 68vh;
  overflow-y: auto;
}

.ai-dialog-toolbar {
  display: flex;
  align-items: flex-start;
  justify-content: space-between;
  gap: 16px;
}

.ai-dialog-toolbar div {
  display: flex;
  flex-direction: column;
  gap: 4px;
}

.ai-dialog-toolbar strong {
  color: #1f2d3d;
  font-size: 14px;
}

.ai-dialog-toolbar span {
  color: #8a96a8;
  font-size: 12px;
}

.ai-candidate-grid {
  display: grid;
  grid-template-columns: repeat(2, minmax(0, 1fr));
  gap: 14px;
}

.ai-candidate-card {
  min-width: 0;
  padding: 14px;
  border: 1px solid #e8edf5;
  border-radius: 10px;
  background: #fff;
}

.ai-candidate-card header {
  display: flex;
  align-items: center;
  justify-content: space-between;
  gap: 12px;
  margin-bottom: 12px;
}

.ai-candidate-card header div {
  display: flex;
  flex-wrap: wrap;
  align-items: baseline;
  gap: 8px;
}

.ai-candidate-card header strong {
  color: #1f2d3d;
  font-size: 14px;
}

.ai-candidate-card header span {
  color: #9aa5b5;
  font-size: 11px;
}

.ai-candidate-card header span.is-invalid {
  color: #c24132;
  font-weight: 600;
}

.ai-candidate-card header span.is-notice {
  color: #a89678;
  font-weight: 500;
}

.ai-candidate-card header .ai-candidate-card-actions {
  flex: none;
  align-items: center;
  gap: 8px;
}

.ai-candidate-card-actions .el-button + .el-button {
  margin-left: 0;
}

.ai-candidate-card header .ai-candidate-translation-status {
  color: #4384ad;
  font-size: 11px;
}

.ai-candidate-card header .ai-candidate-translation-status.is-error {
  color: #d93025;
}

.ai-candidate-validation {
  margin-bottom: 12px;
  padding: 8px 10px;
  border: 1px solid #e7edf5;
  border-radius: 7px;
  background: #f8fafc;
  font-size: 11px;
}

.ai-candidate-validation.is-valid {
  border-color: #b7ddc2;
  background: #f3fbf5;
}

.ai-candidate-validation.is-invalid {
  border-color: #f2c9a5;
  background: #fff8f0;
}

.ai-candidate-validation.is-notice {
  border-color: #dce5ee;
  background: #f7fafc;
}

.ai-candidate-validation-heading {
  display: flex;
  flex-wrap: wrap;
  align-items: center;
  justify-content: space-between;
  gap: 8px;
  color: #56657a;
}

.ai-candidate-validation-heading strong {
  color: #26374d;
}

.ai-candidate-validation-heading span {
  color: #8793a4;
  font-size: 10px;
}

.ai-candidate-validation ul {
  display: grid;
  gap: 4px;
  margin: 7px 0 0;
  padding-left: 17px;
  color: #a43c2d;
  line-height: 1.5;
}

.ai-candidate-validation ul li.is-notice {
  color: #7b8fa3;
}

.ai-candidate-section {
  padding: 10px;
  border: 1px solid #e8edf5;
  border-radius: 8px;
  background: #fbfcfe;
}

.ai-candidate-section + .ai-candidate-section {
  margin-top: 8px;
}

.ai-candidate-section.is-selected {
  border-color: #7fc38e;
  background: #f3fbf5;
  box-shadow: inset 3px 0 0 #3f9c5a;
}

.ai-candidate-section-heading {
  display: flex;
  align-items: center;
  justify-content: space-between;
  gap: 10px;
  margin-bottom: 7px;
}

.ai-candidate-section-heading label {
  color: #7a8699;
  font-size: 12px;
  font-weight: 600;
}

.ai-candidate-section.is-selected .ai-candidate-section-heading label {
  color: #287a40;
}

.ai-candidate-section-heading .el-button {
  flex: none;
  min-height: 22px;
  padding: 0;
  font-size: 11px;
}

.ai-candidate-section > p,
.ai-candidate-bullet p {
  margin: 0;
  color: #445164;
  font-size: 12px;
  line-height: 1.65;
  overflow-wrap: anywhere;
}

.ai-candidate-bullets {
  display: flex;
  flex-direction: column;
  gap: 8px;
}

.ai-candidate-bullet {
  display: flex;
  gap: 8px;
  align-items: flex-start;
}

.ai-candidate-bullet > span {
  display: inline-flex;
  flex: 0 0 54px;
  align-items: center;
  justify-content: center;
  gap: 3px;
  width: 54px;
  height: 20px;
  margin-top: 1px;
  border-radius: 10px;
  background: #eff7fd;
  color: #4384ad;
  font-size: 11px;
}

.ai-candidate-bullet > span em {
  color: #8290a3;
  font-size: 9px;
  font-style: normal;
}

.ai-candidate-bullet > span.is-invalid {
  background: #feeceb;
  color: #c24132;
}

.ai-candidate-bullet > span.is-invalid em {
  color: #c24132;
}

.ai-candidate-bullet-copy,
.ai-candidate-bullet > .el-textarea {
  flex: 1;
  min-width: 0;
}

.ai-listing-dialog-body :deep(.el-textarea__inner),
.sample-source-form :deep(.el-textarea__inner) {
  overflow-y: hidden !important;
  resize: none;
  scrollbar-width: none;
}

.ai-listing-dialog-body :deep(.el-textarea__inner::-webkit-scrollbar),
.sample-source-form :deep(.el-textarea__inner::-webkit-scrollbar) {
  display: none;
}

.ai-candidate-card .ai-candidate-translation,
.ai-mix-preview .ai-candidate-translation {
  margin: 6px 0 0;
  padding: 6px 8px;
  border-left: 2px solid #bfdbfe;
  border-radius: 4px;
  background: #f5faff;
  color: #526071;
  font-size: 12px;
  line-height: 1.6;
  overflow-wrap: anywhere;
}

.ai-mix-preview-translation {
  display: block;
  margin-top: 4px;
  color: #6a7f70;
  font-size: 11px;
  line-height: 1.55;
}

.ai-candidate-keywords {
  display: flex;
  flex-wrap: wrap;
  gap: 6px;
  min-height: 24px;
}

.ai-candidate-keywords em {
  color: #a3adbb;
  font-size: 12px;
  font-style: normal;
  line-height: 24px;
}

.ai-candidate-keywords-translation {
  align-items: center;
  margin-top: 6px;
}

.ai-candidate-translation-label {
  color: #4384ad;
  font-size: 11px;
  line-height: 24px;
}

.ai-mix-preview {
  grid-column: 1 / -1;
  padding: 14px;
  border: 1px solid #c8ddca;
  border-radius: 10px;
  background: linear-gradient(180deg, #f5fbf6 0%, #ffffff 100%);
}

.ai-mix-preview > header {
  display: flex;
  align-items: center;
  justify-content: space-between;
  gap: 12px;
  margin-bottom: 10px;
}

.ai-mix-preview > header div {
  display: flex;
  flex-direction: column;
  gap: 2px;
}

.ai-mix-preview > header strong {
  color: #1f4e2c;
  font-size: 14px;
}

.ai-mix-preview > header span {
  color: #66806d;
  font-size: 11px;
}

.ai-mix-preview-block + .ai-mix-preview-block {
  margin-top: 10px;
  padding-top: 10px;
  border-top: 1px dashed #d7e7da;
}

.ai-mix-preview-block > span {
  display: block;
  margin-bottom: 5px;
  color: #4e7858;
  font-size: 11px;
  font-weight: 600;
}

.ai-mix-preview-block p,
.ai-mix-preview-block ol {
  margin: 0;
  color: #445164;
  font-size: 12px;
  line-height: 1.65;
  overflow-wrap: anywhere;
}

.ai-mix-preview-block ol {
  display: grid;
  gap: 4px;
  padding-left: 20px;
}

.ai-listing-dialog-footer {
  display: flex;
  align-items: center;
  justify-content: space-between;
  gap: 16px;
}

.sample-source-actions {
  display: flex;
  align-items: center;
  justify-content: center;
  gap: 6px;
  white-space: nowrap;
}

.sample-source-label {
  color: #5e6c7f;
  font-size: 12px;
}

.sample-source-alert {
  margin-bottom: 18px;
}

.sample-source-form {
  padding-right: 4px;
}

.sample-asin-grid {
  display: grid;
  grid-template-columns: repeat(2, minmax(0, 1fr));
  gap: 12px 20px;
  margin: 0 0 4px 104px;
  padding: 14px 16px;
  background: #f7f9fc;
  border: 1px solid #e6ebf2;
  border-radius: 8px;
}

.sample-asin-item {
  display: flex;
  flex-direction: column;
  gap: 6px;
  min-width: 0;
}

.sample-asin-label {
  color: #6b778c;
  font-size: 12px;
  line-height: 18px;
}

.sample-source-dialog-footer {
  display: flex;
  justify-content: flex-end;
  gap: 10px;
}

.ai-candidate-select {
  display: flex;
  align-items: center;
  gap: 10px;
  color: #5e6c7f;
  font-size: 13px;
}

.ai-candidate-select strong {
  color: #34465f;
  font-size: 12px;
}

@media (max-width: 900px) {
  .ai-candidate-grid {
    grid-template-columns: minmax(0, 1fr);
  }

  .ai-listing-dialog-footer {
    flex-direction: column;
    align-items: stretch;
  }

  .sample-asin-grid {
    grid-template-columns: minmax(0, 1fr);
    margin-left: 0;
  }
}
</style>

<style>
.ai-listing-detail-popover.el-popover {
  padding: 14px 16px;
}

.ai-listing-detail-popover .listing-popover-content {
  display: flex;
  flex-direction: column;
  gap: 8px;
  color: #445164;
  font-size: 12px;
  line-height: 1.65;
}

.ai-listing-detail-popover .listing-popover-heading {
  color: #1f2d3d;
  font-size: 13px;
  font-weight: 600;
}

.ai-listing-detail-popover .listing-popover-line > span {
  color: #7a8699;
  font-weight: 600;
}

.ai-listing-detail-popover .listing-popover-bullets {
  display: flex;
  gap: 4px;
  align-items: flex-start;
}

.ai-listing-detail-popover .listing-popover-bullets ol {
  flex: 1;
  min-width: 0;
  margin: 0;
  padding-left: 18px;
}

.ai-listing-detail-popover .listing-popover-bullets li + li {
  margin-top: 6px;
}

.ai-listing-detail-popover .listing-popover-bullets em {
  color: #a3adbb;
  font-style: normal;
}

.ai-listing-detail-popover .sample-preview-list {
  display: flex;
  flex-direction: column;
  gap: 12px;
  max-height: 420px;
  padding-right: 4px;
  overflow-y: auto;
}

.ai-listing-detail-popover .sample-preview-item {
  display: flex;
  flex-direction: column;
  gap: 5px;
}

.ai-listing-detail-popover .sample-preview-item + .sample-preview-item {
  padding-top: 12px;
  border-top: 1px solid #e8edf5;
}

.ai-listing-detail-popover .sample-preview-heading {
  display: flex;
  align-items: center;
  justify-content: space-between;
  gap: 12px;
}

.ai-listing-detail-popover .sample-preview-translate {
  display: inline-flex;
  align-items: center;
  gap: 6px;
  font-weight: 400;
}

.ai-listing-detail-popover .sample-preview-translation-status {
  color: #4b8d6c;
  font-size: 11px;
}

.ai-listing-detail-popover .sample-preview-translation-status.is-error {
  color: #d93025;
}

.ai-listing-detail-popover .sample-preview-translated {
  color: #3f7a5c;
  background: #f4faf6;
  border-radius: 4px;
  padding: 3px 6px;
}

.ai-listing-detail-popover .sample-preview-point-translation {
  margin-top: 4px;
  padding: 5px 8px;
  border-radius: 4px;
  background: #eaf4fb;
  color: #3f5f78;
  line-height: 1.6;
}

.ai-listing-detail-popover .sample-preview-error {
  color: #d93025;
  font-size: 11px;
  line-height: 1.5;
}

.ai-listing-detail-popover .prompt-preview-content {
  max-height: 60vh;
  padding-right: 6px;
  overflow-y: auto;
}

.ai-listing-detail-popover .prompt-preview-section {
  display: flex;
  flex-direction: column;
  gap: 5px;
}

.ai-listing-detail-popover .prompt-preview-section + .prompt-preview-section {
  padding-top: 10px;
  border-top: 1px solid #e8edf5;
}

.ai-listing-detail-popover .prompt-preview-section h4 {
  margin: 0;
  color: #334155;
  font-size: 12px;
  font-weight: 600;
}

.ai-listing-detail-popover .prompt-preview-text {
  margin: 0;
  padding: 8px 10px;
  border-radius: 4px;
  background: #f7f9fc;
  color: #526071;
  font-family: Consolas, "Courier New", monospace;
  font-size: 11px;
  line-height: 1.6;
  white-space: pre-wrap;
  overflow-wrap: anywhere;
}

.import-status-msku-cell {
  display: flex;
  min-width: 0;
  align-items: center;
  gap: 5px;
}

.import-status-msku-text {
  overflow: hidden;
  min-width: 0;
  flex: 1;
  text-overflow: ellipsis;
  white-space: nowrap;
}

.import-status-warning {
  flex: 0 0 auto;
  color: var(--el-color-danger);
  font-size: 15px;
  cursor: help;
}
</style>
