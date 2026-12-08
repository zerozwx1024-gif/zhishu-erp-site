import {
  hasRestockAsin,
  restockResultMeta,
} from "./restock-test";

function text(value) {
  return value === null || value === undefined
    ? ""
    : String(value).trim();
}

function listingOf(row) {
  return row?.manual_listing_data || row?.ai_listing_selected || null;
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
    [row.store, "店铺"],
    [row.category_node, "类目节点"],
    [row.country, "国家"],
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

  const imageSource =
    row?.manual_upload_store === "是"
      ? row.manual_image_links
      : row.image_links;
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
  if (missingImages.length === 9) {
    reasons.push("没有图片链接");
  } else if (missingImages.length) {
    reasons.push(`图片链接不完整（缺少第${missingImages.join("、")}张）`);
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
  if (task?.kind === "aiListing" && row?.manual_listing === "是") {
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
  if (
    task?.kind === "uploadStore" &&
    row?.manual_upload_store === "是"
  ) {
    return {
      allowed: false,
      message: "已选择手动上传到店铺，上传店铺开关必须保持“关”",
    };
  }
  if (task?.kind === "uploadStore" && row?.upload_store !== "开") {
    return uploadValidation(row);
  }
  if (task?.kind === "restockTest" && row?.restock_tested === "是") {
    return {
      allowed: false,
      message: "已标记进行了发补货测试，发补货测试开关必须保持“关”",
    };
  }
  if (
    task?.kind === "adOpen" &&
    row?.[task.campaign.switchField] !== "开"
  ) {
    const restockResult = restockResultMeta(row.restock_test_result);
    if (!restockResult.hasValue) {
      return {
        allowed: false,
        message: "发补货测试尚未进行，不能开启广告",
      };
    }
    if (!hasRestockAsin(row.restock_test_asin)) {
      return {
        allowed: false,
        message: "发补货测试未抓取到 ASIN，不能开启广告",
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
        message: "原链接没有上传视频，开关无法开启",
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
    const restockResult = restockResultMeta(row.restock_test_result);
    if (!restockResult.hasValue) {
      return {
        allowed: false,
        message: "发补货测试尚未进行，不能开启上传视频",
      };
    }
    if (!hasRestockAsin(row.restock_test_asin)) {
      return {
        allowed: false,
        message:
          "发补货测试进行之后没有抓取到 ASIN，不能开启上传视频",
      };
    }
  }
  return { allowed: true, message: "" };
}
