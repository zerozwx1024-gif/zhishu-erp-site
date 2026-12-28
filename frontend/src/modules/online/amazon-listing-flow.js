import { onlineStatusMeta } from "./online.status";
import { manualListingEnabled } from "./product-flow-rules";
import { listingBasicRequired } from "./rpa-product-edit";

export function manualSample(row) {
  const samples = Array.isArray(row.sample_data) ? row.sample_data : [];
  return (
    samples.find(
      (sample) =>
        sample.source_type === "manual" &&
        (sample.brand || sample.title || (sample.points || []).length),
    ) || null
  );
}

export function sampleContentComplete(row) {
  const sample = manualSample(row);
  if (!sample) return false;
  const points = Array.isArray(sample.points) ? sample.points : [];
  return (
    Boolean(String(sample.brand || "").trim()) &&
    Boolean(String(sample.title || "").trim()) &&
    Array.from({ length: 5 }, (_, index) =>
      String(points[index] || "").trim(),
    ).every(Boolean)
  );
}

export function selectedListing(row) {
  return row.ai_listing_selected || null;
}

export function listingForUpload(row) {
  return row.upload_listing || null;
}

export function displayListing(row) {
  return selectedListing(row) || null;
}

export function hasListingData(row) {
  return Boolean(listingForUpload(row));
}

export function listingDataLabel(row) {
  return hasListingData(row) ? "已确认" : "未确认";
}

export function generationStatusMeta(row) {
  return onlineStatusMeta(row.ai_listing_task_status);
}

export function productSampleSourceLabel(row) {
  if (row.sample_source === "样本ASIN处抓取") return "ASIN 抓取";
  if (row.sample_source === "直接提供样本数据") return "手动提供";
  return "未设置";
}

export function rowSamples(row) {
  const samples = Array.isArray(row.sample_data) ? row.sample_data : [];
  return samples
    .filter(
      (sample) =>
        sample &&
        (sample.brand ||
          sample.title ||
          (Array.isArray(sample.points) && sample.points.length)),
    )
    .slice(0, 8);
}

export function sampleSourceLabel(sample) {
  if (sample?.source_type === "manual") return "运营提供";
  if (sample?.source_type === "asin") {
    return sample.marketplace
      ? `ASIN 抓取（${String(sample.marketplace).toUpperCase()}）`
      : "ASIN 抓取";
  }
  return sample?.source_type || "样本";
}

