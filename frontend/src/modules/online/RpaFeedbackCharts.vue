<script setup>
import { Refresh } from "@element-plus/icons-vue";
import { ElMessage } from "element-plus";
import {
  computed,
  onActivated,
  onBeforeUnmount,
  onDeactivated,
  onMounted,
  ref,
  watch,
} from "vue";

import EChart from "@/shared/components/EChart.vue";
import {
  canRunOnlineAutoRefresh,
  ONLINE_AUTO_REFRESH_INTERVAL_MS,
} from "./online-auto-refresh";
import { fetchRpaFeedbackHistory } from "./online.api";
import {
  RPA_SUMMARY_CHART_STATUSES,
  aggregateFeedbackOwnerRows,
  aggregateFeedbackSnapshotRows,
  formatSnapshotTime,
  percentage,
} from "./rpa-chart-data";

const HOUR = 60 * 60 * 1000;
const rangeHours = ref(7 * 24);
const rangeOptions = [
  { value: 24, label: "24 小时" },
  { value: 7 * 24, label: "7 天" },
  { value: 30 * 24, label: "30 天" },
];
const scopeMode = ref("all");
const scopeModes = [
  { value: "all", label: "全员" },
  { value: "department", label: "部门" },
  { value: "group", label: "小组" },
  { value: "owner", label: "归属人" },
];
const scopeValue = ref("");
const importDate = ref("");
const loading = ref(false);
const refreshing = ref(false);
const snapshots = ref([]);
const componentActive = ref(true);
let requestSequence = 0;
let autoRefreshTimer = null;

const metricColumns = [
  { prop: "aiListingWaiting", label: "AI生成Listing", tone: "waiting" },
  { prop: "uploadStoreWaiting", label: "上传店铺", tone: "waiting" },
  { prop: "restockTestWaiting", label: "发补货测试", tone: "waiting" },
  { prop: "adWaiting", label: "广告", tone: "waiting" },
  { prop: "uploadVideoWaiting", label: "视频-自动开启", tone: "waiting" },
  { prop: "productCount", label: "总数据", tone: "total" },
  { prop: "successCount", label: "全部成功", tone: "success" },
  { prop: "manualCount", label: "人工介入", tone: "manual" },
  { prop: "failedCount", label: "失败中断", tone: "failed" },
  { prop: "waitingCount", label: "等待运行", tone: "waiting" },
  { prop: "noFeedbackCount", label: "无任何运行反馈", tone: "neutral" },
  { prop: "waitingOver5dCount", label: "超5天仍在运行", tone: "warning" },
  { prop: "manualOver3dCount", label: "超3天人工未处理", tone: "danger" },
];

function dateTimeValue(date) {
  const pad = (value) => String(value).padStart(2, "0");
  return [
    date.getFullYear(),
    "-",
    pad(date.getMonth() + 1),
    "-",
    pad(date.getDate()),
    " ",
    pad(date.getHours()),
    ":",
    pad(date.getMinutes()),
    ":",
    pad(date.getSeconds()),
  ].join("");
}

function rangeValues(hours) {
  const end = new Date();
  return [
    dateTimeValue(new Date(end.getTime() - hours * HOUR)),
    dateTimeValue(end),
  ];
}

function count(value) {
  const parsed = Number(value);
  return Number.isFinite(parsed) ? parsed : 0;
}

function uniqueValues(rows, field) {
  return [...new Set(
    rows
      .map((row) => String(row?.[field] || "").trim())
      .filter(Boolean),
  )].sort((left, right) =>
    left.localeCompare(right, "zh-CN", { numeric: true }),
  );
}

