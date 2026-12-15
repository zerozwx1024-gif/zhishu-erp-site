<script setup>
import { ElMessage } from "element-plus";
import zhCn from "element-plus/es/locale/lang/zh-cn";
import { Download, UploadFilled } from "@element-plus/icons-vue";
import {
  computed,
  defineAsyncComponent,
  nextTick,
  onActivated,
  onBeforeUnmount,
  onDeactivated,
  onMounted,
  reactive,
  ref,
  shallowRef,
  watch,
} from "vue";
import { useRouter } from "vue-router";

import AmazonImportBatchDetail from "./AmazonImportBatchDetail.vue";
import { normalizeAmazonImportRecord } from "./import-record";
import {
  canRunOnlineAutoRefresh,
  shouldRefreshParentSheet,
} from "./online-auto-refresh";
import { onlineTables } from "./online.config";
import { ONLINE_SECTIONS } from "./online.sections";
import { ONLINE_PERMISSIONS } from "./online.permissions";
import {
  fetchAmazonBatches,
  fetchAmazonImportView,
  fetchLingxingAdConfigs,
  downloadAmazonImportTemplate,
  getCachedAmazonImportView,
  uploadAmazonImportFile,
} from "./online.api";
import {
  getTemplateFileHandle,
  writeTemplateFile,
} from "./template-download";
import { useAuthStore } from "@/modules/auth/auth.store";
import {
  refreshTableColumnLayouts,
  syncTableScrollPositions,
} from "@/shared/ui/tableLayout";
import OnlineTableAsyncError from "./OnlineTableAsyncError.vue";
import OnlineTableAsyncLoading from "./OnlineTableAsyncLoading.vue";

function asyncOnlineTable(loader) {
  return defineAsyncComponent({
    loader,
    loadingComponent: OnlineTableAsyncLoading,
    errorComponent: OnlineTableAsyncError,
    delay: 0,
    onError(error, retry, fail, attempts) {
      if (attempts <= 2) {
        window.setTimeout(retry, 600);
      } else {
        fail();
      }
    },
  });
}

const RpaFeedbackCharts = asyncOnlineTable(
  () => import("./RpaFeedbackCharts.vue"),
);
const AmazonListingTable = asyncOnlineTable(
  () => import("./AmazonListingTable.vue"),
);
const AmazonUploadStoreTable = asyncOnlineTable(
  () => import("./AmazonUploadStoreTable.vue"),
);
const AmazonRestockTestTable = asyncOnlineTable(
  () => import("./AmazonRestockTestTable.vue"),
);
const AmazonAdOpenTable = asyncOnlineTable(
  () => import("./AmazonAdOpenTable.vue"),
);
const AmazonUploadVideoTable = asyncOnlineTable(
  () => import("./AmazonUploadVideoTable.vue"),
);
const RpaSummaryTable = asyncOnlineTable(
  () => import("./RpaSummaryTable.vue"),
);

const router = useRouter();
const auth = useAuthStore();
const props = defineProps({
  tableKey: {
    type: String,
    default: "",
  },
  sheetKey: {
    type: String,
    default: "",
  },
});
const DEFAULT_PAGE_SIZE = 200;
const SHEET_PAGE_SIZES = [100, 200, 500, 1000];
const SHEET_PAGINATION_STORAGE_KEY =
  "erp:amazon-automation:sheet-pagination:v1";
const importRecordColumns =
  onlineTables[0]?.sheets.find((sheet) => sheet.key === "product-data")
    ?.columns || [];

function normalizeSheetPagination(value) {
  const currentPage = Math.max(
    1,
    Number.parseInt(value?.currentPage, 10) || 1,
  );
  const requestedPageSize = Number.parseInt(value?.pageSize, 10);
  const pageSize = SHEET_PAGE_SIZES.includes(requestedPageSize)
    ? requestedPageSize
    : DEFAULT_PAGE_SIZE;
  return { currentPage, pageSize };
}

function readSheetPagination() {
  if (typeof window === "undefined") return {};
  try {
    const stored = JSON.parse(
      window.sessionStorage.getItem(SHEET_PAGINATION_STORAGE_KEY) || "{}",
    );
    if (!stored || typeof stored !== "object" || Array.isArray(stored)) {
      return {};
    }
    return Object.fromEntries(
      Object.entries(stored).map(([sheetKey, value]) => [
        sheetKey,
        normalizeSheetPagination(value),
      ]),
    );
  } catch {
    return {};
  }
}

const paginationBySheet = reactive(readSheetPagination());
const activeSheetKey = ref("");
const currentPage = ref(1);
const pageSize = ref(DEFAULT_PAGE_SIZE);
const fileInput = ref(null);
const rowsBySheet = shallowRef({});
const loading = ref(false);
const silentRefreshing = ref(false);
const uploading = ref(false);
const resultDialogVisible = ref(false);
const uploadResult = ref(null);
const uploadFailureMessage = ref("");
const listingTotal = ref(0);
const productCount = ref(0);
const importRecordCount = ref(0);
const batchDetailVisible = ref(false);
const activeImportBatch = ref(null);
const listingFilterQuery = ref({});
const uploadStoreFilterQuery = ref({});
const restockTestFilterQuery = ref({});
const adOpenFilterQuery = ref({});
const uploadVideoFilterQuery = ref({});
const rpaSummaryFilterQuery = ref({});
const adConfigs = shallowRef([]);
const TEXT_FILTER_QUERY_DELAY_MS = 0;
const SELECT_FILTER_QUERY_DELAY_MS = 0;
const FIRST_RENDER_ROWS = 30;
let filterReloadTimer = null;
let importRequestSequence = 0;
let lastProductResponseSignature = "";
let lastImportResponseSignature = "";
let adConfigsPromise = null;
let restoringSheetPagination = false;
let paginationRestoreVersion = 0;
const componentActive = ref(true);

