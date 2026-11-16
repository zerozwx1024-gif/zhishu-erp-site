<script setup>
import {
  InfoFilled,
  WarningFilled,
  WarnTriangleFilled,
} from "@element-plus/icons-vue";
import { ElMessage } from "element-plus";
import {
  computed,
  nextTick,
  onBeforeUnmount,
  reactive,
  ref,
  watch,
} from "vue";

import { useAuthStore } from "@/modules/auth/auth.store";
import {
  updateAmazonProductAdOpenSwitch,
  updateAmazonProductAiListing,
  updateAmazonProductRestockTest,
  updateAmazonProductUploadStore,
  updateAmazonProductUploadVideoSwitch,
} from "./online.api";
import { validateRpaSwitchChange } from "./online-switch-guard";
import { syncTableScrollPositions } from "@/shared/ui/tableLayout";
import {
  RPA_FEEDBACK_STATES,
  RPA_TASKS,
  rpaFeedbackAttentionKey,
  rpaTaskFeedback,
  rpaTaskSwitch,
  summarizeRpaWorkflow,
} from "./rpa-summary";

const props = defineProps({
  products: {
    type: Array,
    default: () => [],
  },
});

const emit = defineEmits(["refresh"]);
const auth = useAuthStore();
const now = ref(Date.now());
const switchOverrides = reactive({});
const switchLoading = reactive({});
let clockTimer = null;
let refreshTimer = null;

const FEEDBACK_ICONS = {
  [RPA_FEEDBACK_STATES.MANUAL]: {
    component: WarnTriangleFilled,
    color: "#f56c6c",
    label: "人工处理",
  },
  [RPA_FEEDBACK_STATES.FAILED]: {
    component: WarnTriangleFilled,
    color: "#f56c6c",
    label: "运行失败",
  },
  [RPA_FEEDBACK_STATES.RUNNING]: {
    component: WarningFilled,
    color: "#e6a23c",
    label: "运行中",
  },
  [RPA_FEEDBACK_STATES.WAITING]: {
    component: WarningFilled,
    color: "#e6a23c",
    label: "等待运行",
  },
  [RPA_FEEDBACK_STATES.BLOCKED]: {
    component: InfoFilled,
    color: "#909399",
    label: "开关卡住",
  },
  [RPA_FEEDBACK_STATES.DISABLED]: {
    component: InfoFilled,
    color: "#909399",
    label: "未开启",
  },
};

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

