<script setup>
import { ElMessage } from "element-plus";
import zhCn from "element-plus/es/locale/lang/zh-cn";
import {
  computed,
  defineAsyncComponent,
  nextTick,
  onBeforeUnmount,
  onMounted,
  ref,
  shallowRef,
  watch,
} from "vue";
import { useRoute, useRouter } from "vue-router";

import AmazonAdOpenTable from "./AmazonAdOpenTable.vue";
import AmazonListingTable from "./AmazonListingTable.vue";
import AmazonRestockTestTable from "./AmazonRestockTestTable.vue";
import AmazonUploadStoreTable from "./AmazonUploadStoreTable.vue";
import AmazonUploadVideoTable from "./AmazonUploadVideoTable.vue";
import RpaSummaryTable from "./RpaSummaryTable.vue";
import { normalizeAmazonImportRecord } from "./import-record";
import { onlineTables } from "./online.config";
import {
  fetchAmazonBatches,
  fetchAmazonErrors,
  fetchAmazonImportView,
  fetchLingxingAdConfigs,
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

const RpaFeedbackCharts = defineAsyncComponent(
  () => import("./RpaFeedbackCharts.vue"),
);

const route = useRoute();
const router = useRouter();
const auth = useAuthStore();
const activeSheetKey = ref("");
const currentPage = ref(1);
const pageSize = ref(20);
const fileInput = ref(null);
const rowsBySheet = shallowRef({});
const loading = ref(false);
const uploading = ref(false);
const resultDialogVisible = ref(false);
const uploadResult = ref(null);
const uploadFailureMessage = ref("");
const dialogVisible = ref(false);
const activeDialogSheetKey = ref("");
const dialogPage = ref(1);
const dialogPageSize = ref(20);
const dialogTotals = ref({});
const listingTotal = ref(0);
const productCount = ref(0);
const importRecordCount = ref(0);
const listingFilterQuery = ref({});
const uploadStoreFilterQuery = ref({});
const restockTestFilterQuery = ref({});
const adOpenFilterQuery = ref({});
const uploadVideoFilterQuery = ref({});
const adConfigs = shallowRef([]);
const TEXT_FILTER_QUERY_DELAY_MS = 280;
const SELECT_FILTER_QUERY_DELAY_MS = 0;
const FILTER_FIRST_RENDER_ROWS = 8;
let filterReloadTimer = null;
let importRequestSequence = 0;
let filterRenderPending = false;
let adConfigsPromise = null;

const table = computed(
  () =>
    onlineTables.find((item) => item.key === route.meta.onlineTableKey) || null,
);
const activeSheet = computed(() => {
  if (!table.value) return null;
  return (
    table.value.sheets.find((sheet) => sheet.key === activeSheetKey.value) ||
    table.value.sheets[0] ||
    null
  );
});
const dialogSheets = computed(
  () =>
    table.value?.sheets.filter((sheet) => sheet.placement === "dialog") ??
    [],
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
const dialogSheet = computed(
  () =>
    dialogSheets.value.find(
      (sheet) => sheet.key === activeDialogSheetKey.value,
    ) || null,
);
const dialogRows = computed(() => {
  if (!dialogSheet.value) return [];
  return (
    rowsBySheet.value[dialogSheet.value.key] ??
    dialogSheet.value.rows ??
    []
  );
});
const totalDialogRows = computed(
  () => dialogTotals.value[dialogSheet.value?.key] ?? dialogRows.value.length,
);
const pagedDialogRows = computed(() => dialogRows.value);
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
    () => route.params.sheetKey,
    () => route.meta.onlineSheetKey,
  ],
  () => {
    if (!table.value) {
      activeSheetKey.value = "";
      return;
    }
    const requestedKey = String(
      route.meta.onlineSheetKey || route.params.sheetKey || "",
    );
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
    currentPage.value = 1;
  },
  { immediate: true },
);