const importDateOptions = computed(() =>
  uniqueValues(snapshots.value, "importDate"),
);
const dateScopedSnapshots = computed(() =>
  importDate.value
    ? snapshots.value.filter(
        (snapshot) => snapshot.importDate === importDate.value,
      )
    : snapshots.value,
);
const scopeValueOptions = computed(() => {
  if (scopeMode.value === "department") {
    return uniqueValues(dateScopedSnapshots.value, "department");
  }
  if (scopeMode.value === "group") {
    return uniqueValues(dateScopedSnapshots.value, "groupName");
  }
  if (scopeMode.value === "owner") {
    return uniqueValues(dateScopedSnapshots.value, "ownerName");
  }
  return [];
});
const scopeField = computed(() => ({
  department: "department",
  group: "groupName",
  owner: "ownerName",
}[scopeMode.value]));
const scopedSnapshots = computed(() => {
  if (scopeMode.value === "all") {
    return dateScopedSnapshots.value;
  }
  if (!scopeValue.value) return [];
  return dateScopedSnapshots.value.filter(
    (snapshot) => snapshot[scopeField.value] === scopeValue.value,
  );
});
const hourlySnapshots = computed(() =>
  aggregateFeedbackSnapshotRows(scopedSnapshots.value),
);
const needsScopeSelection = computed(
  () => scopeMode.value !== "all" && !scopeValue.value,
);
const scopeLabel = computed(() => ({
  department: "部门",
  group: "小组",
  owner: "归属人",
}[scopeMode.value] || ""));
const emptyTitle = computed(() =>
  needsScopeSelection.value
    ? `请选择${scopeLabel.value}`
    : "当前筛选范围暂无反馈数据",
);
const latestScopedRows = computed(() => {
  const latest = new Map();
  for (const row of scopedSnapshots.value) {
    const key = `${row.importDate}\u0000${row.ownerName}`;
    const current = latest.get(key);
    if (
      !current ||
      String(row.snapshotHour) > String(current.snapshotHour)
    ) {
      latest.set(key, row);
    }
  }
  return aggregateFeedbackOwnerRows(
    Array.from(latest.values()).map((row) => ({
      ...row,
      aiListingWaiting: count(
        row.taskWaitingCounts?.aiListing,
      ),
      uploadStoreWaiting: count(
        row.taskWaitingCounts?.uploadStore,
      ),
      restockTestWaiting: count(
        row.taskWaitingCounts?.restockTest,
      ),
      adWaiting: count(row.taskWaitingCounts?.adOpen),
      uploadVideoWaiting: count(
        row.taskWaitingCounts?.uploadVideo,
      ),
      productCount: count(row.productCount),
      successCount: count(row.statusCounts?.success),
      failedCount: count(row.statusCounts?.failed),
      manualCount: count(row.statusCounts?.manual),
      waitingCount: count(row.statusCounts?.waiting),
      noFeedbackCount: count(row.noFeedbackCount),
      waitingOver5dCount: count(row.waitingOver5dCount),
      manualOver3dCount: count(row.manualOver3dCount),
    })),
  );
});
const latestCapturedAt = computed(() => {
  const values = latestScopedRows.value
    .map((row) => String(row.capturedAt || ""))
    .filter(Boolean)
    .sort();
  return formatSnapshotTime(values[values.length - 1] || "");
});
const hasRows = computed(() => latestScopedRows.value.length > 0);
const totalProductCount = computed(() =>
  latestScopedRows.value.reduce(
    (total, row) => total + row.productCount,
    0,
  ),
);

const trendOption = computed(() => ({
  animationDuration: 300,
  color: RPA_SUMMARY_CHART_STATUSES.map((status) => status.color),
  textStyle: {
    color: "#475467",
    fontFamily:
      '"Microsoft YaHei", "PingFang SC", Arial, sans-serif',
  },
  tooltip: {
    trigger: "axis",
    confine: true,
    backgroundColor: "rgba(255, 255, 255, 0.98)",
    borderColor: "#e4e7ec",
    textStyle: { color: "#344054", fontSize: 12 },
    formatter(params) {
      if (!Array.isArray(params) || !params.length) return "";
      const snapshot = hourlySnapshots.value[params[0].dataIndex];
      const total = count(snapshot?.productCount);
      const lines = params.map(
        (item) =>
          `${item.marker}${item.seriesName}：${item.value} 条（${percentage(item.value, total).toFixed(1)}%）`,
      );
      return [
        `${params[0].axisValue} · 总数据 ${total} 条`,
        ...lines,
      ].join("<br/>");
    },
  },
  legend: {
    top: 0,
    left: 0,
    itemWidth: 10,
    itemHeight: 7,
    textStyle: { color: "#667085", fontSize: 11 },
  },
  grid: {
    top: 38,
    right: 18,
    bottom: 20,
    left: 10,
    containLabel: true,
  },
  xAxis: {
    type: "category",
    boundaryGap: false,
    data: hourlySnapshots.value.map((snapshot) =>
      formatSnapshotTime(snapshot.capturedAt),
    ),
    axisLabel: {
      color: "#98a2b3",
      hideOverlap: true,
      fontSize: 10,
    },
    axisLine: { lineStyle: { color: "#eaecf0" } },
    axisTick: { show: false },
  },
  yAxis: {
    type: "value",
    min: 0,
    minInterval: 1,
    axisLabel: { color: "#98a2b3", fontSize: 10 },
    splitLine: { lineStyle: { color: "#f2f4f7" } },
  },
  dataZoom: [{ type: "inside", start: 0, end: 100 }],
  series: RPA_SUMMARY_CHART_STATUSES.map((status) => ({
    name: status.label,
    type: "line",
    smooth: 0.25,
    showSymbol: true,
    symbol: "circle",
    symbolSize: 5,
    lineStyle: { width: 2 },
    emphasis: { focus: "series" },
    data: hourlySnapshots.value.map(
      (snapshot) => snapshot.statusCounts?.[status.key] || 0,
    ),
  })),
}));