async function beforeTaskSwitchChange(row, task) {
  if (taskSwitchDisabled(task)) return false;
  const effectiveRow = { ...row };
  RPA_TASKS.forEach((item) => {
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
    RPA_TASKS.forEach((task) => {
      effectiveRow[task.switchField] = taskSwitchValue(row, task);
    });
    const feedbacks = Object.fromEntries(
      RPA_TASKS.map((task) => [
        task.key,
        rpaTaskFeedback(effectiveRow, task, now.value),
      ]),
    );
    return {
      ...row,
      feedbacks,
      feedbackAttentionKey: rpaFeedbackAttentionKey(feedbacks),
      overallFeedback: summarizeRpaWorkflow(row, feedbacks),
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

const overview = computed(() => {
  const counts = Object.fromEntries(
    Object.values(RPA_FEEDBACK_STATES).map((state) => [state, 0]),
  );
  rows.value.forEach((row) => {
    counts[row.overallFeedback.state] += 1;
  });
  return [
    { label: "人工处理", state: RPA_FEEDBACK_STATES.MANUAL },
    { label: "失败", state: RPA_FEEDBACK_STATES.FAILED },
    { label: "运行中", state: RPA_FEEDBACK_STATES.RUNNING },
    { label: "等待运行", state: RPA_FEEDBACK_STATES.WAITING },
    { label: "开关卡住", state: RPA_FEEDBACK_STATES.BLOCKED },
    { label: "成功", state: RPA_FEEDBACK_STATES.SUCCESS },
  ].map((item) => ({ ...item, count: counts[item.state] }));
});

function feedbackTagType(state) {
  if (state === RPA_FEEDBACK_STATES.SUCCESS) return "success";
  if (state === RPA_FEEDBACK_STATES.RUNNING) return "warning";
  if (state === RPA_FEEDBACK_STATES.BLOCKED) return "warning";
  if (
    state === RPA_FEEDBACK_STATES.MANUAL ||
    state === RPA_FEEDBACK_STATES.FAILED
  ) {
    return "danger";
  }
  return "info";
}

function feedbackIcon(state) {
  return FEEDBACK_ICONS[state] || null;
}

clockTimer = window.setInterval(() => {
  now.value = Date.now();
}, 60_000);

watch(
  hasRunningTask,
  (running) => {
    if (refreshTimer) {
      window.clearInterval(refreshTimer);
      refreshTimer = null;
    }
    if (running) {
      refreshTimer = window.setInterval(() => emit("refresh"), 3_000);
    }
  },
  { immediate: true },
);

watch(
  rows,
  async () => {
    await nextTick();
    syncTableScrollPositions();
  },
  { flush: "post" },
);

onBeforeUnmount(() => {
  if (clockTimer) window.clearInterval(clockTimer);
  if (refreshTimer) window.clearInterval(refreshTimer);
});
</script>

<template>
  <div class="rpa-summary-sheet">
    <div class="rpa-summary-overview">
      <span class="rpa-summary-total">当前页 {{ rows.length }} 条</span>
      <el-tag
        v-for="item in overview"
        :key="item.state"
        :type="feedbackTagType(item.state)"
        effect="plain"
      >
        {{ item.label }} {{ item.count }}
      </el-tag>
    </div>

    <el-table
      :data="rows"
      row-key="id"
      height="100%"
      border
      scrollbar-always-on
      class="rpa-summary-table"
      empty-text="暂无 RPA 处理数据"
    >
      <el-table-column prop="msku" label="MSKU" fixed="left" />
      <el-table-column prop="store" label="店铺" fixed="left" />
      <el-table-column label="整行反馈" fixed="left">
        <template #default="{ row }">
          <div class="rpa-overall-feedback">
            <el-tag
              :type="feedbackTagType(row.overallFeedback.state)"
              effect="plain"
            >
              {{ row.overallFeedback.label }}
            </el-tag>
          </div>
        </template>
      </el-table-column>

      <template v-for="task in RPA_TASKS" :key="task.key">
        <el-table-column :label="task.label">
          <template #default="{ row }">
            <span class="table-status-cell">
              <el-switch
                :model-value="taskSwitchValue(row, task) === '开'"
                :loading="Boolean(switchLoading[switchKey(row, task)])"
                :disabled="taskSwitchDisabled(task)"
                size="small"
                style="--el-switch-on-color: #3f9c5a"
                :before-change="() => beforeTaskSwitchChange(row, task)"
                @change="(value) => changeTaskSwitch(row, task, value)"
              />
              <span
                v-if="task.campaign?.disabled"
                class="rpa-switch-disabled"
              >
                禁用
              </span>
            </span>
          </template>
        </el-table-column>

        <el-table-column :label="`${task.label}-反馈`">
          <template #default="{ row }">
            <span
              v-if="
                row.feedbacks[task.key].label ||
                  row.feedbackAttentionKey === task.key
              "
              class="table-status-cell"
              :title="row.feedbacks[task.key].detail || ''"
            >
              <el-icon
                v-if="
                  row.feedbackAttentionKey === task.key &&
                    feedbackIcon(row.feedbacks[task.key].state)
                "
                class="rpa-feedback-alert-icon"
                data-table-status-icon
                :style="{
                  color: feedbackIcon(row.feedbacks[task.key].state).color,
                }"
                :title="
                  feedbackIcon(row.feedbacks[task.key].state).label
                "
                :aria-label="
                  feedbackIcon(row.feedbacks[task.key].state).label
                "
              >
                <component
                  :is="
                    feedbackIcon(row.feedbacks[task.key].state).component
                  "
                />
              </el-icon>
              <el-tag
                v-if="row.feedbacks[task.key].label"
                :type="feedbackTagType(row.feedbacks[task.key].state)"
                effect="plain"
              >
                {{ row.feedbacks[task.key].label }}
              </el-tag>
              <span
                v-if="row.feedbacks[task.key].detail"
                class="rpa-feedback-detail"
                data-table-status-detail
              >
                {{ row.feedbacks[task.key].detail }}
              </span>
            </span>
          </template>
        </el-table-column>
      </template>
    </el-table>
  </div>
</template>

<style scoped>
.rpa-summary-sheet {
  display: flex;
  flex: 1 1 auto;
  flex-direction: column;
  gap: 10px;
  min-height: 0;
}

.rpa-summary-overview {
  display: flex;
  flex: 0 0 auto;
  flex-wrap: wrap;
  align-items: center;
  gap: 8px;
  min-height: 24px;
}

.rpa-summary-total {
  color: #6b7280;
  font-size: 12px;
}

.rpa-summary-table {
  flex: 1;
  min-height: 0;
}

.rpa-overall-feedback {
  display: flex;
  min-width: 0;
  align-items: center;
  gap: 6px;
}

.rpa-feedback-alert-icon {
  flex: 0 0 auto;
  font-size: 16px;
}

.rpa-feedback-detail {
  min-width: 0;
  overflow: hidden;
  color: #6b7280;
  font-size: 11px;
  text-overflow: ellipsis;
  white-space: nowrap;
}

.rpa-switch-disabled {
  color: #9ca3af;
  font-size: 12px;
}
</style>