watch(
  () => activeSheet.value?.key,
  (_value, oldValue) => {
    const pageChanged = currentPage.value !== 1;
    if (pageChanged) currentPage.value = 1;
    if (
      oldValue &&
      !pageChanged &&
      activeSheet.value?.key !== "rpa-charts"
    ) {
      cancelScheduledImport();
      loadImportData({ silent: true, refreshLayout: true });
    }
  },
);

watch(pageSize, () => {
  currentPage.value = 1;
});

watch([currentPage, pageSize], () => {
  loadImportData({ silent: true, refreshLayout: true });
});

watch(dialogPageSize, () => {
  dialogPage.value = 1;
});

watch([dialogPage, dialogPageSize], loadDialogData);

onMounted(() => {
  if (activeSheet.value?.key !== "rpa-charts") {
    loadImportData({ silent: true, refreshLayout: true });
  }
});

onBeforeUnmount(cancelScheduledImport);

async function openDataDialog(sheet) {
  activeDialogSheetKey.value = sheet.key;
  dialogPage.value = 1;
  dialogVisible.value = true;
  await loadDialogData();
}

async function loadDialogData() {
  const sheet = dialogSheet.value;
  if (!sheet || !dialogVisible.value) return;
  loading.value = true;
  try {
    const page =
      sheet.key === "import-errors"
          ? await fetchAmazonErrors({
              page: dialogPage.value,
              pageSize: dialogPageSize.value,
            })
          : { count: dialogRows.value.length, results: dialogRows.value };
    const rows =
      sheet.key === "import-errors"
          ? page.results.map((row) => ({
              ...row,
              rowNumber: row.excel_row ?? row.row_number,
            }))
          : page.results;
    rowsBySheet.value = {
      ...rowsBySheet.value,
      [sheet.key]: rows,
    };
    dialogTotals.value = {
      ...dialogTotals.value,
      [sheet.key]: page.count,
    };
  } catch {
    ElMessage.warning("当前数据暂时无法加载");
  } finally {
    loading.value = false;
  }
}

