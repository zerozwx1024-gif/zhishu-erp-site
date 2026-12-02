<script setup>
import { ElMessage, ElMessageBox } from "element-plus";
import {
  CircleCheckFilled,
  CircleCloseFilled,
  Clock,
  WarningFilled,
} from "@element-plus/icons-vue";
import {
  computed,
  nextTick,
  onActivated,
  onBeforeUnmount,
  onDeactivated,
  onMounted,
  reactive,
  ref,
  watch,
} from "vue";

import { useAuthStore } from "@/modules/auth/auth.store";
import AmazonListingFilterBar from "./AmazonListingFilterBar.vue";
import {
  productBaseFilterState,
  productFilterConfig,
} from "./filter-config";
import { buildFacetedFilterOptions } from "./filter-facets";
import {
  refreshTableColumnLayouts,
  syncTableScrollPositions,
} from "@/shared/ui/tableLayout";
import {
  updateAmazonProductAdOpenSwitch,
  updateAmazonProductAiListing,
  updateAmazonProductRestockTest,
  deleteAmazonProductSummary,
  fetchAmazonProductFilterOptions,
  updateAmazonProductSummary,
  updateAmazonProductUploadStore,
  updateAmazonProductUploadVideoSwitch,
} from "./online.api";
import { validateRpaSwitchChange } from "./online-switch-guard";
import { formatDateOnly } from "./online.date";
import {
  RPA_FEEDBACK_STATES,
  RPA_IMPORT_DATA_COLUMNS,
  RPA_SUMMARY_TASKS,
  rpaSummaryFeedbackClass,
  rpaSummaryFeedbackLabel,
  rpaSummaryImages,
  rpaSummaryListing,
  rpaSummaryOverallFeedback,
  rpaTaskFeedback,
  rpaTaskSwitch,
} from "./rpa-summary";

const props = defineProps({
  products: {
    type: Array,
    default: () => [],
  },
});
const summaryDataColumns = RPA_IMPORT_DATA_COLUMNS.filter(
  (column) => !["A", "B", "C", "D", "E", "F", "G"].includes(column.letter),
);

const emit = defineEmits(["refresh", "filterChange"]);
const filterConfig = productFilterConfig();
const searchOptions = [{ label: "MSKU", value: "msku" }];
const filterState = reactive(productBaseFilterState());
const searchType = ref("msku");
const searchText = ref("");
const batchSearchApplied = ref("");
const remoteFilterRows = ref(null);
const filterOptionCache = reactive(
  Object.fromEntries(
    Object.keys(filterState).map((key) => [key, new Set()]),
  ),
);
const auth = useAuthStore();
const now = ref(Date.now());
const componentActive = ref(true);
const switchOverrides = reactive({});
const switchLoading = reactive({});
const editVisible = ref(false);
const editSaving = ref(false);
const editingRow = ref(null);
const editForm = reactive({});
const deletingId = ref(null);
let clockTimer = null;
let refreshTimer = null;

const filterGetters = {
  importDate: (row) => formatDateOnly(row.date_time),
  ownerName: (row) => row.owner_name,
  department: (row) => row.department,
  groupName: (row) => row.group_name,
  store: (row) => row.store,
  country: (row) => row.country,
};

function filterLabel(value) {
  return String(value ?? "").trim();
}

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
    remoteRows,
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
  (products) => {
    for (const row of products) {
      for (const [key, getter] of Object.entries(filterGetters)) {
        const value = filterLabel(getter(row));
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
    department: filterState.department || undefined,
    group_name: filterState.groupName || undefined,
    store: filterState.store || undefined,
    country: filterState.country || undefined,
    search_field: searchType.value,
    search: searchText.value.trim() || undefined,
    batch_search: batchSearchApplied.value.trim() || undefined,
  });
});

function resetFilters() {
  Object.assign(filterState, productBaseFilterState());
  searchType.value = "msku";
  searchText.value = "";
  batchSearchApplied.value = "";
}

function handleSearchInput(value) {
  if (value) batchSearchApplied.value = "";
}