function metricRate(row, prop) {
  if (prop === "productCount") return row.productCount ? 100 : 0;
  return percentage(row[prop], row.productCount);
}

function summaryMethod({ columns, data }) {
  const total = data.reduce(
    (sum, row) => sum + row.productCount,
    0,
  );
  return columns.map((column) => {
    if (column.property === "ownerName") return "合计";
    if (column.property === "department") {
      return `${data.length} 位运营`;
    }
    const metric = metricColumns.find(
      (item) => item.prop === column.property,
    );
    if (!metric) return "";
    const value = data.reduce(
      (sum, row) => sum + count(row[metric.prop]),
      0,
    );
    const rate =
      metric.prop === "productCount"
        ? total
          ? 100
          : 0
        : percentage(value, total);
    return `${value} / ${rate.toFixed(2)}%`;
  });
}

async function loadHistory({ silent = false } = {}) {
  const sequence = ++requestSequence;
  if (silent) refreshing.value = true;
  else loading.value = true;
  try {
    const [start, end] = rangeValues(rangeHours.value);
    const result = await fetchRpaFeedbackHistory({ start, end });
    if (sequence !== requestSequence) return;
    snapshots.value = result.snapshots;
    if (
      importDate.value &&
      !importDateOptions.value.includes(importDate.value)
    ) {
      importDate.value = "";
    }
    if (
      scopeValue.value &&
      !scopeValueOptions.value.includes(scopeValue.value)
    ) {
      scopeValue.value = "";
    }
  } catch (error) {
    if (sequence !== requestSequence) return;
    if (!silent) {
      snapshots.value = [];
      ElMessage.error(
        error?.response?.data?.detail ||
          error?.message ||
          "反馈表格加载失败",
      );
    }
  } finally {
    if (sequence === requestSequence) {
      if (silent) refreshing.value = false;
      else loading.value = false;
    }
  }
}

function stopAutoRefresh() {
  if (!autoRefreshTimer) return;
  window.clearInterval(autoRefreshTimer);
  autoRefreshTimer = null;
}

function canAutoRefresh() {
  return canRunOnlineAutoRefresh({
    componentActive: componentActive.value,
    visibilityState: document.visibilityState,
    loading: loading.value,
    refreshing: refreshing.value,
    sheetKey: "rpa-charts",
  });
}

function runAutoRefresh() {
  if (canAutoRefresh()) {
    void loadHistory({ silent: true });
  }
}

function startAutoRefresh() {
  stopAutoRefresh();
  if (!componentActive.value) return;
  autoRefreshTimer = window.setInterval(
    runAutoRefresh,
    ONLINE_AUTO_REFRESH_INTERVAL_MS,
  );
}

function handleVisibilityChange() {
  if (document.visibilityState === "visible" && canAutoRefresh()) {
    void loadHistory({ silent: true });
  }
}

function resetFilters() {
  scopeMode.value = "all";
  scopeValue.value = "";
  importDate.value = "";
}

watch(rangeHours, () => loadHistory());
watch([scopeMode, importDate], () => {
  scopeValue.value = "";
});
onMounted(() => {
  document.addEventListener("visibilitychange", handleVisibilityChange);
  void loadHistory();
  startAutoRefresh();
});
onActivated(() => {
  const wasActive = componentActive.value;
  componentActive.value = true;
  startAutoRefresh();
  if (!wasActive) {
    void loadHistory({ silent: true });
  }
});
onDeactivated(() => {
  componentActive.value = false;
  stopAutoRefresh();
});
onBeforeUnmount(() => {
  stopAutoRefresh();
  document.removeEventListener("visibilitychange", handleVisibilityChange);
});
</script>

