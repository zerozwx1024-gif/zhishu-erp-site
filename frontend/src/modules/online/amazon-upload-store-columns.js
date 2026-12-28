export const uploadStoreGroupRanks = {
  "基础数据": 0,
  "上传数据": 1,
  "Listing数据": 2,
  "图片链接": 3,
  "流程开关": 4,
  "运行反馈": 5,
};

export const uploadStoreBaseKeys = new Set([
  "id",
  "date_time",
  "msku",
  "owner_name",
  "department",
  "group_name",
  "store",
  "country",
  "product_type",
  "brand",
]);

export const uploadStoreUploadKeys = new Set([
  "currency",
  "category_node",
  "price",
  "length_cm",
  "width_cm",
  "height_cm",
  "weight_g",
]);

export const uploadStoreListingKeys = new Set([
  "title",
  "detail",
  "st_words",
]);

export function uploadStoreColumnGroup(column) {
  const key = String(column.key || "");
  if (uploadStoreBaseKeys.has(key)) return "基础数据";
  if (uploadStoreUploadKeys.has(key)) return "上传数据";
  if (uploadStoreListingKeys.has(key) || key.startsWith("bullet:")) {
    return "Listing数据";
  }
  if (key.startsWith("image:")) return "图片链接";
  if (key === "upload_switch") return "流程开关";
  return "运行反馈";
}

export const uploadStoreColumnOptions = [
  { key: "id", label: "ID" },
  { key: "date_time", label: "导入日期" },
  { key: "msku", label: "MSKU" },
  { key: "owner_name", label: "归属人" },
  { key: "department", label: "部门" },
  { key: "group_name", label: "组名" },
  { key: "store", label: "店铺" },
  { key: "country", label: "国家" },
  { key: "currency", label: "货币" },
  { key: "brand", label: "品牌" },
  { key: "title", label: "标题" },
  ...Array.from({ length: 5 }, (_, index) => ({
    key: `bullet:${index + 1}`,
    label: `五点${index + 1}`,
  })),
  { key: "detail", label: "详情页" },
  { key: "st_words", label: "ST词" },
  { key: "category_node", label: "类目节点" },
  { key: "price", label: "售价" },
  { key: "length_cm", label: "长(cm)" },
  { key: "width_cm", label: "宽(cm)" },
  { key: "height_cm", label: "高(cm)" },
  { key: "weight_g", label: "重量(g)" },
  ...Array.from({ length: 9 }, (_, index) => ({
    key: `image:${index + 1}`,
    label: `图片链接${index + 1}`,
  })),
  { key: "product_type", label: "新/老品" },
  { key: "upload_switch", label: "上传开关" },
  { key: "data_adjust", label: "数据调整" },
  { key: "image_scrape", label: "图片抓取" },
  { key: "image_error", label: "图片抓取失败原因" },
  { key: "upload_condition", label: "上传条件" },
  { key: "upload_file", label: "上传文件名" },
  { key: "upload_result", label: "上传结果" },
  { key: "failure_reason", label: "失败原因" },
  { key: "reupload", label: "重试" },
].map((column) => {
  const group = uploadStoreColumnGroup(column);
  return {
    ...column,
    groups: [group],
    groupRanks: { [group]: uploadStoreGroupRanks[group] },
  };
});

export const uploadStoreDialogColumnOptions = [
  "id",
  "date_time",
  "msku",
  "owner_name",
  "department",
  "group_name",
  "store",
  "country",
  "product_type",
  "brand",
  "currency",
  "category_node",
  "price",
  "length_cm",
  "width_cm",
  "height_cm",
  "weight_g",
  "title",
  ...Array.from({ length: 5 }, (_, index) => `bullet:${index + 1}`),
  "detail",
  "st_words",
  ...Array.from({ length: 9 }, (_, index) => `image:${index + 1}`),
  "upload_switch",
  "data_adjust",
  "image_scrape",
  "image_error",
  "upload_condition",
  "upload_file",
  "upload_result",
  "failure_reason",
  "reupload",
]
  .map((key) =>
    uploadStoreColumnOptions.find((column) => column.key === key),
  )
  .filter(Boolean)
  .map((column) => {
    if (column.key === "title") {
      return { ...column, label: "Listing标题" };
    }
    if (column.key.startsWith("bullet:")) {
      return {
        ...column,
        label: `Listing五点${column.key.split(":")[1]}`,
      };
    }
    if (column.key === "st_words") {
      return { ...column, label: "Listing ST词" };
    }
    if (column.key.startsWith("image:")) {
      return {
        ...column,
        label: `图片${column.key.split(":")[1]}`,
      };
    }
    return column;
  });

export const uploadStoreColumnWidthDefaults = {
  id: 45,
  date_time: 85,
  msku: 150,
  owner_name: 70,
  department: 80,
  group_name: 70,
  store: 90,
  country: 70,
  currency: 70,
  brand: 70,
  title: 140,
  detail: 140,
  st_words: 140,
  category_node: 100,
  price: 70,
  length_cm: 70,
  width_cm: 70,
  height_cm: 70,
  weight_g: 70,
  ...Object.fromEntries(
    Array.from({ length: 5 }, (_, index) => [
      `bullet:${index + 1}`,
      140,
    ]),
  ),
  ...Object.fromEntries(
    Array.from({ length: 9 }, (_, index) => [
      `image:${index + 1}`,
      140,
    ]),
  ),
  product_type: 70,
  upload_switch: 90,
  data_adjust: 90,
  image_scrape: 90,
  image_error: 200,
  upload_condition: 320,
  upload_file: 240,
  upload_result: 180,
  failure_reason: 200,
  reupload: 90,
};
