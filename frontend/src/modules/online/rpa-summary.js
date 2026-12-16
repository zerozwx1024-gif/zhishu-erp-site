import {
  AD_OPEN_CAMPAIGNS,
  adOpenFeedbackMeta,
  adOpenPrerequisite,
} from "./ad-open";
import {
  buildRestockCondition,
  restockResultMeta,
} from "./restock-test";

const BASE_RPA_TASKS = [
  {
    key: "aiListing",
    label: "AI写Listing",
    switchField: "ai_listing",
    kind: "aiListing",
  },
  {
    key: "uploadStore",
    label: "上传店铺",
    switchField: "upload_store",
    kind: "uploadStore",
  },
  {
    key: "restockTest",
    label: "发补货测试",
    switchField: "restock_test",
    kind: "restockTest",
  },
];

export const RPA_TASKS = [
  ...BASE_RPA_TASKS,
  ...AD_OPEN_CAMPAIGNS.map((campaign) => ({
    key: campaign.key,
    label: campaign.label,
    switchField: campaign.switchField,
    kind: "adOpen",
    campaign,
  })),
  {
    key: "uploadVideo",
    label: "上传视频",
    switchField: "upload_video",
    kind: "uploadVideo",
  },
];

export const RPA_SUMMARY_TASKS = RPA_TASKS.filter(
  (task) => !task.campaign?.disabled,
);

export const RPA_IMPORT_DATA_COLUMNS = [
  { letter: "A", prop: "import_status", label: "导入状态" },
  { letter: "B", prop: "correction", label: "修改意见" },
  { letter: "C", prop: "msku", label: "MSKU" },
  { letter: "D", prop: "owner_name", label: "归属人" },
  { letter: "E", prop: "department", label: "部门" },
  { letter: "F", prop: "group_name", label: "组名" },
  { letter: "G", prop: "store", label: "店铺" },
  { letter: "H", prop: "country", label: "国家" },
  { letter: "I", prop: "product_type", label: "新/老品" },
  { letter: "J", prop: "ai_listing", label: "AI写listing" },
  { letter: "K", prop: "upload_store", label: "上传店铺" },
  { letter: "L", prop: "restock_test", label: "发补货测试" },
  { letter: "T", prop: "sample_source", label: "样本来源" },
  { letter: "U", prop: "chinese_keyword", label: "中文核心关键词" },
  { letter: "V", prop: "english_keyword", label: "英文核心关键词" },
  { letter: "W", prop: "brand", label: "品牌" },
  { letter: "X", prop: "category_node", label: "类目节点" },
  { letter: "Y", prop: "price", label: "售价" },
  { letter: "Z", prop: "length_cm", label: "长(cm)" },
  { letter: "AA", prop: "width_cm", label: "宽(cm)" },
  { letter: "AB", prop: "height_cm", label: "高(cm)" },
  { letter: "AC", prop: "weight_g", label: "重量(g)" },
  { letter: "AD", prop: "quantity", label: "数量" },
  { letter: "AE", prop: "color", label: "颜色" },
  { letter: "AF", prop: "capacity", label: "容量" },
  { letter: "AG", prop: "size", label: "尺寸" },
  { letter: "AH", prop: "product_weight", label: "产品重量" },
  { letter: "AI", prop: "power", label: "功率" },
  { letter: "AJ", prop: "other", label: "其他" },
];

export const RPA_FEEDBACK_STATES = {
  MANUAL: "manual",
  WAITING: "waiting",
  RUNNING: "running",
  SUCCESS: "success",
  FAILED: "failed",
  DISABLED: "disabled",
  BLOCKED: "blocked",
};

export function rpaSummaryFeedbackLabel(feedback, taskEnabled = true) {
  if (!taskEnabled) return "";
  if (feedback?.state === RPA_FEEDBACK_STATES.SUCCESS) return "运行成功";
  if (feedback?.state === RPA_FEEDBACK_STATES.FAILED) return "运行失败";
  if (feedback?.state === RPA_FEEDBACK_STATES.MANUAL) return "人工介入";
  return "等待运行";
}