function persistSheetPagination() {
  if (typeof window === "undefined") return;
  try {
    window.sessionStorage.setItem(
      SHEET_PAGINATION_STORAGE_KEY,
      JSON.stringify(paginationBySheet),
    );
  } catch {
    // Session storage is optional; keep the in-memory state when unavailable.
  }
}

function rememberSheetPagination(sheetKey = activeSheetKey.value) {
  if (!sheetKey) return;
  paginationBySheet[sheetKey] = normalizeSheetPagination({
    currentPage: currentPage.value,
    pageSize: pageSize.value,
  });
  persistSheetPagination();
}

function restoreSheetPagination(sheetKey) {
  const state = normalizeSheetPagination(paginationBySheet[sheetKey]);
  const restoreVersion = ++paginationRestoreVersion;
  restoringSheetPagination = true;
  currentPage.value = state.currentPage;
  pageSize.value = state.pageSize;
  void nextTick(() => {
    if (restoreVersion === paginationRestoreVersion) {
      restoringSheetPagination = false;
    }
  });
}

const table = computed(
  () =>
    onlineTables.find((item) => item.key === props.tableKey) || null,
);
const activeSheet = computed(() => {
  if (!table.value) return null;
  return (
    table.value.sheets.find((sheet) => sheet.key === activeSheetKey.value) ||
    table.value.sheets[0] ||
    null
  );
});
const accessibleOnlineSections = computed(() => {
  if (!table.value) return [];
  return ONLINE_SECTIONS.map((section) => ({
    ...section,
    sheets: section.sheets
      .map((sheetKey) =>
        table.value.sheets.find(
          (sheet) =>
            sheet.key === sheetKey &&
            sheet.placement !== "dialog" &&
            (!sheet.permission ||
              auth.hasPermission(sheet.permission)),
        ),
      )
      .filter(Boolean),
  })).filter((section) => section.sheets.length > 0);
});
const activeOnlineSection = computed(
  () =>
    accessibleOnlineSections.value.find((section) =>
      section.sheets.some(
        (sheet) => sheet.key === activeSheetKey.value,
      ),
    ) ||
    accessibleOnlineSections.value[0] ||
    null,
);

function navigateOnlineSection(section) {
  if (!table.value) return;
  const target =
    section.sheets.find(
      (sheet) => sheet.key === section.defaultSheet,
    ) || section.sheets[0];
  if (target && target.key !== activeSheetKey.value) {
    router.push(`/online/${table.value.key}/${target.key}`);
  }
}

function navigateOnlineSheet(sheet) {
  if (!table.value || sheet.key === activeSheetKey.value) return;
  router.push(`/online/${table.value.key}/${sheet.key}`);
}
const displayColumns = computed(() => {
  if (!activeSheet.value) return [];
  if (activeSheet.value.key !== "product-data") {
    return activeSheet.value.columns || [];
  }
  return importRecordColumns;
});
const showImportDetailColumn = computed(
  () =>
    activeSheet.value?.key === "product-data" &&
    auth.hasPermission(ONLINE_PERMISSIONS.importDetail),
);
const tableRows = computed(() => {
  if (!activeSheet.value) return [];
  if (activeSheet.value.key === "product-data") {
    return rowsBySheet.value["import-records"] || [];
  }
  if (
    ["upload-store", "ad-open", "upload-video", "rpa-summary"].includes(
      activeSheet.value.key,
    )
  ) {
    return rowsBySheet.value["product-data"] || [];
  }
  return (
    rowsBySheet.value[activeSheet.value.key] ??
    activeSheet.value.rows ??
    []
  );
});
const showInitialLoading = computed(
  () => loading.value && tableRows.value.length === 0,
);
const isServerPaginatedSheet = computed(() =>
  [
    "product-data",
    "temp-sheet",
    "upload-store",
    "restock-test",
    "ad-open",
    "upload-video",
    "rpa-summary",
  ].includes(activeSheet.value?.key),
);
const totalRows = computed(() => {
  if (activeSheet.value?.key === "product-data") {
    return importRecordCount.value;
  }
  if (activeSheet.value?.key === "temp-sheet") {
    return listingTotal.value;
  }
  return (
    activeSheet.value?.key === "upload-store" ||
    activeSheet.value?.key === "restock-test" ||
    activeSheet.value?.key === "ad-open" ||
    activeSheet.value?.key === "upload-video" ||
    activeSheet.value?.key === "rpa-summary"
      ? productCount.value
      : tableRows.value.length
  );
});
const showPagination = computed(
  () => activeSheet.value?.pagination !== false,
);
const pagedRows = computed(() => {
  if (isServerPaginatedSheet.value) return tableRows.value;
  const start = (currentPage.value - 1) * pageSize.value;
  return tableRows.value.slice(start, start + pageSize.value);
});

const resultDialogTitle = computed(() =>
  uploadFailureMessage.value ? "上传失败" : "上传结果",
);
const resultAlertType = computed(() => {
  if (uploadFailureMessage.value) return "error";
  return uploadResult.value?.failed_rows ? "warning" : "success";
});
const resultAlertTitle = computed(() => {
  if (uploadFailureMessage.value) return "文件未能导入";
  if (!uploadResult.value) return "";
  if (uploadResult.value.failed_rows) {
    return "上传完成，部分数据需要修正";
  }
  return "上传完成，数据已写入";
});

