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
import AmazonUploadStoreCell from "./AmazonUploadStoreCell.vue";
import { buildFacetedFilterOptions } from "./filter-facets";
import { mergeFilterState } from "./filter-state";
import { formatDateOnly, formatDateTimeSeconds } from "./online.date";
import { onlineStatusMeta } from "./online.status";
import {
  applyTableColumnOrder,
  useOnlineTableColumns,
} from "./online-table-columns";
import {
  fetchAllAmazonProductPages,
  fetchAmazonProductFilterOptions,
  resetAmazonProductUpload,
  updateAmazonProductUploadData,
  updateAmazonProductUploadStore,
} from "./online.api";
import { ONLINE_ACTIONS } from "./online.permissions";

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
  "refresh",
  "update:currentPage",
  "filterChange",
]);
const auth = useAuthStore();
const canUpdateUpload = computed(() =>
  auth.hasPermission(ONLINE_ACTIONS.uploadStoreUpdate),
);
const canResetUploadPermission = computed(() =>
  auth.hasPermission(ONLINE_ACTIONS.uploadStoreReset),
);
const uploadFilterConfig = productFilterConfig([
  { key: "uploadStore", label: "上传开关", width: "90px" },
  { key: "imageScrape", label: "图片抓取", width: "90px" },
  { key: "canUpload", label: "上传条件", width: "102px" },
  { key: "uploadResult", label: "上传结果", width: "102px" },
  { key: "importStatus", label: "导入状态", width: "90px" },
]);
const uploadSearchOptions = [
  { label: "MSKU", value: "msku" },
  { label: "类目节点", value: "category_node" },
  { label: "品牌", value: "brand" },
];
const filterState = reactive({
  importDate: "",
  ownerName: "",
  department: "",
  groupName: "",
  store: "",
  country: "",
  importStatus: "",
  uploadStore: "",
  imageScrape: "",
  canUpload: "",
  uploadResult: "",
});
const searchType = ref("msku");
const searchText = ref("");
const batchSearchApplied = ref("");
const filterOptionCache = reactive(
  Object.fromEntries(
    Object.keys(filterState).map((key) => [key, new Set()]),
  ),
);
const remoteFilterRows = shallowRef(null);

async function loadFilterRows() {
  try {
    remoteFilterRows.value = await fetchAmazonProductFilterOptions();
  } catch {
    remoteFilterRows.value = null;
  }
}

onMounted(() => {
  void loadFilterRows();
});

function replaceFilterState(nextFilters) {
  mergeFilterState(filterState, nextFilters);
}
let refreshTimer = null;
const adjustDialogVisible = ref(false);
const adjustProduct = ref(null);
const adjustSaving = ref(false);
const resetUploadLoadingIds = reactive({});
const adjustTab = ref("attributes");
const adjustForm = reactive({
  brand: "",
  categoryNode: "",
  price: "",
  lengthCm: "",
  widthCm: "",
  heightCm: "",
  weightG: "",
  originalLink: "",
  imageLinks: ["", "", "", "", "", "", "", "", ""],
  listingTitle: "",
  listingBullets: ["", "", "", "", ""],
  listingKeywords: "",
});
const adjustIsOldProduct = computed(
  () => adjustProduct.value?.product_type === "老品",
);
const adjustListing = computed(() => uploadListing(adjustProduct.value));
const adjustHasListing = computed(() =>
  Boolean(adjustListing.value),
);
const hasWaitingImages = computed(() =>
  props.products.some((row) =>
    ["pending", "running"].includes(row.image_scrape_status),
  ),
);
const hasWaitingUploads = computed(() =>
  props.products.some(
    (row) =>
      row.upload_store === "开" &&
      uploadRecordMeta(row).label === "未上传" &&
      uploadCheck(row).allowed,
  ),
);
const componentActive = ref(true);

