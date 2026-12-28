import { RPA_PRODUCT_EDIT_FIELD_META } from "./rpa-product-edit";
import { RPA_SUMMARY_TASKS, RPA_TASKS } from "./rpa-summary";

export const adSummaryTasks = RPA_SUMMARY_TASKS.filter(
  (task) => task.kind === "adOpen",
);
export const adColumnTasks = RPA_TASKS.filter(
  (task) => task.kind === "adOpen",
);
export const videoSummaryTasks = RPA_SUMMARY_TASKS.filter(
  (task) => task.kind === "uploadVideo",
);
export const coreSummaryTasks = RPA_SUMMARY_TASKS.filter(
  (task) =>
    task.kind !== "adOpen" && task.kind !== "uploadVideo",
);

export function summaryTaskLabel(task) {
  if (task.key === "spManualAsin") {
    return "SP-手动-捡-asin品类";
  }
  return task.label;
}

export function summarySwitchColumnLabel(task) {
  if (task.key === "sbVideo") {
    return "SB-视频（暂不允许填写）";
  }
  return `${summaryTaskLabel(task)}-开关`;
}

export function summaryAdTaskLabel(task) {
  return task.key === "sbVideo" ? "SB-视频" : summaryTaskLabel(task);
}

export const summaryBaseColumns = [
  { key: "id", label: "ID", group: "基础数据" },
  { key: "import_date", label: "导入日期", group: "基础数据" },
  { key: "msku", label: "MSKU", group: "基础数据" },
  { key: "owner_name", label: "归属人", group: "基础数据" },
  { key: "department", label: "部门", group: "基础数据" },
  { key: "group_name", label: "组名", group: "基础数据" },
  { key: "store", label: "店铺", group: "基础数据" },
  { key: "country", label: "国家", group: "基础数据" },
  { key: "product_type", label: "新/老品", group: "基础数据" },
];

export const summaryDataColumns = [
  {
    key: "chinese_keyword",
    prop: "chinese_keyword",
    label: "中文核心关键词",
    group: "基础数据",
  },
  {
    key: "english_keyword",
    prop: "english_keyword",
    label: "英文核心关键词",
    group: "基础数据",
  },
  { key: "brand", prop: "brand", label: "品牌", group: "基础数据" },
  {
    key: "category_node",
    prop: "category_node",
    label: "类目节点",
    group: "上传数据",
  },
  { key: "price", prop: "price", label: "售价", group: "上传数据" },
  {
    key: "length_cm",
    prop: "length_cm",
    label: "长(cm)",
    group: "上传数据",
  },
  {
    key: "width_cm",
    prop: "width_cm",
    label: "宽(cm)",
    group: "上传数据",
  },
  {
    key: "height_cm",
    prop: "height_cm",
    label: "高(cm)",
    group: "上传数据",
  },
  { key: "weight_g", prop: "weight_g", label: "重量(g)", group: "上传数据" },
  {
    key: "quantity",
    prop: "quantity",
    label: "数量",
    group: "产品属性",
  },
  { key: "color", prop: "color", label: "颜色", group: "产品属性" },
  { key: "capacity", prop: "capacity", label: "容量", group: "产品属性" },
  { key: "size", prop: "size", label: "尺寸", group: "产品属性" },
  {
    key: "product_weight",
    prop: "product_weight",
    label: "产品重量",
    group: "产品属性",
  },
  { key: "power", prop: "power", label: "功率", group: "产品属性" },
  { key: "other", prop: "other", label: "其他", group: "产品属性" },
];

