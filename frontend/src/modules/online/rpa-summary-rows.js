import { formatDateOnly } from "./online.date";
import {
  RPA_SUMMARY_TASKS,
  rpaSummaryFeedbackLabel,
  rpaSummaryImages,
  rpaSummaryListing,
  rpaSummaryOverallFeedback,
  rpaTaskFeedback,
  rpaTaskSwitch,
} from "./rpa-summary";
import {
  adColumnTasks,
  adSummaryTasks,
} from "./rpa-summary-columns";

export function text(value) {
  return value === null || value === undefined
    ? ""
    : String(value).trim();
}

export function switchKey(row, task) {
  return `${row.id}:${task.key}`;
}

export function summaryListingPoints(row = {}) {
  const listing = rpaSummaryListing(row || {});
  const points = Array.isArray(listing.bullets)
    ? listing.bullets
    : Array.isArray(listing.points)
      ? listing.points
      : [];
  return Array.from({ length: 5 }, (_, index) => text(points[index]));
}

export function summaryListingKeywords(row = {}) {
  const listing = rpaSummaryListing(row || {});
  return Array.isArray(listing.keywords)
    ? listing.keywords.map(text).filter(Boolean).join("、")
    : text(listing.keywords);
}

export function listingPoints(listing) {
  const points = Array.isArray(listing?.bullets)
    ? listing.bullets
    : Array.isArray(listing?.points)
      ? listing.points
      : [];
  return Array.from({ length: 5 }, (_, index) => text(points[index]));
}

export function listingKeywords(listing) {
  const keywords = Array.isArray(listing?.keywords)
    ? listing.keywords
    : text(listing?.keywords).split(/\r?\n/);
  return keywords.map(text).filter(Boolean).join("、");
}

export function imageLinks(row = {}) {
  const images = rpaSummaryImages(row || {});
  return Array.from({ length: 9 }, (_, index) => text(images[index]));
}

export function overallFeedbackLabel(value) {
  return String(value ?? "").replace(/\(\d+\/\d+\)$/, "");
}

export function countEnabledAdTasks(
  row = {},
  taskSwitchValue = rpaTaskSwitch,
) {
  return adColumnTasks.filter(
    (task) =>
      !task.campaign?.disabled &&
      taskSwitchValue(row, task) === "开",
  ).length;
}

export function adSwitchSummaryForRow(
  row = {},
  taskSwitchValue = rpaTaskSwitch,
) {
  const enabledCount = countEnabledAdTasks(row, taskSwitchValue);
  return enabledCount
    ? `开 ${enabledCount}/${adColumnTasks.length}`
    : "关";
}

export function adFeedbackLabelForRow(
  row = {},
  task,
  taskSwitchValue = rpaTaskSwitch,
) {
  return (
    row?.feedbackValues?.[task.key] ||
    (taskSwitchValue(row, task) === "开" ? "等待运行" : "未开启")
  );
}

export function buildRpaSummaryRow(
  row = {},
  nowValue,
  taskSwitchValue = rpaTaskSwitch,
) {
  const safeRow = row || {};
  const effectiveRow = { ...safeRow };
  RPA_SUMMARY_TASKS.forEach((task) => {
    effectiveRow[task.switchField] = taskSwitchValue(safeRow, task);
  });
  const feedbacks = Object.fromEntries(
    RPA_SUMMARY_TASKS.map((task) => [
      task.key,
      rpaTaskFeedback(effectiveRow, task, nowValue),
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
  const listing = rpaSummaryListing(safeRow);
  const overallFeedback =
    rpaSummaryOverallFeedback(feedbackValues);
  const adFeedbackValues = Object.fromEntries(
    adSummaryTasks.map((task) => [
      task.key,
      feedbackValues[task.key],
    ]),
  );
  const enabledAdTasks = adSummaryTasks.filter(
    (task) => effectiveRow[task.switchField] === "开",
  );
  const adOverallFeedback = enabledAdTasks.length
    ? rpaSummaryOverallFeedback(adFeedbackValues, enabledAdTasks)
    : "未开启";
  return {
    ...safeRow,
    importDate: formatDateOnly(safeRow.date_time),
    listingTitle: text(listing.title),
    listingPoints: listingPoints(listing),
    listingKeywords: listingKeywords(listing),
    imageLinks: imageLinks(safeRow),
    feedbacks,
    feedbackValues,
    overallFeedback,
    adOverallFeedback,
  };
}

export function buildRpaSummaryExportValue(
  row = {},
  column = {},
  taskSwitchValue = rpaTaskSwitch,
) {
  const safeRow = row || {};
  const key = String(column?.key || "");
  if (key.startsWith("listing_point:")) {
    return summaryListingPoints(safeRow)[
      Number(key.split(":")[1]) - 1
    ];
  }
  if (key.startsWith("image:")) {
    return imageLinks(safeRow)[Number(key.split(":")[1]) - 1];
  }
  if (key === "switch:sb_video") {
    return "暂不允许填写";
  }
  if (key.startsWith("switch:")) {
    const task = RPA_SUMMARY_TASKS.find(
      (item) => `switch:${item.key}` === key,
    );
    return task ? taskSwitchValue(safeRow, task) : "";
  }
  if (key.startsWith("feedback:")) {
    const task = RPA_SUMMARY_TASKS.find(
      (item) => `feedback:${item.key}` === key,
    );
    return task ? safeRow.feedbackValues?.[task.key] || "" : "";
  }
  if (key === "ad_feedback") {
    return safeRow.adOverallFeedback || "未开启";
  }
  return {
    import_date: formatDateOnly(safeRow.date_time),
    listing_title: text(rpaSummaryListing(safeRow).title),
    listing_keywords: summaryListingKeywords(safeRow),
    restock_asin: safeRow.restock_test_asin,
    restock_fnsku: safeRow.restock_test_fnsku,
    restock_storage: safeRow.restock_test_storage_type,
    ad_switch: adSwitchSummaryForRow(safeRow, taskSwitchValue),
    overall_feedback: overallFeedbackLabel(safeRow.overallFeedback || ""),
    actions: "编辑/删除",
  }[key] ?? safeRow[key];
}