export function rpaSummaryFeedbackClass(label) {
  if (label === "运行成功") return "is-success";
  if (label === "运行失败") return "is-failed";
  if (label === "人工介入") return "is-manual";
  return "is-waiting";
}

export function rpaSummaryOverallFeedback(
  feedbackValues = {},
  tasks = RPA_SUMMARY_TASKS,
) {
  const values = tasks
    .map((task) => feedbackValues[task.key])
    .filter(Boolean);
  if (!values.length) return "";

  const problemIndex = values.findIndex(
    (value) => value !== "运行成功",
  );
  if (problemIndex < 0) {
    return `运行成功(${values.length}/${values.length})`;
  }
  return `${values[problemIndex]}(${problemIndex + 1}/${values.length})`;
}

export function rpaSummaryListing(row = {}) {
  const listing = row.upload_listing || null;
  return listing && typeof listing === "object" ? listing : {};
}

export function rpaSummaryImages(row = {}) {
  const images = row.image_links;
  return Array.isArray(images) ? images : [];
}

function text(value) {
  return value === null || value === undefined
    ? ""
    : String(value).trim();
}

function result(state, label, detail = "") {
  return { state, label, detail };
}

function disabledResult(label = "未开启") {
  return result(RPA_FEEDBACK_STATES.DISABLED, label);
}

function blockedResult(detail = "") {
  return result(RPA_FEEDBACK_STATES.BLOCKED, "", detail);
}

function normalizeUploadResult(value) {
  return text(value).replace(
    /\s+\d{4}[-/.]\d{1,2}[-/.]\d{1,2}(?:\s+\d{1,2}:\d{2}(?::\d{2})?)?$/,
    "",
  );
}

function uploadFeedback(row) {
  const uploadResult = normalizeUploadResult(row.upload_result);
  const normalized = uploadResult.toLowerCase();
  if (["已上传", "上传成功", "success"].includes(normalized)) {
    return result(RPA_FEEDBACK_STATES.SUCCESS, "成功");
  }
  if (normalized === "failed" || uploadResult.includes("失败")) {
    return result(RPA_FEEDBACK_STATES.FAILED, "失败", uploadResult);
  }
  if (row.upload_store !== "开") return disabledResult();
  if (row.import_status && row.import_status !== "可导入") {
    return result(
      RPA_FEEDBACK_STATES.MANUAL,
      "人工处理",
      `导入校验未通过：${row.import_status}`,
    );
  }
  if (!row.has_listing_data) {
    return result(
      RPA_FEEDBACK_STATES.MANUAL,
      "人工处理",
      "没有 Listing 数据",
    );
  }
  const requiredFields = [
    row.category_node,
    row.brand,
    row.price,
    row.length_cm,
    row.width_cm,
    row.height_cm,
    row.weight_g,
  ];
  if (requiredFields.some((value) => !text(value))) {
    return result(
      RPA_FEEDBACK_STATES.MANUAL,
      "人工处理",
      "上传所需字段不完整",
    );
  }
  if (uploadResult) {
    return result(RPA_FEEDBACK_STATES.RUNNING, "运行中", uploadResult);
  }
  return result(RPA_FEEDBACK_STATES.WAITING, "等待运行");
}

