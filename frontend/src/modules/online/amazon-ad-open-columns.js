import {
  AD_OPEN_CAMPAIGNS,
  adOpenColumnGroupName,
} from "./ad-open";

export const adCampaigns = AD_OPEN_CAMPAIGNS;

export const adAdvancedColumnsEnabled = AD_OPEN_CAMPAIGNS.some(
  (campaign) => campaign.key === "sb_video" && !campaign.disabled,
);

export function adOpenCampaignColumnLabel(campaign, kind) {
  return `${campaign.label}-${kind === "switch" ? "开关" : "反馈"}`;
}

export function adOpenCampaignColumnWidth(campaign, kind) {
  if (kind === "switch") return 120;
  return campaign.key === "sbVideo" ? 130 : 240;
}

export const adOpenGroupRanks = {
  "商品基础": 0,
  "流程开关": 1,
  "创建条件": 2,
  "创建反馈": 3,
  "操作": 4,
};

export function adOpenColumnGroup(column) {
  return adOpenColumnGroupName(column);
}

export const adOpenColumnOptions = [
  { key: "id", label: "ID" },
  { key: "date_time", label: "导入日期" },
  { key: "msku", label: "MSKU" },
  { key: "owner_name", label: "归属人" },
  { key: "department", label: "部门" },
  { key: "group_name", label: "组名" },
  { key: "store", label: "店铺" },
  { key: "country", label: "国家" },
  { key: "asin", label: "ASIN" },
  { key: "chinese_keyword", label: "产品中文名" },
  {
    key: "brand",
    label: adAdvancedColumnsEnabled ? "品牌" : "品牌（暂禁用）",
  },
  {
    key: "keywords",
    label: adAdvancedColumnsEnabled ? "关键词" : "关键词（暂禁用）",
  },
  ...adCampaigns.flatMap((campaign) => [
    {
      key: `switch:${campaign.key}`,
      label: adOpenCampaignColumnLabel(campaign, "switch"),
    },
    {
      key: `condition:${campaign.key}`,
      label: adOpenCampaignColumnLabel(campaign, "feedback"),
    },
  ]),
  { key: "result", label: "广告创建结果" },
  { key: "reset", label: "重试" },
].map((column) => {
  const group = adOpenColumnGroup(column);
  return {
    ...column,
    groups: [group],
    groupRanks: { [group]: adOpenGroupRanks[group] },
  };
});

export const adOpenColumnWidthDefaults = {
  id: 45,
  date_time: 85,
  msku: 150,
  owner_name: 70,
  department: 80,
  group_name: 70,
  store: 90,
  country: 70,
  asin: 130,
  chinese_keyword: 120,
  brand: 70,
  keywords: 100,
  ...Object.fromEntries(
    adCampaigns.flatMap((campaign) => [
      [
        `switch:${campaign.key}`,
        adOpenCampaignColumnWidth(campaign, "switch"),
      ],
      [
        `condition:${campaign.key}`,
        adOpenCampaignColumnWidth(campaign, "feedback"),
      ],
    ]),
  ),
  result: 180,
  reset: 90,
};

export const adOpenDefaultColumnOrderSeed = [
  "id",
  "date_time",
  "msku",
  "owner_name",
  "department",
  "group_name",
  "store",
  "country",
  "asin",
  "chinese_keyword",
  "brand",
  "keywords",
  ...adCampaigns.map((campaign) => `switch:${campaign.key}`),
  ...adCampaigns.map((campaign) => `condition:${campaign.key}`),
  "result",
  "reset",
];