onMounted(async () => {
  try {
    remoteFilterRows.value = await fetchAmazonProductFilterOptions();
  } catch {
    remoteFilterRows.value = null;
  }
});

function text(value) {
  return value === null || value === undefined
    ? ""
    : String(value).trim();
}

function switchKey(row, task) {
  return `${row.id}:${task.key}`;
}

function taskSwitchValue(row, task) {
  const key = switchKey(row, task);
  if (Object.prototype.hasOwnProperty.call(switchOverrides, key)) {
    return switchOverrides[key];
  }
  return rpaTaskSwitch(row, task);
}

function taskSwitchDisabled(task) {
  if (task.campaign?.disabled) return true;
  if (task.kind === "aiListing") {
    return !auth.hasPermission("online.ai_generate");
  }
  return !auth.hasPermission("online.update");
}

function listingPoints(listing) {
  const points = Array.isArray(listing.bullets)
    ? listing.bullets
    : Array.isArray(listing.points)
      ? listing.points
      : [];
  return Array.from({ length: 5 }, (_, index) => text(points[index]));
}

function listingKeywords(listing) {
  const keywords = Array.isArray(listing.keywords)
    ? listing.keywords
    : text(listing.keywords).split(/\r?\n/);
  return keywords.map(text).filter(Boolean).join("、");
}

function imageLinks(row) {
  const images = rpaSummaryImages(row);
  return Array.from({ length: 9 }, (_, index) => text(images[index]));
}

async function beforeTaskSwitchChange(row, task) {
  if (taskSwitchDisabled(task)) return false;
  const effectiveRow = { ...row };
  RPA_SUMMARY_TASKS.forEach((item) => {
    effectiveRow[item.switchField] = taskSwitchValue(row, item);
  });
  const validation = validateRpaSwitchChange(effectiveRow, task);
  if (!validation.allowed) {
    ElMessage.warning(validation.message);
    return false;
  }
  return true;
}

async function changeTaskSwitch(row, task, enabled) {
  if (taskSwitchDisabled(task)) return;
  const key = switchKey(row, task);
  if (switchLoading[key]) return;

  const previous = taskSwitchValue(row, task);
  const next = enabled ? "开" : "关";
  if (previous === next) return;

  switchOverrides[key] = next;
  switchLoading[key] = true;
  try {
    if (task.kind === "aiListing") {
      await updateAmazonProductAiListing(row.id, next);
    } else if (task.kind === "uploadStore") {
      await updateAmazonProductUploadStore(row.id, next);
    } else if (task.kind === "restockTest") {
      await updateAmazonProductRestockTest(row.id, next);
    } else if (task.kind === "uploadVideo") {
      await updateAmazonProductUploadVideoSwitch(row.id, next);
    } else {
      await updateAmazonProductAdOpenSwitch(
        row.id,
        task.campaign.campaignType,
        next,
      );
    }
    ElMessage.success(`${task.label}已${next === "开" ? "开启" : "关闭"}`);
    emit("refresh");
  } catch (error) {
    switchOverrides[key] = previous;
    ElMessage.error(
      error?.response?.data?.detail ||
        error?.message ||
        `修改${task.label}开关失败`,
    );
  } finally {
    delete switchLoading[key];
  }
}

const rows = computed(() =>
  props.products.map((row) => {
    const effectiveRow = { ...row };
    RPA_SUMMARY_TASKS.forEach((task) => {
      effectiveRow[task.switchField] = taskSwitchValue(row, task);
    });
    const feedbacks = Object.fromEntries(
      RPA_SUMMARY_TASKS.map((task) => [
        task.key,
        rpaTaskFeedback(effectiveRow, task, now.value),
      ]),
    );
    const feedbackValues = Object.fromEntries(
      RPA_SUMMARY_TASKS.map((task) => [
        task.key,
        rpaSummaryFeedbackLabel(
          feedbacks[task.key],
          effectiveRow[task.switchField] === "开",
        ),
      ]),
    );
    const listing = rpaSummaryListing(row);
    const overallFeedback =
      rpaSummaryOverallFeedback(feedbackValues);
    return {
      ...row,
      importDate: formatDateOnly(row.date_time),
      listingTitle: text(listing.title),
      listingPoints: listingPoints(listing),
      listingKeywords: listingKeywords(listing),
      imageLinks: imageLinks(row),
      feedbacks,
      feedbackValues,
      overallFeedback,
    };
  }),
);

