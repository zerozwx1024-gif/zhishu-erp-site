<script setup>
import { ElMessage } from "element-plus";
import {
  computed,
  onMounted,
  ref,
  watch,
} from "vue";

import EChart from "@/shared/components/EChart.vue";
import { fetchRpaFeedbackHistory } from "./online.api";
import {
  RPA_CHART_DEFAULT_STATUS_KEYS,
  RPA_CHART_STATUSES,
  aggregateTaskStatusCounts,
  buildTaskStatusTotals,
  formatSnapshotTime,
  percentage,
  sumOverallStatusCounts,
  sumTaskStateTotal,
} from "./rpa-chart-data";

const HOUR = 60 * 60 * 1000;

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

function recentRange(hours) {
  const end = new Date();
  return [
    dateTimeValue(new Date(end.getTime() - hours * HOUR)),
    dateTimeValue(end),
  ];
}

const dateShortcuts = [
  { text: "最近 24 小时", value: () => recentRange(24) },
  { text: "最近 7 天", value: () => recentRange(24 * 7) },
  { text: "最近 30 天", value: () => recentRange(24 * 30) },
];

const dateRange = ref(recentRange(24 * 7));
const loading = ref(false);
const snapshots = ref([]);
const tasks = ref([]);
const selectedTaskKeys = ref([]);
const selectedStatusKeys = ref([...RPA_CHART_DEFAULT_STATUS_KEYS]);
const metricMode = ref("ratio");
let requestSequence = 0;
let taskSelectionInitialized = false;

const statusOptions = RPA_CHART_STATUSES;
const latestSnapshot = computed(
  () => snapshots.value[snapshots.value.length - 1] || null,
);
const previousSnapshot = computed(
  () =>
    snapshots.value[snapshots.value.length - 2] ||
    null,
);
const isRatioMode = computed(() => metricMode.value === "ratio");
const selectedTasks = computed(() => {
  const selected = new Set(selectedTaskKeys.value);
  return tasks.value.filter((task) => selected.has(task.key));
});
const selectedStatuses = computed(() => {
  const selected = new Set(selectedStatusKeys.value);
  return RPA_CHART_STATUSES.filter((status) => selected.has(status.key));
});
const timeLabels = computed(() =>
  snapshots.value.map((snapshot) =>
    formatSnapshotTime(snapshot.capturedAt),
  ),
);
const statusTotals = computed(() =>
  sumOverallStatusCounts(
    snapshots.value,
    selectedStatusKeys.value,
  ),
);
const latestManualCount = computed(
  () => latestSnapshot.value?.statusCounts?.manual || 0,
);
const latestProductCount = computed(
  () => latestSnapshot.value?.productCount || 0,
);
const latestProductDelta = computed(() => {
  if (!latestSnapshot.value || !previousSnapshot.value) return 0;
  return (
    latestProductCount.value -
    (previousSnapshot.value.productCount || 0)
  );
});
const latestSuccessRate = computed(() => {
  const snapshot = latestSnapshot.value;
  if (!snapshot?.productCount) return 0;
  return (
    ((snapshot.statusCounts?.success || 0) / snapshot.productCount) *
    100
  );
});

function baseChartOption() {
  return {
    animationDuration: 320,
    aria: { enabled: true },
    textStyle: {
      color: "#475569",
      fontFamily:
        '"Microsoft YaHei", "PingFang SC", Arial, sans-serif',
    },
    tooltip: {
      trigger: "axis",
      confine: true,
      backgroundColor: "rgba(255, 255, 255, 0.98)",
      borderColor: "#dbe4ee",
      textStyle: { color: "#334155", fontSize: 12 },
    },
    legend: {
      type: "scroll",
      top: 4,
      left: 8,
      right: 8,
      itemWidth: 12,
      itemHeight: 8,
      textStyle: { color: "#64748b", fontSize: 12 },
    },
    grid: {
      top: 48,
      right: 20,
      bottom: 48,
      left: 20,
      containLabel: true,
    },
  };
}

