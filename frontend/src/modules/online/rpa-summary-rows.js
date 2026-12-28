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

export function summaryListingPoints(row) {
  const listing = rpaSummaryListing(row);
  const points = Array.isArray(listing.bullets)
    ? listing.bullets
    : Array.isArray(listing.points)
      ? listing.points
      : [];
  return Array.from({ length: 5 }, (_, index) => text(points[index]));
}

export function summaryListingKeywords(row) {
  const listing = rpaSummaryListing(row);
  return Array.isArray(listing.keywords)
    ? listing.keywords.map(text).filter(Boolean).join("、")
    : text(listing.keywords);
}

export function listingPoints(listing) {
  const points = Array.isArray(listing.bullets)
    ? listing.bullets
    : Array.isArray(listing.points)
      ? listing.points
      : [];
  return Array.from({ length: 5 }, (_, index) => text(points[index]));
}

export function listingKeywords(listing) {
  const keywords = Array.isArray(listing.keywords)
    ? listing.keywords
    : text(listing.keywords).split(/\r?\n/);
  return keywords.map(text).filter(Boolean).join("、");
}

export function imageLinks(row) {
  const images = rpaSummaryImages(row);
  return Array.from({ length: 9 }, (_, index) => text(images[index]));
}

export function overallFeedbackLabel(value) {
  return value.replace(/\(\d+\/\d+\)$/, "");
}

export function countEnabledAdTasks(
  row,
  taskSwitchValue = rpaTaskSwitch,
) {
  return adColumnTasks.filter(
    (task) =>
      !task.campaign?.disabled &&
      taskSwitchValue(row, task) === "开",
  ).length;
}

export function adSwitchSummaryForRow(
  row,
  taskSwitchValue = rpaTaskSwitch,
) {
  const enabledCount = countEnabledAdTasks(row, taskSwitchValue);
  return enabledCount
    ? `开 ${enabledCount}/${adColumnTasks.length}`
    : "关";
}

export function adFeedbackLabelForRow(
  row,
  task,
  taskSwitchValue = rpaTaskSwitch,
) {
  return (
    row.feedbackValues?.[task.key] ||
    (taskSwitchValue(row, task) === "开" ? "等待运行" : "未开启")
  );
}

export function buildRpaSummaryRow(
  row,
  nowValue,
  taskSwitchValue = rpaTaskSwitch,
) {
  const effectiveRow = { ...row };
  RPA_SUMMARY_TASKS.forEach((task) => {
    effectiveRow[task.switchField] = taskSwitchValue(row, task);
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
  const listing = rpaSummaryListing(row);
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
    ...row,
    importDate: formatDateOnly(row.date_time),
    listingTitle: text(listing.title),
    listingPoints: listingPoints(listing),
    listingKeywords: listingKeywords(listing),
    imageLinks: imageLinks(row),
    feedbacks,
    feedbackValues,
    overallFeedback,
    adOverallFeedback,
  };
}

export function buildRpaSummaryExportValue(
  row,
  column,
  taskSwitchValue = rpaTaskSwitch,
) {
  if (column.key.startsWith("listing_point:")) {
    return summaryListingPoints(row)[
      Number(column.key.split(":")[1]) - 1
    ];
  }
  if (column.key.startsWith("image:")) {
    return imageLinks(row)[Number(column.key.split(":")[1]) - 1];
  }
  if (column.key === "switch:sb_video") {
    return "暂不允许填写";
  }
  if (column.key.startsWith("switch:")) {
    const task = RPA_SUMMARY_TASKS.find(
      (item) => `switch:${item.key}` === column.key,
    );
    return task ? taskSwitchValue(row, task) : "";
  }
  if (column.key.startsWith("feedback:")) {
    const task = RPA_SUMMARY_TASKS.find(
      (item) => `feedback:${item.key}` === column.key,
    );
    return task ? row.feedbackValues?.[task.key] || "" : "";
  }
  if (column.key === "ad_feedback") {
    return row.adOverallFeedback || "未开启";
  }
  return {
    import_date: formatDateOnly(row.date_time),
    listing_title: text(rpaSummaryListing(row).title),
    listing_keywords: summaryListingKeywords(row),
    restock_asin: row.restock_test_asin,
    restock_fnsku: row.restock_test_fnsku,
    restock_storage: row.restock_test_storage_type,
    overall_feedback: overallFeedbackLabel(row.overallFeedback || ""),
    actions: "编辑/删除",
  }[column.key] ?? row[column.key];
}