<template>
  <div v-loading="loading" class="feedback-table-page">
    <header class="feedback-table-heading">
      <div>
        <span>RPA FEEDBACK</span>
        <h2>自动化反馈数据</h2>
        <p>
          每行汇总一个归属人，跨导入日期合并
          <template v-if="latestCapturedAt">
            · 最新快照 {{ latestCapturedAt }}
          </template>
        </p>
      </div>
      <el-button
        :icon="Refresh"
        :loading="loading"
        circle
        title="刷新数据"
        @click="loadHistory"
      />
    </header>

    <section class="feedback-filter-bar">
      <div class="feedback-filter-group">
        <span>时间范围</span>
        <el-radio-group v-model="rangeHours" size="small">
          <el-radio-button
            v-for="option in rangeOptions"
            :key="option.value"
            :value="option.value"
          >
            {{ option.label }}
          </el-radio-button>
        </el-radio-group>
      </div>
      <div class="feedback-filter-group">
        <span>导入日期</span>
        <el-select
          v-model="importDate"
          clearable
          placeholder="全部日期"
          size="small"
        >
          <el-option
            v-for="date in importDateOptions"
            :key="date"
            :label="date"
            :value="date"
          />
        </el-select>
      </div>
      <div class="feedback-filter-group">
        <span>查看范围</span>
        <el-radio-group v-model="scopeMode" size="small">
          <el-radio-button
            v-for="mode in scopeModes"
            :key="mode.value"
            :value="mode.value"
          >
            {{ mode.label }}
          </el-radio-button>
        </el-radio-group>
      </div>
      <div
        v-if="scopeMode !== 'all'"
        class="feedback-filter-group is-scope-value"
      >
        <span>
          {{
            scopeMode === "department"
              ? "部门"
              : scopeMode === "group"
                ? "小组"
                : "归属人"
          }}
        </span>
        <el-select
          v-model="scopeValue"
          clearable
          placeholder="请选择"
          size="small"
        >
          <el-option
            v-for="option in scopeValueOptions"
            :key="option"
            :label="option"
            :value="option"
          />
        </el-select>
      </div>
      <el-button size="small" @click="resetFilters">
        重置
      </el-button>
    </section>

    <section class="feedback-result-panel">
      <header class="feedback-result-heading">
        <div>
          <h3>筛选结果</h3>
          <p>
            共 {{ latestScopedRows.length }} 位运营，总数据
            {{ totalProductCount }} 条
          </p>
        </div>
        <span>数量 / 占比</span>
      </header>

      <el-alert
        v-if="!loading && !hasRows"
        type="info"
        :closable="false"
        show-icon
        :title="emptyTitle"
      />

      <div v-if="hasRows" class="feedback-hourly-trend">
        <header>
          <div>
            <h3>小时反馈走势</h3>
            <p>按快照小时展示四类综合反馈数量</p>
          </div>
          <span>{{ hourlySnapshots.length }} 个快照小时</span>
        </header>
        <EChart :option="trendOption" :height="250" />
      </div>

      <el-table
        v-if="hasRows"
        :data="latestScopedRows"
        row-key="id"
        height="100%"
        border
        show-summary
        :summary-method="summaryMethod"
        scrollbar-always-on
        class="feedback-result-table"
      >
        <el-table-column
          prop="ownerName"
          label="归属人"
          width="110"
          fixed="left"
        />
        <el-table-column
          prop="department"
          label="部门"
          width="100"
        />
        <el-table-column
          prop="groupName"
          label="小组"
          width="80"
          align="center"
        />
        <el-table-column
          v-for="metric in metricColumns"
          :key="metric.prop"
          :prop="metric.prop"
          :label="metric.label"
          :width="
            ['noFeedbackCount', 'waitingOver5dCount', 'manualOver3dCount'].includes(metric.prop)
              ? 142
              : 118
          "
          align="right"
          :class-name="`feedback-metric is-${metric.tone}`"
        >
          <template #default="{ row }">
            <div class="feedback-metric-cell">
              <strong>{{ row[metric.prop] }}</strong>
              <span>
                / {{ metricRate(row, metric.prop).toFixed(2) }}%
              </span>
            </div>
          </template>
        </el-table-column>
      </el-table>
    </section>
  </div>