const trendOption = computed(() => {
  const base = baseChartOption();
  return {
    ...base,
    color: [
      ...selectedStatuses.value.map((status) => status.color),
      "#94a3b8",
    ],
    tooltip: {
      ...base.tooltip,
      formatter(params) {
        if (!Array.isArray(params) || !params.length) return "";
        const index = params[0].dataIndex;
        const snapshot = snapshots.value[index];
        const lines = params.map((item) => {
          if (item.seriesName === "商品总数") {
            return `${item.marker}商品总数：${item.value} 条`;
          }
          const rawCount = Number(
            snapshot?.statusCounts?.[
              selectedStatuses.value.find(
                (status) => status.label === item.seriesName,
              )?.key
            ] || 0,
          );
          const value = isRatioMode.value
            ? `${Number(item.value).toFixed(1)}%（${rawCount} 条）`
            : `${rawCount} 条`;
          return `${item.marker}${item.seriesName}：${value}`;
        });
        return [params[0].axisValueLabel, ...lines].join("<br/>");
      },
    },
    grid: {
      ...base.grid,
      right: 54,
    },
    xAxis: {
      type: "category",
      boundaryGap: false,
      data: timeLabels.value,
      axisLabel: { color: "#64748b", hideOverlap: true },
      axisLine: { lineStyle: { color: "#cbd5e1" } },
    },
    yAxis: [
      {
        type: "value",
        name: isRatioMode.value ? "反馈占比" : "反馈数量",
        min: 0,
        ...(isRatioMode.value
          ? {
              max: 100,
              axisLabel: {
                color: "#64748b",
                formatter: "{value}%",
              },
            }
          : {
              minInterval: 1,
              axisLabel: { color: "#64748b" },
            }),
        splitLine: { lineStyle: { color: "#eef2f7" } },
      },
      {
        type: "value",
        name: "商品总数",
        min: 0,
        minInterval: 1,
        position: "right",
        axisLabel: { color: "#94a3b8" },
        splitLine: { show: false },
      },
    ],
    dataZoom: [
      { type: "inside", start: 0, end: 100 },
      {
        type: "slider",
        height: 14,
        bottom: 8,
        borderColor: "transparent",
        backgroundColor: "#f1f5f9",
        fillerColor: "rgba(37, 99, 235, 0.14)",
        handleSize: 18,
        showDetail: false,
      },
    ],
    series: [
      ...selectedStatuses.value.map((status) => ({
        name: status.label,
        type: "line",
        yAxisIndex: 0,
        smooth: true,
        connectNulls: true,
        symbol: "circle",
        symbolSize: 6,
        lineStyle: { width: 2 },
        emphasis: { focus: "series" },
        data: snapshots.value.map((snapshot) =>
          isRatioMode.value
            ? Number(
                percentage(
                  snapshot.statusCounts?.[status.key],
                  snapshot.productCount,
                ).toFixed(1),
              )
            : Number(snapshot.statusCounts?.[status.key] || 0),
        ),
      })),
      {
        name: "商品总数",
        type: "line",
        yAxisIndex: 1,
        symbol: "none",
        lineStyle: {
          width: 1.5,
          type: "dashed",
          color: "#94a3b8",
        },
        itemStyle: { color: "#94a3b8" },
        emphasis: { focus: "series" },
        data: snapshots.value.map(
          (snapshot) => Number(snapshot.productCount || 0),
        ),
      },
    ],
  };
});