async function downloadTemplate() {
  if (!table.value?.templateUrl) {
    ElMessage.warning("尚未配置导入模板");
    return;
  }
  const templateUrl = table.value.templateUrl;
  const templateFileName = normalizeTemplateFileName(
    table.value.templateFileName || "导入模板.xlsm",
  );

  if (typeof window.showSaveFilePicker === "function") {
    try {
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
      const response = await fetch(templateUrl);
      if (!response.ok) throw new Error("读取导入模板失败");
      await writeTemplateFile(handle, await response.blob());
      ElMessage.success(`模板已保存：${handle.name}`);
    } catch (error) {
      if (error?.name !== "AbortError") {
        ElMessage.error(error?.message || "保存导入模板失败");
      }
    }
    return;
  }
  const link = document.createElement("a");
  link.href = templateUrl;
  link.download = templateFileName;
  link.rel = "noopener";
  document.body.appendChild(link);
  link.click();
  link.remove();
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
  const renderFilterFirst = filterRenderPending;
  filterRenderPending = false;
  loading.value = true;
  try {
    if (activeSheet.value?.key === "ad-open") {
      await ensureAdConfigsLoaded();
    }
    if (activeSheet.value?.key === "product-data") {
      const page = await fetchAmazonBatches({
        page: currentPage.value,
        pageSize: pageSize.value,
      });
      if (requestSequence !== importRequestSequence) return;
      importRecordCount.value = page.count;
      rowsBySheet.value = {
        ...rowsBySheet.value,
        "import-records": page.results.map(normalizeAmazonImportRecord),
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
                : {};
    const { products, productCount: totalProducts } = await fetchAmazonImportView({
      page: currentPage.value,
      pageSize: pageSize.value,
      filters,
    });
    if (requestSequence !== importRequestSequence) return;
    productCount.value = totalProducts;
    listingTotal.value = totalProducts;
    const previousRows = rowsBySheet.value;
    const productRows = products.map((row, index) => ({
      ...row,
      serial: index + 1,
      newOld: row.product_type,
      importStatus: row.import_status,
      updatedAt: row.updated_at,
    }));
    const firstRenderRows =
      renderFilterFirst &&
      productRows.length > FILTER_FIRST_RENDER_ROWS
        ? productRows.slice(0, FILTER_FIRST_RENDER_ROWS)
        : productRows;
    rowsBySheet.value = {
      ...previousRows,
      "product-data": firstRenderRows,
      "import-errors": previousRows["import-errors"] || [],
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
      loading.value = false;
    }
  }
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
  loading.value = true;
  filterRenderPending = true;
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
</script>

<template>
  <section class="page">
    <el-card shadow="never" class="table-card">
      <template v-if="table">
        <div
          v-if="activeSheet?.showImportToolbar"
          class="online-toolbar"
        >
          <div class="online-actions">
            <el-button @click="downloadTemplate">
              下载模板
            </el-button>
            <el-button
              v-if="auth.hasPermission('online.import')"
              :loading="uploading"
              @click="triggerUpload"
            >
              {{ uploading ? "正在上传" : "上传文件" }}
            </el-button>
          </div>
          <div
            v-if="dialogSheets.length"
            class="sheet-tags online-view-tabs"
            role="group"
            aria-label="导入数据详情"
          >
            <el-button
              v-for="sheet in dialogSheets"
              :key="sheet.key"
              class="online-view-button"
              @click="openDataDialog(sheet)"
            >
              {{ sheet.name }}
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
          v-loading="loading"
          :data="pagedRows"
          row-key="id"
          empty-text="暂无数据"
          scrollbar-always-on
        >
          <el-table-column
            v-for="column in activeSheet.columns"
            :key="column.prop"
            :prop="column.prop"
            :label="column.label"
            :align="column.align"
          >
            <template #default="{ row }">
              {{
                row[column.prop] ?? "-"
              }}
            </template>
          </el-table-column>
        </el-table>
        <AmazonListingTable
          v-else-if="activeSheet?.key === 'temp-sheet'"
          v-model:current-page="currentPage"
          :page-size="pageSize"
          :products="rowsBySheet['product-data'] || []"
          @refresh="loadImportData({ silent: true })"
          @filter-change="handleListingFilterChange"
        />
        <RpaSummaryTable
          v-else-if="activeSheet?.key === 'rpa-summary'"
          :products="rowsBySheet['product-data'] || []"
          @refresh="loadImportData({ silent: true })"
        />
        <RpaFeedbackCharts
          v-else-if="activeSheet?.key === 'rpa-charts'"
        />
        <AmazonUploadStoreTable
          v-else-if="activeSheet?.key === 'upload-store'"
          v-model:current-page="currentPage"
          :page-size="pageSize"
          :products="rowsBySheet['product-data'] || []"
          @refresh="loadImportData({ silent: true })"
          @filter-change="handleUploadStoreFilterChange"
        />
        <AmazonRestockTestTable
          v-else-if="activeSheet?.key === 'restock-test'"
          v-model:current-page="currentPage"
          :page-size="pageSize"
          :products="rowsBySheet['product-data'] || []"
          @refresh="loadImportData({ silent: true })"
          @filter-change="handleRestockTestFilterChange"
        />
        <AmazonAdOpenTable
          v-else-if="activeSheet?.key === 'ad-open'"
          :products="rowsBySheet['product-data'] || []"
          :ad-configs="adConfigs"
          @refresh="loadImportData({ silent: true })"
          @filter-change="handleAdOpenFilterChange"
        />
        <AmazonUploadVideoTable
          v-else-if="activeSheet?.key === 'upload-video'"
          :products="rowsBySheet['product-data'] || []"
          @refresh="loadImportData({ silent: true })"
          @filter-change="handleUploadVideoFilterChange"
        />
        <div
          v-else-if="activeSheet"
          class="online-custom-sheet"
          :data-sheet-key="activeSheet.key"
        >
          <el-empty
            :description="`${activeSheet.name}：待添加排版布局`"
          />
        </div>
        <el-empty v-else description="暂无 Sheet 数据" />

        <div v-if="showPagination" class="online-table-footer">
          <div class="list-pagination online-pagination">
            <el-config-provider :locale="zhCn">
              <el-pagination
                v-model:current-page="currentPage"
                v-model:page-size="pageSize"
                :total="totalRows"
                :page-sizes="[20, 50, 100, 200]"
                :pager-count="7"
                :hide-on-single-page="false"
                layout="total, prev, pager, next, sizes"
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
              <el-table-column prop="msku" label="新MSKU" />
              <el-table-column prop="store" label="店铺" />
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

    <el-dialog
      v-model="dialogVisible"
      :title="dialogSheet?.name || '数据详情'"
      width="1100px"
      class="online-data-dialog"
      align-center
      :close-on-click-modal="false"
    >
      <div v-if="dialogSheet" class="online-data-dialog-body">
        <el-table
          v-loading="loading"
          :data="pagedDialogRows"
          row-key="id"
          scrollbar-always-on
          border
          max-height="58vh"
          empty-text="暂无数据"
        >
          <el-table-column
            v-for="column in dialogSheet.columns"
            :key="column.prop"
            :prop="column.prop"
            :label="column.label"
            :align="column.align"
          >
            <template #default="{ row }">
              {{
                row[column.prop] ?? "-"
              }}
            </template>
          </el-table-column>
        </el-table>

        <div class="online-data-dialog-footer">
          <el-config-provider :locale="zhCn">
            <el-pagination
              v-model:current-page="dialogPage"
              v-model:page-size="dialogPageSize"
              :total="totalDialogRows"
              :page-sizes="[20, 50, 100, 200]"
              :pager-count="7"
              :hide-on-single-page="false"
              layout="total, prev, pager, next, sizes"
              background
            />
          </el-config-provider>
        </div>
      </div>
      <template #footer>
        <el-button @click="dialogVisible = false">
          关闭
        </el-button>
      </template>
    </el-dialog>
  </section>
</template>

<style scoped>
.online-toolbar {
  display: flex;
  flex: 0 0 auto;
  flex-wrap: wrap;
  align-items: center;
  justify-content: space-between;
  gap: 10px;
  min-height: 32px;
  margin-bottom: 12px;
}

.online-actions {
  display: flex;
  flex-wrap: wrap;
  align-items: center;
  gap: 6px;
}

.online-actions .el-button + .el-button {
  margin-left: 0;
}

.online-actions .el-button {
  border-color: #d3e8f7;
  background: #eff7fd;
  color: #4384ad;
  font-weight: 500;
}

.online-actions .el-button:hover,
.online-actions .el-button:focus-visible {
  border-color: #b9dcf3;
  background: #e5f2fc;
  color: #34779f;
}

.online-view-tabs {
  flex: 0 0 auto;
  gap: 6px;
  padding: 0;
  overflow: visible;
}

.online-view-button.el-button {
  margin-left: 0;
  border-color: #d3eadc;
  background: #eff9f3;
  color: #4b8d6c;
  font-weight: 500;
}

.online-view-button.el-button:hover,
.online-view-button.el-button:focus-visible {
  border-color: #badfc9;
  background: #e5f5ec;
  color: #3a7f5d;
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
  margin-top: 12px;
  padding-top: 12px;
  border-top: 1px solid #eef2f7;
}

.online-table-footer .sheet-tags {
  flex: 1 1 auto;
  min-width: 0;
  padding: 0;
}

.online-custom-sheet {
  display: flex;
  flex: 1 1 auto;
  align-items: center;
  justify-content: center;
  min-height: 320px;
}

.online-custom-sheet + .online-table-footer,
.ai-listing-sheet + .online-table-footer,
.upload-store-sheet + .online-table-footer,
.rpa-charts-sheet + .online-table-footer {
  margin-top: 8px;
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

.online-data-dialog-body {
  min-width: 0;
}

.online-data-dialog-footer {
  display: flex;
  justify-content: flex-end;
  margin-top: 12px;
}

@media (max-width: 960px) {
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

.online-data-dialog {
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
