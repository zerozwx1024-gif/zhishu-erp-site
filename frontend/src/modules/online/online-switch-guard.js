import { adOpenPrerequisite } from "./ad-open";
import { manualListingEnabled } from "./product-flow-rules";

function text(value) {
  return value === null || value === undefined
    ? ""
    : String(value).trim();
}

function listingOf(row) {
  return (
    row?.upload_listing ||
    row?.manual_listing_data ||
    row?.ai_listing_selected ||
    null
  );
}

function listingBullets(listing) {
  if (Array.isArray(listing?.points)) return listing.points;
  if (Array.isArray(listing?.bullets)) return listing.bullets;
  return [];
}

function listingKeywords(listing) {
  const raw = listing?.keywords;
  if (Array.isArray(raw)) {
    return raw.map((item) => text(item)).filter(Boolean);
  }
  if (typeof raw === "string") {
    return raw
      .split(/\r?\n|、|，|,/)
      .map((item) => text(item))
      .filter(Boolean);
  }
  return [];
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

function uploadValidation(row) {
  const listing = listingOf(row);
  const missing = [];
  if (!listing) {
    missing.push("Listing 数据");
  } else {
    if (!text(listing.title)) missing.push("标题");
    const bullets = listingBullets(listing);
    for (let index = 0; index < 5; index += 1) {
      if (!text(bullets[index])) missing.push(`五点${index + 1}`);
    }
    if (!listingKeywords(listing).length) missing.push("ST 词");
  }

  const requiredFields = [
    [row.date_time, "导入日期"],
    [row.msku, "MSKU"],
    [row.owner_name, "归属人"],
    [row.department, "部门"],
    [row.group_name, "组名"],
    [row.store, "店铺"],
    [row.category_node, "类目节点"],
    [row.country, "国家"],
    [row.site, "站点"],
    [row.product_type, "新/老品"],
    [row.chinese_keyword, "中文核心关键词"],
    [row.english_keyword, "英文核心关键词"],
    [row.price, "售价"],
    [row.brand, "品牌"],
    [row.length_cm, "长(cm)"],
    [row.width_cm, "宽(cm)"],
    [row.height_cm, "高(cm)"],
    [row.weight_g, "重量(g)"],
  ];
  requiredFields.forEach(([value, label]) => {
    if (!text(value)) missing.push(label);
  });

  const imageSource = row.image_links;
  const images = Array.isArray(imageSource) ? imageSource : [];
  const missingImages = Array.from({ length: 9 }, (_, index) => index + 1)
    .filter((index) => !text(images[index - 1]));
  const reasons = [];
  if (row.import_status !== "可导入") {
    reasons.push(`导入校验未通过（当前：${row.import_status || "异常"}）`);
  }
  if (
    row.product_type === "老品" &&
    (!text(row.original_asin) || !text(row.original_country))
  ) {
    reasons.push("老品缺少原链接数据，无法抓取图片链接");
  }
  if (missing.includes("Listing 数据")) {
    const others = missing.filter((item) => item !== "Listing 数据");
    reasons.push(
      others.length
        ? `没有 Listing 数据（另缺少${others.join("、")}）`
        : "没有 Listing 数据",
    );
  } else if (missing.length) {
    reasons.push(`Listing 数据不完整（缺少${missing.join("、")}）`);
  }
  if (row.product_type === "新品" && missingImages.length === 9) {
    reasons.push("没有图片链接");
  } else if (row.product_type === "新品" && missingImages.includes(1)) {
    reasons.push("图片链接1为主图，不能为空");
  }
  return {
    allowed: reasons.length === 0,
    message: `当前数据不可上传：${reasons.join("；")}`,
  };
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
      !row.has_manual_listing &&
      !manualListing(row)
    ) {
      return {
        allowed: false,
        message: "请先填写样本数据，再开启 AI Listing 生成",
      };
    }
  }
  if (task?.kind === "uploadStore" && row?.upload_store !== "开") {
    return uploadValidation(row);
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