export const rpaSummaryColumnOptions = [
  ...summaryBaseColumns,
  ...summaryDataColumns,
  { key: "listing_title", label: "Listing标题", group: "Listing数据" },
  ...Array.from({ length: 5 }, (_, index) => ({
    key: `listing_point:${index + 1}`,
    label: `Listing五点${index + 1}`,
    group: "Listing数据",
  })),
  { key: "listing_keywords", label: "Listing ST词", group: "Listing数据" },
  ...Array.from({ length: 9 }, (_, index) => ({
    key: `image:${index + 1}`,
    label: `图片${index + 1}`,
    group: "图片链接",
  })),
  ...coreSummaryTasks.map((task) => ({
    key: `switch:${task.key}`,
    label: summarySwitchColumnLabel(task),
    group: "流程开关",
  })),
  {
    key: "ad_switch",
    label: "广告总开关",
    group: "流程开关",
  },
  ...adColumnTasks.map((task) => ({
    key: `switch:${task.key}`,
    label: summarySwitchColumnLabel(task),
    group: "流程开关",
  })),
  ...videoSummaryTasks.map((task) => ({
    key: `switch:${task.key}`,
    label: summarySwitchColumnLabel(task),
    group: "流程开关",
  })),
  { key: "overall_feedback", label: "综合反馈", group: "运行反馈" },
  ...coreSummaryTasks.map((task) => ({
    key: `feedback:${task.key}`,
    label: `${task.label}-反馈`,
    group: "运行反馈",
  })),
  { key: "ad_feedback", label: "广告反馈", group: "运行反馈" },
  ...videoSummaryTasks.map((task) => ({
    key: `feedback:${task.key}`,
    label: `${task.label}-反馈`,
    group: "运行反馈",
  })),
  { key: "restock_asin", label: "ASIN", group: "发补货测试数据" },
  { key: "restock_fnsku", label: "FNSKU", group: "发补货测试数据" },
  { key: "restock_storage", label: "仓储类型", group: "发补货测试数据" },
  { key: "actions", label: "操作", group: "操作" },
];

export const rpaSummaryDialogColumns = rpaSummaryColumnOptions.filter(
  (column) => column.key !== "ad_switch",
);

export function buildFullDataColumn(option) {
  if (!option?.key) return null;
  if (option.key === "actions") return null;
  if (option.key === "id") {
    return { ...option, readonly: true, readonlySource: "id" };
  }
  if (option.key === "import_date") {
    return { ...option, readonly: true, readonlySource: "importDate" };
  }
  const baseColumn = summaryBaseColumns.find(
    (column) => column.key === option.key,
  );
  if (baseColumn) {
    return {
      ...RPA_PRODUCT_EDIT_FIELD_META[baseColumn.key],
      ...option,
      field: baseColumn.key,
    };
  }
  const dataColumn = summaryDataColumns.find(
    (column) => column.key === option.key,
  );
  if (dataColumn) {
    return {
      ...RPA_PRODUCT_EDIT_FIELD_META[dataColumn.prop],
      ...option,
      field: dataColumn.prop,
    };
  }
  if (option.key === "listing_title") {
    return {
      ...RPA_PRODUCT_EDIT_FIELD_META.manual_listing_title,
      ...option,
      field: "manual_listing_title",
    };
  }
  if (option.key.startsWith("listing_point:")) {
    const index = Number(option.key.split(":")[1]);
    const field = `manual_listing_point_${index}`;
    return {
      ...RPA_PRODUCT_EDIT_FIELD_META[field],
      ...option,
      field,
    };
  }
  if (option.key === "listing_keywords") {
    return {
      ...RPA_PRODUCT_EDIT_FIELD_META.manual_listing_keywords,
      ...option,
      field: "manual_listing_keywords",
    };
  }
  if (option.key.startsWith("image:")) {
    const index = Number(option.key.split(":")[1]);
    const field = `image_link_${index}`;
    return {
      ...RPA_PRODUCT_EDIT_FIELD_META[field],
      ...option,
      field,
    };
  }
  if (option.key.startsWith("switch:")) {
    const taskKey = option.key.split(":")[1];
    const task = RPA_SUMMARY_TASKS.find((item) => item.key === taskKey);
    if (taskKey === "sbVideo") {
      return {
        ...option,
        readonly: true,
        literalValue: "暂不允许填写",
      };
    }
    return task
      ? {
          ...RPA_PRODUCT_EDIT_FIELD_META[task.switchField],
          ...option,
          field: task.switchField,
        }
      : null;
  }
  if (option.key.startsWith("feedback:")) {
    const taskKey = option.key.split(":")[1];
    return {
      ...option,
      readonly: true,
      readonlySource: `feedback:${taskKey}`,
    };
  }
  if (option.key === "overall_feedback") {
    return { ...option, readonly: true, readonlySource: "overallFeedback" };
  }
  if (option.key === "ad_feedback") {
    return { ...option, readonly: true, readonlySource: "adOverallFeedback" };
  }
  if (option.key === "restock_asin") {
    return {
      ...RPA_PRODUCT_EDIT_FIELD_META.restock_test_asin,
      ...option,
      field: "restock_test_asin",
    };
  }
  if (option.key === "restock_fnsku") {
    return {
      ...RPA_PRODUCT_EDIT_FIELD_META.restock_test_fnsku,
      ...option,
      field: "restock_test_fnsku",
    };
  }
  if (option.key === "restock_storage") {
    return {
      ...RPA_PRODUCT_EDIT_FIELD_META.restock_test_storage_type,
      ...option,
      field: "restock_test_storage_type",
    };
  }
  return null;
}

