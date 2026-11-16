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

function count(value) {
  const parsed = Number(value);
  return Number.isFinite(parsed) ? parsed : 0;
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