const stackedTrendOption = computed(() => {
  const base = baseChartOption();
  const aggregated = snapshots.value.map((snapshot) => ({
    counts: aggregateTaskStatusCounts(
      snapshot,
      selectedTaskKeys.value,
      selectedStatusKeys.value,
    ),
    total: sumTaskStateTotal(snapshot, selectedTaskKeys.value),
  }));
  return {
    ...base,
    color: selectedStatuses.value.map((status) => status.color),
    tooltip: {
      ...base.tooltip,
      formatter(params) {
        if (!Array.isArray(params) || !params.length) return "";
        const index = params[0].dataIndex;
        const aggregate = aggregated[index];
        const lines = params.map((item) => {
          const status = selectedStatuses.value.find(
            (entry) => entry.label === item.seriesName,
          );
          const rawCount = aggregate?.counts?.[status?.key] || 0;
          const value = isRatioMode.value
            ? `${Number(item.value).toFixed(1)}%（${rawCount} 条）`
            : `${rawCount} 条`;
          return `${item.marker}${item.seriesName}：${value}`;
        });
        lines.push(`所选任务状态总数：${aggregate?.total || 0}`);
        return [params[0].axisValueLabel, ...lines].join("<br/>");
      },
    },
    xAxis: {
      type: "category",
      data: timeLabels.value,
      axisLabel: { color: "#64748b", hideOverlap: true },
      axisLine: { lineStyle: { color: "#cbd5e1" } },
    },
    yAxis: {
      type: "value",
      min: 0,
      ...(isRatioMode.value
        ? {
            max: 100,
            axisLabel: {
              color: "#64748b",
              formatter: "{value}%",
            },
          }
        : {
            minInterval: 1,
            axisLabel: { color: "#64748b" },
          }),
      splitLine: { lineStyle: { color: "#eef2f7" } },
    },
    dataZoom: [
      { type: "inside", start: 0, end: 100 },
      {
        type: "slider",
        height: 14,
        bottom: 8,
        borderColor: "transparent",
        backgroundColor: "#f1f5f9",
        fillerColor: "rgba(37, 99, 235, 0.14)",
        handleSize: 18,
        showDetail: false,
      },
    ],
    series: selectedStatuses.value.map((status) => ({
      name: status.label,
      type: "bar",
      stack: "feedback",
      barMaxWidth: 28,
      emphasis: { focus: "series" },
      data: aggregated.map((aggregate) =>
        isRatioMode.value
          ? Number(
              percentage(
                aggregate.counts[status.key],
                aggregate.total,
              ).toFixed(1),
            )
          : aggregate.counts[status.key],
      ),
    })),
  };
});

const statusShareOption = computed(() => {
  const selected = new Set(selectedStatusKeys.value);
  const data = RPA_CHART_STATUSES
    .filter((status) => selected.has(status.key))
    .map((status) => ({
      name: status.label,
      value: statusTotals.value[status.key] || 0,
      itemStyle: { color: status.color },
    }))
    .filter((item) => item.value > 0);
  return {
    animationDuration: 320,
    aria: { enabled: true },
    color: data.map((item) => item.itemStyle.color),
    tooltip: {
      trigger: "item",
      confine: true,
      formatter: "{b}<br/>{c}（{d}%）",
    },
    legend: {
      type: "scroll",
      orient: "vertical",
      right: 8,
      top: "middle",
      itemWidth: 12,
      itemHeight: 8,
      textStyle: { color: "#64748b", fontSize: 12 },
    },
    series: [
      {
        name: "反馈状态",
        type: "pie",
        radius: ["42%", "68%"],
        center: ["38%", "52%"],
        avoidLabelOverlap: true,
        itemStyle: {
          borderColor: "#ffffff",
          borderWidth: 2,
          borderRadius: 4,
        },
        label: {
          color: "#475569",
          formatter: "{b}\n{c}",
        },
        labelLine: { length: 8, length2: 8 },
        data,
      },
    ],
  };
});