function restockFeedback(row, nowValue) {
  const meta = restockResultMeta(row.restock_test_result);
  if (meta.hasValue) {
    if (meta.type === "warning") {
      return result(
        RPA_FEEDBACK_STATES.RUNNING,
        "运行中",
        row.restock_test_error,
      );
    }
    return result(
      meta.type === "success"
        ? RPA_FEEDBACK_STATES.SUCCESS
        : RPA_FEEDBACK_STATES.FAILED,
      meta.label,
      row.restock_test_error,
    );
  }
  if (row.restock_test !== "开") return disabledResult();

  const condition = buildRestockCondition(row, nowValue);
  if (condition.type === "danger") {
    return result(
      RPA_FEEDBACK_STATES.MANUAL,
      "人工处理",
      condition.detail || condition.label,
    );
  }
  if (
    condition.type === "warning" &&
    !condition.label.includes("未满")
  ) {
    return result(
      RPA_FEEDBACK_STATES.MANUAL,
      "人工处理",
      condition.detail || condition.label,
    );
  }
  if (
    condition.type === "warning" ||
    condition.type === "info"
  ) {
    return blockedResult(condition.detail || condition.label);
  }
  return result(
    RPA_FEEDBACK_STATES.WAITING,
    "等待运行",
    condition.detail || condition.label,
  );
}

function aiListingFeedback(row) {
  const taskStatus = text(row.ai_listing_task_status).toLowerCase();
  const selected = row.ai_listing_selected;
  const sampleStatus = text(row.sample_scrape_status).toLowerCase();
  const candidates = Array.isArray(row.ai_listing_candidates)
    ? row.ai_listing_candidates
    : [];
  if (row.ai_listing !== "开") return disabledResult();
  if (selected && typeof selected === "object") {
    return result(RPA_FEEDBACK_STATES.SUCCESS, "成功");
  }
  if (sampleStatus === "failed") {
    return result(
      RPA_FEEDBACK_STATES.MANUAL,
      "人工处理",
      text(row.sample_scrape_error) || "样本抓取失败，请人工处理",
    );
  }
  if (taskStatus === "failed") {
    return result(
      RPA_FEEDBACK_STATES.FAILED,
      "失败",
      row.ai_listing_task_error,
    );
  }
  if (["pending", "running"].includes(taskStatus)) {
    return result(RPA_FEEDBACK_STATES.RUNNING, "运行中");
  }
  if (taskStatus === "success" || candidates.length) {
    return result(
      RPA_FEEDBACK_STATES.MANUAL,
      "人工处理",
      "AI Listing 已生成，等待运营选择或微调",
    );
  }
  return result(RPA_FEEDBACK_STATES.WAITING, "等待运行");
}

function adOpenFeedback(row, campaign) {
  if (campaign.disabled) return disabledResult("已禁用");
  const meta = adOpenFeedbackMeta(row, campaign);
  if (meta.type === "success") {
    return result(RPA_FEEDBACK_STATES.SUCCESS, "成功", meta.label);
  }
  if (meta.type === "danger") {
    return result(RPA_FEEDBACK_STATES.FAILED, "失败", meta.label);
  }
  if (meta.type === "warning") {
    return result(RPA_FEEDBACK_STATES.RUNNING, "运行中", meta.label);
  }
  if (meta.hasValue) {
    return result(RPA_FEEDBACK_STATES.RUNNING, "运行中", meta.label);
  }
  if (row[campaign.switchField] !== "开") return disabledResult();

  const prerequisite = adOpenPrerequisite(row);
  if (prerequisite) {
    return prerequisite.type === "danger"
      ? result(
          RPA_FEEDBACK_STATES.MANUAL,
          "人工处理",
          prerequisite.detail,
        )
      : blockedResult(prerequisite.detail);
  }

  const missing = [
    !text(row.date_time) && "导入日期",
    !text(row.msku) && "MSKU",
    !text(row.owner_name) && "归属人",
    !text(row.department) && "部门",
    !text(row.group_name) && "组名",
    !text(row.store) && "店铺",
    !text(row.country) && "国家",
    !text(row.product_type) && "新/老品",
    !text(row.chinese_keyword) && "中文核心关键词",
  ].filter(Boolean);
  if (missing.length) {
    return result(
      RPA_FEEDBACK_STATES.MANUAL,
      "人工处理",
      `缺少：${missing.join("、")}`,
    );
  }
  return result(RPA_FEEDBACK_STATES.WAITING, "等待运行");
}