const hasRunningTask = computed(() =>
  rows.value.some((row) =>
    Object.values(row.feedbacks).some(
      (feedback) => feedback.state === RPA_FEEDBACK_STATES.RUNNING,
    ),
  ),
);

const canManageRows = computed(() =>
  auth.hasPermission("online.update"),
);

function uploadedValue(row, column) {
  return row[column.prop] ?? "-";
}

function listingPoint(row, index) {
  return row.listingPoints[index] || "-";
}

function imageLink(row, index) {
  return row.imageLinks[index] || "-";
}

function openEditDialog(row) {
  if (!canManageRows.value) return;
  editingRow.value = row;
  RPA_IMPORT_DATA_COLUMNS.forEach((column) => {
    editForm[column.prop] = row[column.prop] ?? "";
  });
  editVisible.value = true;
}

async function saveProductEdit() {
  if (!editingRow.value || editSaving.value) return;
  editSaving.value = true;
  try {
    const payload = Object.fromEntries(
      RPA_IMPORT_DATA_COLUMNS.map((column) => [
        column.prop,
        editForm[column.prop],
      ]),
    );
    await updateAmazonProductSummary(editingRow.value.id, payload);
    ElMessage.success("商品数据已更新");
    editVisible.value = false;
    emit("refresh");
  } catch (error) {
    ElMessage.error(
      error?.response?.data?.detail ||
        error?.message ||
        "商品数据更新失败",
    );
  } finally {
    editSaving.value = false;
  }
}

async function confirmDeleteProduct(row) {
  if (!canManageRows.value || deletingId.value) return;
  try {
    await ElMessageBox.confirm(
      `确定删除商品「${row.msku}」吗？该商品的 Listing、任务、样本和缓存会一并删除，此操作不可恢复。`,
      "删除商品",
      {
        type: "warning",
        confirmButtonText: "确认删除",
        cancelButtonText: "取消",
        confirmButtonClass: "el-button--danger",
      },
    );
  } catch {
    return;
  }
  deletingId.value = row.id;
  try {
    await deleteAmazonProductSummary(row.id);
    ElMessage.success(`商品 ${row.msku} 已删除`);
    emit("refresh");
  } catch (error) {
    ElMessage.error(
      error?.response?.data?.detail ||
        error?.message ||
        "商品删除失败",
    );
  } finally {
    deletingId.value = null;
  }
}

function feedbackClass(label) {
  return rpaSummaryFeedbackClass(label);
}

function feedbackIcon(label) {
  return {
    运行成功: CircleCheckFilled,
    运行失败: CircleCloseFilled,
    人工介入: WarningFilled,
    等待运行: Clock,
  }[label] || null;
}

function overallFeedbackClass(value) {
  return feedbackClass(overallFeedbackLabel(value));
}

function overallFeedbackLabel(value) {
  return value.replace(/\(\d+\/\d+\)$/, "");
}

function overallFeedbackIcon(value) {
  return feedbackIcon(overallFeedbackLabel(value));
}

clockTimer = window.setInterval(() => {
  now.value = Date.now();
}, 60_000);

watch(
  [hasRunningTask, componentActive],
  ([running, isActive]) => {
    if (refreshTimer) {
      window.clearInterval(refreshTimer);
      refreshTimer = null;
    }
    if (isActive && running) {
      refreshTimer = window.setInterval(() => {
        if (document.visibilityState !== "hidden") emit("refresh");
      }, 10_000);
    }
  },
  { immediate: true },
);

watch(
  rows,
  async () => {
    await nextTick();
    syncTableScrollPositions();
    refreshTableColumnLayouts();
  },
  { flush: "post", immediate: true },
);

onActivated(() => {
  componentActive.value = true;
  if (!clockTimer) {
    clockTimer = window.setInterval(() => {
      now.value = Date.now();
    }, 60_000);
  }
});

