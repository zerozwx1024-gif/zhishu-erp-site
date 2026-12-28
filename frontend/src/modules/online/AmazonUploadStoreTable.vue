<script setup>
import { WarningFilled } from "@element-plus/icons-vue";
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
import { buildUploadStoreCondition } from "./upload-store-condition";
import { useOnlineColumnControls } from "./online-column-controls";
import {
  applyTableColumnOrder,
  readOnlineTableColumnPreferences,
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
  { label: "中文核心关键词", value: "chinese_keyword" },
  { label: "英文核心关键词", value: "english_keyword" },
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
const filterOptionsLoadFailed = ref(false);
const filterOptionsLoading = ref(false);

async function loadFilterRows() {
  if (filterOptionsLoading.value) return;
  filterOptionsLoading.value = true;
  try {
    remoteFilterRows.value = await fetchAmazonProductFilterOptions();
    filterOptionsLoadFailed.value = false;
  } catch {
    remoteFilterRows.value = null;
    filterOptionsLoadFailed.value = true;
  } finally {
    filterOptionsLoading.value = false;
  }
}

onMounted(() => {
  void loadFilterRows();
});

function replaceFilterState(nextFilters) {
  mergeFilterState(filterState, nextFilters);
}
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
const adjustImageLinksText = computed({
  get: () => adjustForm.imageLinks.join("\n"),
  set: (value) => {
    const lines = String(value ?? "")
      .replace(/\r\n?/g, "\n")
      .split("\n")
      .slice(0, 9);
    adjustForm.imageLinks = Array.from(
      { length: 9 },
      (_, index) => lines[index] || "",
    );
  },
});
const adjustListingBulletsText = computed({
  get: () => adjustForm.listingBullets.join("\n"),
  set: (value) => {
    const lines = String(value ?? "")
      .replace(/\r\n?/g, "\n")
      .split("\n")
      .slice(0, 5);
    adjustForm.listingBullets = Array.from(
      { length: 5 },
      (_, index) => lines[index] || "",
    );
  },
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
    uploadRecordMeta(row).label !== "未上传"
  );
}

function resetUploadBlockedReason(row) {
  if (!canResetUploadPermission.value) {
    return "当前账号没有重置商品上传的权限";
  }
  if (uploadRecordMeta(row).label === "未上传") {
    return "当前商品尚未上传，无需重新上传";
  }
  return "立即清空本次上传结果，重新进入待上传状态";
}

async function resetUpload(row) {
  if (!canResetUpload(row) || resetUploadLoadingIds[row.id]) return;
  resetUploadLoadingIds[row.id] = true;
  try {
    await resetAmazonProductUpload(row.id);
    ElMessage.success("上传结果已清空，等待 RPA 重新上传");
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

const uploadConditionCache = computed(() => {
  const cache = new Map();
  for (const row of props.products) {
    cache.set(row.id, buildUploadStoreCondition(row));
  }
  return cache;
});

function uploadCheck(row) {
  return (
    uploadConditionCache.value.get(row.id) ||
    buildUploadStoreCondition(row)
  );
}

function uploadRecordMeta(row) {
  return businessResultMeta(row, "uploadStore");
}

function uploadFilterLabel(value) {
  const label = String(value ?? "").trim();
  return label || "-";
}

function uploadFilterResult(value) {
  return uploadRecordMeta({ upload_result: value }).label;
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

function uploadResultFilterCode(label) {
  if (label === "上传成功") return "已上传";
  if (label.startsWith("上传失败")) return "上传失败";
  return label || "";
}

function buildFilterQuery() {
  return {
    ...columnFilterQuery.value,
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
    upload_result:
      uploadResultFilterCode(filterState.uploadResult) || undefined,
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
  searchType.value = effectiveSearchOptions.value[0]?.value || "";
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
  { key: "upload_file", label: "上传文件名" },
  { key: "upload_result", label: "上传结果" },
  { key: "failure_reason", label: "失败原因" },
  { key: "reupload", label: "重试" },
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
  "failure_reason",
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

const uploadStoreColumnWidthDefaults = {
  id: 45,
  date_time: 85,
  msku: 150,
  owner_name: 70,
  department: 80,
  group_name: 70,
  store: 90,
  country: 70,
  currency: 70,
  brand: 70,
  title: 140,
  detail: 140,
  st_words: 140,
  category_node: 100,
  price: 70,
  length_cm: 70,
  width_cm: 70,
  height_cm: 70,
  weight_g: 70,
  ...Object.fromEntries(
    Array.from({ length: 5 }, (_, index) => [
      `bullet:${index + 1}`,
      140,
    ]),
  ),
  ...Object.fromEntries(
    Array.from({ length: 9 }, (_, index) => [
      `image:${index + 1}`,
      140,
    ]),
  ),
  product_type: 70,
  upload_switch: 90,
  data_adjust: 90,
  image_scrape: 90,
  image_error: 200,
  upload_condition: 320,
  upload_file: 240,
  upload_result: 180,
  failure_reason: 200,
  reupload: 90,
};

const {
  hiddenKeys: uploadStoreHiddenColumns,
  exportHiddenKeys: uploadStoreExportHiddenColumns,
  pinnedKeys: uploadStorePinnedColumns,
  rightPinnedKeys: uploadStoreRightPinnedColumns,
  columnOrder: uploadStoreColumnOrder,
  columnWidths: uploadStoreColumnWidths,
  defaultPinnedKeys: uploadStoreDefaultPinnedColumns,
  defaultRightPinnedKeys: uploadStoreDefaultRightPinnedColumns,
  defaultColumnOrder: uploadStoreDefaultColumnOrder,
  isVisible: isUploadStoreColumnVisible,
  fixedPosition: isUploadStoreColumnFixed,
  setColumnOrder: setUploadStoreColumnOrder,
} = useOnlineTableColumns("upload-store", uploadStoreColumnOptions, {
  defaultPinnedKeys: ["id", "date_time", "msku", "owner_name"],
  defaultColumnWidths: uploadStoreColumnWidthDefaults,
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
  tableKey: "upload-store",
  columns: uploadStoreDialogColumnOptions,
  columnOrder: uploadStoreColumnOrder,
  filterConfig: uploadFilterConfig,
  searchOptions: uploadSearchOptions,
  rows: pagedRows,
  getValue: (row, key) =>
    uploadStoreExportValue(row, { key }),
  knownFilterOptions: () => filterOptions.value,
  filterState,
  searchType,
  searchText,
  batchSearchApplied,
});

const storedUploadStorePreferences =
  readOnlineTableColumnPreferences("upload-store");

if (
  Array.isArray(storedUploadStorePreferences.columnOrder) &&
  !storedUploadStorePreferences.columnOrder.includes("failure_reason")
) {
  const migratedOrder = uploadStoreColumnOrder.value.filter(
    (key) => key !== "failure_reason",
  );
  const resultIndex = migratedOrder.indexOf("upload_result");
  migratedOrder.splice(
    resultIndex >= 0 ? resultIndex + 1 : migratedOrder.length,
    0,
    "failure_reason",
  );
  setUploadStoreColumnOrder(migratedOrder);
}

watch(
  [
    uploadStoreColumnOrder,
    uploadStoreHiddenColumns,
    uploadStorePinnedColumns,
    uploadStoreRightPinnedColumns,
    uploadStoreColumnWidths,
    pagedRows,
  ],
  () => {
    void applyTableColumnOrder(
      tableRef,
      uploadStoreColumnOptions,
      uploadStoreColumnOrder.value,
      uploadStoreColumnWidths.value,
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
    failure_reason: businessResultFailureReason(row, "uploadStore"),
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
      :options="columnFilterOptions"
      :filter-config="effectiveFilterConfig"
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
          v-model:hidden-keys="uploadStoreHiddenColumns"
          v-model:export-hidden-keys="uploadStoreExportHiddenColumns"
          v-model:pinned-keys="uploadStorePinnedColumns"
          v-model:right-pinned-keys="uploadStoreRightPinnedColumns"
          v-model:column-order="uploadStoreColumnOrder"
          v-model:column-widths="uploadStoreColumnWidths"
          :column-controls="columnControls"
          :column-control-columns="columnControlColumns"
          :default-column-controls="defaultColumnControls"
          :default-pinned-keys="uploadStoreDefaultPinnedColumns"
          :default-right-pinned-keys="
            uploadStoreDefaultRightPinnedColumns
          "
          :default-column-order="uploadStoreDefaultColumnOrder"
          :default-column-widths="uploadStoreColumnWidthDefaults"
          :columns="uploadStoreDialogColumnOptions"
          :rows="pagedRows"
          :total-rows="totalRows"
          :get-value="uploadStoreExportValue"
          :load-rows="loadExportRows"
          template-key="upload-store"
          file-name="上传店铺"
          sheet-name="上传店铺"
          @update:column-controls="setColumnControls"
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
      class="upload-store-table online-data-table"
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
        label="上传文件名"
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
        width="220"
        :fixed="isUploadStoreColumnFixed('upload_result')"
      >
        <template #default="{ row }">
          <BusinessResultCell :row="row" kind="uploadStore" />
        </template>
      </el-table-column>
      <el-table-column
        v-if="isUploadStoreColumnVisible('failure_reason')"
        label="失败原因"
        width="300"
        :fixed="isUploadStoreColumnFixed('failure_reason')"
      >
        <template #default="{ row }">
          <BusinessFailureReasonCell :row="row" kind="uploadStore" />
        </template>
      </el-table-column>
      <el-table-column
        v-if="isUploadStoreColumnVisible('reupload')"
        label="重试"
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
              <el-form-item label="图片链接">
                <el-input
                  v-model="adjustImageLinksText"
                  type="textarea"
                  :autosize="{ minRows: 9 }"
                  resize="none"
                  placeholder="每行填写一个图片链接，最多9行"
                />
              </el-form-item>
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
                :autosize="{ minRows: 2 }"
                resize="none"
              />
            </el-form-item>
            <el-form-item label="Listing 五点">
              <el-input
                v-model="adjustListingBulletsText"
                type="textarea"
                :autosize="{ minRows: 5 }"
                resize="none"
                placeholder="每行填写一条五点，最多5行"
              />
            </el-form-item>
            <el-form-item label="ST 词">
              <el-input
                v-model="adjustForm.listingKeywords"
                type="textarea"
                :autosize="{ minRows: 3 }"
                resize="none"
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

.upload-store-adjust-grid {
  display: grid;
  grid-template-columns: repeat(2, minmax(0, 1fr));
  gap: 0 20px;
}

.upload-store-adjust-form :deep(.el-textarea__inner) {
  overflow-y: hidden !important;
  resize: none;
  scrollbar-width: none;
}

.upload-store-adjust-form :deep(.el-textarea__inner::-webkit-scrollbar) {
  display: none;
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