function uploadVideoFeedback(row) {
  if (row.product_type !== "老品") {
    return result(
      RPA_FEEDBACK_STATES.DISABLED,
      row.product_type === "新品" ? "新品无视频来源" : "无视频来源",
      row.product_type === "新品"
        ? "新品没有视频来源，无法开启开关"
        : "非老品没有视频来源，无法开启开关",
    );
  }
  if (
    (!text(row.original_asin) || !text(row.original_country)) &&
    !text(row.m3u8_url)
  ) {
    return result(
      RPA_FEEDBACK_STATES.DISABLED,
      "缺少原链接网址",
      "老品缺少原链接网址，无法抓取视频来源",
    );
  }
  if (
    row.image_scrape_status === "success" &&
    !text(row.m3u8_url)
  ) {
    return result(
      RPA_FEEDBACK_STATES.DISABLED,
      "原链接无视频",
      "原链接没有视频，开关无法开启",
    );
  }
  if (!text(row.m3u8_url)) {
    return result(
      RPA_FEEDBACK_STATES.BLOCKED,
      "",
      "等待原链接抓取任务获取视频链接",
    );
  }
  const prerequisite = adOpenPrerequisite(row);
  if (prerequisite) {
    return prerequisite.type === "danger"
      ? result(
          RPA_FEEDBACK_STATES.MANUAL,
          "人工处理",
          prerequisite.detail,
        )
      : blockedResult(prerequisite.detail);
  }
  if (row.upload_video !== "开") {
    return disabledResult();
  }
  if (!text(row.brand) || !text(row.english_keyword)) {
    return result(
      RPA_FEEDBACK_STATES.MANUAL,
      "人工处理",
      "缺少品牌或英文核心关键词",
    );
  }
  const uploadResult = normalizeUploadResult(
    row.upload_video_result,
  );
  const normalized = uploadResult.toLowerCase();
  if (["已上传", "上传成功", "success"].includes(normalized)) {
    return result(RPA_FEEDBACK_STATES.SUCCESS, "成功");
  }
  if (normalized === "failed" || uploadResult.includes("失败")) {
    return result(
      RPA_FEEDBACK_STATES.FAILED,
      "失败",
      uploadResult,
    );
  }
  if (uploadResult) {
    return result(RPA_FEEDBACK_STATES.RUNNING, "运行中", uploadResult);
  }
  return result(RPA_FEEDBACK_STATES.WAITING, "等待上传");
}

export function rpaTaskSwitch(row, task) {
  if (task.campaign?.disabled) return "禁用";
  return row?.[task.switchField] === "开" ? "开" : "关";
}

export function rpaTaskFeedback(row, task, nowValue = Date.now()) {
  if (task.kind === "aiListing") return aiListingFeedback(row);
  if (task.kind === "uploadStore") return uploadFeedback(row);
  if (task.kind === "restockTest") {
    return restockFeedback(row, nowValue);
  }
  if (task.kind === "uploadVideo") {
    return uploadVideoFeedback(row);
  }
  return adOpenFeedback(row, task.campaign);
}

const SUMMARY_LABELS = {
  [RPA_FEEDBACK_STATES.MANUAL]: "人工处理",
  [RPA_FEEDBACK_STATES.FAILED]: "失败",
  [RPA_FEEDBACK_STATES.RUNNING]: "运行中",
  [RPA_FEEDBACK_STATES.WAITING]: "等待运行",
  [RPA_FEEDBACK_STATES.SUCCESS]: "成功",
  [RPA_FEEDBACK_STATES.DISABLED]: "未启用",
  [RPA_FEEDBACK_STATES.BLOCKED]: "开关卡住",
};