onDeactivated(() => {
  componentActive.value = false;
  if (clockTimer) {
    window.clearInterval(clockTimer);
    clockTimer = null;
  }
});

onBeforeUnmount(() => {
  if (clockTimer) window.clearInterval(clockTimer);
  if (refreshTimer) window.clearInterval(refreshTimer);
});
</script>

<template>
  <div class="rpa-summary-sheet">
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
      @update:filters="(next) => Object.assign(filterState, next)"
      @search-input="handleSearchInput"
      @reset="resetFilters"
    />
    <el-table
      v-online-row-selection
      v-online-column-resize
      :data="rows"
      row-key="id"
      height="100%"
      border
      scrollbar-always-on
      class="rpa-summary-table"
      empty-text="暂无总表数据"
    >
      <el-table-column
        prop="id"
        label="ID"
        width="72"
        align="center"
        fixed="left"
      />
      <el-table-column
        prop="importDate"
        label="导入日期"
        width="110"
        fixed="left"
      />
      <el-table-column
        prop="msku"
        label="MSKU"
        width="180"
        fixed="left"
      />
      <el-table-column
        prop="owner_name"
        label="归属人"
        width="100"
        fixed="left"
      />
      <el-table-column prop="department" label="部门" width="100" />
      <el-table-column prop="group_name" label="组名" width="76" align="center" />
      <el-table-column prop="store" label="店铺" width="110" />
      <el-table-column prop="country" label="国家" width="84" />
      <el-table-column prop="site" label="站点" width="80" align="center" />
      <el-table-column
        v-for="column in summaryDataColumns"
        :key="column.letter"
        :label="column.label"
        :width="
          ['I', 'J', 'K', 'L'].includes(column.letter) ? 180 : 120
        "
      >
        <template #default="{ row }">
          {{ uploadedValue(row, column) }}
        </template>
      </el-table-column>

      <el-table-column
        prop="listingTitle"
        label="Listing标题"
        width="360"
      />

      <el-table-column
        v-for="index in 5"
        :key="`point-${index}`"
        :label="`五点${index}`"
        width="320"
      >
        <template #default="{ row }">
          {{ listingPoint(row, index - 1) }}
        </template>
      </el-table-column>

      <el-table-column
        prop="listingKeywords"
        label="Listing ST词"
        width="320"
      />

      <el-table-column
        v-for="index in 9"
        :key="`image-${index}`"
        :label="`图片${index}`"
        width="320"
      >
        <template #default="{ row }">
          {{ imageLink(row, index - 1) }}
        </template>
      </el-table-column>

      <el-table-column
        prop="restock_test_asin"
        label="ASIN"
        width="130"
      />
      <el-table-column
        prop="restock_test_fnsku"
        label="FNSKU"
        width="150"
      />
      <el-table-column
        prop="restock_test_storage_type"
        label="仓储类型"
        width="130"
      />

      <el-table-column
        v-for="task in RPA_SUMMARY_TASKS"
        :key="`switch-${task.key}`"
        :label="`${task.label}-开关`"
        width="180"
        align="center"
      >
        <template #default="{ row }">
          <el-switch
            :model-value="taskSwitchValue(row, task) === '开'"
            :loading="Boolean(switchLoading[switchKey(row, task)])"
            :disabled="taskSwitchDisabled(task)"
            size="small"
            style="--el-switch-on-color: #3f9c5a"
            :before-change="() => beforeTaskSwitchChange(row, task)"
            @change="(value) => changeTaskSwitch(row, task, value)"
          />
        </template>
      </el-table-column>

      <el-table-column
        v-for="task in RPA_SUMMARY_TASKS"
        :key="`feedback-${task.key}`"
        :label="`${task.label}-反馈`"
        width="130"
        align="center"
      >
        <template #default="{ row }">
          <span
            class="rpa-feedback-value"
            :class="feedbackClass(row.feedbackValues[task.key])"
          >
            <el-icon
              v-if="feedbackIcon(row.feedbackValues[task.key])"
              class="rpa-feedback-icon"
            >
              <component
                :is="feedbackIcon(row.feedbackValues[task.key])"
              />
            </el-icon>
            {{ row.feedbackValues[task.key] }}
          </span>
        </template>
      </el-table-column>

      <el-table-column
        prop="overallFeedback"
        label="综合反馈"
        width="150"
        align="center"
        fixed="right"
      >
        <template #default="{ row }">
          <span
            class="rpa-feedback-value"
            :class="overallFeedbackClass(row.overallFeedback)"
          >
            <el-icon
              v-if="overallFeedbackIcon(row.overallFeedback)"
              class="rpa-feedback-icon"
            >
              <component
                :is="overallFeedbackIcon(row.overallFeedback)"
              />
            </el-icon>
            {{ row.overallFeedback }}
          </span>
        </template>
      </el-table-column>

      <el-table-column
        label="操作"
        width="140"
        align="center"
        fixed="right"
      >
        <template #default="{ row }">
          <div class="rpa-row-actions">
            <el-button
              link
              type="primary"
              :disabled="!canManageRows"
              @click="openEditDialog(row)"
            >
              编辑
            </el-button>
            <el-button
              link
              type="danger"
              :loading="deletingId === row.id"
              :disabled="!canManageRows || Boolean(deletingId)"
              @click="confirmDeleteProduct(row)"
            >
              {{ deletingId === row.id ? "删除中" : "删除" }}
            </el-button>
          </div>
        </template>
      </el-table-column>
    </el-table>

    <el-dialog
      v-model="editVisible"
      :title="`编辑商品 · ${editingRow?.msku || ''}`"
      width="920px"
      class="rpa-product-edit-dialog"
      align-center
      :close-on-click-modal="false"
    >
      <el-form label-position="top" class="rpa-product-edit-form">
        <el-form-item
          v-for="column in RPA_IMPORT_DATA_COLUMNS"
          :key="column.prop"
          :label="column.label"
          :class="{
            'is-wide-field': ['other', 'category_node'].includes(column.prop),
          }"
        >
          <el-input
            v-model="editForm[column.prop]"
            :type="column.prop === 'other' ? 'textarea' : 'text'"
            :rows="column.prop === 'other' ? 3 : 1"
            clearable
          />
        </el-form-item>
      </el-form>
      <template #footer>
        <el-button :disabled="editSaving" @click="editVisible = false">
          取消
        </el-button>
        <el-button
          type="primary"
          :loading="editSaving"
          @click="saveProductEdit"
        >
          保存
        </el-button>
      </template>
    </el-dialog>
  </div>
