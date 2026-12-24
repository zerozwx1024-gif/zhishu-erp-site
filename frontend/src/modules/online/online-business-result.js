import {
  AD_OPEN_CAMPAIGNS,
  adOpenFeedbackMeta,
  adOpenFeedbackTime,
} from "./ad-open";
import { restockResultMeta } from "./restock-test";

function text(value) {
  return value === null || value === undefined
    ? ""
    : String(value).trim();
}

function stripTrailingTime(value) {
  return text(value).replace(
    /\s+\d{4}[-/.]\d{1,2}[-/.]\d{1,2}(?:\s+\d{1,2}:\d{2}(?::\d{2})?)?$/,
    "",
  );
}

function reasonAfterFailure(value) {
  const raw = stripTrailingTime(value);
  const match = /(?:失败|错误)/.exec(raw);
  if (!match) return "";
  return raw
    .slice(match.index + match[0].length)
    .replace(/^[\s：:，,；;、\-—]+/, "")
    .trim();
}

function failureResult(action, value, explicitReason = "") {
  const raw = stripTrailingTime(value);
  const englishFailure = /^(?:failed|failure|error)(?:[\s:：-]+(.*))?$/i.exec(raw);
  const fallbackReason = /^(?:failed|failure|error|(?:上传|测试|创建)?失败|错误)$/i.test(raw)
    ? ""
    : raw;
  const reason =
    text(explicitReason) ||
    reasonAfterFailure(raw) ||
    text(englishFailure?.[1]) ||
    fallbackReason;
  return {
    label: `${action}失败`,
    reason,
    type: "danger",
    hasValue: true,
  };
}

function successResult(label, type = "success") {
  return {
    label,
    reason: "",
    type,
    hasValue: true,
  };
}

function emptyResult(label = "未处理") {
  return {
    label,
    reason: "",
    type: "info",
    hasValue: false,
  };
}

function latestTime(values) {
  return values
    .map(text)
    .filter(Boolean)
    .sort()
    .at(-1) || "";
}

function uploadStoreResult(row = {}) {
  const raw = stripTrailingTime(row.upload_result);
  const normalized = raw.toLowerCase();
  let meta;
  if (!raw || raw === "未上传" || normalized === "idle") {
    meta = emptyResult("未上传");
  } else if (
    ["已上传", "上传成功", "success"].includes(normalized) ||
    raw.includes("上传成功") ||
    (raw.includes("成功") && !raw.includes("失败"))
  ) {
    meta = successResult("上传成功");
  } else if (normalized === "partial" || raw === "部分成功") {
    meta = successResult("部分成功", "warning");
  } else if (raw.includes("失败") || raw.includes("错误") || normalized === "failed") {
    meta = failureResult("上传", raw);
  } else {
    meta = { ...emptyResult(raw), hasValue: true };
  }
  return { ...meta, time: text(row.upload_time) };
}

function restockTestResult(row = {}) {
  const result = restockResultMeta(row.restock_test_result);
  const time = text(row.restock_test_time);
  if (!result.hasValue) {
    return {
      ...emptyResult(
        text(row.restock_test) === "开" ? "等待测试" : "未测试",
      ),
      time,
    };
  }
  if (result.type === "success") {
    return { ...successResult("测试成功"), time };
  }
  if (result.type === "warning") {
    return { ...successResult(result.label, "warning"), time };
  }
  return {
    ...failureResult(
      "测试",
      row.restock_test_result,
      row.restock_test_error,
    ),
    time,
  };
}

function enabledAdCampaigns(row = {}) {
  return AD_OPEN_CAMPAIGNS.filter(
    (campaign) =>
      !campaign.disabled && text(row[campaign.switchField]) === "开",
  );
}

export function adOpenCampaignFeedbackMeta(row, campaign) {
  const base = adOpenFeedbackMeta(row, campaign);
  const raw = text(row[campaign.feedbackField]);
  if (base.type === "danger") {
    const failure = failureResult("创建", base.label || raw);
    return {
      ...base,
      label: "创建失败",
      reason: failure.reason,
      hasValue: true,
    };
  }
  if (
    /^(?:failed|failure|error)(?:[\s:：-]|$)/i.test(raw)
  ) {
    return {
      ...failureResult("创建", raw),
      hasValue: true,
    };
  }
  return base;
}

