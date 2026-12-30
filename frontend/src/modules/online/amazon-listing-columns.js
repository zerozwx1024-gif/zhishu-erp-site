export const productAttributeColumns = [
  { prop: "quantity", label: "数量", align: "center", width: 70 },
  { prop: "color", label: "颜色", width: 70 },
  { prop: "capacity", label: "容量", width: 70 },
  { prop: "size", label: "尺寸", width: 70 },
  { prop: "product_weight", label: "产品重量", width: 70 },
  { prop: "power", label: "功率", width: 70 },
  { prop: "other", label: "其他", width: 70 },
];

export const listingGroupRanks = {
  "商品基础": 0,
  "产品属性": 1,
  "流程开关": 2,
  "样本数据": 3,
  "其他信息": 4,
  "运行反馈": 5,
};

export function listingColumnGroup(column) {
  const key = String(column.key || "");
  if (key.startsWith("attribute:")) return "产品属性";
  if (key.startsWith("sample_")) return "样本数据";
  if (["result_selection", "result_preview", "confirmed"].includes(key)) {
    return "运行反馈";
  }
  if (["decision", "prompt_preview", "generation_status"].includes(key)) {
    return "其他信息";
  }
  if (key === "ai_listing") return "流程开关";
  return "商品基础";
}

export const listingColumnOptions = [
  { key: "id", label: "ID" },
  { key: "date_time", label: "导入日期" },
  { key: "msku", label: "MSKU" },
  { key: "owner_name", label: "归属人" },
  { key: "department", label: "部门" },
  { key: "group_name", label: "组名" },
  { key: "store", label: "店铺" },
  { key: "country", label: "国家" },
  { key: "product_type", label: "新/老品" },
  { key: "chinese_keyword", label: "中文核心关键词" },
  { key: "english_keyword", label: "英文核心关键词" },
  { key: "brand", label: "品牌" },
  ...productAttributeColumns.map((column) => ({
    key: `attribute:${column.prop}`,
    label: column.label,
  })),
  { key: "ai_listing", label: "生成开关" },
  { key: "sample_status", label: "样本抓取" },
  { key: "sample_preview", label: "样本预览" },
  { key: "sample_source", label: "样本来源调整" },
  { key: "decision", label: "判断说明" },
  { key: "prompt_preview", label: "Prompt预览" },
  { key: "generation_status", label: "AI生成结果" },
  { key: "result_selection", label: "结果选择" },
  { key: "result_preview", label: "结果预览" },
  { key: "confirmed", label: "确认结果" },
].map((column) => {
  const group = listingColumnGroup(column);
  return {
    ...column,
    groups: [group],
    groupRanks: { [group]: listingGroupRanks[group] },
  };
});

export const listingExportPresets = [
  {
    id: "listing-result-confirm",
    name: "listing结果确认",
    keys: [
      "msku",
      "owner_name",
      "store",
      "result_selection",
      "result_preview",
    ],
  },
];

export const listingColumnWidthDefaults = {
  id: 45,
  date_time: 85,
  msku: 150,
  owner_name: 70,
  department: 80,
  group_name: 70,
  store: 90,
  country: 70,
  product_type: 70,
  chinese_keyword: 120,
  english_keyword: 120,
  brand: 70,
  ...Object.fromEntries(
    productAttributeColumns.map((column) => [
      `attribute:${column.prop}`,
      column.width,
    ]),
  ),
  ai_listing: 90,
  sample_status: 90,
  sample_preview: 200,
  sample_source: 120,
  decision: 260,
  prompt_preview: 100,
  generation_status: 90,
  result_selection: 90,
  result_preview: 200,
  confirmed: 90,
};