const taskDistributionOption = computed(() => {
  const taskTotals = buildTaskStatusTotals(
    snapshots.value,
    selectedTasks.value,
    selectedStatusKeys.value,
  );
  const base = baseChartOption();
  return {
    ...base,
    color: selectedStatuses.value.map((status) => status.color),
    tooltip: {
      ...base.tooltip,
      trigger: "axis",
      axisPointer: { type: "shadow" },
      formatter(params) {
        if (!Array.isArray(params) || !params.length) return "";
        const task = taskTotals[params[0].dataIndex];
        const lines = params.map((item) => {
          const status = selectedStatuses.value.find(
            (entry) => entry.label === item.seriesName,
          );
          const rawCount = task?.counts?.[status?.key] || 0;
          const value = isRatioMode.value
            ? `${Number(item.value).toFixed(1)}%（${rawCount} 次）`
            : `${rawCount} 次`;
          return `${item.marker}${item.seriesName}：${value}`;
        });
        lines.push(`任务状态总数：${task?.total || 0}`);
        return [task?.label || params[0].axisValue, ...lines].join(
          "<br/>",
        );
      },
    },
    grid: {
      top: 42,
      right: 24,
      bottom: 20,
      left: 20,
      containLabel: true,
    },
    xAxis: {
      type: "value",
      min: 0,
      ...(isRatioMode.value
        ? {
            max: 100,
            axisLabel: {
              color: "#64748b",
              formatter: "{value}%",
            },
          }
        : {
            minInterval: 1,
            axisLabel: { color: "#64748b" },
          }),
      splitLine: { lineStyle: { color: "#eef2f7" } },
    },
    yAxis: {
      type: "category",
      inverse: true,
      data: taskTotals.map((task) => task.label),
      axisLabel: {
        color: "#475569",
        width: 150,
        overflow: "truncate",
      },
      axisLine: { lineStyle: { color: "#cbd5e1" } },
    },
    series: selectedStatuses.value.map((status) => ({
      name: status.label,
      type: "bar",
      stack: "task",
      barMaxWidth: 20,
      emphasis: { focus: "series" },
      data: taskTotals.map((task) =>
        isRatioMode.value
          ? Number(
              percentage(
                task.counts[status.key],
                task.total,
              ).toFixed(1),
            )
          : task.counts[status.key],
      ),
    })),
  };
});

const hasSnapshots = computed(() => snapshots.value.length > 0);
const hasTaskData = computed(
  () =>
    selectedTaskKeys.value.length > 0 &&
    selectedStatusKeys.value.length > 0,
);
const hasOverallData = computed(
  () => selectedStatusKeys.value.length > 0,
);
const hasShareData = computed(() =>
  Object.values(statusTotals.value).some((value) => value > 0),
);

async function loadHistory() {
  const sequence = ++requestSequence;
  if (!dateRange.value?.length) return;
  loading.value = true;
  try {
    const result = await fetchRpaFeedbackHistory({
      start: dateRange.value[0],
      end: dateRange.value[1],
    });
    if (sequence !== requestSequence) return;
    snapshots.value = result.snapshots;
    tasks.value = result.tasks;
    const availableKeys = new Set(result.tasks.map((task) => task.key));
    if (!taskSelectionInitialized) {
      selectedTaskKeys.value = result.tasks.map((task) => task.key);
      taskSelectionInitialized = true;
    } else {
      selectedTaskKeys.value = selectedTaskKeys.value.filter((key) =>
        availableKeys.has(key),
      );
    }
  } catch (error) {
    if (sequence !== requestSequence) return;
    snapshots.value = [];
    ElMessage.error(
      error?.response?.data?.detail ||
        error?.message ||
        "反馈图表数据加载失败",
    );
  } finally {
    if (sequence === requestSequence) loading.value = false;
  }
}

watch(dateRange, loadHistory, { deep: true });
onMounted(loadHistory);
</script>