function adOpenResult(row = {}) {
  const campaigns = AD_OPEN_CAMPAIGNS;
  const present = campaigns
    .map((campaign) => ({
      campaign,
      meta: adOpenCampaignFeedbackMeta(row, campaign),
      time: adOpenFeedbackTime(row, campaign),
    }))
    .filter((item) => item.meta.hasValue);
  const time = latestTime([
    row.ad_open_feedback_time,
    ...present.map((item) => item.time),
  ]);
  const overall = stripTrailingTime(row.ad_open_feedback);
  const normalizedOverall = overall.toLowerCase();
  const campaignFailures = present.filter(
    (item) => item.meta.type === "danger",
  );
  const failureReasons = [
    ...new Set(
      campaignFailures
        .map((item) => {
          const reason =
            text(item.meta.reason) ||
            reasonAfterFailure(item.meta.label) ||
            text(item.meta.label) ||
            "未提供具体原因";
          return `${item.campaign.label}：${reason}`;
        })
        .filter(Boolean),
    ),
  ];

  if (overall) {
    if (
      ["success", "成功", "创建成功", "完成"].includes(normalizedOverall) ||
      overall.includes("创建成功")
    ) {
      return { ...successResult("创建成功"), time };
    }
    if (
      overall.includes("失败") ||
      overall.includes("错误") ||
      normalizedOverall === "failed"
    ) {
      const base = failureResult("创建", overall);
      if (failureReasons.length) {
        const reason = failureReasons.join("；");
        return {
          ...base,
          detail: reason,
          reason,
          time,
        };
      }
      return {
        ...base,
        reason: base.reason || "未提供具体原因",
        time,
      };
    }
    if (/运行中|等待运行|处理中|创建中/.test(overall)) {
      return { ...successResult("创建中", "warning"), time };
    }
  }

  if (present.length) {
    if (campaignFailures.length) {
      const reason = failureReasons.join("；");
      return {
        label: "创建失败",
        reason,
        type: "danger",
        hasValue: true,
        time,
      };
    }
    if (present.some((item) => item.meta.type === "warning")) {
      return { ...successResult("创建中", "warning"), time };
    }
    const enabled = enabledAdCampaigns(row);
    const pendingEnabled = enabled.some(
      (campaign) => !adOpenFeedbackMeta(row, campaign).hasValue,
    );
    if (pendingEnabled) {
      return { ...successResult("创建中", "warning"), time };
    }
    if (present.every((item) => item.meta.type === "success")) {
      return { ...successResult("创建成功"), time };
    }
    return {
      ...emptyResult(present[0].meta.label || "等待创建"),
      hasValue: true,
      time,
    };
  }

  if (enabledAdCampaigns(row).length) {
    return { ...emptyResult("等待创建"), time };
  }
  return { ...emptyResult("未创建"), time };
}

function uploadVideoResult(row = {}) {
  const raw = stripTrailingTime(row.upload_video_result);
  const normalized = raw.toLowerCase();
  let meta;
  if (!raw || raw === "未上传" || normalized === "idle") {
    meta = emptyResult("未上传");
  } else if (
    ["已上传", "上传成功", "success"].includes(normalized) ||
    raw.includes("上传成功") ||
    (raw.includes("成功") && !raw.includes("失败"))
  ) {
    meta = successResult("上传成功");
  } else if (raw.includes("失败") || raw.includes("错误") || normalized === "failed") {
    meta = failureResult("上传", raw);
  } else {
    meta = { ...emptyResult(raw), hasValue: true };
  }
  return { ...meta, time: text(row.upload_video_time) };
}

export function businessResultMeta(row = {}, kind = "") {
  if (kind === "uploadStore") return uploadStoreResult(row);
  if (kind === "restockTest") return restockTestResult(row);
  if (kind === "adOpen") return adOpenResult(row);
  if (kind === "uploadVideo") return uploadVideoResult(row);
  return emptyResult();
}

export function businessResultFailureReason(row = {}, kind = "") {
  const meta = businessResultMeta(row, kind);
  if (meta.type !== "danger") return "";
  return text(meta.reason) || "未提供具体原因";
}
