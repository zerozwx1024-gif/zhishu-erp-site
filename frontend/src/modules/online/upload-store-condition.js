function text(value) {
  return value === null || value === undefined
    ? ""
    : String(value).trim();
}

function listingOf(row) {
  return row?.upload_listing || null;
}

function listingBullets(listing) {
  if (!listing) return [];
  if (Array.isArray(listing.bullets)) return listing.bullets;
  if (Array.isArray(listing.points)) return listing.points;
  return [];
}

function rawListingKeywords(listing) {
  const raw = listing?.keywords;
  if (Array.isArray(raw)) return raw;
  if (typeof raw === "string") {
    return raw.split(/\r?\n|、|，|,/);
  }
  return [];
}

function listingKeywords(listing) {
  return rawListingKeywords(listing)
    .map((item) => text(item))
    .filter(Boolean);
}

function currencyOf(row) {
  const country = text(row?.country).toUpperCase();
  if (country.includes("沙特") || country === "SA") return "SAR";
  if (country.includes("阿联酋") || country === "AE") return "AED";
  return "";
}

function imageCount(row) {
  const images = Array.isArray(row?.image_links)
    ? row.image_links
    : [];
  return images.filter((item) => text(item)).length;
}

function missingListingFields(row) {
  const listing = listingOf(row);
  const missing = [];
  if (!listing) {
    missing.push("Listing 数据");
  } else {
    if (!text(listing.title)) missing.push("标题");
    const bullets = listingBullets(listing);
    if (bullets.length !== 5) {
      missing.push(`五点应恰好5条（当前${bullets.length}条）`);
    } else {
      bullets.forEach((item, index) => {
        if (!text(item)) missing.push(`五点${index + 1}`);
      });
    }
    if (!listingKeywords(listing).length) {
      missing.push("ST 词");
    } else if (
      rawListingKeywords(listing).some((item) => !text(item))
    ) {
      missing.push("ST 词包含空值");
    }
  }

  const requiredFields = [
    [row.date_time, "导入日期"],
    [row.msku, "MSKU"],
    [row.owner_name, "归属人"],
    [row.department, "部门"],
    [row.group_name, "组名"],
    [row.store, "店铺"],
    [row.country, "国家"],
    [row.product_type, "新/老品"],
    [row.chinese_keyword, "中文核心关键词"],
    [row.category_node, "类目节点"],
    [currencyOf(row), "货币"],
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
  return missing;
}

export function buildUploadStoreCondition(
  row = {},
  { requireSwitch = true } = {},
) {
  if (requireSwitch && row.upload_store !== "开") {
    return {
      allowed: false,
      reason: "上传店铺开关未开启",
    };
  }

  const missing = missingListingFields(row);
  const reasons = [];
  if (row.import_status !== "可导入") {
    reasons.push(
      `导入校验未通过（当前：${row.import_status || "异常"}）`,
    );
  }
  if (row.product_type !== "新品" && row.product_type !== "老品") {
    reasons.push("新/老品必须为“新品”或“老品”");
  }
  if (
    row.product_type === "老品" &&
    (!text(row.original_asin) || !text(row.original_country))
  ) {
    reasons.push("老品缺少原链接数据，无法抓取图片链接");
  }
  if (missing.includes("Listing 数据")) {
    const otherFields = missing.filter(
      (item) => item !== "Listing 数据",
    );
    reasons.push(
      otherFields.length
        ? `Listing 数据未就绪（另缺少${otherFields.join("、")}）`
        : row.ai_listing === "开"
          ? "AI Listing 结果尚未选择"
          : "手动 Listing 数据未填写",
    );
  } else if (missing.length) {
    reasons.push(
      `Listing 数据不完整（缺少${missing.join("、")}）`,
    );
  }
  const images = imageCount(row);
  if (images === 0) {
    reasons.push("没有图片链接");
  } else if (images > 9) {
    reasons.push(`图片链接超过 9 张（当前 ${images} 张）`);
  }

  return {
    allowed: reasons.length === 0,
    reason: reasons.join("；"),
  };
}