const WORKFLOW_STATE_PRIORITY = [
  RPA_FEEDBACK_STATES.MANUAL,
  RPA_FEEDBACK_STATES.FAILED,
  RPA_FEEDBACK_STATES.BLOCKED,
  RPA_FEEDBACK_STATES.RUNNING,
  RPA_FEEDBACK_STATES.WAITING,
  RPA_FEEDBACK_STATES.SUCCESS,
];

function taskEnabled(row, task) {
  return (
    !task.campaign?.disabled &&
    row?.[task.switchField] === "开"
  );
}

function groupSummary(items) {
  if (!items.length) return null;
  const state =
    WORKFLOW_STATE_PRIORITY.find((candidate) =>
      items.some((item) => item.feedback.state === candidate),
    ) || RPA_FEEDBACK_STATES.SUCCESS;
  const count = items.filter(
    (item) => item.feedback.state === state,
  ).length;
  return {
    state,
    label:
      state === RPA_FEEDBACK_STATES.SUCCESS
        ? `运行完成(${count}/${items.length})`
        : `${SUMMARY_LABELS[state]}(${count}/${items.length})`,
  };
}

function mainStageResult(task, feedback) {
  const state =
    feedback.state === RPA_FEEDBACK_STATES.DISABLED ||
    feedback.state === RPA_FEEDBACK_STATES.BLOCKED
      ? RPA_FEEDBACK_STATES.BLOCKED
      : feedback.state;
  const suffix =
    feedback.label ||
    feedback.detail ||
    SUMMARY_LABELS[feedback.state] ||
    "等待处理";
  return result(state, `${task.label}：${suffix}`, feedback.detail);
}

function videoSummary(feedback) {
  const prefix = {
    [RPA_FEEDBACK_STATES.SUCCESS]: "视频上传成功",
    [RPA_FEEDBACK_STATES.FAILED]: "视频上传失败",
    [RPA_FEEDBACK_STATES.RUNNING]: "视频上传中",
    [RPA_FEEDBACK_STATES.WAITING]: "视频等待上传",
    [RPA_FEEDBACK_STATES.MANUAL]: "视频人工处理",
    [RPA_FEEDBACK_STATES.BLOCKED]: "视频等待前序流程",
  };
  return {
    state: feedback.state,
    label: prefix[feedback.state] || `视频${feedback.label || "处理中"}`,
  };
}