export function computeDecision(row) {
  if (row.import_status !== "可导入") {
    return {
      canStart: "否",
      reason: "导入校验未通过，不能继续处理",
      canContinue: "否",
    };
  }
  if (manualListingEnabled(row)) {
    const listing = listingForUpload(row);
    const points = Array.isArray(listing?.bullets)
      ? listing.bullets
      : Array.isArray(listing?.points)
        ? listing.points
        : [];
    const keywords = Array.isArray(listing?.keywords)
      ? listing.keywords.filter(Boolean)
      : String(listing?.keywords || "")
          .split(/\r?\n/)
          .filter(Boolean);
    const complete =
      Boolean(String(listing?.title || "").trim()) &&
      points.slice(0, 5).filter(Boolean).length === 5 &&
      keywords.length > 0;
    return {
      canStart: "否",
      canContinue: complete ? "是" : "否",
      reason: complete
        ? "已使用手动 Listing 数据，可进入上传流程"
        : "手动 Listing 数据不完整（需标题、5 个五点、ST 词）",
    };
  }
  if (row.ai_listing !== "开") {
    let reason = "生成开关未开启，无法继续";
    if (row.sample_source === "样本ASIN处抓取") {
      reason =
        Array.isArray(row.sample_asins) && row.sample_asins.length
          ? "样本 ASIN 已填写，开启生成开关后将抓取样本"
          : "生成开关未开启，且未填写样本 ASIN";
    } else if (row.sample_source === "直接提供样本数据") {
      reason = manualSample(row)
        ? "手动样本已提供，开启生成开关后将创建 AI 任务"
        : "生成开关未开启，且未填写样本数据";
    } else if (row.sample_source) {
      reason = `生成开关未开启，当前样本来源为${row.sample_source}`;
    }
    return {
      canStart: "否",
      reason,
      canContinue: "否",
    };
  }

  const listingRequirements = listingBasicRequired(row);
  const missingGenerationFields = [
    ["chinese_keyword", "中文核心关键词"],
    ["english_keyword", "英文核心关键词"],
    ["brand", "品牌"],
  ]
    .filter(
      ([field]) =>
        listingRequirements[field] &&
        !String(row[field] || "").trim(),
    )
    .map(([, label]) => label);
  if (missingGenerationFields.length) {
    return {
      canStart: "否",
      reason: `缺少：${missingGenerationFields.join("、")}`,
      canContinue: "否",
    };
  }
  if (!row.sample_source) {
    return {
      canStart: "否",
      reason: "缺少：样本来源",
      canContinue: "否",
    };
  }
  if (
    row.sample_source === "样本ASIN处抓取" &&
    !(Array.isArray(row.sample_asins) && row.sample_asins.length)
  ) {
    return {
      canStart: "否",
      reason: "样本来源为 ASIN 抓取，至少填写 1 个样本 ASIN",
      canContinue: "否",
    };
  }
  if (
    row.sample_source === "直接提供样本数据" &&
    !sampleContentComplete(row)
  ) {
    return {
      canStart: "否",
      reason: "直接提供样本时，需完整填写样本品牌、标题和5个五点",
      canContinue: "否",
    };
  }

  const taskStatus = row.ai_listing_task_status;
  const candidateCount = Array.isArray(row.ai_listing_candidates)
    ? row.ai_listing_candidates.length
    : 0;

  if (["pending", "running"].includes(taskStatus)) {
    return {
      canStart: "否",
      reason: "AI Listing 正在后台生成，请等待",
      canContinue: "是",
    };
  }
  if (taskStatus === "failed") {
    return {
      canStart: "是",
      reason: "AI Listing 生成失败，可重新生成",
      canContinue: "否",
    };
  }
  if (selectedListing(row)) {
    return {
      canStart: "否",
      reason: "已选择 AI Listing 结果，可进入后续流程",
      canContinue: "是",
    };
  }
  if (candidateCount) {
    return {
      canStart: "否",
      reason: `AI Listing 已生成 ${candidateCount} 份候选，请选择结果`,
      canContinue: "是",
    };
  }
  if (taskStatus === "success") {
    return {
      canStart: "是",
      reason: "AI Listing 任务已完成，但没有可用结果，可重新生成",
      canContinue: "否",
    };
  }

  if (row.sample_scrape_status === "failed") {
    return {
      canStart: "否",
      reason: "样本抓取失败，请检查样本 ASIN",
      canContinue: "否",
    };
  }
  if (["pending", "running"].includes(row.sample_scrape_status)) {
    return {
      canStart: "否",
      reason: "正在抓取样本，完成后才能生成 AI Listing",
      canContinue: "是",
    };
  }
  if (["success", "partial"].includes(row.sample_scrape_status)) {
    return {
      canStart: "是",
      reason: "样本已就绪，可以生成 AI Listing",
      canContinue: "是",
    };
  }
  return {
    canStart: "否",
    reason: "缺少可用的样本数据，无法生成 AI Listing",
    canContinue: "否",
  };
}

export function computeSelectionCellState(
  row,
  decision = computeDecision(row),
) {
  if (["pending", "running"].includes(row.ai_listing_task_status)) {
    return {
      label: "等待中",
      type: "warning",
      disabled: true,
      action: "",
    };
  }
  if (selectedListing(row)) {
    return {
      label: "更换结果",
      type: "primary",
      disabled: false,
      action: "open",
    };
  }
  if (row.ai_listing_candidates?.length) {
    return {
      label: "选择结果",
      type: "primary",
      disabled: false,
      action: "open",
    };
  }
  if (row.ai_listing_task_status === "failed") {
    return {
      label: "查看并重试",
      type: "danger",
      disabled: false,
      action: "open",
    };
  }
  if (decision.canStart === "是") {
    return {
      label: "待创建",
      type: "info",
      disabled: true,
      action: "",
    };
  }
  return {
    label: "-",
    type: "info",
    disabled: true,
    action: "",
  };
}

export function createAmazonListingFlow() {
  const decisionCache = new WeakMap();
  const selectionStateCache = new WeakMap();

  function getDecision(row) {
    let decision = decisionCache.get(row);
    if (!decision) {
      decision = computeDecision(row);
      decisionCache.set(row, decision);
    }
    return decision;
  }

  function selectionCellState(row) {
    let state = selectionStateCache.get(row);
    if (!state) {
      state = computeSelectionCellState(row, getDecision(row));
      selectionStateCache.set(row, state);
    }
    return state;
  }

  return {
    getDecision,
    selectionCellState,
  };
}
