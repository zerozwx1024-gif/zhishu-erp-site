import { formatDateTime } from "@/shared/utils/date";
import { adCampaigns } from "./amazon-ad-open-columns";
import { adOpenFeedbackTime } from "./ad-open";
import { adOpenCampaignFeedbackMeta } from "./online-business-result";

export function adOpenTimeText(value, format = "MM-DD HH:mm") {
  const raw = String(value || "").trim();
  if (!raw) return "";
  const formatted = formatDateTime(raw, format);
  return formatted === "-" ? raw : formatted;
}

export function adOpenCampaignResultOptions(row) {
  return adCampaigns.map((campaign) => {
    const sourceMeta = adOpenCampaignFeedbackMeta(row, campaign);
    const time = adOpenFeedbackTime(row, campaign);
    if (!sourceMeta.hasValue) {
      return {
        campaign,
        label: campaign.disabled ? "禁用" : "未创建",
        reason: "",
        type: "info",
        hasValue: false,
        time,
      };
    }
    if (sourceMeta.type === "success") {
      return { ...sourceMeta, campaign, label: "创建成功", time };
    }
    if (sourceMeta.type === "danger") {
      return {
        ...sourceMeta,
        campaign,
        label: "创建失败",
        reason: sourceMeta.reason || "未提供具体原因",
        time,
      };
    }
    return { ...sourceMeta, campaign, time };
  });
}
