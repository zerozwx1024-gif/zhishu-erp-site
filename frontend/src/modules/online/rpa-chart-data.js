export const RPA_CHART_STATUSES = [
  { key: "manual", label: "人工处理", color: "#f56c6c" },
  { key: "failed", label: "运行失败", color: "#d9534f" },
  { key: "blocked", label: "开关卡住", color: "#909399" },
  { key: "running", label: "运行中", color: "#e6a23c" },
  { key: "waiting", label: "等待运行", color: "#d4b106" },
  { key: "success", label: "运行完成", color: "#3f9c5a" },
  { key: "disabled", label: "未开启", color: "#cbd5e1" },
];

export const RPA_CHART_DEFAULT_STATUS_KEYS = RPA_CHART_STATUSES
  .filter((item) => item.key !== "disabled")
  .map((item) => item.key);

export const RPA_SUMMARY_CHART_STATUSES = [
  {
    key: "manual",
    label: "人工介入",
    color: "#f79009",
    sourceKeys: ["manual"],
  },
  {
    key: "failed",
    label: "运行失败",
    color: "#ef4444",
    sourceKeys: ["failed"],
  },
  {
    key: "waiting",
    label: "等待运行",
    color: "#3b82f6",
    sourceKeys: ["waiting", "running", "blocked"],
  },
  {
    key: "success",
    label: "运行成功",
    color: "#22a06b",
    sourceKeys: ["success"],
  },
];

function count(value) {
  const parsed = Number(value);
  return Number.isFinite(parsed) ? parsed : 0;
}

const FEEDBACK_OWNER_METRIC_KEYS = [
  "aiListingWaiting",
  "uploadStoreWaiting",
  "restockTestWaiting",
  "adWaiting",
  "uploadVideoWaiting",
  "productCount",
  "successCount",
  "manualCount",
  "failedCount",
  "waitingCount",
  "noFeedbackCount",
  "waitingOver5dCount",
  "manualOver3dCount",
];

export function summarizeFeedbackStatusCounts(counts = {}) {
  return Object.fromEntries(
    RPA_SUMMARY_CHART_STATUSES.map((status) => [
      status.key,
      status.sourceKeys.reduce(
        (total, key) => total + count(counts?.[key]),
        0,
      ),
    ]),
  );
}

export function aggregateFeedbackSnapshotRows(rows = []) {
  const snapshots = new Map();
  for (const row of rows) {
    const hour = String(row?.snapshotHour || "");
    let snapshot = snapshots.get(hour);
    if (!snapshot) {
      snapshot = {
        snapshotHour: hour,
        capturedAt: row?.capturedAt || "",
        productCount: 0,
        enabledTaskCount: 0,
        statusCounts: {
          success: 0,
          failed: 0,
          manual: 0,
          waiting: 0,
        },
        taskWaitingCounts: {
          aiListing: 0,
          uploadStore: 0,
          restockTest: 0,
          adOpen: 0,
          uploadVideo: 0,
        },
        noFeedbackCount: 0,
        waitingOver5dCount: 0,
        manualOver3dCount: 0,
      };
      snapshots.set(hour, snapshot);
    }
    snapshot.capturedAt =
      String(row?.capturedAt || "") > snapshot.capturedAt
        ? row.capturedAt
        : snapshot.capturedAt;
    snapshot.productCount += count(row?.productCount);
    snapshot.enabledTaskCount += count(row?.enabledTaskCount);
    for (const key of Object.keys(snapshot.statusCounts)) {
      snapshot.statusCounts[key] += count(row?.statusCounts?.[key]);
    }
    for (const key of Object.keys(snapshot.taskWaitingCounts)) {
      snapshot.taskWaitingCounts[key] += count(
        row?.taskWaitingCounts?.[key],
      );
    }
    snapshot.noFeedbackCount += count(row?.noFeedbackCount);
    snapshot.waitingOver5dCount += count(row?.waitingOver5dCount);
    snapshot.manualOver3dCount += count(row?.manualOver3dCount);
  }
  return Array.from(snapshots.values()).sort((left, right) =>
    left.snapshotHour.localeCompare(right.snapshotHour),
  );
}

export function aggregateFeedbackOwnerRows(rows = []) {
  const owners = new Map();
  for (const row of rows) {
    const ownerName = String(row?.ownerName || "").trim() || "未分配";
    const metrics = Object.fromEntries(
      FEEDBACK_OWNER_METRIC_KEYS.map((key) => [key, count(row?.[key])]),
    );
    const current = owners.get(ownerName);
    if (!current) {
      owners.set(ownerName, {
        id: `owner:${ownerName}`,
        ownerName,
        department: row?.department || "",
        groupName: row?.groupName || "",
        importDate: row?.importDate || "",
        capturedAt: row?.capturedAt || "",
        ...metrics,
      });
      continue;
    }

    for (const key of FEEDBACK_OWNER_METRIC_KEYS) {
      current[key] += metrics[key];
    }
    if (String(row?.importDate || "") >= String(current.importDate || "")) {
      current.department = row?.department || "";
      current.groupName = row?.groupName || "";
      current.importDate = row?.importDate || "";
    }
    if (String(row?.capturedAt || "") > current.capturedAt) {
      current.capturedAt = row.capturedAt;
    }
  }
  return Array.from(owners.values()).sort((left, right) =>
    left.ownerName.localeCompare(right.ownerName, "zh-CN", {
      numeric: true,
    }),
  );
}

export function aggregateTaskStatusCounts(
  snapshot,
  taskKeys,
  statusKeys,
) {
  const counts = Object.fromEntries(
    statusKeys.map((status) => [status, 0]),
  );
  taskKeys.forEach((taskKey) => {
    const taskCounts = snapshot?.taskCounts?.[taskKey] || {};
    statusKeys.forEach((status) => {
      counts[status] += count(taskCounts[status]);
    });
  });
  return counts;
}

export function sumTaskStateTotal(snapshot, taskKeys) {
  let total = 0;
  taskKeys.forEach((taskKey) => {
    Object.values(snapshot?.taskCounts?.[taskKey] || {}).forEach(
      (value) => {
        total += count(value);
      },
    );
  });
  return total;
}

export function sumOverallStatusCounts(snapshots, statusKeys) {
  const counts = Object.fromEntries(
    statusKeys.map((status) => [status, 0]),
  );
  snapshots.forEach((snapshot) => {
    statusKeys.forEach((status) => {
      counts[status] += count(snapshot?.statusCounts?.[status]);
    });
  });
  return counts;
}

export function buildTaskStatusTotals(snapshots, tasks, statusKeys) {
  return tasks.map((task) => {
    const counts = Object.fromEntries(
      statusKeys.map((status) => [status, 0]),
    );
    let total = 0;
    snapshots.forEach((snapshot) => {
      const taskCounts = snapshot?.taskCounts?.[task.key] || {};
      Object.values(taskCounts).forEach((value) => {
        total += count(value);
      });
      statusKeys.forEach((status) => {
        counts[status] += count(taskCounts[status]);
      });
    });
    return {
      key: task.key,
      label: task.label,
      counts,
      total,
    };
  });
}

export function percentage(value, total) {
  const denominator = count(total);
  if (denominator <= 0) return 0;
  return (count(value) / denominator) * 100;
}

export function formatSnapshotTime(value) {
  const text = String(value || "").trim();
  const match = text.match(
    /^\d{4}-(\d{2})-(\d{2})\s+(\d{2}):(\d{2})/,
  );
  if (!match) return text;
  return `${match[1]}-${match[2]} ${match[3]}:${match[4]}`;
}