export const listingPointsEditorField = "__listing_points_editor";
export const imageLinksEditorField = "__image_links_editor";
export const samplePointsEditorField = "__sample_points_editor";
export const listingPointFieldNames = Array.from(
  { length: 5 },
  (_, index) => `manual_listing_point_${index + 1}`,
);
export const imageLinkFieldNames = Array.from(
  { length: 9 },
  (_, index) => `image_link_${index + 1}`,
);
export const samplePointFieldNames = Array.from(
  { length: 5 },
  (_, index) => `sample_point_${index + 1}`,
);
export const MANUAL_LISTING_FIELD_NAMES = new Set([
  "manual_listing_title",
  ...listingPointFieldNames,
  "manual_listing_keywords",
]);
export const listingPointsEditorColumn = {
  key: "listing_points_editor",
  label: "Listing五点",
  group: "Listing数据",
  field: listingPointsEditorField,
  stateField: "manual_listing_point_1",
  multiline: true,
  rows: 5,
  wide: true,
  placeholder: "每行填写一条五点，共5行",
  errorFields: listingPointFieldNames,
};
export const imageLinksEditorColumn = {
  key: "image_links_editor",
  label: "图片链接",
  group: "图片链接",
  field: imageLinksEditorField,
  stateField: "image_link_1",
  multiline: true,
  rows: 9,
  wide: true,
  placeholder: "每行填写一个图片链接，共9行",
  errorFields: imageLinkFieldNames,
};
export const samplePointsEditorColumn = {
  key: "sample_points_editor",
  label: "样本五点",
  group: "样本数据",
  field: samplePointsEditorField,
  stateField: "sample_point_1",
  multiline: true,
  rows: 5,
  wide: true,
  placeholder: "每行填写一条样本五点，共5行",
  errorFields: samplePointFieldNames,
};

export const rpaFullDataColumns = rpaSummaryDialogColumns.flatMap((option) => {
  if (option.key.startsWith("listing_point:")) {
    return option.key === "listing_point:1"
      ? [listingPointsEditorColumn]
      : [];
  }
  if (option.key.startsWith("image:")) {
    return option.key === "image:1" ? [imageLinksEditorColumn] : [];
  }
  const column = buildFullDataColumn(option);
  return column ? [column] : [];
});

function productEditColumn(field, group) {
  return {
    ...RPA_PRODUCT_EDIT_FIELD_META[field],
    key: `edit:${field}`,
    field,
    group,
  };
}

