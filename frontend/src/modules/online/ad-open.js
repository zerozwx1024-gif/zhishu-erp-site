import {
  normalizeRestockAsin,
  restockResultMeta,
} from "./restock-test";
import { productFlowMode } from "./product-flow-rules";

const AD_OPEN_CAMPAIGNS_BASE = [
  {
    key: "spAutoPick",
    label: "SP-自动-捡",
    campaignType: "SP-自动-捡",
    switchField: "sp_auto_pick",
    feedbackField: "sp_auto_pick_feedback",
    feedbackTimeField: "sp_auto_pick_feedback_time",
    campaignNameMode: "owner",
    hasCampaignId: true,
  },
  {
    key: "spManualAsin",
    label: "SP-手动-捡-asin品类-固定",
    campaignType: "SP-手动-捡-asin品类",
    switchField: "sp_manual_asin",
    feedbackField: "sp_manual_asin_feedback",
    feedbackTimeField: "sp_manual_asin_feedback_time",
    campaignNameMode: "owner",
    hasCampaignId: true,
  },
  {
    key: "spManualKeyword",
    label: "SP-手动-捡-词-广泛+词组+精准",
    campaignType: "SP-手动-捡-词-广泛+词组+精准",
    switchField: "sp_manual_keyword",
    feedbackField: "sp_manual_keyword_feedback",
    feedbackTimeField: "sp_manual_keyword_feedback_time",
    campaignNameMode: "owner",
    hasCampaignId: true,
  },
  {
    key: "sbVideo",
    label: "SB-视频-固定",
    campaignType: "SB-视频",
    switchField: "sb_video",
    feedbackField: "sb_video_feedback",
    feedbackTimeField: "sb_video_feedback_time",
    campaignNameMode: "owner",
    hasCampaignId: true,
    disabled: true,
  },
  {
    key: "sdAsin",
    label: "SD-转化量-内容-asin品类",
    campaignType: "SD-转化量-内容-asin品类",
    switchField: "sd_asin",
    feedbackField: "sd_asin_feedback",
    feedbackTimeField: "sd_asin_feedback_time",
    campaignNameMode: "owner",
    hasCampaignId: true,
  },
  {
    key: "sdAudience",
    label: "SD-转化量-受众",
    campaignType: "SD-转化量-受众",
    switchField: "sd_audience",
    feedbackField: "sd_audience_feedback",
    feedbackTimeField: "sd_audience_feedback_time",
    campaignNameMode: "owner",
    hasCampaignId: true,
  },
];

export const AD_OPEN_CAMPAIGNS = [
  ...AD_OPEN_CAMPAIGNS_BASE.filter((campaign) => campaign.key !== "sbVideo"),
  ...AD_OPEN_CAMPAIGNS_BASE.filter((campaign) => campaign.key === "sbVideo"),
];

const AD_OPEN_BASE_COLUMN_KEYS = new Set([
  "id",
  "date_time",
  "msku",
  "owner_name",
  "department",
  "group_name",
  "store",
  "country",
  "chinese_keyword",
  "brand",
  "keywords",
  "asin",
]);

export function adOpenColumnGroupName(column) {
  const key = String(column?.key || "");
  if (AD_OPEN_BASE_COLUMN_KEYS.has(key)) return "商品基础";
  if (key.startsWith("switch:")) return "流程开关";
  if (key.startsWith("condition:") || key === "result") return "创建反馈";
  return "操作";
}

export function normalizeAdCampaignType(value) {
  return String(value || "")
    .replace(/\r?\n/g, "")
    .replace(/[（(]禁用[）)]/g, "")
    .replace(/-广告组$/g, "")
    .trim();
}

export function buildAdConfigLookup(rows) {
  const lookup = new Map();
  for (const row of rows || []) {
    const ownerName = String(row?.owner_name || "").trim();
    const store = String(row?.store_name || "").trim();
    const campaignType = normalizeAdCampaignType(row?.campaign_type);
    if (!ownerName || !store || !campaignType) continue;
    lookup.set(
      `${store}\u0000${ownerName}\u0000${campaignType}`,
      String(row?.campaign_id || "").trim(),
    );
  }
  return lookup;
}