export function summarizeRpaWorkflow(
  row,
  feedbacks,
  tasks = RPA_TASKS,
) {
  if (!feedbacks) {
    return result(RPA_FEEDBACK_STATES.DISABLED, "无启用任务");
  }

  const taskIndex = Object.fromEntries(
    tasks.map((task, index) => [task.key, index]),
  );
  const enabledTasks = tasks.filter((task) => taskEnabled(row, task));
  if (!enabledTasks.length) {
    return result(RPA_FEEDBACK_STATES.DISABLED, "无启用任务");
  }

  const adItems = tasks
    .filter(
      (task) =>
        task.kind === "adOpen" && taskEnabled(row, task),
    )
    .map((task) => ({ task, feedback: feedbacks[task.key] }));
  const videoTask = tasks.find((task) => task.key === "uploadVideo");
  const videoFeedback = feedbacks.uploadVideo;
  const videoEnabled = taskEnabled(row, videoTask);
  const branchItems = [
    ...adItems.map((item) => item.feedback),
    ...(videoEnabled ? [videoFeedback] : []),
  ];
  const branchSuccess = branchItems.some(
    (feedback) =>
      feedback.state === RPA_FEEDBACK_STATES.SUCCESS,
  );
  const listingFeedback = feedbacks.aiListing;
  const uploadFeedback = feedbacks.uploadStore;
  const restockFeedback = feedbacks.restockTest;
  const listingPassed =
    listingFeedback?.state === RPA_FEEDBACK_STATES.SUCCESS ||
    uploadFeedback?.state === RPA_FEEDBACK_STATES.SUCCESS ||
    restockFeedback?.state === RPA_FEEDBACK_STATES.SUCCESS ||
    branchSuccess;
  const uploadPassed =
    uploadFeedback?.state === RPA_FEEDBACK_STATES.SUCCESS ||
    restockFeedback?.state === RPA_FEEDBACK_STATES.SUCCESS ||
    branchSuccess;
  const restockPassed =
    restockFeedback?.state === RPA_FEEDBACK_STATES.SUCCESS;

  const listingTask = tasks[taskIndex.aiListing];
  const uploadTask = tasks[taskIndex.uploadStore];
  const restockTask = tasks[taskIndex.restockTest];
  const restockAndLaterEnabled = tasks
    .slice(taskIndex.restockTest)
    .some((task) => taskEnabled(row, task));
  const branchesEnabled = tasks
    .slice(taskIndex.restockTest + 1)
    .some((task) => taskEnabled(row, task));

  if (
    !listingPassed &&
    (taskEnabled(row, listingTask) || restockAndLaterEnabled)
  ) {
    return mainStageResult(listingTask, listingFeedback);
  }
  if (
    listingPassed &&
    !uploadPassed &&
    (taskEnabled(row, uploadTask) || restockAndLaterEnabled)
  ) {
    return mainStageResult(uploadTask, uploadFeedback);
  }
  if (
    uploadPassed &&
    !restockPassed &&
    (taskEnabled(row, restockTask) || branchesEnabled)
  ) {
    return mainStageResult(restockTask, restockFeedback);
  }

  const adSummary = groupSummary(adItems);
  const videoGroup = videoEnabled
    ? videoSummary(videoFeedback)
    : null;

  if (!adSummary && !videoGroup) {
    const total = enabledTasks.length;
    return result(
      RPA_FEEDBACK_STATES.SUCCESS,
      `运行完成(${total}/${total})`,
    );
  }

  const allSuccess = branchItems.every(
    (feedback) =>
      feedback.state === RPA_FEEDBACK_STATES.SUCCESS,
  );
  if (allSuccess) {
    const total = enabledTasks.length;
    return result(
      RPA_FEEDBACK_STATES.SUCCESS,
      `运行完成(${total}/${total})`,
    );
  }

  const branchState =
    WORKFLOW_STATE_PRIORITY.find((candidate) =>
      branchItems.some(
        (feedback) => feedback.state === candidate,
      ),
    ) || RPA_FEEDBACK_STATES.SUCCESS;
  const parts = [];
  if (adSummary) parts.push(`广告${adSummary.label}`);
  if (videoGroup) parts.push(videoGroup.label);
  return result(branchState, parts.join("；"));
}

export function rpaFeedbackAttentionKey(feedbacks, tasks = RPA_TASKS) {
  if (!feedbacks) return null;

  const problemStates = new Set([
    RPA_FEEDBACK_STATES.MANUAL,
    RPA_FEEDBACK_STATES.FAILED,
    RPA_FEEDBACK_STATES.BLOCKED,
  ]);
  const firstProblemIndex = tasks.findIndex((task) =>
    problemStates.has(feedbacks[task.key]?.state),
  );
  if (firstProblemIndex >= 0) {
    const uploadStoreIndex = tasks.findIndex(
      (task) => task.key === "uploadStore",
    );
    if (
      uploadStoreIndex >= 0 &&
      uploadStoreIndex < firstProblemIndex &&
      feedbacks.uploadStore?.state === RPA_FEEDBACK_STATES.DISABLED
    ) {
      return "uploadStore";
    }
    return tasks[firstProblemIndex].key;
  }

  const progressTask = tasks.find((task) =>
    [
      RPA_FEEDBACK_STATES.RUNNING,
      RPA_FEEDBACK_STATES.WAITING,
    ].includes(feedbacks[task.key]?.state),
  );
  return progressTask?.key || null;
}

