export const uploadVideoGroupRanks = {
  "基础数据": 0,
  "流程开关": 2,
  "运行反馈": 3,
};

export const uploadVideoBaseKeys = new Set([
  "id",
  "date_time",
  "msku",
  "owner_name",
  "department",
  "group_name",
  "store",
  "country",
  "english_keyword",
  "brand",
  "product_type",
  "asin",
]);

export const uploadVideoSourceKeys = new Set([
  "original_link",
  "image_scrape",
  "video_link",
]);

export function uploadVideoColumnGroups(column) {
  const key = String(column.key || "");
  if (uploadVideoBaseKeys.has(key)) return ["基础数据"];
  if (uploadVideoSourceKeys.has(key)) {
    return ["运行反馈"];
  }
  if (key === "upload_switch") return ["流程开关"];
  return ["运行反馈"];
}

export const uploadVideoColumnOptions = [
  { key: "id", label: "ID" },
  { key: "date_time", label: "导入日期" },
  { key: "msku", label: "MSKU" },
  { key: "owner_name", label: "归属人" },
  { key: "department", label: "部门" },
  { key: "group_name", label: "组名" },
  { key: "store", label: "店铺" },
  { key: "country", label: "国家" },
  { key: "english_keyword", label: "英文核心关键词" },
  { key: "brand", label: "品牌" },
  { key: "product_type", label: "新/老品" },
  { key: "asin", label: "ASIN" },
  { key: "original_link", label: "原链接网址" },
  { key: "image_scrape", label: "原链接抓取" },
  { key: "video_link", label: "视频链接" },
  { key: "restock_result", label: "发补货结果" },
  { key: "condition", label: "自动开启条件" },
  { key: "upload_switch", label: "上传视频开关" },
  { key: "data_adjust", label: "数据调整" },
  { key: "upload_condition", label: "上传视频条件" },
  { key: "upload_result", label: "上传视频结果" },
  { key: "failure_reason", label: "失败原因" },
  { key: "reupload", label: "重试" },
].map((column) => {
  const groups = uploadVideoColumnGroups(column);
  return {
    ...column,
    groups,
    groupRanks: Object.fromEntries(
      groups.map((group) => [group, uploadVideoGroupRanks[group]]),
    ),
  };
});

export const uploadVideoColumnWidthDefaults = {
  id: 45,
  date_time: 85,
  msku: 150,
  owner_name: 70,
  department: 80,
  group_name: 70,
  store: 90,
  country: 70,
  english_keyword: 120,
  brand: 70,
  product_type: 70,
  asin: 90,
  original_link: 140,
  image_scrape: 90,
  video_link: 140,
  restock_result: 90,
  condition: 270,
  upload_switch: 100,
  data_adjust: 70,
  upload_condition: 270,
  upload_result: 180,
  failure_reason: 200,
  reupload: 90,
};