watch(
  [hasWaitingImages, hasWaitingUploads, componentActive],
  ([waitingImages, waitingUploads, isActive]) => {
    if (refreshTimer) {
      clearInterval(refreshTimer);
      refreshTimer = null;
    }
    if (isActive && (waitingImages || waitingUploads)) {
      refreshTimer = setInterval(
        () => {
          if (document.visibilityState !== "hidden") emit("refresh");
        },
        waitingImages ? 5000 : 10000,
      );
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

onBeforeUnmount(() => {
  if (refreshTimer) clearInterval(refreshTimer);
});

function text(value) {
  return value === null || value === undefined ? "" : String(value).trim();
}

function uploadListing(row) {
  return row.upload_listing || null;
}

function uploadImages(row) {
  const images = row.image_links;
  return Array.isArray(images) ? images : [];
}

function bulletsOf(listing) {
  if (!listing) return [];
  if (Array.isArray(listing.points)) return listing.points;
  if (Array.isArray(listing.bullets)) return listing.bullets;
  return [];
}

function titleOf(row) {
  return text(uploadListing(row)?.title);
}

function bulletOf(row, index) {
  return text(bulletsOf(uploadListing(row))[index]);
}

function keywordsOf(row) {
  const raw = uploadListing(row)?.keywords;
  if (Array.isArray(raw)) {
    return raw.map((item) => text(item)).filter(Boolean);
  }
  if (typeof raw === "string") {
    return raw
      .split(/\r?\n|、|，|,/)
      .map((item) => text(item))
      .filter(Boolean);
  }
  return [];
}

function stWordsOf(row) {
  return keywordsOf(row).join("、");
}

function numberText(value) {
  return value === null || value === undefined ? "" : String(value);
}

function originalLinkOf(row) {
  const asin = text(row.original_asin);
  if (!asin) return "";
  const country = text(row.original_country);
  const domain = country === "沙特"
    ? "amazon.sa"
    : country === "阿联酋"
      ? "amazon.ae"
      : country === "美国"
        ? "amazon.com"
        : "";
  return domain ? `https://www.${domain}/dp/${asin}` : asin;
}

function imageScrapeMeta(row) {
  return onlineStatusMeta(row.image_scrape_status);
}

function openAdjustDialog(row) {
  if (!canUpdateUpload.value) return;
  const images = uploadImages(row);
  const listing = uploadListing(row);
  const listingPoints = bulletsOf(listing);
  adjustProduct.value = row;
  adjustTab.value = "attributes";
  adjustForm.brand = text(row.brand);
  adjustForm.categoryNode = text(row.category_node);
  adjustForm.price = numberText(row.price);
  adjustForm.lengthCm = numberText(row.length_cm);
  adjustForm.widthCm = numberText(row.width_cm);
  adjustForm.heightCm = numberText(row.height_cm);
  adjustForm.weightG = numberText(row.weight_g);
  adjustForm.originalLink = originalLinkOf(row);
  adjustForm.imageLinks = Array.from(
    { length: 9 },
    (_, index) => text(images[index]),
  );
  adjustForm.listingTitle = text(listing?.title);
  adjustForm.listingBullets = Array.from(
    { length: 5 },
    (_, index) => text(listingPoints[index]),
  );
  adjustForm.listingKeywords = keywordsOf(row).join("、");
  adjustDialogVisible.value = true;
}

function normalizeNumber(value, label) {
  const raw = text(value);
  if (!raw) return null;
  const numeric = Number(raw);
  if (!Number.isFinite(numeric) || numeric < 0) {
    throw new Error(`${label}必须是大于或等于 0 的数字`);
  }
  return numeric;
}

async function saveAdjustData() {
  if (!canUpdateUpload.value) return;
  const row = adjustProduct.value;
  if (!row || adjustSaving.value) return;
  const oldProduct = row.product_type === "老品";
  const originalLink = text(adjustForm.originalLink);
  const imageLinks = adjustForm.imageLinks.map((item) => text(item));
  if (oldProduct && !originalLink) {
    ElMessage.warning("老品请填写原商品链接");
    adjustTab.value = "images";
    return;
  }
  if (!oldProduct && !imageLinks.some(Boolean)) {
    ElMessage.warning("新品请至少填写 1 个图片链接");
    adjustTab.value = "images";
    return;
  }
  const listingTitle = text(adjustForm.listingTitle);
  const listingBullets = adjustForm.listingBullets.map((item) =>
    text(item),
  );
  const listingKeywords = adjustForm.listingKeywords
    .split(/\r?\n|、|，|,/)
    .map((item) => text(item))
    .filter(Boolean);
  const hasListingInput =
    Boolean(listingTitle) ||
    listingBullets.some(Boolean) ||
    listingKeywords.length > 0;
  const shouldSaveListing =
    adjustHasListing.value || hasListingInput;
  if (shouldSaveListing && !listingTitle) {
    ElMessage.warning("Listing 标题不能为空");
    adjustTab.value = "listing";
    return;
  }

  let payload;
  try {
    payload = {
      brand: text(adjustForm.brand),
      category_node: text(adjustForm.categoryNode),
      price: normalizeNumber(adjustForm.price, "售价"),
      length_cm: normalizeNumber(adjustForm.lengthCm, "长"),
      width_cm: normalizeNumber(adjustForm.widthCm, "宽"),
      height_cm: normalizeNumber(adjustForm.heightCm, "高"),
      weight_g: normalizeNumber(adjustForm.weightG, "重量"),
      ...(oldProduct
        ? { original_link: originalLink }
        : { image_links: imageLinks }),
      ...(shouldSaveListing
        ? {
            listing: {
              brand: text(adjustForm.brand),
              title: listingTitle,
              bullets: listingBullets,
              keywords: listingKeywords,
            },
          }
        : {}),
    };
  } catch (error) {
    ElMessage.warning(error.message);
    adjustTab.value = "attributes";
    return;
  }

  adjustSaving.value = true;
  try {
    await updateAmazonProductUploadData(row.id, payload);
    adjustDialogVisible.value = false;
    ElMessage.success(
      oldProduct
        ? "调整数据已保存，图片抓取任务已创建"
        : "调整数据已保存",
    );
    emit("refresh");
  } catch (error) {
    ElMessage.error(
      error.response?.data?.detail || error.message || "保存调整数据失败",
    );
  } finally {
    adjustSaving.value = false;
  }
}

async function beforeUploadStoreChange(row) {
  if (row.upload_store === "开") return true;
  const check = uploadCheck(row);
  if (!check.allowed) {
    ElMessage.warning(`当前数据不可上传：${check.reason}`);
    return false;
  }
  return true;
}

async function changeUploadStore(row, value) {
  if (!canUpdateUpload.value) return;
  const previous = row.upload_store || "";
  const next = value ? "开" : "关";
  if (previous === next || row._upload_store_saving) return;
  row._upload_store_saving = true;
  row.upload_store = next;
  try {
    await updateAmazonProductUploadStore(row.id, next);
    ElMessage.success(next === "开" ? "已开启上传" : "已关闭上传");
    emit("refresh");
  } catch (error) {
    row.upload_store = previous;
    ElMessage.error(
      error.response?.data?.detail || error.message || "修改上传开关失败",
    );
  } finally {
    row._upload_store_saving = false;
  }
}

function canResetUpload(row) {
  return (
    canResetUploadPermission.value &&
    uploadRecordMeta(row).label !== "未上传" &&
    uploadCheck(row).allowed
  );
}

function resetUploadBlockedReason(row) {
  if (!canResetUploadPermission.value) {
    return "当前账号没有重置商品上传的权限";
  }
  if (uploadRecordMeta(row).label === "未上传") {
    return "当前商品尚未上传，无需重新上传";
  }
  const check = uploadCheck(row);
  if (!check.allowed) return `当前数据不可上传：${check.reason}`;
  return "清空本次上传记录并重新进入待上传状态，实际由影刀 RPA 上传";
}

async function resetUpload(row) {
  if (!canResetUpload(row) || resetUploadLoadingIds[row.id]) return;
  try {
    await ElMessageBox.confirm(
      "将清空该商品当前的上传结果、上传时间和上传文件名。确认后商品会重新进入待上传状态，是否继续？",
      "重新上传",
      {
        type: "warning",
        confirmButtonText: "确认重新上传",
        cancelButtonText: "取消",
      },
    );
  } catch {
    return;
  }
  resetUploadLoadingIds[row.id] = true;
  try {
    await resetAmazonProductUpload(row.id);
    ElMessage.success("已重置为待上传，影刀 RPA 重新执行时会生成并上传文件");
    emit("refresh");
  } catch (error) {
    ElMessage.error(
      error.response?.data?.detail || error.message || "重置上传记录失败",
    );
  } finally {
    delete resetUploadLoadingIds[row.id];
  }
}

function currencyOf(row) {
  const country = text(row.country).toUpperCase();
  if (country.includes("沙特") || country === "SA") return "SAR";
  if (country.includes("阿联酋") || country === "AE") return "AED";
  return "";
}

function priceOf(row) {
  if (row.price === null || row.price === undefined || row.price === "") {
    return "";
  }
  const value = Number(row.price);
  return Number.isFinite(value) ? value.toFixed(2) : text(row.price);
}

function detailHtml(row) {
  if (!uploadListing(row)) return "";
  return Array.from(
    { length: 5 },
    (_, index) => `<p>${bulletOf(row, index)}</p>`,
  ).join("<p><br></p>");
}

function imageOf(row, index) {
  const images = uploadImages(row);
  return text(images[index]);
}

function missingListingFields(row) {
  const listing = uploadListing(row);
  const missing = [];
  if (!listing) {
    missing.push("Listing 数据");
  } else {
    if (!titleOf(row)) missing.push("标题");
    for (let index = 0; index < 5; index += 1) {
      if (!bulletOf(row, index)) missing.push(`五点${index + 1}`);
    }
    if (!keywordsOf(row).length) missing.push("ST 词");
  }

  const requiredFields = [
    [row.date_time, "导入日期"],
    [row.msku, "MSKU"],
    [row.owner_name, "归属人"],
    [row.department, "部门"],
    [row.group_name, "组名"],
    [row.store, "店铺"],
    [row.country, "国家"],
    [row.product_type, "新/老品"],
    [row.chinese_keyword, "中文核心关键词"],
    [row.english_keyword, "英文核心关键词"],
    [row.category_node, "类目节点"],
    [currencyOf(row), "货币"],
    [priceOf(row), "售价"],
    [row.brand, "品牌"],
    [row.length_cm, "长(cm)"],
    [row.width_cm, "宽(cm)"],
    [row.height_cm, "高(cm)"],
    [row.weight_g, "重量(g)"],
  ];
  for (const [value, label] of requiredFields) {
    if (!text(value)) missing.push(label);
  }

  return missing;
}

function uploadImageCount(row) {
  return uploadImages(row).filter((item) => text(item)).length;
}

function uploadCheck(row) {
  const missingListing = missingListingFields(row);
  const imageCount = uploadImageCount(row);
  const reasons = [];

  if (row.upload_store !== "开") {
    return {
      allowed: false,
      reason: "上传店铺开关未开启",
    };
  }

  if (row.import_status !== "可导入") {
    reasons.push(`导入校验未通过（当前：${row.import_status || "异常"}）`);
  }

  if (
    row.product_type === "老品" &&
    (!text(row.original_asin) || !text(row.original_country))
  ) {
    reasons.push("老品缺少原链接数据，无法抓取图片链接");
  }

  if (missingListing.includes("Listing 数据")) {
    const otherFields = missingListing.filter((item) => item !== "Listing 数据");
    reasons.push(
      otherFields.length
        ? `Listing 数据未就绪（另缺少${otherFields.join("、")}）`
        : row.ai_listing === "开"
          ? "AI Listing 结果尚未选择"
          : "手动 Listing 数据未填写",
    );
  } else if (missingListing.length) {
    reasons.push(`Listing 数据不完整（缺少${missingListing.join("、")}）`);
  }

  if (row.product_type === "新品" && imageCount === 0) {
    reasons.push("没有图片链接");
  }

  return {
    allowed: reasons.length === 0,
    reason: reasons.join("；"),
  };
}

function uploadRecordMeta(row) {
  const result = text(row.upload_result);
  const normalized = result.toLowerCase();
  if (!result || result === "未上传" || normalized === "idle") {
    return { label: "未上传", type: "info" };
  }
  if (["已上传", "上传成功", "success"].includes(normalized)) {
    return { label: "已上传", type: "success" };
  }
  if (normalized === "partial") {
    return { label: "部分成功", type: "warning" };
  }
  if (result.includes("失败") || normalized === "failed") {
    return { label: normalized === "failed" ? "上传失败" : result, type: "danger" };
  }
  return { label: result, type: "info" };
}

function uploadFilterLabel(value) {
  const label = String(value ?? "").trim();
  return label || "-";
}

function uploadFilterResult(value) {
  const result = text(value).replace(
    /\s+\d{4}[-/.]\d{1,2}[-/.]\d{1,2}(?:\s+\d{1,2}:\d{2}(?::\d{2})?)?$/,
    "",
  );
  return uploadRecordMeta({ upload_result: result }).label;
}

const uploadFilterGetters = {
  importDate: (row) => formatDateOnly(row.date_time),
  ownerName: (row) => row.owner_name,
  department: (row) => row.department,
  groupName: (row) => row.group_name,
  store: (row) => row.store,
  country: (row) => row.country,
  importStatus: (row) => row.import_status,
  uploadStore: (row) => row.upload_store,
  imageScrape: (row) => imageScrapeMeta(row).label,
  canUpload: (row) => (uploadCheck(row).allowed ? "可上传" : "不可上传"),
  uploadResult: (row) => uploadFilterResult(row.upload_result),
};

watch(
  () => props.products,
  (rows) => {
    for (const row of rows) {
      for (const [key, getter] of Object.entries(uploadFilterGetters)) {
        filterOptionCache[key].add(uploadFilterLabel(getter(row)));
      }
    }
  },
  { immediate: true },
);

const filterOptions = computed(() => {
  const remoteRows = remoteFilterRows.value;
  if (remoteRows === null) {
    return Object.fromEntries(
      Object.entries(filterOptionCache).map(([key, values]) => [
        key,
        Array.from(values)
          .filter((value) => value !== "-")
          .sort((a, b) =>
            a.localeCompare(b, "zh-CN", { numeric: true }),
          ),
      ]),
    );
  }
  const normalizedRemoteRows = remoteRows.map((row) => ({
    ...row,
    department: row.department,
    groupName: row.groupName,
    country: row.country,
    imageScrape: imageScrapeMeta({
      image_scrape_status: row.imageScrape,
    }).label,
    uploadResult: uploadFilterResult(row.uploadResult),
  }));
  return buildFacetedFilterOptions(
    normalizedRemoteRows,
    filterState,
    Object.keys(uploadFilterGetters),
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

function imageScrapeCode(label) {
  const legacyCodes = {
    未抓取: "idle",
    等待抓取: "pending",
    抓取中: "running",
    抓取成功: "success",
    抓取失败: "failed",
  };
  return legacyCodes[label] || String(label || "").trim();
}

function buildFilterQuery() {
  return {
    import_date: filterState.importDate || undefined,
    owner_name: filterState.ownerName || undefined,
    department: filterState.department || undefined,
    group_name: filterState.groupName || undefined,
    store: filterState.store || undefined,
    country: filterState.country || undefined,
    brand: filterState.brand || undefined,
    import_status: filterState.importStatus || undefined,
    upload_store: filterState.uploadStore || undefined,
    image_scrape: imageScrapeCode(filterState.imageScrape) || undefined,
    can_upload: filterState.canUpload || undefined,
    upload_result: filterState.uploadResult || undefined,
    search_field: searchType.value,
    search: searchText.value.trim() || undefined,
    batch_search: batchSearchApplied.value.trim() || undefined,
  };
}

watch(filterSignature, () => {
  emit("filterChange", buildFilterQuery());
});

function handleSearchInput(value) {
  if (value) batchSearchApplied.value = "";
}

function resetFilters() {
  Object.keys(filterState).forEach((key) => {
    filterState[key] = "";
  });
  searchType.value = "msku";
  searchText.value = "";
  batchSearchApplied.value = "";
}

const pagedRows = computed(() => props.products);
const tableRef = ref(null);

const uploadStoreGroupRanks = {
  "基础数据": 0,
  "上传数据": 1,
  "Listing数据": 2,
  "图片链接": 3,
  "流程开关": 4,
  "运行反馈": 5,
};

const uploadStoreBaseKeys = new Set([
  "id",
  "date_time",
  "msku",
  "owner_name",
  "department",
  "group_name",
  "store",
  "country",
  "product_type",
  "brand",
]);

const uploadStoreUploadKeys = new Set([
  "currency",
  "category_node",
  "price",
  "length_cm",
  "width_cm",
  "height_cm",
  "weight_g",
]);

const uploadStoreListingKeys = new Set([
  "title",
  "detail",
  "st_words",
]);

function uploadStoreColumnGroup(column) {
  const key = String(column.key || "");
  if (uploadStoreBaseKeys.has(key)) return "基础数据";
  if (uploadStoreUploadKeys.has(key)) return "上传数据";
  if (uploadStoreListingKeys.has(key) || key.startsWith("bullet:")) {
    return "Listing数据";
  }
  if (key.startsWith("image:")) return "图片链接";
  if (key === "upload_switch") return "流程开关";
  return "运行反馈";
}

const uploadStoreColumnOptions = [
  { key: "id", label: "ID" },
  { key: "date_time", label: "导入日期" },
  { key: "msku", label: "MSKU" },
  { key: "owner_name", label: "归属人" },
  { key: "department", label: "部门" },
  { key: "group_name", label: "组名" },
  { key: "store", label: "店铺" },
  { key: "country", label: "国家" },
  { key: "currency", label: "货币" },
  { key: "brand", label: "品牌" },
  { key: "title", label: "标题" },
  ...Array.from({ length: 5 }, (_, index) => ({
    key: `bullet:${index + 1}`,
    label: `五点${index + 1}`,
  })),
  { key: "detail", label: "详情页" },
  { key: "st_words", label: "ST词" },
  { key: "category_node", label: "类目节点" },
  { key: "price", label: "售价" },
  { key: "length_cm", label: "长(cm)" },
  { key: "width_cm", label: "宽(cm)" },
  { key: "height_cm", label: "高(cm)" },
  { key: "weight_g", label: "重量(g)" },
  ...Array.from({ length: 9 }, (_, index) => ({
    key: `image:${index + 1}`,
    label: `图片链接${index + 1}`,
  })),
  { key: "product_type", label: "新/老品" },
  { key: "upload_switch", label: "上传开关" },
  { key: "data_adjust", label: "数据调整" },
  { key: "image_scrape", label: "图片抓取" },
  { key: "image_error", label: "图片抓取失败原因" },
  { key: "upload_condition", label: "上传条件" },
  { key: "upload_file", label: "上传文件" },
  { key: "upload_result", label: "上传结果" },
  { key: "reupload", label: "重新上传" },
].map((column) => {
  const group = uploadStoreColumnGroup(column);
  return {
    ...column,
    groups: [group],
    groupRanks: { [group]: uploadStoreGroupRanks[group] },
  };
});

const uploadStoreDialogColumnOptions = [
  "id",
  "date_time",
  "msku",
  "owner_name",
  "department",
  "group_name",
  "store",
  "country",
  "product_type",
  "brand",
  "currency",
  "category_node",
  "price",
  "length_cm",
  "width_cm",
  "height_cm",
  "weight_g",
  "title",
  ...Array.from({ length: 5 }, (_, index) => `bullet:${index + 1}`),
  "detail",
  "st_words",
  ...Array.from({ length: 9 }, (_, index) => `image:${index + 1}`),
  "upload_switch",
  "data_adjust",
  "image_scrape",
  "image_error",
  "upload_condition",
  "upload_file",
  "upload_result",
  "reupload",
]
  .map((key) =>
    uploadStoreColumnOptions.find((column) => column.key === key),
  )
  .filter(Boolean)
  .map((column) => {
    if (column.key === "title") {
      return { ...column, label: "Listing标题" };
    }
    if (column.key.startsWith("bullet:")) {
      return {
        ...column,
        label: `Listing五点${column.key.split(":")[1]}`,
      };
    }
    if (column.key === "st_words") {
      return { ...column, label: "Listing ST词" };
    }
    if (column.key.startsWith("image:")) {
      return {
        ...column,
        label: `图片${column.key.split(":")[1]}`,
      };
    }
    return column;
  });

const {
  hiddenKeys: uploadStoreHiddenColumns,
  exportHiddenKeys: uploadStoreExportHiddenColumns,
  pinnedKeys: uploadStorePinnedColumns,
  rightPinnedKeys: uploadStoreRightPinnedColumns,
  columnOrder: uploadStoreColumnOrder,
  defaultPinnedKeys: uploadStoreDefaultPinnedColumns,
  defaultRightPinnedKeys: uploadStoreDefaultRightPinnedColumns,
  defaultColumnOrder: uploadStoreDefaultColumnOrder,
  isVisible: isUploadStoreColumnVisible,
  fixedPosition: isUploadStoreColumnFixed,
} = useOnlineTableColumns("upload-store", uploadStoreColumnOptions, {
  defaultPinnedKeys: ["id", "date_time", "msku", "owner_name"],
});

watch(
  [
    uploadStoreColumnOrder,
    uploadStoreHiddenColumns,
    uploadStorePinnedColumns,
    uploadStoreRightPinnedColumns,
    pagedRows,
  ],
  () => {
    void applyTableColumnOrder(
      tableRef,
      uploadStoreColumnOptions,
      uploadStoreColumnOrder.value,
    );
  },
  { deep: true },
);

const visibleUploadBulletIndexes = computed(() =>
  Array.from({ length: 5 }, (_, index) => index + 1).filter((index) =>
    isUploadStoreColumnVisible(`bullet:${index}`),
  ),
);
const visibleUploadImageIndexes = computed(() =>
  Array.from({ length: 9 }, (_, index) => index + 1).filter((index) =>
    isUploadStoreColumnVisible(`image:${index}`),
  ),
);

function uploadStoreExportValue(row, column) {
  if (column.key.startsWith("bullet:")) {
    return bulletOf(row, Number(column.key.split(":")[1]) - 1);
  }
  if (column.key.startsWith("image:")) {
    return imageOf(row, Number(column.key.split(":")[1]) - 1);
  }
  return {
    date_time: formatDateOnly(row.date_time),
    currency: currencyOf(row),
    title: titleOf(row),
    detail: detailHtml(row),
    st_words: stWordsOf(row),
    price: priceOf(row),
    image_scrape: imageScrapeMeta(row).label,
    upload_condition: uploadCheck(row).allowed
      ? "可上传"
      : uploadCheck(row).reason,
    upload_result: uploadRecordMeta(row).label,
  }[column.key] ?? row[column.key];
}

function loadExportRows(onProgress) {
  return fetchAllAmazonProductPages({
    filters: buildFilterQuery(),
    view: "upload-store",
    onProgress,
  });
}
</script>

<template>
  <div class="upload-store-sheet">
    <AmazonListingFilterBar
      :filters="filterState"
      :options="filterOptions"
      :filter-config="uploadFilterConfig"
      :search-options="uploadSearchOptions"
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
          v-model:hidden-keys="uploadStoreHiddenColumns"
          v-model:export-hidden-keys="uploadStoreExportHiddenColumns"
          v-model:pinned-keys="uploadStorePinnedColumns"
          v-model:right-pinned-keys="uploadStoreRightPinnedColumns"
          v-model:column-order="uploadStoreColumnOrder"
          :default-pinned-keys="uploadStoreDefaultPinnedColumns"
          :default-right-pinned-keys="
            uploadStoreDefaultRightPinnedColumns
          "
          :default-column-order="uploadStoreDefaultColumnOrder"
          :columns="uploadStoreDialogColumnOptions"
          :rows="pagedRows"
          :total-rows="totalRows"
          :get-value="uploadStoreExportValue"
          :load-rows="loadExportRows"
          template-key="upload-store"
          file-name="上传店铺"
          sheet-name="上传店铺"
        />
      </template>
    </AmazonListingFilterBar>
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
      class="upload-store-table"
      empty-text="暂无商品数据"
    >
      <el-table-column
        v-if="isUploadStoreColumnVisible('id')"
        label="ID"
        width="72"
        align="center"
        :fixed="isUploadStoreColumnFixed('id')"
      >
        <template #default="{ row }">
          {{ row.id }}
        </template>
      </el-table-column>
      <el-table-column
        v-if="isUploadStoreColumnVisible('date_time')"
        label="导入日期"
        width="110"
        :fixed="isUploadStoreColumnFixed('date_time')"
      >
        <template #default="{ row }">
          <AmazonUploadStoreCell
            :text="formatDateOnly(row.date_time)"
            :width="180"
          />
        </template>
      </el-table-column>
      <el-table-column
        v-if="isUploadStoreColumnVisible('msku')"
        label="MSKU"
        width="220"
        :fixed="isUploadStoreColumnFixed('msku')"
      >
        <template #default="{ row }">
          <div class="import-status-msku-cell">
            <AmazonUploadStoreCell
              class="import-status-msku-text"
              :text="row.msku"
              :width="360"
            />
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
        v-if="isUploadStoreColumnVisible('owner_name')"
        label="归属人"
        width="110"
        :fixed="isUploadStoreColumnFixed('owner_name')"
      >
        <template #default="{ row }">
          <AmazonUploadStoreCell :text="row.owner_name" :width="220" />
        </template>
      </el-table-column>
      <el-table-column
        v-if="isUploadStoreColumnVisible('department')"
        label="部门"
        width="130"
        :fixed="isUploadStoreColumnFixed('department')"
      >
        <template #default="{ row }">
          <AmazonUploadStoreCell :text="row.department" :width="220" />
        </template>
      </el-table-column>
      <el-table-column
        v-if="isUploadStoreColumnVisible('group_name')"
        label="组名"
        width="80"
        align="center"
        :fixed="isUploadStoreColumnFixed('group_name')"
      >
        <template #default="{ row }">
          {{ row.group_name || "-" }}
        </template>
      </el-table-column>
      <el-table-column
        v-if="isUploadStoreColumnVisible('store')"
        label="店铺"
        width="140"
        :fixed="isUploadStoreColumnFixed('store')"
      >
        <template #default="{ row }">
          <AmazonUploadStoreCell :text="row.store" :width="300" />
        </template>
      </el-table-column>
      <el-table-column
        v-if="isUploadStoreColumnVisible('country')"
        label="国家"
        width="90"
        :fixed="isUploadStoreColumnFixed('country')"
      >
        <template #default="{ row }">
          <AmazonUploadStoreCell :text="row.country" :width="180" />
        </template>
      </el-table-column>
      <el-table-column
        v-if="isUploadStoreColumnVisible('currency')"
        label="货币"
        width="80"
        align="center"
        :fixed="isUploadStoreColumnFixed('currency')"
      >
        <template #default="{ row }">
          {{ currencyOf(row) || "-" }}
        </template>
      </el-table-column>
      <el-table-column
        v-if="isUploadStoreColumnVisible('brand')"
        label="品牌"
        width="120"
        :fixed="isUploadStoreColumnFixed('brand')"
      >
        <template #default="{ row }">
          <AmazonUploadStoreCell :text="row.brand" :width="260" />
        </template>
      </el-table-column>
      <el-table-column
        v-if="isUploadStoreColumnVisible('title')"
        label="标题"
        width="360"
        :fixed="isUploadStoreColumnFixed('title')"
      >
        <template #default="{ row }">
          <AmazonUploadStoreCell :text="titleOf(row)" :width="560" />
        </template>
      </el-table-column>
      <el-table-column
        v-for="index in visibleUploadBulletIndexes"
        :key="`bullet-${index}`"
        :label="`五点${index}`"
        width="320"
        :fixed="
          isUploadStoreColumnFixed(`bullet:${index}`)
        "
      >
        <template #default="{ row }">
          <AmazonUploadStoreCell :text="bulletOf(row, index - 1)" :width="560" />
        </template>
      </el-table-column>
      <el-table-column
        v-if="isUploadStoreColumnVisible('detail')"
        label="详情页"
        width="120"
        :fixed="isUploadStoreColumnFixed('detail')"
      >
        <template #default="{ row }">
          <AmazonUploadStoreCell :text="detailHtml(row)" :width="640" mono />
        </template>
      </el-table-column>
      <el-table-column
        v-if="isUploadStoreColumnVisible('st_words')"
        label="ST词"
        width="260"
        :fixed="isUploadStoreColumnFixed('st_words')"
      >
        <template #default="{ row }">
          <AmazonUploadStoreCell :text="stWordsOf(row)" :width="560" />
        </template>
      </el-table-column>
      <el-table-column
        v-if="isUploadStoreColumnVisible('category_node')"
        label="类目节点"
        width="160"
        :fixed="isUploadStoreColumnFixed('category_node')"
      >
        <template #default="{ row }">
          <AmazonUploadStoreCell :text="row.category_node" :width="300" />
        </template>
      </el-table-column>
      <el-table-column
        v-if="isUploadStoreColumnVisible('price')"
        label="售价"
        width="100"
        align="right"
        :fixed="isUploadStoreColumnFixed('price')"
      >
        <template #default="{ row }">
          {{ priceOf(row) || "-" }}
        </template>
      </el-table-column>
      <el-table-column
        v-if="isUploadStoreColumnVisible('length_cm')"
        label="长(cm)"
        width="100"
        align="right"
        :fixed="isUploadStoreColumnFixed('length_cm')"
      >
        <template #default="{ row }">
          {{ row.length_cm ?? "-" }}
        </template>
      </el-table-column>
      <el-table-column
        v-if="isUploadStoreColumnVisible('width_cm')"
        label="宽(cm)"
        width="100"
        align="right"
        :fixed="isUploadStoreColumnFixed('width_cm')"
      >
        <template #default="{ row }">
          {{ row.width_cm ?? "-" }}
        </template>
      </el-table-column>
      <el-table-column
        v-if="isUploadStoreColumnVisible('height_cm')"
        label="高(cm)"
        width="100"
        align="right"
        :fixed="isUploadStoreColumnFixed('height_cm')"
      >
        <template #default="{ row }">
          {{ row.height_cm ?? "-" }}
        </template>
      </el-table-column>
      <el-table-column
        v-if="isUploadStoreColumnVisible('weight_g')"
        label="重量(g)"
        width="110"
        align="right"
        :fixed="isUploadStoreColumnFixed('weight_g')"
      >
        <template #default="{ row }">
          {{ row.weight_g ?? "-" }}
        </template>
      </el-table-column>
      <el-table-column
        v-for="index in visibleUploadImageIndexes"
        :key="`image-${index}`"
        :label="`图片链接${index}`"
        width="320"
        :fixed="
          isUploadStoreColumnFixed(`image:${index}`)
        "
      >
        <template #default="{ row }">
          <AmazonUploadStoreCell
            :text="imageOf(row, index - 1)"
            :href="imageOf(row, index - 1)"
            :width="620"
            mono
          />
        </template>
      </el-table-column>
      <el-table-column
        v-if="isUploadStoreColumnVisible('product_type')"
        label="新/老品"
        width="90"
        align="center"
        :fixed="isUploadStoreColumnFixed('product_type')"
      >
        <template #default="{ row }">
          {{ row.product_type || "-" }}
        </template>
      </el-table-column>
      <el-table-column
        v-if="canUpdateUpload && isUploadStoreColumnVisible('upload_switch')"
        label="上传开关"
        width="120"
        align="center"
        :fixed="isUploadStoreColumnFixed('upload_switch')"
      >
        <template #default="{ row }">
          <div class="upload-store-switch-cell">
            <el-switch
              :model-value="row.upload_store === '开'"
              :loading="Boolean(row._upload_store_saving)"
              :disabled="Boolean(row._upload_store_saving)"
              :before-change="() => beforeUploadStoreChange(row)"
              size="small"
              style="--el-switch-on-color: #3f9c5a"
              @change="(value) => changeUploadStore(row, value)"
            />
            <span
              class="upload-store-switch-text"
              :class="{ 'is-on': row.upload_store === '开' }"
            >
              {{ row.upload_store || "-" }}
            </span>
          </div>
        </template>
      </el-table-column>
      <el-table-column
        v-if="canUpdateUpload && isUploadStoreColumnVisible('data_adjust')"
        label="数据调整"
        width="110"
        align="center"
        :fixed="isUploadStoreColumnFixed('data_adjust')"
      >
        <template #default="{ row }">
          <el-button
            link
            type="primary"
            size="small"
            @click="openAdjustDialog(row)"
          >
            调整
          </el-button>
        </template>
      </el-table-column>
      <el-table-column
        v-if="isUploadStoreColumnVisible('image_scrape')"
        label="图片抓取"
        width="120"
        align="center"
        :fixed="isUploadStoreColumnFixed('image_scrape')"
      >
        <template #default="{ row }">
          <span class="table-status-cell">
            <el-tag :type="imageScrapeMeta(row).type" effect="plain">
              {{ imageScrapeMeta(row).label }}
            </el-tag>
          </span>
        </template>
      </el-table-column>
      <el-table-column
        v-if="isUploadStoreColumnVisible('image_error')"
        label="图片抓取失败原因"
        width="300"
        :fixed="isUploadStoreColumnFixed('image_error')"
      >
        <template #default="{ row }">
          <AmazonUploadStoreCell
            :text="row.image_scrape_status === 'failed' ? row.image_scrape_error : ''"
            :width="520"
          />
        </template>
      </el-table-column>
      <el-table-column
        v-if="isUploadStoreColumnVisible('upload_condition')"
        label="上传条件"
        width="300"
        :fixed="isUploadStoreColumnFixed('upload_condition')"
      >
        <template #default="{ row }">
          <div class="upload-store-eligibility-cell">
            <span
              class="upload-store-status"
              :class="uploadCheck(row).allowed ? 'is-allowed' : 'is-blocked'"
            >
              {{ uploadCheck(row).allowed ? "可上传" : "不可上传" }}
            </span>
            <AmazonUploadStoreCell
              v-if="!uploadCheck(row).allowed"
              class="upload-store-block-reason"
              :text="uploadCheck(row).reason"
              :width="520"
            />
          </div>
        </template>
      </el-table-column>
      <el-table-column
        v-if="isUploadStoreColumnVisible('upload_file')"
        label="上传文件"
        width="240"
        :fixed="isUploadStoreColumnFixed('upload_file')"
      >
        <template #default="{ row }">
          <AmazonUploadStoreCell
            :text="row.upload_file_name"
            :width="560"
            mono
          />
        </template>
      </el-table-column>
      <el-table-column
        v-if="isUploadStoreColumnVisible('upload_result')"
        label="上传结果"
        width="140"
        :fixed="isUploadStoreColumnFixed('upload_result')"
      >
        <template #default="{ row }">
          <div class="upload-store-record-cell">
            <el-tag :type="uploadRecordMeta(row).type" effect="plain">
              {{ uploadRecordMeta(row).label }}
            </el-tag>
            <time
              v-if="row.upload_time"
              class="upload-store-record-time"
              :datetime="row.upload_time"
            >
              {{ formatDateTimeSeconds(row.upload_time) }}
            </time>
          </div>
        </template>
      </el-table-column>
      <el-table-column
        v-if="isUploadStoreColumnVisible('reupload')"
        label="重新上传"
        width="110"
        align="center"
        :fixed="isUploadStoreColumnFixed('reupload')"
      >
        <template #default="{ row }">
          <el-tooltip :content="resetUploadBlockedReason(row)" placement="top">
            <span>
              <el-button
                link
                :type="canResetUpload(row) ? 'warning' : 'info'"
                :loading="Boolean(resetUploadLoadingIds[row.id])"
                :disabled="
                  Boolean(resetUploadLoadingIds[row.id]) || !canResetUpload(row)
                "
                @click="resetUpload(row)"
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
      width="920px"
      class="upload-store-adjust-dialog"
      align-center
      :close-on-click-modal="false"
    >
      <el-form label-width="88px" class="upload-store-adjust-form">
        <el-tabs v-model="adjustTab">
          <el-tab-pane label="上架参数" name="attributes">
            <div class="upload-store-adjust-grid">
              <el-form-item label="品牌">
                <el-input v-model="adjustForm.brand" maxlength="100" />
              </el-form-item>
              <el-form-item label="类目节点">
                <el-input
                  v-model="adjustForm.categoryNode"
                  maxlength="500"
                />
              </el-form-item>
              <el-form-item label="售价">
                <el-input
                  v-model="adjustForm.price"
                  inputmode="decimal"
                  placeholder="0.00"
                />
              </el-form-item>
              <el-form-item label="长(cm)">
                <el-input v-model="adjustForm.lengthCm" inputmode="decimal" />
              </el-form-item>
              <el-form-item label="宽(cm)">
                <el-input v-model="adjustForm.widthCm" inputmode="decimal" />
              </el-form-item>
              <el-form-item label="高(cm)">
                <el-input v-model="adjustForm.heightCm" inputmode="decimal" />
              </el-form-item>
              <el-form-item label="重量(g)">
                <el-input v-model="adjustForm.weightG" inputmode="decimal" />
              </el-form-item>
            </div>
          </el-tab-pane>

          <el-tab-pane label="图片资料" name="images">
            <template v-if="adjustIsOldProduct">
              <el-alert
                title="保存后会清空当前图片链接，并立即创建图片抓取任务。"
                type="info"
                :closable="false"
                show-icon
                class="upload-store-image-alert"
              />
              <el-form-item label="原链接">
                <el-input
                  v-model="adjustForm.originalLink"
                  clearable
                  placeholder="https://www.amazon.sa/.../dp/B0XXXXXXXX"
                />
              </el-form-item>
            </template>
            <template v-else>
              <el-alert
                title="新品不上传原链接，请手动填写最终使用的图片链接。"
                type="info"
                :closable="false"
                show-icon
                class="upload-store-image-alert"
              />
              <div class="upload-store-image-grid">
                <el-form-item
                  v-for="(_, index) in adjustForm.imageLinks"
                  :key="`adjust-image-${index}`"
                  :label="`图片${index + 1}`"
                >
                  <el-input
                    v-model="adjustForm.imageLinks[index]"
                    clearable
                    placeholder="https://..."
                  />
                </el-form-item>
              </div>
            </template>
          </el-tab-pane>

          <el-tab-pane label="Listing 数据" name="listing">
            <el-alert
              v-if="!adjustHasListing"
              title="当前商品尚无 Listing 数据，可在本页补充并保存。"
              type="info"
              :closable="false"
              show-icon
            />
            <el-alert
              v-else
              title="保存后会使用调整后的 Listing 数据，并清空当前上传结果和视频上传结果。"
              type="info"
              :closable="false"
              show-icon
              class="upload-store-listing-alert"
            />
            <el-form-item label="标题">
              <el-input
                v-model="adjustForm.listingTitle"
                type="textarea"
                :rows="2"
              />
            </el-form-item>
            <el-form-item
              v-for="(_, index) in adjustForm.listingBullets"
              :key="`adjust-bullet-${index}`"
              :label="`五点${index + 1}`"
            >
              <el-input
                v-model="adjustForm.listingBullets[index]"
                type="textarea"
                :rows="2"
              />
            </el-form-item>
            <el-form-item label="ST 词">
              <el-input
                v-model="adjustForm.listingKeywords"
                type="textarea"
                :rows="3"
                placeholder="多个关键词可用顿号、逗号或换行分隔"
              />
            </el-form-item>
          </el-tab-pane>
        </el-tabs>
      </el-form>

      <template #footer>
        <el-button @click="adjustDialogVisible = false">
          取消
        </el-button>
        <el-button
          type="primary"
          :loading="adjustSaving"
          @click="saveAdjustData"
        >
          保存调整
        </el-button>
      </template>
    </el-dialog>
  </div>
</template>

<style scoped>
.upload-store-sheet {
  display: flex;
  flex: 1 1 auto;
  flex-direction: column;
  min-width: 0;
  min-height: 0;
}

.upload-store-table {
  flex: 1;
  min-height: 0;
}

.upload-store-switch-cell {
  display: flex;
  align-items: center;
  justify-content: center;
  gap: 6px;
}

.upload-store-switch-text {
  min-width: 12px;
  color: #8a94a6;
  font-size: 12px;
}

.upload-store-switch-text.is-on {
  color: #3f9c5a;
}

.upload-store-adjust-form {
  max-height: 64vh;
  overflow-y: auto;
  padding-right: 8px;
}

.upload-store-adjust-form :deep(.el-form-item:last-child) {
  margin-bottom: 8px;
}

.upload-store-adjust-grid,
.upload-store-image-grid {
  display: grid;
  grid-template-columns: repeat(2, minmax(0, 1fr));
  gap: 0 20px;
}

.upload-store-image-grid {
  grid-template-columns: 1fr;
}

.upload-store-image-alert {
  margin-bottom: 18px;
}

.upload-store-status {
  display: inline-flex;
  align-items: center;
  justify-content: center;
  min-width: 64px;
  height: 24px;
  padding: 0 8px;
  border: 1px solid transparent;
  border-radius: 4px;
  font-size: 12px;
  font-weight: 500;
  line-height: 22px;
}

.upload-store-status.is-allowed {
  color: #1f9d55;
  background: #ecf8f1;
  border-color: #b7e4c9;
}

.upload-store-status.is-blocked {
  color: #7a8699;
  background: #f5f7fa;
  border-color: #e4e7ed;
}

.upload-store-eligibility-cell {
  display: flex;
  min-width: 0;
  align-items: center;
  gap: 8px;
  white-space: nowrap;
}

.upload-store-eligibility-cell .upload-store-status {
  flex: 0 0 auto;
}

.upload-store-block-reason {
  min-width: 0;
  flex: 1 1 auto;
  overflow: hidden;
  color: #8a94a6;
  font-size: 12px;
}

.upload-store-record-cell {
  display: flex;
  min-width: 0;
  align-items: center;
  gap: 8px;
  color: #697586;
  font-size: 12px;
  white-space: nowrap;
}

.upload-store-record-time {
  font-variant-numeric: tabular-nums;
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
}

.import-status-warning {
  flex: 0 0 auto;
  color: var(--el-color-danger);
  font-size: 15px;
  cursor: help;
}
</style>

<style>
.upload-store-cell-popper {
  max-width: calc(100vw - 32px);
}

.upload-store-cell-popover-text {
  max-height: 360px;
  overflow-y: auto;
  color: #1f2d3d;
  line-height: 1.65;
  overflow-wrap: anywhere;
  white-space: pre-wrap;
}

.upload-store-cell-popover-text.is-mono {
  font-family: Consolas, "Courier New", monospace;
  font-size: 12px;
}
</style>