export function adCampaignId(lookup, store, campaignType, ownerName) {
  const storeName = String(store || "").trim();
  const normalizedOwner = String(ownerName || "").trim();
  const normalizedType = normalizeAdCampaignType(campaignType);
  if (!lookup || !storeName || !normalizedOwner || !normalizedType) {
    return "";
  }
  return (
    lookup.get(
      `${storeName}\u0000${normalizedOwner}\u0000${normalizedType}`,
    ) || ""
  );
}

export function adStoreId(rows, store) {
  const storeName = String(store || "").trim();
  if (!storeName) return "";
  const match = (rows || []).find(
    (row) =>
      String(row?.store_name || "").trim() === storeName &&
      String(row?.store_id || "").trim(),
  );
  return String(match?.store_id || "").trim();
}

export function formatAdOpenDate(value) {
  const text = String(value || "").trim();
  const match = text.match(/^(\d{4})[-/](\d{2})[-/](\d{2})/);
  if (match) return `${match[1]}${match[2]}${match[3]}`;
  return /^\d{8}$/.test(text) ? text : "";
}

export function resolveAdOpenAsin(row) {
  return normalizeRestockAsin(row?.restock_test_asin);
}

export function adOpenPrerequisite(row) {
  const mode = productFlowMode(row);
  const asin = resolveAdOpenAsin(row);
  if (asin) return null;
  if (String(row?.restock_test || "").trim() === "开") {
    const restockResult = restockResultMeta(
      row?.restock_test_result,
    );
    if (restockResult.type === "danger" && restockResult.hasValue) {
      const reason = String(row?.restock_test_error || "").trim();
      return {
        label: "发补货测试失败",
        type: "danger",
        detail: reason
          ? `发补货测试失败，未获取 ASIN：${reason}`
          : "发补货测试失败，未获取 ASIN",
      };
    }
    return {
      label: "等待发补货测试回写 ASIN",
      type: "info",
      detail: "发补货测试开启时，测试完成数据由流程回写",
    };
  }
  if (mode === "upload") {
    return {
      label: "等待上传生成 ASIN",
      type: "info",
      detail: "上传店铺并生成 ASIN 后才能创建广告",
    };
  }
  return {
    label: "前置数据缺失",
    type: "danger",
    detail: "缺少：ASIN",
  };
}

function joinAdName(parts) {
  const values = parts.map((value) => String(value || "").trim());
  return values.some((value) => !value) ? "" : values.join("-");
}

export function adOpenCampaignNames(row, campaign) {
  if (!row || !campaign) {
    return { campaignName: "", adGroupName: "" };
  }
  const asin = resolveAdOpenAsin(row);
  const productName = String(row.chinese_keyword || "").trim();
  const date = formatAdOpenDate(row.date_time);
  const campaignName =
    campaign.campaignNameMode === "asin"
      ? joinAdName([
          asin.replace(/\s+/g, ""),
          campaign.campaignType,
          productName,
          date,
        ])
      : joinAdName([row.owner_name, campaign.campaignType]);
  const adGroupName = joinAdName([
    asin,
    campaign.campaignType,
    productName,
    date,
  ]);
  return { campaignName, adGroupName };
}

export function adOpenFeedback(row, campaign) {
  return String(row?.[campaign?.feedbackField] || "").trim();
}

export function adOpenFeedbackTime(row, campaign) {
  return String(row?.[campaign?.feedbackTimeField] || "").trim();
}

export function adOpenFeedbackMeta(row, campaign) {
  const feedback = adOpenFeedback(row, campaign);
  if (!feedback) return { label: "", type: "info", hasValue: false };
  const englishLabel = {
    success: { label: "成功", type: "success" },
    partial: { label: "部分成功", type: "warning" },
    failed: { label: "失败", type: "danger" },
    idle: { label: "未开始", type: "info" },
  }[feedback.toLowerCase()];
  if (englishLabel) {
    return { ...englishLabel, hasValue: true };
  }
  if (/失败|错误/.test(feedback)) {
    return { label: feedback, type: "danger", hasValue: true };
  }
  if (/运行中|等待运行|处理中/.test(feedback)) {
    return { label: feedback, type: "warning", hasValue: true };
  }
  if (/成功|完成/.test(feedback)) {
    return { label: feedback, type: "success", hasValue: true };
  }
  return { label: feedback, type: "info", hasValue: true };
}