<template>
  <div v-loading="loading" class="rpa-charts-sheet">
    <el-card shadow="never" class="rpa-charts-filter-card">
      <div class="rpa-charts-filter-row">
        <div class="rpa-charts-filter-field is-time">
          <span class="rpa-charts-filter-label">时间范围</span>
          <el-date-picker
            v-model="dateRange"
            type="datetimerange"
            value-format="YYYY-MM-DD HH:mm:ss"
            range-separator="至"
            start-placeholder="开始时间"
            end-placeholder="结束时间"
            :shortcuts="dateShortcuts"
            :clearable="false"
          />
        </div>
        <div class="rpa-charts-filter-field">
          <span class="rpa-charts-filter-label">任务</span>
          <el-select
            v-model="selectedTaskKeys"
            multiple
            collapse-tags
            collapse-tags-tooltip
            placeholder="选择任务"
          >
            <el-option
              v-for="task in tasks"
              :key="task.key"
              :label="task.label"
              :value="task.key"
            />
          </el-select>
        </div>
        <div class="rpa-charts-filter-field">
          <span class="rpa-charts-filter-label">状态</span>
          <el-select
            v-model="selectedStatusKeys"
            multiple
            collapse-tags
            collapse-tags-tooltip
            placeholder="选择状态"
          >
            <el-option
              v-for="status in statusOptions"
              :key="status.key"
              :label="status.label"
              :value="status.key"
            />
          </el-select>
        </div>
        <div class="rpa-charts-filter-field is-mode">
          <span class="rpa-charts-filter-label">统计口径</span>
          <el-radio-group v-model="metricMode">
            <el-radio-button value="ratio">
              占比
            </el-radio-button>
            <el-radio-button value="count">
              数量
            </el-radio-button>
          </el-radio-group>
        </div>
        <el-button :loading="loading" @click="loadHistory">
          刷新数据
        </el-button>
      </div>
    </el-card>

    <div class="rpa-charts-summary">
      <div class="rpa-charts-summary-item">
        <span>快照数量</span>
        <strong>{{ snapshots.length }}</strong>
      </div>
      <div class="rpa-charts-summary-item">
        <span>最新商品数</span>
        <div class="rpa-charts-summary-value">
          <strong>{{ latestProductCount }}</strong>
          <small
            v-if="snapshots.length > 1"
            :class="{
              'is-up': latestProductDelta > 0,
              'is-down': latestProductDelta < 0,
            }"
          >
            较上次
            {{ latestProductDelta > 0 ? "+" : "" }}{{ latestProductDelta }}
          </small>
        </div>
      </div>
      <div class="rpa-charts-summary-item is-warning">
        <span>待人工处理</span>
        <strong>{{ latestManualCount }}</strong>
      </div>
      <div class="rpa-charts-summary-item is-success">
        <span>最新成功率</span>
        <strong>{{ latestSuccessRate.toFixed(1) }}%</strong>
      </div>
      <div class="rpa-charts-summary-note">
        按占比统计可消除临时导入导致的总数波动
        <template v-if="latestSnapshot">
          ；最近快照 {{ formatSnapshotTime(latestSnapshot.capturedAt) }}
        </template>
      </div>
    </div>

    <el-alert
      v-if="!loading && !hasSnapshots"
      type="info"
      :closable="false"
      show-icon
      title="当前时间范围内暂无反馈快照"
      description="在线表服务启动后会立即生成一条快照，之后每小时整点更新。"
    />

    <div v-else class="rpa-charts-grid">
      <el-card shadow="never" class="rpa-chart-card">
        <template #header>
          <div class="rpa-chart-card-header">
            <div>
              <strong>商品整行状态趋势</strong>
              <span>
                {{
                  isRatioMode
                    ? "按商品总数归一化统计整行反馈"
                    : "按快照时间统计整行反馈数量"
                }}；虚线表示商品总数
              </span>
            </div>
          </div>
        </template>
        <EChart
          v-if="hasOverallData"
          :option="trendOption"
          :height="310"
        />
        <el-empty
          v-else
          description="请至少选择一个反馈状态"
          :image-size="64"
        />
      </el-card>

      <el-card shadow="never" class="rpa-chart-card">
        <template #header>
          <div class="rpa-chart-card-header">
            <div>
              <strong>任务反馈堆叠走势</strong>
              <span>
                {{
                  isRatioMode
                    ? "按所选任务全部状态总数归一化"
                    : "按所选任务汇总每小时反馈数量"
                }}
              </span>
            </div>
          </div>
        </template>
        <EChart
          v-if="hasTaskData"
          :option="stackedTrendOption"
          :height="310"
        />
        <el-empty
          v-else
          description="请选择任务和反馈状态"
          :image-size="64"
        />
      </el-card>

      <el-card shadow="never" class="rpa-chart-card">
        <template #header>
          <div class="rpa-chart-card-header">
            <div>
              <strong>范围内状态占比</strong>
              <span>饼图始终按占比展示所选状态构成</span>
            </div>
          </div>
        </template>
        <EChart
          v-if="hasShareData"
          :option="statusShareOption"
          :height="310"
        />
        <el-empty
          v-else
          description="当前筛选下没有可统计的数据"
          :image-size="64"
        />
      </el-card>

      <el-card shadow="never" class="rpa-chart-card">
        <template #header>
          <div class="rpa-chart-card-header">
            <div>
              <strong>任务状态分布</strong>
              <span>
                {{
                  isRatioMode
                    ? "每个任务按自身状态总数归一化比较"
                    : "比较所选任务的反馈数量构成"
                }}
              </span>
            </div>
          </div>
        </template>
        <EChart
          v-if="hasTaskData"
          :option="taskDistributionOption"
          :height="360"
        />
        <el-empty
          v-else
          description="请选择任务和反馈状态"
          :image-size="64"
        />
      </el-card>
    </div>
  </div>
