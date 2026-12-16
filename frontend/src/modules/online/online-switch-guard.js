import { adOpenPrerequisite } from "./ad-open";
import { manualListingEnabled } from "./product-flow-rules";
import { buildUploadStoreCondition } from "./upload-store-condition";

function text(value) {
  return value === null || value === undefined
    ? ""
    : String(value).trim();
}

function manualListing(row) {
  if (row?.manual_listing_data) return row.manual_listing_data;
  const samples = Array.isArray(row?.sample_data) ? row.sample_data : [];
  return (
    samples.find(
      (sample) =>
        sample.source_type === "manual" &&
        (sample.brand ||
          sample.title ||
          (Array.isArray(sample.points) && sample.points.length)),
    ) || null
  );
}

export function validateRpaSwitchChange(row, task) {
  if (task?.campaign?.disabled) {
    return { allowed: false, message: "该广告类型当前禁用" };
  }
  if (task?.kind === "aiListing" && manualListingEnabled(row)) {
    return {
      allowed: false,
      message: "已选择手动上传Listing数据，AI写listing开关必须保持“关”",
    };
  }
  if (task?.kind === "aiListing" && row?.ai_listing !== "开") {
    if (
      row?.sample_source === "样本ASIN处抓取" &&
      !(Array.isArray(row.sample_asins) && row.sample_asins.length)
    ) {
      return {
        allowed: false,
        message: "请先填写至少 1 个样本 ASIN，再开启 AI Listing 生成",
      };
    }
    if (
      row?.sample_source === "直接提供样本数据" &&
      !row.has_manual_sample &&
      !manualListing(row)
    ) {
      return {
        allowed: false,
        message: "请先填写样本数据，再开启 AI Listing 生成",
      };
    }
  }
  if (task?.kind === "uploadStore" && row?.upload_store !== "开") {
    const check = buildUploadStoreCondition(row, {
      requireSwitch: false,
    });
    return {
      allowed: check.allowed,
      message: check.allowed
        ? ""
        : `当前数据不可上传：${check.reason}`,
    };
  }
  if (
    task?.kind === "adOpen" &&
    row?.[task.campaign.switchField] !== "开"
  ) {
    const prerequisite = adOpenPrerequisite(row);
    if (prerequisite) {
      return {
        allowed: false,
        message: prerequisite.detail,
      };
    }
  }
  if (task?.kind === "uploadVideo" && row?.upload_video !== "开") {
    if (row.product_type !== "老品") {
      return {
        allowed: false,
        message:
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
        message: "老品缺少原链接网址，无法抓取视频来源",
      };
    }
    if (
      row.image_scrape_status === "success" &&
      !text(row.m3u8_url)
    ) {
      return {
        allowed: false,
        message: "原链接没有视频，开关无法开启",
      };
    }
    if (!text(row.m3u8_url)) {
      return {
        allowed: false,
        message:
          {
            pending: "等待原链接抓取视频链接，不能开启上传视频",
            running: "正在原链接抓取视频链接，不能开启上传视频",
            failed: "原链接抓取失败，无法确认视频来源",
          }[row.image_scrape_status] ||
          "原链接抓取尚未完成，不能开启上传视频",
      };
    }
    const prerequisite = adOpenPrerequisite(row);
    if (prerequisite) {
      return {
        allowed: false,
        message: `${prerequisite.detail}，不能开启上传视频`,
      };
    }
  }
  return { allowed: true, message: "" };
}