function summaryColumn(key, group, label = "") {
  const column = rpaFullDataColumns.find((item) => item.key === key);
  if (!column) return null;
  return {
    ...column,
    group,
    ...(label ? { label } : {}),
  };
}

function columnsForGroup(group, fields) {
  return fields.map((field) => productEditColumn(field, group));
}

function businessResultColumn(kind, label) {
  return {
    key: `business:${kind}:result`,
    label,
    group: "业务执行与重试",
    type: "business-result",
    resultKind: kind,
    requirementKind: "rpa-uploaded",
  };
}

function businessRetryColumn(
  key,
  label,
  actionKey,
  actionLabel,
  actionHint,
) {
  return {
    key: `business:${key}:retry`,
    label,
    group: "业务执行与重试",
    type: "action",
    actionKey,
    actionLabel,
    actionHint,
  };
}

const businessEditColumns = [
  businessResultColumn("uploadStore", "上传店铺结果"),
  businessRetryColumn(
    "uploadStore",
    "上传店铺重试",
    "rpa-upload-store",
    "重新上传",
    "立即清空当前上传结果，等待 RPA 重新上传",
  ),
  {
    key: "business:upload_file_name",
    label: "上传文件名",
    group: "业务执行与重试",
    readonly: true,
    readonlySource: "upload_file_name",
    requirementKind: "rpa-uploaded",
  },
  businessResultColumn("restockTest", "发补货测试结果"),
  businessRetryColumn(
    "restockTest",
    "发补货测试重试",
    "rpa-restock",
    "重新测试",
    "立即清空当前发补货测试结果，等待 RPA 重新测试",
  ),
  {
    key: "business:restock_link_status",
    label: "链接状态",
    group: "业务执行与重试",
    type: "link-status",
    requirementKind: "rpa-uploaded",
  },
  {
    ...productEditColumn("restock_test_asin", "业务执行与重试"),
    key: "business:restock_test_asin",
    label: "ASIN",
    hint: "对应导入模板 BQ 列；开启广告前必须填写",
  },
  {
    ...productEditColumn(
      "restock_test_fnsku",
      "业务执行与重试",
    ),
    key: "business:restock_test_fnsku",
  },
  {
    ...productEditColumn(
      "restock_test_storage_type",
      "业务执行与重试",
    ),
    key: "business:restock_test_storage_type",
  },
  businessResultColumn("adOpen", "开广告结果"),
  businessRetryColumn(
    "adOpen",
    "开广告重试",
    "ad-open",
    "重新创建",
    "立即清空全部广告创建结果，等待 RPA 重新创建",
  ),
  {
    ...businessResultColumn("uploadVideo", "上传视频结果"),
    rowStart: true,
  },
  businessRetryColumn(
    "uploadVideo",
    "上传视频重试",
    "rpa-upload-video",
    "重新上传",
    "立即清空当前上传视频结果，等待 RPA 重新上传",
  ),
];