watch(
  [
    () => table.value?.key,
    () => props.sheetKey,
  ],
  () => {
    if (!table.value) {
      activeSheetKey.value = "";
      return;
    }
    rememberSheetPagination();
    const requestedKey = String(props.sheetKey || "");
    const nextSheet =
      table.value.sheets.find((sheet) => sheet.key === requestedKey) ||
      table.value.sheets[0];
    activeSheetKey.value = nextSheet?.key || "";
    if (
      requestedKey &&
      requestedKey !== nextSheet?.key &&
      nextSheet?.key
    ) {
      router.replace(`/online/${table.value.key}/${nextSheet.key}`);
    }
    restoreSheetPagination(nextSheet?.key);
  },
  { immediate: true },
);

watch(
  () => activeSheet.value?.key,
  (value, oldValue) => {
    if (!oldValue || !value || value === "rpa-charts") return;
    cancelScheduledImport();
    loadImportData({ silent: true, refreshLayout: true });
  },
);

watch(pageSize, () => {
  if (restoringSheetPagination) return;
  currentPage.value = 1;
});

watch([currentPage, pageSize], () => {
  if (restoringSheetPagination) return;
  rememberSheetPagination();
  loadImportData({ silent: true, refreshLayout: true });
});

onMounted(() => {
  document.addEventListener("visibilitychange", handleVisibilityChange);
  if (activeSheet.value?.key !== "rpa-charts") {
    loadImportData({ silent: true, refreshLayout: true });
  }
});

onActivated(() => {
  const wasActive = componentActive.value;
  componentActive.value = true;
  if (!wasActive && activeSheet.value?.key !== "rpa-charts") {
    loadImportData({ silent: true, refreshLayout: false });
  }
});

onDeactivated(() => {
  componentActive.value = false;
});

onBeforeUnmount(() => {
  cancelScheduledImport();
  document.removeEventListener("visibilitychange", handleVisibilityChange);
});

function openImportBatchDetail(batch) {
  if (!auth.hasPermission(ONLINE_PERMISSIONS.importDetail)) return;
  activeImportBatch.value = batch;
  batchDetailVisible.value = true;
}

async function downloadTemplate() {
  const templateFileName = normalizeTemplateFileName(
    table.value.templateFileName || "导入模板.xlsm",
  );

  try {
    const response = await downloadAmazonImportTemplate();
    const templateBlob = response.data;

    if (typeof window.showSaveFilePicker === "function") {
      const handle = await getTemplateFileHandle(templateFileName, {
        id: "zhishu-erp-template-download",
        suggestedName: templateFileName,
        startIn: "downloads",
        types: [
          {
            description: "Excel 启用宏的工作簿",
            accept: {
              "application/vnd.ms-excel.sheet.macroEnabled.12": [".xlsm"],
            },
          },
        ],
      });
      await writeTemplateFile(handle, templateBlob);
      ElMessage.success(`模板已保存：${handle.name}`);
      return;
    }

    const url = URL.createObjectURL(templateBlob);
    const link = document.createElement("a");
    link.href = url;
    link.download = templateFileName;
    link.rel = "noopener";
    document.body.appendChild(link);
    link.click();
    link.remove();
    window.setTimeout(() => URL.revokeObjectURL(url), 1000);
  } catch (error) {
    if (error?.name !== "AbortError") {
      ElMessage.error(
        error.response?.data?.detail ||
          error.message ||
          "下载导入模板失败",
      );
    }
  }
}