export function adOpenRowHasFeedback(row) {
  return (
    AD_OPEN_CAMPAIGNS.some(
      (campaign) => adOpenFeedbackMeta(row, campaign).hasValue,
    ) || Boolean(String(row?.ad_open_feedback || "").trim())
  );
}

export function adOpenCanReset(row, campaign) {
  const meta = adOpenFeedbackMeta(row, campaign);
  return (
    meta.hasValue &&
    meta.type !== "success" &&
    meta.type !== "warning"
  );
}

export function adOpenResetBlockedReason(row, campaign) {
  const meta = adOpenFeedbackMeta(row, campaign);
  if (campaign?.disabled) return "该广告类型当前禁用";
  if (!meta.hasValue) return "尚未创建，无需重新创建";
  if (meta.type === "success") return "创建成功时不能重新创建";
  if (meta.type === "warning") return "广告正在创建中，不能重新创建";
  return "";
}

export function buildAdOpenCondition(
  row,
  campaign,
  campaignId = "",
  storeId = undefined,
) {
  if (campaign?.disabled) {
    return {
      label: "禁用",
      type: "info",
      detail: "该广告类型当前禁用",
    };
  }
  const meta = adOpenFeedbackMeta(row, campaign);
  if (meta.type === "success") {
    return {
      label: "已经创建",
      type: "primary",
      detail: meta.label,
    };
  }
  if (meta.type === "danger") {
    return {
      label: "创建失败",
      type: "danger",
      detail: meta.label,
    };
  }
  if (meta.type === "warning") {
    return {
      label: "创建中",
      type: "warning",
      detail: meta.label,
    };
  }
  if (meta.hasValue) {
    return {
      label: "已经提交",
      type: "primary",
      detail: meta.label,
    };
  }
  if (row?.[campaign.switchField] !== "开") {
    return {
      label: "未开启",
      type: "info",
      detail: "开启广告开关后才能创建",
    };
  }
  const prerequisite = adOpenPrerequisite(row);
  if (prerequisite) return prerequisite;

  const missing = [];
  if (!formatAdOpenDate(row?.date_time)) missing.push("导入日期");
  if (!String(row?.msku || "").trim()) missing.push("MSKU");
  if (!String(row?.owner_name || "").trim()) missing.push("归属人");
  if (!String(row?.department || "").trim()) missing.push("部门");
  if (!String(row?.group_name || "").trim()) missing.push("组名");
  if (!String(row?.store || "").trim()) missing.push("店铺");
  if (storeId !== undefined && !String(storeId || "").trim()) {
    missing.push("店铺ID");
  }
  if (!String(row?.country || "").trim()) missing.push("国家");
  if (!String(row?.product_type || "").trim()) missing.push("新/老品");
  if (!String(row?.chinese_keyword || "").trim()) missing.push("中文核心关键词");
  if (campaign.hasCampaignId && !campaignId) {
    missing.push("广告活动ID");
  }
  if (missing.length) {
    return {
      label: "前置数据缺失",
      type: "danger",
      detail: `缺少：${missing.join("、")}`,
    };
  }
  return {
    label: "等待创建",
    type: "success",
    detail: "数据已就绪，等待 RPA 创建广告",
  };
}

export function adOpenKeywords(row) {
  const source = Array.isArray(row?.ad_open_keywords)
    ? row.ad_open_keywords
    : [];
  const keywords = [];
  const seen = new Set();
  for (const value of source) {
    const keyword = String(value || "").trim();
    if (!keyword || seen.has(keyword)) continue;
    seen.add(keyword);
    keywords.push(keyword);
    if (keywords.length === 5) break;
  }
  return keywords;
}

export function adOpenKeywordsText(row) {
  return adOpenKeywords(row).join("、");
}