</template>

<style scoped>
.rpa-summary-sheet {
  display: flex;
  flex: 1 1 auto;
  flex-direction: column;
  min-width: 0;
  min-height: 0;
}

.rpa-summary-table {
  flex: 1 1 auto;
  width: 100%;
  min-width: 0;
  min-height: 0;
}

.rpa-feedback-value {
  display: inline-flex;
  align-items: center;
  gap: 4px;
  font-size: 12px;
  font-weight: 500;
}

.rpa-feedback-icon {
  flex: 0 0 auto;
  color: currentColor;
  font-size: 14px;
}

.rpa-feedback-value.is-success {
  color: #15803d;
}

.rpa-feedback-value.is-failed {
  color: #dc2626;
}

.rpa-feedback-value.is-manual {
  color: #b45309;
}

.rpa-feedback-value.is-waiting {
  color: #2563eb;
}

.rpa-row-actions {
  display: flex;
  align-items: center;
  justify-content: space-between;
  gap: 8px;
}

.rpa-row-actions .el-button + .el-button {
  margin-left: 0;
}

.rpa-product-edit-form {
  display: grid;
  grid-template-columns: repeat(3, minmax(0, 1fr));
  gap: 4px 14px;
  max-height: 60vh;
  overflow-y: auto;
  padding-right: 6px;
}

.rpa-product-edit-form .is-wide-field {
  grid-column: span 2;
}

@media (max-width: 760px) {
  .rpa-product-edit-form {
    grid-template-columns: 1fr;
  }

  .rpa-product-edit-form .is-wide-field {
    grid-column: span 1;
  }
}
</style>

<style>
.rpa-product-edit-dialog {
  max-width: calc(100vw - 32px);
}
</style>