function normalizeTemplateFileName(fileName) {
  let value = String(fileName || "").trim() || "导入模板.xlsm";
  value = value.replace(/[\\/:*?"<>|]/g, "_");
  if (!/\.xlsm$/i.test(value)) {
    value = value.replace(/\.[^.]+$/, "");
    value = `${value}.xlsm`;
  }
  return value;
}

function triggerUpload() {
  if (uploading.value) return;
  fileInput.value?.click();
}

function openFailureDialog(file, message) {
  uploadResult.value = {
    file_name: file?.name || "",
    total_rows: 0,
    success_rows: 0,
    failed_rows: 0,
    created_rows: 0,
    updated_rows: 0,
    errors: [],
  };
  uploadFailureMessage.value = message;
  resultDialogVisible.value = true;
}

async function handleFileChange(event) {
  const file = event.target.files?.[0];
  event.target.value = "";
  if (!file) return;
  if (!/\.(xlsm|xlsx)$/i.test(file.name)) {
    openFailureDialog(file, "请选择 .xlsm 或 .xlsx 文件");
    return;
  }
  if (file.size > 20 * 1024 * 1024) {
    openFailureDialog(file, "文件不能超过 20MB");
    return;
  }

  uploading.value = true;
  try {
    const response = await uploadAmazonImportFile(file);
    uploadResult.value = response.data;
    uploadFailureMessage.value = "";
    resultDialogVisible.value = true;
    await loadImportData();
  } catch (error) {
    const detail =
      error.response?.data?.detail ||
      error.response?.data?.message ||
      error.message ||
      "上传失败，请稍后重试";
    openFailureDialog(file, detail);
  } finally {
    uploading.value = false;
  }
}

async function loadImportData({
  silent = false,
  refreshLayout = !silent,
} = {}) {
  const requestSequence = ++importRequestSequence;
  if (silent) {
    silentRefreshing.value = true;
  } else {
    silentRefreshing.value = false;
    loading.value = true;
  }
  try {
    if (activeSheet.value?.key === "ad-open") {
      void ensureAdConfigsLoaded();
    }
    if (activeSheet.value?.key === "product-data") {
      const page = await fetchAmazonBatches({
        page: currentPage.value,
        pageSize: pageSize.value,
      });
      if (requestSequence !== importRequestSequence) return;
      const importRows = page.results.map(normalizeAmazonImportRecord);
      const importResponseSignature = JSON.stringify({
        rows: page.results,
        count: page.count,
      });
      if (
        importResponseSignature === lastImportResponseSignature &&
        (rowsBySheet.value["import-records"] || []).length ===
          importRows.length
      ) {
        return;
      }
      lastImportResponseSignature = importResponseSignature;
      importRecordCount.value = page.count;
      rowsBySheet.value = {
        ...rowsBySheet.value,
        "import-records": importRows,
      };
      await nextTick();
      syncTableScrollPositions();
      if (refreshLayout) {
        refreshTableColumnLayouts();
      }
      return;
    }
    const filters =
      activeSheet.value?.key === "upload-store"
        ? uploadStoreFilterQuery.value
        : activeSheet.value?.key === "restock-test"
          ? restockTestFilterQuery.value
          : activeSheet.value?.key === "temp-sheet"
            ? listingFilterQuery.value
            : activeSheet.value?.key === "ad-open"
              ? adOpenFilterQuery.value
              : activeSheet.value?.key === "upload-video"
                ? uploadVideoFilterQuery.value
                : activeSheet.value?.key === "rpa-summary"
                  ? rpaSummaryFilterQuery.value
                : {};
    const view = activeSheet.value?.key || "";
    const requestOptions = {
      page: currentPage.value,
      pageSize: pageSize.value,
      filters,
      view,
    };
    const responsePromise = fetchAmazonImportView(requestOptions);
    const currentProductRows = rowsBySheet.value["product-data"] || [];
    const cached = currentProductRows.length
      ? null
      : getCachedAmazonImportView(requestOptions);
    if (cached) {
      productCount.value = cached.productCount;
      listingTotal.value = cached.productCount;
      lastProductResponseSignature = JSON.stringify({
        products: cached.products,
        productCount: cached.productCount,
      });
      rowsBySheet.value = {
        ...rowsBySheet.value,
        "product-data": normalizeProductRows(cached.products),
      };
      await nextTick();
      syncTableScrollPositions();
      if (refreshLayout) {
        refreshTableColumnLayouts();
      }
    }

    const { products, productCount: totalProducts } =
      await responsePromise;
    if (requestSequence !== importRequestSequence) return;
    const responseSignature = JSON.stringify({
      products,
      productCount: totalProducts,
    });
    const latestProductRows = rowsBySheet.value["product-data"] || [];
    if (
      responseSignature === lastProductResponseSignature &&
      latestProductRows.length === products.length
    ) {
      return;
    }
    lastProductResponseSignature = responseSignature;
    productCount.value = totalProducts;
    listingTotal.value = totalProducts;
    const previousRows = rowsBySheet.value;
    const productRows = normalizeProductRows(products);
    const firstRenderRows =
      productRows.length > FIRST_RENDER_ROWS
        ? productRows.slice(0, FIRST_RENDER_ROWS)
        : productRows;
    rowsBySheet.value = {
      ...previousRows,
      "product-data": firstRenderRows,
    };
    await nextTick();
    syncTableScrollPositions();
    if (refreshLayout && firstRenderRows.length === productRows.length) {
      refreshTableColumnLayouts();
    }
    if (firstRenderRows.length < productRows.length) {
      requestAnimationFrame(() => {
        requestAnimationFrame(async () => {
          if (requestSequence !== importRequestSequence) return;
          rowsBySheet.value = {
            ...rowsBySheet.value,
            "product-data": productRows,
          };
          await nextTick();
          syncTableScrollPositions();
          if (refreshLayout) {
            refreshTableColumnLayouts();
          }
        });
      });
    }
  } catch (error) {
    if (requestSequence !== importRequestSequence) return;
    if (!silent && error.response?.status !== 401) {
      ElMessage.warning("导入数据暂时无法加载，请稍后刷新");
    }
  } finally {
    if (requestSequence === importRequestSequence) {
      if (silent) silentRefreshing.value = false;
      else loading.value = false;
    }
  }
}

function normalizeProductRows(products) {
  return [...products]
    .sort((left, right) => Number(left.id) - Number(right.id))
    .map((row, index) => ({
      ...row,
      serial: index + 1,
      newOld: row.product_type,
      importStatus: row.import_status,
      updatedAt: row.updated_at,
    }));
}

async function ensureAdConfigsLoaded() {
  if (adConfigs.value.length || adConfigsPromise) {
    await adConfigsPromise;
    return;
  }
  adConfigsPromise = fetchLingxingAdConfigs()
    .then((rows) => {
      adConfigs.value = rows;
    })
    .catch(() => {
      adConfigsPromise = null;
    });
  await adConfigsPromise;
}

function cancelScheduledImport() {
  if (filterReloadTimer) {
    clearTimeout(filterReloadTimer);
    filterReloadTimer = null;
  }
}

function handleVisibilityChange() {
  if (!shouldRefreshParentSheet(activeSheet.value?.key)) return;
  if (
    document.visibilityState !== "visible" ||
    !canRunOnlineAutoRefresh({
      componentActive: componentActive.value,
      visibilityState: document.visibilityState,
      loading: loading.value,
      refreshing: silentRefreshing.value,
      uploading: uploading.value,
      sheetKey: activeSheet.value?.key,
    })
  ) {
    return;
  }
  void loadImportData({ silent: true, refreshLayout: false });
}

function scheduleFilteredImport(delay) {
  cancelScheduledImport();
  filterReloadTimer = setTimeout(() => {
    filterReloadTimer = null;
    loadImportData({ silent: true, refreshLayout: true });
  }, delay);
}

function applyProductFilters(target, filters) {
  const previous = target.value || {};
  const next = filters || {};
  const searchChanged =
    String(previous.search || "") !== String(next.search || "") ||
    String(previous.batch_search || "") !==
      String(next.batch_search || "");
  importRequestSequence += 1;
  loading.value = false;
  target.value = next;
  if (currentPage.value !== 1) currentPage.value = 1;
  else {
    scheduleFilteredImport(
      searchChanged
        ? TEXT_FILTER_QUERY_DELAY_MS
        : SELECT_FILTER_QUERY_DELAY_MS,
    );
  }
}

function handleListingFilterChange(filters) {
  applyProductFilters(listingFilterQuery, filters);
}

function handleUploadStoreFilterChange(filters) {
  applyProductFilters(uploadStoreFilterQuery, filters);
}

function handleRestockTestFilterChange(filters) {
  applyProductFilters(restockTestFilterQuery, filters);
}

function handleAdOpenFilterChange(filters) {
  applyProductFilters(adOpenFilterQuery, filters);
}

function handleUploadVideoFilterChange(filters) {
  applyProductFilters(uploadVideoFilterQuery, filters);
}

function handleRpaSummaryFilterChange(filters) {
  applyProductFilters(rpaSummaryFilterQuery, filters);
}
</script>

<template>
  <section class="page online-page">
    <header v-if="table" class="online-shell-header">
      <div class="online-shell-title">
        <span class="online-shell-mark" aria-hidden="true">AZ</span>
        <div>
          <span>ONLINE OPERATIONS</span>
          <h1>{{ table.title }}</h1>
          <p>
            {{ activeOnlineSection?.description || table.description }}
          </p>
        </div>
      </div>
      <nav
        v-if="accessibleOnlineSections.length > 1"
        class="online-section-tabs"
        aria-label="在线表模块"
      >
        <button
          v-for="section in accessibleOnlineSections"
          :key="section.key"
          type="button"
          class="online-section-tab"
          :class="{
            'is-active': activeOnlineSection?.key === section.key,
          }"
          :aria-current="
            activeOnlineSection?.key === section.key
              ? 'page'
              : undefined
          "
          @click="navigateOnlineSection(section)"
        >
          {{ section.label }}
        </button>
      </nav>
    </header>

    <el-card shadow="never" class="table-card online-workspace-card">
      <template v-if="table">
        <div
          v-if="activeOnlineSection?.sheets.length > 1"
          class="online-view-bar"
        >
          <div class="online-view-summary">
            <span>当前视图</span>
            <strong>{{ activeSheet?.name }}</strong>
            <p>{{ activeSheet?.description }}</p>
          </div>
          <div
            class="online-view-tabs"
            role="tablist"
            aria-label="工作视图"
          >
            <button
              v-for="sheet in activeOnlineSection.sheets"
              :key="sheet.key"
              type="button"
              role="tab"
              class="online-view-tab"
              :class="{
                'is-active': activeSheet?.key === sheet.key,
              }"
              :aria-selected="activeSheet?.key === sheet.key"
              @click="navigateOnlineSheet(sheet)"
            >
              {{ sheet.name }}
            </button>
          </div>
        </div>

        <div
          v-if="activeSheet?.showImportToolbar"
          class="online-toolbar"
        >
          <div class="online-actions">
            <el-button
              v-if="auth.hasPermission('online.import')"
              class="online-action-button online-template-button"
              @click="downloadTemplate"
            >
              <el-icon>
                <Download />
              </el-icon>
              <span>下载模板</span>
            </el-button>
            <el-button
              v-if="auth.hasPermission('online.import')"
              class="online-action-button online-upload-button"
              :loading="uploading"
              @click="triggerUpload"
            >
              <el-icon v-if="!uploading">
                <UploadFilled />
              </el-icon>
              <span>{{ uploading ? "正在上传" : "上传文件" }}</span>
            </el-button>
          </div>
          <input
            ref="fileInput"
            class="online-file-input"
            type="file"
            accept=".xlsm,.xlsx"
            @change="handleFileChange"
          />
        </div>

        <el-table
          v-if="activeSheet?.columns?.length"
          :key="activeSheet.key"
          v-online-row-selection
          v-online-column-resize
          v-loading="showInitialLoading"
          element-loading-text="正在加载数据…"
          element-loading-background="rgba(255, 255, 255, 0.96)"
          :data="pagedRows"
          row-key="id"
          :empty-text="loading ? '正在加载数据…' : '暂无数据'"
          scrollbar-always-on
        >
          <el-table-column
            v-for="column in displayColumns"
            :key="column.prop"
            :prop="column.prop"
            :label="column.label"
            :align="column.align"
          >
            <template #default="{ row }">
              <span
                :class="{
                  'is-positive-danger':
                    column.dangerWhenPositive &&
                    Number(row[column.prop] || 0) > 0,
                }"
              >
                {{ row[column.prop] ?? "-" }}
              </span>
            </template>
          </el-table-column>
          <el-table-column
            v-if="showImportDetailColumn"
            label="详情"
            width="86"
            align="center"
            fixed="right"
          >
            <template #default="{ row }">
              <el-button
                link
                type="primary"
                @click="openImportBatchDetail(row)"
              >
                查看
              </el-button>
            </template>
          </el-table-column>
          <el-table-column
            label=""
            min-width="1"
            class-name="online-table-flex-spacer"
          />
        </el-table>
        <div
          v-else-if="activeSheet?.layout === 'custom'"
          v-loading="showInitialLoading"
          element-loading-text="正在加载数据…"
          element-loading-background="rgba(255, 255, 255, 0.98)"
          class="online-custom-stage"
        >
          <KeepAlive :max="3">
            <AmazonListingTable
              v-if="activeSheet?.key === 'temp-sheet'"
              v-model:current-page="currentPage"
              :page-size="pageSize"
              :total-rows="totalRows"
              :products="rowsBySheet['product-data'] || []"
              @refresh="loadImportData({ silent: true })"
              @filter-change="handleListingFilterChange"
            />
            <RpaSummaryTable
              v-else-if="activeSheet?.key === 'rpa-summary'"
              :products="rowsBySheet['product-data'] || []"
              :total-rows="totalRows"
              @refresh="loadImportData({ silent: true })"
              @filter-change="handleRpaSummaryFilterChange"
            />
            <RpaFeedbackCharts
              v-else-if="activeSheet?.key === 'rpa-charts'"
            />
            <AmazonUploadStoreTable
              v-else-if="activeSheet?.key === 'upload-store'"
              v-model:current-page="currentPage"
              :page-size="pageSize"
              :total-rows="totalRows"
              :products="rowsBySheet['product-data'] || []"
              @refresh="loadImportData({ silent: true })"
              @filter-change="handleUploadStoreFilterChange"
            />
            <AmazonRestockTestTable
              v-else-if="activeSheet?.key === 'restock-test'"
              v-model:current-page="currentPage"
              :page-size="pageSize"
              :total-rows="totalRows"
              :products="rowsBySheet['product-data'] || []"
              @refresh="loadImportData({ silent: true })"
              @filter-change="handleRestockTestFilterChange"
            />
            <AmazonAdOpenTable
              v-else-if="activeSheet?.key === 'ad-open'"
              :products="rowsBySheet['product-data'] || []"
              :ad-configs="adConfigs"
              :total-rows="totalRows"
              @refresh="loadImportData({ silent: true })"
              @filter-change="handleAdOpenFilterChange"
            />
            <AmazonUploadVideoTable
              v-else-if="activeSheet?.key === 'upload-video'"
              :products="rowsBySheet['product-data'] || []"
              :total-rows="totalRows"
              @refresh="loadImportData({ silent: true })"
              @filter-change="handleUploadVideoFilterChange"
            />
            <div
              v-else
              class="online-custom-sheet"
              :data-sheet-key="activeSheet.key"
            >
              <el-empty
                :description="`${activeSheet.name}：待添加排版布局`"
              />
            </div>
          </KeepAlive>
        </div>
        <el-empty v-else description="暂无 Sheet 数据" />

        <div v-if="showPagination" class="online-table-footer">
          <div class="list-pagination online-pagination">
            <el-config-provider :locale="zhCn">
              <el-pagination
                v-model:current-page="currentPage"
                v-model:page-size="pageSize"
                :total="totalRows"
                :page-sizes="SHEET_PAGE_SIZES"
                :pager-count="7"
                :hide-on-single-page="false"
                layout="total, prev, pager, next, sizes, jumper"
                background
              />
            </el-config-provider>
          </div>
        </div>
      </template>
      <el-empty v-else description="在线表不存在或尚未配置" />
    </el-card>

    <el-dialog
      v-model="resultDialogVisible"
      :title="resultDialogTitle"
      width="720px"
      class="import-result-dialog"
      align-center
      :close-on-click-modal="false"
    >
      <div v-if="uploadResult" class="import-result">
        <el-alert
          :type="resultAlertType"
          :title="resultAlertTitle"
          :description="uploadFailureMessage || uploadResult.file_name"
          :closable="false"
          show-icon
        />

        <div v-if="!uploadFailureMessage" class="import-result-grid">
          <div class="import-result-item">
            <span>总行数</span>
            <strong>{{ uploadResult.total_rows }}</strong>
          </div>
          <div class="import-result-item is-success">
            <span>成功</span>
            <strong>{{ uploadResult.success_rows }}</strong>
          </div>
          <div class="import-result-item is-failed">
            <span>失败</span>
            <strong>{{ uploadResult.failed_rows }}</strong>
          </div>
          <div class="import-result-item">
            <span>新增</span>
            <strong>{{ uploadResult.created_rows }}</strong>
          </div>
          <div class="import-result-item">
            <span>更新</span>
            <strong>{{ uploadResult.updated_rows }}</strong>
          </div>
          <div class="import-result-item">
            <span>抓取任务</span>
            <strong>{{ uploadResult.scrape_jobs_created ?? 0 }}</strong>
          </div>
          <div class="import-result-item">
            <span>AI 任务</span>
            <strong>{{ uploadResult.ai_tasks_queued ?? 0 }}</strong>
          </div>
        </div>

        <template v-if="!uploadFailureMessage">
          <div
            v-if="uploadResult.errors?.length"
            class="import-result-errors"
          >
            <div class="import-result-errors-title">
              失败明细（共 {{ uploadResult.errors.length }} 条）
            </div>
            <el-table
              :data="uploadResult.errors"
              size="small"
              max-height="260"
              scrollbar-always-on
              border
            >
              <el-table-column
                prop="row_number"
                label="行号"
                align="center"
              />
              <el-table-column prop="msku" label="MSKU" />
              <el-table-column prop="store" label="店铺" />
              <el-table-column
                prop="column"
                label="错误列"
                align="center"
              />
              <el-table-column prop="field" label="字段" />
              <el-table-column
                prop="message"
                label="原因"
              />
            </el-table>
          </div>
          <el-empty
            v-else
            class="import-result-empty"
            description="全部数据校验通过"
            :image-size="64"
          />
        </template>
      </div>
      <template #footer>
        <el-button type="primary" @click="resultDialogVisible = false">
          知道了
        </el-button>
      </template>
    </el-dialog>

    <AmazonImportBatchDetail
      v-model="batchDetailVisible"
      :batch="activeImportBatch"
    />
  </section>