</template>

<style scoped>
.rpa-charts-sheet {
  display: flex;
  flex: 1 1 auto;
  flex-direction: column;
  gap: 14px;
  min-height: 0;
  padding-right: 6px;
  overflow-x: hidden;
  overflow-y: auto;
  scrollbar-gutter: stable;
}

.rpa-charts-filter-card {
  position: sticky;
  z-index: 5;
  top: 0;
  flex: 0 0 auto;
  border-color: #e2e8f0;
}

:deep(.rpa-charts-filter-card .el-card__body) {
  padding: 12px;
}

.rpa-charts-filter-row {
  display: flex;
  flex-wrap: wrap;
  align-items: flex-end;
  gap: 12px;
}

.rpa-charts-filter-field {
  display: flex;
  flex: 0 1 260px;
  flex-direction: column;
  gap: 5px;
  min-width: 190px;
}

.rpa-charts-filter-field.is-time {
  flex-basis: 380px;
}

.rpa-charts-filter-field.is-mode {
  flex: 0 0 auto;
  min-width: 150px;
}

.rpa-charts-filter-label {
  color: #64748b;
  font-size: 12px;
  font-weight: 500;
}

.rpa-charts-filter-field :deep(.el-select),
.rpa-charts-filter-field :deep(.el-date-editor) {
  width: 100%;
}

.rpa-charts-summary {
  display: flex;
  flex: 0 0 auto;
  flex-wrap: wrap;
  align-items: center;
  gap: 10px;
}

.rpa-charts-summary-item {
  display: flex;
  min-width: 126px;
  flex-direction: column;
  gap: 2px;
  padding: 10px 12px;
  border: 1px solid #e2e8f0;
  border-radius: 8px;
  background: #f8fafc;
}

.rpa-charts-summary-item span {
  color: #64748b;
  font-size: 11px;
}

.rpa-charts-summary-item strong {
  color: #1e293b;
  font-size: 19px;
  line-height: 1.15;
}

.rpa-charts-summary-value {
  display: flex;
  align-items: baseline;
  gap: 7px;
}

.rpa-charts-summary-value small {
  color: #94a3b8;
  font-size: 10px;
  white-space: nowrap;
}

.rpa-charts-summary-value small.is-up {
  color: #d97706;
}

.rpa-charts-summary-value small.is-down {
  color: #dc2626;
}

.rpa-charts-summary-item.is-warning strong {
  color: #d48806;
}

.rpa-charts-summary-item.is-success strong {
  color: #2f855a;
}

.rpa-charts-summary-note {
  margin-left: auto;
  color: #94a3b8;
  font-size: 12px;
}

.rpa-charts-grid {
  display: grid;
  flex: 0 0 auto;
  grid-template-columns: repeat(2, minmax(0, 1fr));
  gap: 14px;
  padding-bottom: 4px;
}

.rpa-chart-card {
  min-width: 0;
  border-color: #e2e8f0;
}

:deep(.rpa-chart-card .el-card__header) {
  padding: 12px 14px;
}

:deep(.rpa-chart-card .el-card__body) {
  padding: 8px 12px 12px;
}

.rpa-chart-card-header {
  display: flex;
  align-items: flex-start;
  justify-content: space-between;
  gap: 10px;
}

.rpa-chart-card-header > div {
  display: flex;
  min-width: 0;
  flex-direction: column;
  gap: 3px;
}

.rpa-chart-card-header strong {
  color: #1e293b;
  font-size: 14px;
}

.rpa-chart-card-header span {
  color: #94a3b8;
  font-size: 11px;
}

@media (max-width: 1080px) {
  .rpa-charts-grid {
    grid-template-columns: minmax(0, 1fr);
  }

  .rpa-charts-summary-note {
    width: 100%;
    margin-left: 0;
  }
}
</style>
