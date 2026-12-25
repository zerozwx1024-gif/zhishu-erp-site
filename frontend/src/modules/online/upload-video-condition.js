import { adOpenPrerequisite } from "./ad-open";

function text(value) {
  return value === null || value === undefined
    ? ""
    : String(value).trim();
}

export function uploadVideoAutoOpenCondition(row) {
  if (row.product_type !== "老品") {
    return {
      allowed: false,
      permanent: true,
      reason:
        row.product_type === "新品"
          ? "新品没有视频来源，无法开启开关"
          : "非老品没有视频来源，无法开启开关",
    };
  }
  if (
    (!text(row.original_asin) || !text(row.original_country)) &&
    !text(row.m3u8_url)
  ) {
    return {
      allowed: false,
      permanent: true,
      reason: "老品缺少原链接网址，无法抓取视频来源",
    };
  }
  if (
    row.image_scrape_status === "success" &&
    !text(row.m3u8_url)
  ) {
    return {
      allowed: false,
      permanent: true,
      reason: "原链接没有视频，开关无法开启",
    };
  }

  const reasons = [];
  if (!text(row.m3u8_url)) {
    reasons.push(
      {
        pending: "等待原链接抓取视频链接",
        running: "正在原链接抓取视频链接",
        failed: "原链接抓取失败，无法确认视频来源",
      }[row.image_scrape_status] || "原链接抓取尚未完成",
    );
  }
  const prerequisite = adOpenPrerequisite(row);
  if (prerequisite) {
    return {
      allowed: false,
      permanent: false,
      reason: prerequisite.detail,
    };
  }
  return {
    allowed: reasons.length === 0,
    permanent: false,
    reason: reasons.join("；"),
  };
}

export function uploadVideoCondition(row) {
  const autoOpen = uploadVideoAutoOpenCondition(row);
  if (!autoOpen.allowed || text(row.upload_video) !== "开") {
    return autoOpen;
  }
  const missing = [];
  if (!text(row.brand)) missing.push("品牌");
  if (!text(row.english_keyword)) missing.push("英文核心关键词");
  if (missing.length) {
    return {
      allowed: false,
      permanent: false,
      reason: `上传视频前置数据缺失（缺少${missing.join("、")}）`,
    };
  }
  return autoOpen;
}