</template>

<style scoped>
.feedback-table-page {
  display: flex;
  flex: 1 1 auto;
  flex-direction: column;
  gap: 12px;
  min-width: 0;
  min-height: 0;
  padding-right: 4px;
  overflow: hidden;
}

.feedback-table-heading {
  display: flex;
  flex: 0 0 auto;
  align-items: flex-end;
  justify-content: space-between;
  gap: 18px;
  padding: 2px 2px 0;
}

.feedback-table-heading > div > span {
  color: #667085;
  font-size: 10px;
  font-weight: 700;
  letter-spacing: 0.12em;
}

.feedback-table-heading h2 {
  margin: 2px 0 3px;
  color: #101828;
  font-size: 21px;
  font-weight: 650;
}

.feedback-table-heading p {
  margin: 0;
  color: #98a2b3;
  font-size: 12px;
}

.feedback-filter-bar {
  display: flex;
  flex: 0 0 auto;
  flex-wrap: wrap;
  align-items: center;
  gap: 10px 16px;
  padding: 10px 12px;
  border: 1px solid #eaecf0;
  border-radius: 9px;
  background: #ffffff;
}

.feedback-filter-group {
  display: flex;
  align-items: center;
  gap: 7px;
}

.feedback-filter-group > span {
  color: #667085;
  font-size: 11px;
  white-space: nowrap;
}

.feedback-filter-group :deep(.el-select) {
  width: 145px;
}

.feedback-filter-group.is-scope-value :deep(.el-select) {
  width: 170px;
}

.feedback-result-panel {
  display: flex;
  flex: 1 1 auto;
  min-height: 0;
  flex-direction: column;
  gap: 8px;
  padding: 12px;
  overflow: hidden;
  border: 1px solid #eaecf0;
  border-radius: 10px;
  background: #ffffff;
}

.feedback-result-heading {
  display: flex;
  flex: 0 0 auto;
  align-items: flex-end;
  justify-content: space-between;
  gap: 12px;
}

.feedback-result-heading h3 {
  margin: 0;
  color: #1d2939;
  font-size: 14px;
  font-weight: 600;
}

.feedback-result-heading p,
.feedback-result-heading > span {
  margin: 2px 0 0;
  color: #98a2b3;
  font-size: 11px;
}

.feedback-result-table {
  flex: 1 1 auto;
  min-height: 0;
}

.feedback-hourly-trend {
  display: flex;
  flex: 0 0 auto;
  flex-direction: column;
  padding: 0 2px 4px;
  border-bottom: 1px solid #f0f2f5;
}

.feedback-hourly-trend > header {
  display: flex;
  align-items: flex-start;
  justify-content: space-between;
  gap: 12px;
}

.feedback-hourly-trend h3 {
  margin: 0;
  color: #1d2939;
  font-size: 13px;
  font-weight: 600;
}

.feedback-hourly-trend p,
.feedback-hourly-trend header > span {
  margin: 2px 0 0;
  color: #98a2b3;
  font-size: 10px;
}

.feedback-metric-cell {
  display: flex;
  align-items: baseline;
  justify-content: flex-end;
  gap: 5px;
  white-space: nowrap;
}

.feedback-metric-cell strong {
  color: #344054;
  font-size: 12px;
  font-weight: 600;
}

.feedback-metric-cell span {
  color: #98a2b3;
  font-size: 10px;
}

:deep(.feedback-metric.is-success .feedback-metric-cell strong) {
  color: #16835b;
}

:deep(.feedback-metric.is-failed .feedback-metric-cell strong),
:deep(.feedback-metric.is-danger .feedback-metric-cell strong) {
  color: #d92d20;
}

:deep(.feedback-metric.is-manual .feedback-metric-cell strong),
:deep(.feedback-metric.is-warning .feedback-metric-cell strong) {
  color: #b54708;
}

:deep(.feedback-metric.is-waiting .feedback-metric-cell strong) {
  color: #2563eb;
}

:deep(.el-table__footer-wrapper td) {
  background: #f8fafc;
  color: #344054;
  font-weight: 600;
}

@media (max-width: 720px) {
  .feedback-table-heading {
    align-items: flex-start;
    flex-direction: column;
  }
}
</style>