export const rpaUnifiedBaseColumns = [
  ...columnsForGroup("商品基础必填数据", [
    "msku",
    "owner_name",
    "department",
    "group_name",
    "store",
    "country",
    "product_type",
  ]),
  ...columnsForGroup("流程开关", [
    "ai_listing",
    "upload_store",
    "restock_test",
    "sp_auto_pick",
    "sp_manual_asin",
    "sp_manual_keyword",
    "sd_asin",
    "sd_audience",
    "upload_video",
    "sb_video",
  ]),
  ...columnsForGroup("商品基础选填数据", [
    "chinese_keyword",
    "english_keyword",
    "brand",
  ]),
  ...columnsForGroup("上架数据", [
    "category_node",
    "price",
    "length_cm",
    "width_cm",
    "height_cm",
    "weight_g",
  ]),
  ...columnsForGroup("产品属性", [
    "quantity",
    "color",
    "capacity",
    "size",
    "product_weight",
    "power",
    "other",
  ]),
  ...columnsForGroup("样本与采集", ["sample_source"]),
  ...columnsForGroup(
    "样本与采集",
    Array.from(
      { length: 7 },
      (_, index) => `sample_asin_${index + 1}`,
    ),
  ),
  ...columnsForGroup("样本与采集", ["sample_brand", "sample_title"]),
  { ...samplePointsEditorColumn, group: "样本与采集" },
  productEditColumn("manual_listing_title", "Listing 文案"),
  { ...listingPointsEditorColumn, group: "Listing 文案" },
  productEditColumn(
    "manual_listing_keywords",
    "Listing 文案",
  ),
  ...columnsForGroup("图片链接数据", [
    "original_asin",
    "original_country",
  ]),
  { ...imageLinksEditorColumn, group: "图片链接数据" },
  summaryColumn("overall_feedback", "总表反馈结果"),
  summaryColumn("feedback:aiListing", "总表反馈结果"),
  summaryColumn("feedback:uploadStore", "总表反馈结果"),
  summaryColumn("feedback:restockTest", "总表反馈结果"),
  summaryColumn("ad_feedback", "总表反馈结果"),
  summaryColumn("feedback:uploadVideo", "总表反馈结果"),
  ...businessEditColumns,
].filter(Boolean);

export const defaultSummaryColumnOrder = [
  ...summaryBaseColumns.map((column) => column.key),
  ...summaryDataColumns.map((column) => column.key),
  "listing_title",
  ...Array.from({ length: 5 }, (_, index) => `listing_point:${index + 1}`),
  "listing_keywords",
  ...Array.from({ length: 9 }, (_, index) => `image:${index + 1}`),
  ...coreSummaryTasks.map((task) => `switch:${task.key}`),
  "ad_switch",
  ...adColumnTasks.map((task) => `switch:${task.key}`),
  ...videoSummaryTasks.map((task) => `switch:${task.key}`),
  "overall_feedback",
  ...coreSummaryTasks.map((task) => `feedback:${task.key}`),
  "ad_feedback",
  ...videoSummaryTasks.map((task) => `feedback:${task.key}`),
  "restock_asin",
  "restock_fnsku",
  "restock_storage",
  "actions",
];

export const summaryColumnWidthDefaults = {
  id: 45,
  import_date: 85,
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
  category_node: 100,
  price: 70,
  length_cm: 70,
  width_cm: 70,
  height_cm: 70,
  weight_g: 70,
  quantity: 70,
  color: 70,
  capacity: 70,
  size: 70,
  product_weight: 70,
  power: 70,
  other: 70,
  listing_title: 140,
  listing_keywords: 140,
  overall_feedback: 120,
  ad_switch: 120,
  ad_feedback: 120,
  restock_asin: 100,
  restock_fnsku: 100,
  restock_storage: 100,
  actions: 90,
  ...Object.fromEntries(
    [
      ...coreSummaryTasks,
      ...adColumnTasks,
      ...videoSummaryTasks,
    ].flatMap((task) => [
      [`switch:${task.key}`, 120],
      [`feedback:${task.key}`, 120],
    ]),
  ),
  ...Object.fromEntries(
    Array.from({ length: 5 }, (_, index) => [
      `listing_point:${index + 1}`,
      140,
    ]),
  ),
  ...Object.fromEntries(
    Array.from({ length: 9 }, (_, index) => [
      `image:${index + 1}`,
      140,
    ]),
  ),
};

export function keepGroupedAdColumnAfterCoreSwitches(keys = []) {
  const normalized = keys.filter((key) => key !== "ad_switch");
  const coreSwitchKeys = new Set(
    coreSummaryTasks.map((task) => `switch:${task.key}`),
  );
  const insertAfter = normalized.reduce(
    (lastIndex, key, index) =>
      coreSwitchKeys.has(key) ? index : lastIndex,
    -1,
  );
  normalized.splice(insertAfter + 1, 0, "ad_switch");
  return normalized;
}