</template>

<style scoped>
.online-page {
  gap: 8px;
}

.online-shell-header {
  display: flex;
  flex: 0 0 auto;
  align-items: center;
  justify-content: space-between;
  gap: 20px;
  min-height: 62px;
  padding: 9px 14px 9px 12px;
  border: 1px solid var(--erp-color-border);
  border-radius: 12px;
  background:
    linear-gradient(115deg, #f7fbff 0%, #ffffff 58%),
    #fff;
  box-shadow: 0 1px 2px rgba(15, 23, 42, 0.04);
}

.online-shell-title {
  display: flex;
  min-width: 0;
  align-items: center;
  gap: 11px;
}

.online-shell-mark {
  display: inline-grid;
  width: 36px;
  height: 36px;
  flex: 0 0 36px;
  place-items: center;
  border-radius: 10px;
  background: linear-gradient(145deg, #2563eb, #1d4ed8);
  color: #fff;
  box-shadow: 0 5px 12px rgba(37, 99, 235, 0.22);
  font-size: 10px;
  font-weight: 800;
  letter-spacing: 0.08em;
}

.online-shell-title > div {
  min-width: 0;
}

.online-shell-title > div > span {
  display: block;
  color: #6b8fc7;
  font-size: 9px;
  font-weight: 700;
  letter-spacing: 0.12em;
  line-height: 1.2;
}

.online-shell-title h1 {
  margin: 1px 0 2px;
  color: #172033;
  font-size: 17px;
  font-weight: 700;
  line-height: 1.25;
}

.online-shell-title p {
  max-width: 620px;
  margin: 0;
  overflow: hidden;
  color: var(--erp-color-text-secondary);
  font-size: 11px;
  line-height: 1.45;
  text-overflow: ellipsis;
  white-space: nowrap;
}

.online-section-tabs,
.online-view-tabs {
  display: inline-flex;
  flex: 0 0 auto;
  align-items: center;
  gap: 3px;
  padding: 3px;
  border-radius: 9px;
  background: #edf2f8;
}

.online-section-tab,
.online-view-tab {
  border: 0;
  border-radius: 7px;
  background: transparent;
  color: var(--erp-color-text-secondary);
  font: inherit;
  font-weight: 600;
  white-space: nowrap;
  cursor: pointer;
  transition:
    color 0.15s ease,
    background-color 0.15s ease,
    box-shadow 0.15s ease;
}

.online-section-tab {
  height: 34px;
  padding: 0 15px;
  font-size: 12px;
}

.online-section-tab:hover,
.online-view-tab:hover {
  color: var(--erp-color-text);
}

.online-section-tab.is-active,
.online-view-tab.is-active {
  background: #fff;
  color: var(--erp-color-primary);
  box-shadow: 0 1px 4px rgba(15, 23, 42, 0.12);
}

.online-workspace-card {
  --el-card-padding: 0;
}

.online-view-bar {
  display: flex;
  flex: 0 0 auto;
  align-items: center;
  justify-content: space-between;
  gap: 16px;
  min-height: 50px;
  padding: 8px 14px;
  border-bottom: 1px solid var(--erp-color-border-soft);
  background: #fbfcff;
}

.online-view-summary {
  display: flex;
  min-width: 0;
  align-items: baseline;
  gap: 7px;
}

.online-view-summary > span {
  flex: 0 0 auto;
  color: #6b8fc7;
  font-size: 10px;
  font-weight: 700;
  letter-spacing: 0.05em;
}

.online-view-summary strong {
  flex: 0 0 auto;
  color: var(--erp-color-text);
  font-size: 13px;
  font-weight: 700;
}

.online-view-summary p {
  min-width: 0;
  margin: 0;
  overflow: hidden;
  color: var(--erp-color-text-muted);
  font-size: 11px;
  text-overflow: ellipsis;
  white-space: nowrap;
}

.online-view-tab {
  height: 28px;
  padding: 0 11px;
  font-size: 11px;
}

.online-toolbar {
  display: flex;
  flex: 0 0 auto;
  flex-wrap: wrap;
  align-items: center;
  justify-content: space-between;
  gap: 10px;
  min-height: 32px;
  min-height: 50px;
  margin-bottom: 0;
  padding: 9px 14px;
  border-bottom: 1px solid var(--erp-color-border-soft);
  background: #fbfcff;
}

.online-actions {
  display: flex;
  flex-wrap: wrap;
  align-items: center;
  gap: 10px;
}

.online-actions .el-button + .el-button {
  margin-left: 0;
}

.online-actions .online-action-button {
  display: inline-flex;
  height: 34px;
  align-items: center;
  justify-content: center;
  gap: 7px;
  padding: 0 14px;
  border-radius: 6px;
  box-shadow: none;
  font-size: 13px;
  font-weight: 500;
  transition:
    border-color 160ms ease,
    background-color 160ms ease,
    color 160ms ease;
}

.online-actions .online-action-button .el-icon {
  width: 15px;
  height: 15px;
  color: #667085;
  font-size: 15px;
}

.online-actions .online-template-button {
  border-color: #d8dee8;
  background: #ffffff;
  color: #475467;
}

.online-actions .online-template-button:hover,
.online-actions .online-template-button:focus-visible {
  border-color: #b8c2d0;
  background: #f7f9fc;
  color: #344054;
}

.online-actions .online-upload-button {
  border-color: #c8d8e8;
  background: #f7fafc;
  color: #315f85;
}

.online-actions .online-upload-button .el-icon {
  color: #527a9c;
}

.online-actions .online-upload-button:hover,
.online-actions .online-upload-button:focus-visible {
  border-color: #adc5da;
  background: #eef5fa;
  color: #254e70;
}

.online-actions .online-upload-button:active,
.online-actions .online-template-button:active {
  background: #eef2f7;
}

.online-actions .online-upload-button.is-loading {
  border-color: #d5e1ec;
  background: #f2f6f9;
  color: #6c879e;
}

.is-positive-danger {
  color: #d93025;
  font-weight: 600;
}

.online-file-input {
  display: none;
}

.online-table-footer {
  display: flex;
  flex: 0 0 auto;
  align-items: center;
  justify-content: flex-end;
  min-width: 0;
  margin-top: 0;
  padding: 10px 14px;
  border-top: 1px solid var(--erp-color-border-soft);
}

.online-custom-stage {
  display: flex;
  flex: 1 1 auto;
  flex-direction: column;
  align-items: stretch;
  min-width: 0;
  min-height: 0;
  padding: 0;
}

.online-custom-stage
  :deep(.ai-listing-sheet, .upload-store-sheet, .restock-test-sheet),
.online-custom-stage
  :deep(.ad-open-sheet, .upload-video-sheet, .rpa-summary-sheet) {
  width: 100%;
}

.online-workspace-card :deep(.online-filter-bar) {
  margin-bottom: 0;
  padding: 10px 14px 11px;
  border-bottom: 1px solid var(--erp-color-border-soft);
  background: #fbfcff;
}

.online-workspace-card :deep(.feedback-table-page) {
  gap: 10px;
  padding: 12px 14px 0;
}

.online-workspace-card :deep(.feedback-filter-bar) {
  padding: 9px 10px;
  border-color: var(--erp-color-border-soft);
  background: #fbfcff;
}

.online-custom-stage :deep(.el-table) {
  width: 100% !important;
  margin-top: 0;
}

.online-custom-sheet {
  display: flex;
  flex: 1 1 auto;
  align-items: center;
  justify-content: center;
  min-height: 320px;
}

.online-custom-stage + .online-table-footer,
.online-custom-sheet + .online-table-footer,
.ai-listing-sheet + .online-table-footer,
.upload-store-sheet + .online-table-footer,
.rpa-charts-sheet + .online-table-footer {
  margin-top: 0;
}

.online-pagination {
  flex: 0 0 auto;
  margin: 0;
  padding: 0;
  border: 0;
  overflow: visible;
}

:deep(.online-pagination .el-pagination) {
  flex-wrap: nowrap;
  white-space: nowrap;
}

@media (max-width: 960px) {
  .online-shell-header {
    align-items: flex-start;
    flex-direction: column;
    gap: 8px;
    padding: 10px 12px;
  }

  .online-shell-title p {
    display: none;
  }

  .online-section-tabs {
    width: 100%;
  }

  .online-section-tab {
    flex: 1 1 0;
  }

  .online-view-bar {
    align-items: flex-start;
    flex-direction: column;
    gap: 7px;
  }

  .online-view-summary p {
    display: none;
  }

  .online-view-tabs {
    max-width: 100%;
    overflow-x: auto;
  }

  .online-table-footer {
    flex-wrap: wrap;
  }

  .online-pagination {
    justify-content: flex-end;
  }
}
</style>

<style>
.import-result-dialog {
  max-width: calc(100vw - 32px);
}

.import-result {
  display: flex;
  flex-direction: column;
  gap: 16px;
}

.import-result-grid {
  display: grid;
  grid-template-columns: repeat(6, minmax(0, 1fr));
  gap: 10px;
}

.import-result-item {
  display: flex;
  flex-direction: column;
  gap: 6px;
  padding: 12px 14px;
  background: #f7f9fc;
  border: 1px solid #eef2f7;
  border-radius: 8px;
}

.import-result-item span {
  color: #7a8699;
  font-size: 12px;
}

.import-result-item strong {
  color: #1f2d3d;
  font-size: 22px;
  line-height: 1;
}

.import-result-item.is-success strong {
  color: #1f9d55;
}

.import-result-item.is-failed strong {
  color: #d93025;
}

.import-result-errors {
  display: flex;
  flex-direction: column;
  gap: 10px;
}

.import-result-errors-title {
  color: #d93025;
  font-size: 13px;
  font-weight: 600;
}

.import-result-empty {
  padding: 6px 0;
}

@media (max-width: 760px) {
  .import-result-grid {
    grid-template-columns: repeat(2, minmax(0, 1fr));
  }
}
</style>
