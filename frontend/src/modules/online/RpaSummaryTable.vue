<script setup>
import { ElMessage, ElMessageBox } from "element-plus";
import {
  ArrowDown,
  CircleCheckFilled,
  CircleCloseFilled,
  Clock,
  WarningFilled,
} from "@element-plus/icons-vue";
import {
  computed,
  nextTick,
  onActivated,
  onBeforeUnmount,
  onDeactivated,
  onMounted,
  reactive,
  ref,
  watch,
} from "vue";

import { useAuthStore } from "@/modules/auth/auth.store";
import AmazonListingFilterBar from "./AmazonListingFilterBar.vue";
import OnlineFilterOptionsNotice from "./OnlineFilterOptionsNotice.vue";
import OnlineTableTools from "./OnlineTableTools.vue";
import RpaProductFullDataForm from "./RpaProductFullDataForm.vue";
import { useOnlineColumnControls } from "./online-column-controls";
import {
  productBaseFilterState,
  productFilterConfig,
} from "./filter-config";
import { buildFacetedFilterOptions } from "./filter-facets";
import {
  refreshTableColumnLayouts,
  syncTableScrollPositions,
} from "@/shared/ui/tableLayout";
import {
  updateAmazonProductAdOpenSwitch,
  updateAmazonProductAiListing,
  updateAmazonProductRestockTest,
  deleteAmazonProductSummary,
  fetchAllAmazonProductPages,
  fetchAmazonImportDropdownOptions,
  fetchAmazonProductFilterOptions,
  resetAmazonProductAdOpenFeedback,
  resetAmazonProductRestockTest,
  resetAmazonProductUpload,
  resetAmazonProductUploadVideo,
  updateAmazonProductSummary,
  updateAmazonProductUploadStore,
  updateAmazonProductUploadVideoSwitch,
} from "./online.api";
import { validateRpaSwitchChange } from "./online-switch-guard";
import { formatDateOnly } from "./online.date";
import { ONLINE_ACTIONS } from "./online.permissions";
import {
  RPA_PRODUCT_EDIT_FIELD_META,
  applyImageLinksEditorText,
  applyListingPointsEditorText,
  applySamplePointsEditorText,
  applyOwnerRelation,
  applyStoreRelation,
  buildProductEditOptions,
  buildProductEditPayload,
  createProductEditForm,
  imageLinksEditorText,
  listingPointsEditorText,
  productEditFieldOrigin,
  productEditFieldHint,
  productEditFieldState,
  productEditRequirementKind,
  productEditRelationWarnings,
  samplePointsEditorText,
  uploadVideoAutoValue,
  validateProductEditForm,
} from "./rpa-product-edit";
import {
  RPA_EDIT_SECTIONS,
  rpaEditSectionKey,
} from "./rpa-product-edit-layout";
import {
  RPA_SUMMARY_TASKS,
  RPA_TASKS,
  rpaSummaryFeedbackClass,
  rpaSummaryFeedbackLabel,
  rpaSummaryImages,
  rpaSummaryListing,
  rpaSummaryOverallFeedback,
  rpaTaskFeedback,
  rpaTaskSwitch,
} from "./rpa-summary";
import {
  applyTableColumnOrder,
  readOnlineTableColumnPreferences,
  useOnlineTableColumns,
} from "./online-table-columns";

const props = defineProps({
  products: {
    type: Array,
    default: () => [],
  },
  totalRows: {
    type: Number,
    default: 0,
  },
});
const adSummaryTasks = RPA_SUMMARY_TASKS.filter(
  (task) => task.kind === "adOpen",
);
const adColumnTasks = RPA_TASKS.filter(
  (task) => task.kind === "adOpen",
);
const videoSummaryTasks = RPA_SUMMARY_TASKS.filter(
  (task) => task.kind === "uploadVideo",
);
const coreSummaryTasks = RPA_SUMMARY_TASKS.filter(
  (task) =>
    task.kind !== "adOpen" && task.kind !== "uploadVideo",
);

function summaryTaskLabel(task) {
  if (task.key === "spManualAsin") {
    return "SP-手动-捡-asin品类";
  }
  return task.label;
}

function summarySwitchColumnLabel(task) {
  if (task.key === "sbVideo") {
    return "SB-视频（暂不允许填写）";
  }
  return `${summaryTaskLabel(task)}-开关`;
}

function summaryAdTaskLabel(task) {
  return task.key === "sbVideo" ? "SB-视频" : summaryTaskLabel(task);
}

const summaryBaseColumns = [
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

const summaryDataColumns = [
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

const rpaSummaryColumnOptions = [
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

const rpaSummaryDialogColumns = rpaSummaryColumnOptions.filter(
  (column) => column.key !== "ad_switch",
);

function buildFullDataColumn(option) {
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
    if (taskKey === "sb_video") {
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

const listingPointsEditorField = "__listing_points_editor";
const imageLinksEditorField = "__image_links_editor";
const samplePointsEditorField = "__sample_points_editor";
const listingPointFieldNames = Array.from(
  { length: 5 },
  (_, index) => `manual_listing_point_${index + 1}`,
);
const imageLinkFieldNames = Array.from(
  { length: 9 },
  (_, index) => `image_link_${index + 1}`,
);
const samplePointFieldNames = Array.from(
  { length: 5 },
  (_, index) => `sample_point_${index + 1}`,
);
const MANUAL_LISTING_FIELD_NAMES = new Set([
  "manual_listing_title",
  ...listingPointFieldNames,
  "manual_listing_keywords",
]);
const listingPointsEditorColumn = {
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
const imageLinksEditorColumn = {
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
const samplePointsEditorColumn = {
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

const rpaFullDataColumns = rpaSummaryDialogColumns.flatMap((option) => {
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

const rpaUnifiedBaseColumns = [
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

const defaultSummaryColumnOrder = [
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

const summaryColumnWidthDefaults = {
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

const {
  hiddenKeys: summaryHiddenColumns,
  exportHiddenKeys: summaryExportHiddenColumns,
  pinnedKeys: summaryPinnedColumns,
  rightPinnedKeys: summaryRightPinnedColumns,
  columnOrder: summaryColumnOrder,
  columnWidths: summaryColumnWidths,
  defaultPinnedKeys: summaryDefaultPinnedColumns,
  defaultRightPinnedKeys: summaryDefaultRightPinnedColumns,
  defaultColumnOrder: summaryDefaultColumnOrder,
  isVisible: isSummaryColumnVisible,
  fixedPosition: isSummaryColumnFixed,
  setColumnOrder: setSummaryColumnOrder,
} = useOnlineTableColumns("rpa-summary-compact-v6", rpaSummaryColumnOptions, {
  defaultPinnedKeys: ["id", "import_date", "msku", "owner_name"],
  defaultRightPinnedKeys: ["actions"],
  defaultColumnOrder: defaultSummaryColumnOrder,
  defaultColumnWidths: summaryColumnWidthDefaults,
});

const storedSummaryPreferences =
  readOnlineTableColumnPreferences("rpa-summary-compact-v6");
if (
  Array.isArray(storedSummaryPreferences.columnOrder) &&
  !storedSummaryPreferences.columnOrder.includes("product_type")
) {
  const migratedOrder = summaryColumnOrder.value.filter(
    (key) => key !== "product_type",
  );
  const countryIndex = migratedOrder.indexOf("country");
  migratedOrder.splice(
    countryIndex >= 0 ? countryIndex + 1 : migratedOrder.length,
    0,
    "product_type",
  );
  setSummaryColumnOrder(migratedOrder);
}

function keepGroupedAdColumnAfterCoreSwitches(keys = []) {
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

watch(
  summaryColumnOrder,
  (keys) => {
    const nextKeys = keepGroupedAdColumnAfterCoreSwitches(keys);
    if (JSON.stringify(nextKeys) !== JSON.stringify(keys)) {
      summaryColumnOrder.value = nextKeys;
    }
  },
  { deep: true },
);

const visibleSummaryDataColumns = computed(() =>
  summaryDataColumns.filter((column) =>
    isSummaryColumnVisible(column.key),
  ),
);

const visibleSummaryListingPointIndexes = computed(() =>
  Array.from({ length: 5 }, (_, index) => index + 1).filter((index) =>
    isSummaryColumnVisible(`listing_point:${index}`),
  ),
);

const visibleSummaryImageIndexes = computed(() =>
  Array.from({ length: 9 }, (_, index) => index + 1).filter((index) =>
    isSummaryColumnVisible(`image:${index}`),
  ),
);

const visibleSummarySwitchTasks = computed(() =>
  coreSummaryTasks.filter((task) =>
    isSummaryColumnVisible(`switch:${task.key}`),
  ),
);

const adGroupedSwitchVisible = computed(() =>
  adColumnTasks.some((task) =>
    isSummaryColumnVisible(`switch:${task.key}`),
  ),
);

const visibleSummaryFeedbackTasks = computed(() =>
  coreSummaryTasks.filter((task) =>
    isSummaryColumnVisible(`feedback:${task.key}`),
  ),
);

const visibleSummaryVideoTasks = computed(() =>
  videoSummaryTasks.filter(
    (task) =>
      isSummaryColumnVisible(`switch:${task.key}`) ||
      isSummaryColumnVisible(`feedback:${task.key}`),
  ),
);

const adFeedbackVisible = computed(() =>
  isSummaryColumnVisible("ad_feedback"),
);

function summaryListingPoints(row) {
  const listing = rpaSummaryListing(row);
  const points = Array.isArray(listing.bullets)
    ? listing.bullets
    : Array.isArray(listing.points)
      ? listing.points
      : [];
  return Array.from({ length: 5 }, (_, index) => text(points[index]));
}

function summaryListingKeywords(row) {
  const listing = rpaSummaryListing(row);
  return Array.isArray(listing.keywords)
    ? listing.keywords.map(text).filter(Boolean).join("、")
    : text(listing.keywords);
}

function rpaSummaryExportValue(row, column) {
  if (column.key.startsWith("listing_point:")) {
    return summaryListingPoints(row)[
      Number(column.key.split(":")[1]) - 1
    ];
  }
  if (column.key.startsWith("image:")) {
    return imageLink(row, Number(column.key.split(":")[1]) - 1);
  }
  if (column.key === "switch:sb_video") {
    return "暂不允许填写";
  }
  if (column.key.startsWith("switch:")) {
    const task = RPA_SUMMARY_TASKS.find(
      (item) => `switch:${item.key}` === column.key,
    );
    return task ? taskSwitchValue(row, task) : "";
  }
  if (column.key.startsWith("feedback:")) {
    const task = RPA_SUMMARY_TASKS.find(
      (item) => `feedback:${item.key}` === column.key,
    );
    return task ? row.feedbackValues?.[task.key] || "" : "";
  }
  if (column.key === "ad_feedback") {
    return row.adOverallFeedback || "未开启";
  }
  return {
    import_date: formatDateOnly(row.date_time),
    listing_title: text(rpaSummaryListing(row).title),
    listing_keywords: summaryListingKeywords(row),
    restock_asin: row.restock_test_asin,
    restock_fnsku: row.restock_test_fnsku,
    restock_storage: row.restock_test_storage_type,
    overall_feedback: overallFeedbackLabel(row.overallFeedback || ""),
    actions: "编辑/删除",
  }[column.key] ?? row[column.key];
}

const emit = defineEmits(["refresh", "filterChange"]);
const filterConfig = productFilterConfig();
const searchOptions = [
  { label: "MSKU", value: "msku" },
  { label: "中文核心关键词", value: "chinese_keyword" },
  { label: "英文核心关键词", value: "english_keyword" },
  { label: "品牌", value: "brand" },
  { label: "ASIN", value: "asin" },
  { label: "FNSKU", value: "fnsku" },
];
const filterState = reactive(productBaseFilterState());
const searchType = ref("msku");
const searchText = ref("");
const batchSearchApplied = ref("");
const remoteFilterRows = ref(null);
const filterOptionsLoadFailed = ref(false);
const filterOptionsLoading = ref(false);
const importDropdownOptions = ref(null);
const filterOptionCache = reactive(
  Object.fromEntries(
    Object.keys(filterState).map((key) => [key, new Set()]),
  ),
);
const auth = useAuthStore();
const now = ref(Date.now());
const componentActive = ref(true);
const switchOverrides = reactive({});
const switchLoading = reactive({});
const editVisible = ref(false);
const editSaving = ref(false);
const editingRow = ref(null);
const editForm = reactive({});
const editResetLoading = reactive({});
const deletingId = ref(null);
let clockTimer = null;

const filterGetters = {
  importDate: (row) => formatDateOnly(row.date_time),
  ownerName: (row) => row.owner_name,
  department: (row) => row.department,
  groupName: (row) => row.group_name,
  store: (row) => row.store,
  country: (row) => row.country,
};

function filterLabel(value) {
  return String(value ?? "").trim();
}

const filterOptions = computed(() => {
  const remoteRows = remoteFilterRows.value;
  if (remoteRows === null) {
    return Object.fromEntries(
      Object.entries(filterOptionCache).map(([key, values]) => [
        key,
        Array.from(values)
          .filter(Boolean)
          .sort((left, right) =>
            String(left).localeCompare(String(right), "zh-CN", {
              numeric: true,
            }),
          ),
      ]),
    );
  }
  return buildFacetedFilterOptions(
    remoteRows,
    filterState,
    Object.keys(filterGetters),
    {
      searchType: searchType.value,
      searchText: searchText.value,
    },
  );
});

const filterSignature = computed(() =>
  JSON.stringify({
    ...filterState,
    searchType: searchType.value,
    searchText: searchText.value,
    batchSearchApplied: batchSearchApplied.value,
  }),
);

watch(
  () => props.products,
  (products) => {
    for (const row of products) {
      for (const [key, getter] of Object.entries(filterGetters)) {
        const value = filterLabel(getter(row));
        if (value) filterOptionCache[key].add(value);
      }
    }
  },
  { immediate: true },
);

function buildFilterQuery() {
  return {
    ...columnFilterQuery.value,
    import_date: filterState.importDate || undefined,
    owner_name: filterState.ownerName || undefined,
    department: filterState.department || undefined,
    group_name: filterState.groupName || undefined,
    store: filterState.store || undefined,
    country: filterState.country || undefined,
    search_field: searchType.value,
    search: searchText.value.trim() || undefined,
    batch_search: batchSearchApplied.value.trim() || undefined,
  };
}

watch(filterSignature, () => {
  emit("filterChange", buildFilterQuery());
});

function resetFilters() {
  Object.assign(filterState, productBaseFilterState());
  clearColumnFilters();
  searchType.value = effectiveSearchOptions.value[0]?.value || "";
  searchText.value = "";
  batchSearchApplied.value = "";
}

function handleSearchInput(value) {
  if (value) batchSearchApplied.value = "";
}

onMounted(async () => {
  const [filterResult, dropdownResult] = await Promise.allSettled([
    fetchAmazonProductFilterOptions(),
    fetchAmazonImportDropdownOptions(),
  ]);
  remoteFilterRows.value =
    filterResult.status === "fulfilled" ? filterResult.value : null;
  filterOptionsLoadFailed.value = filterResult.status === "rejected";
  importDropdownOptions.value =
    dropdownResult.status === "fulfilled" ? dropdownResult.value : null;
});

async function loadFilterRows() {
  if (filterOptionsLoading.value) return;
  filterOptionsLoading.value = true;
  try {
    remoteFilterRows.value = await fetchAmazonProductFilterOptions();
    filterOptionsLoadFailed.value = false;
  } catch {
    remoteFilterRows.value = null;
    filterOptionsLoadFailed.value = true;
  } finally {
    filterOptionsLoading.value = false;
  }
}

function text(value) {
  return value === null || value === undefined
    ? ""
    : String(value).trim();
}

function switchKey(row, task) {
  return `${row.id}:${task.key}`;
}

function taskSwitchValue(row, task) {
  const key = switchKey(row, task);
  if (Object.prototype.hasOwnProperty.call(switchOverrides, key)) {
    return switchOverrides[key];
  }
  return rpaTaskSwitch(row, task);
}

function taskSwitchDisabled(task) {
  if (task.campaign?.disabled) return true;
  if (task.kind === "aiListing") {
    return !auth.hasPermission(ONLINE_ACTIONS.aiListingUpdate);
  }
  const permission =
    task.kind === "uploadStore"
      ? ONLINE_ACTIONS.uploadStoreUpdate
      : task.kind === "restockTest"
        ? ONLINE_ACTIONS.restockTestUpdate
        : task.kind === "uploadVideo"
          ? ONLINE_ACTIONS.uploadVideoUpdate
          : ONLINE_ACTIONS.adOpenUpdate;
  return !auth.hasPermission(permission);
}

function adEnabledCount(row) {
  return adColumnTasks.filter(
    (task) =>
      !task.campaign?.disabled &&
      taskSwitchValue(row, task) === "开",
  ).length;
}

function adSwitchSummary(row) {
  const enabledCount = adEnabledCount(row);
  return enabledCount
    ? `开 ${enabledCount}/${adColumnTasks.length}`
    : "关";
}

function adFeedbackLabel(row, task) {
  return (
    row.feedbackValues?.[task.key] ||
    (taskSwitchValue(row, task) === "开" ? "等待运行" : "未开启")
  );
}

function listingPoints(listing) {
  const points = Array.isArray(listing.bullets)
    ? listing.bullets
    : Array.isArray(listing.points)
      ? listing.points
      : [];
  return Array.from({ length: 5 }, (_, index) => text(points[index]));
}

function listingKeywords(listing) {
  const keywords = Array.isArray(listing.keywords)
    ? listing.keywords
    : text(listing.keywords).split(/\r?\n/);
  return keywords.map(text).filter(Boolean).join("、");
}

function imageLinks(row) {
  const images = rpaSummaryImages(row);
  return Array.from({ length: 9 }, (_, index) => text(images[index]));
}

async function beforeTaskSwitchChange(row, task) {
  if (taskSwitchDisabled(task)) return false;
  const effectiveRow = { ...row };
  RPA_SUMMARY_TASKS.forEach((item) => {
    effectiveRow[item.switchField] = taskSwitchValue(row, item);
  });
  const validation = validateRpaSwitchChange(effectiveRow, task);
  if (!validation.allowed) {
    ElMessage.warning(validation.message);
    return false;
  }
  return true;
}

async function changeTaskSwitch(row, task, enabled) {
  if (taskSwitchDisabled(task)) return;
  const key = switchKey(row, task);
  if (switchLoading[key]) return;

  const previous = taskSwitchValue(row, task);
  const next = enabled ? "开" : "关";
  if (previous === next) return;

  switchOverrides[key] = next;
  switchLoading[key] = true;
  try {
    if (task.kind === "aiListing") {
      await updateAmazonProductAiListing(row.id, next);
    } else if (task.kind === "uploadStore") {
      await updateAmazonProductUploadStore(row.id, next);
    } else if (task.kind === "restockTest") {
      await updateAmazonProductRestockTest(row.id, next);
    } else if (task.kind === "uploadVideo") {
      await updateAmazonProductUploadVideoSwitch(row.id, next);
    } else {
      await updateAmazonProductAdOpenSwitch(
        row.id,
        task.campaign.campaignType,
        next,
      );
    }
    ElMessage.success(`${task.label}已${next === "开" ? "开启" : "关闭"}`);
    emit("refresh");
  } catch (error) {
    switchOverrides[key] = previous;
    ElMessage.error(
      error?.response?.data?.detail ||
        error?.message ||
        `修改${task.label}开关失败`,
    );
  } finally {
    delete switchLoading[key];
  }
}

function buildSummaryRow(row, nowValue = now.value) {
  const effectiveRow = { ...row };
  RPA_SUMMARY_TASKS.forEach((task) => {
    effectiveRow[task.switchField] = taskSwitchValue(row, task);
  });
  const feedbacks = Object.fromEntries(
    RPA_SUMMARY_TASKS.map((task) => [
      task.key,
      rpaTaskFeedback(effectiveRow, task, nowValue),
    ]),
  );
  const feedbackValues = Object.fromEntries(
    RPA_SUMMARY_TASKS.map((task) => [
      task.key,
      rpaSummaryFeedbackLabel(
        feedbacks[task.key],
        effectiveRow[task.switchField] === "开",
      ),
    ]),
  );
  const listing = rpaSummaryListing(row);
  const overallFeedback =
    rpaSummaryOverallFeedback(feedbackValues);
  const adFeedbackValues = Object.fromEntries(
    adSummaryTasks.map((task) => [
      task.key,
      feedbackValues[task.key],
    ]),
  );
  const enabledAdTasks = adSummaryTasks.filter(
    (task) => effectiveRow[task.switchField] === "开",
  );
  const adOverallFeedback = enabledAdTasks.length
    ? rpaSummaryOverallFeedback(adFeedbackValues, enabledAdTasks)
    : "未开启";
  return {
    ...row,
    importDate: formatDateOnly(row.date_time),
    listingTitle: text(listing.title),
    listingPoints: listingPoints(listing),
    listingKeywords: listingKeywords(listing),
    imageLinks: imageLinks(row),
    feedbacks,
    feedbackValues,
    overallFeedback,
    adOverallFeedback,
  };
}

const rows = computed(() =>
  props.products.map((row) => buildSummaryRow(row)),
);

const {
  columnControls,
  columnControlColumns,
  defaultColumnControls,
  effectiveFilterConfig,
  effectiveSearchOptions,
  columnFilterOptions,
  columnFilterQuery,
  clearColumnFilters,
  setColumnControls,
} = useOnlineColumnControls({
  tableKey: "rpa-summary",
  columns: rpaSummaryColumnOptions,
  columnOrder: summaryColumnOrder,
  filterConfig,
  searchOptions,
  rows,
  getValue: (row, key) =>
    rpaSummaryExportValue(row, { key }),
  knownFilterOptions: () => filterOptions.value,
  filterState,
  searchType,
  searchText,
  batchSearchApplied,
});

const tableRef = ref(null);
watch(
  [
    summaryColumnOrder,
    summaryHiddenColumns,
    summaryPinnedColumns,
    summaryRightPinnedColumns,
    summaryColumnWidths,
    rows,
  ],
  () => {
    void applyTableColumnOrder(
      tableRef,
      rpaSummaryColumnOptions,
      summaryColumnOrder.value,
      summaryColumnWidths.value,
    );
  },
  { deep: true, immediate: true, flush: "post" },
);

async function loadExportRows(onProgress) {
  const result = await fetchAllAmazonProductPages({
    filters: buildFilterQuery(),
    view: "rpa-summary",
    onProgress,
  });
  return {
    ...result,
    rows: result.rows.map((row) => buildSummaryRow(row)),
  };
}

const canManageRows = computed(() =>
  auth.hasPermission(ONLINE_ACTIONS.summaryUpdate),
);
const canDeleteRows = computed(() =>
  auth.hasPermission(ONLINE_ACTIONS.summaryDelete),
);

function uploadedValue(row, column) {
  return row[column.prop] ?? "-";
}

function listingPoint(row, index) {
  return row.listingPoints[index] || "-";
}

function imageLink(row, index) {
  return row.imageLinks[index] || "-";
}

function syncListingPointsEditorField() {
  editForm[listingPointsEditorField] =
    listingPointsEditorText(editForm);
}

function syncImageLinksEditorField() {
  editForm[imageLinksEditorField] =
    imageLinksEditorText(editForm);
}

function syncSamplePointsEditorField() {
  editForm[samplePointsEditorField] =
    samplePointsEditorText(editForm);
}

function openEditDialog(row) {
  if (!canManageRows.value) return;
  editingRow.value = row;
  Object.keys(editForm).forEach((key) => delete editForm[key]);
  Object.keys(editResetLoading).forEach((key) => {
    delete editResetLoading[key];
  });
  Object.assign(editForm, createProductEditForm(row));
  syncListingPointsEditorField();
  syncImageLinksEditorField();
  syncSamplePointsEditorField();
  editVisible.value = true;
}

const editOptions = computed(() =>
  buildProductEditOptions(
    remoteFilterRows.value || props.products,
    editingRow.value,
    importDropdownOptions.value,
  ),
);

const editErrors = computed(() => validateProductEditForm(editForm));

const editWarnings = computed(() =>
  productEditRelationWarnings(editForm, editOptions.value),
);

const editRequirementMeta = {
  "fixed-required": { label: "固定必填", className: "is-fixed-required" },
  "fixed-optional": { label: "固定选填", className: "is-fixed-optional" },
  "fixed-disabled": { label: "固定禁用，可保留", className: "is-fixed-disabled" },
  "dynamic-required": { label: "动态必填", className: "is-dynamic-required" },
  "dynamic-optional": { label: "动态选填", className: "is-dynamic-optional" },
  "dynamic-disabled": { label: "当前不需要，可保留", className: "is-dynamic-disabled" },
  "worker-generated": { label: "worker生成", className: "is-worker-generated" },
  "rpa-uploaded": { label: "RPA上传", className: "is-rpa-uploaded" },
  "auto-derived": { label: "自动带出", className: "is-auto-derived" },
};

function hasAnyEditValue(fields) {
  return fields.some((field) => text(editForm[field]));
}

function hasResettableUploadResult(row, resultField) {
  const result = text(row?.[resultField]);
  if (!result) return false;
  return !["未上传", "idle"].includes(result.toLowerCase());
}

function workerResetGroup(stateField, origin) {
  if (origin === "worker-generated") {
    if (MANUAL_LISTING_FIELD_NAMES.has(stateField)) return "worker-listing";
    if (imageLinkFieldNames.includes(stateField)) return "worker-images";
  }
  return "";
}

function uploadVideoDerivedNote(form, row) {
  const value = uploadVideoAutoValue(form, row);
  if (value === "开") {
    const brand = text(form.brand ?? row?.brand);
    const englishKeyword = text(
      form.english_keyword ?? row?.english_keyword,
    );
    if (!brand || !englishKeyword) {
      return "自动开启，但缺少品牌或英文关键词，需人工补充";
    }
    return "已满足条件，自动开启";
  }
  if (text(form.product_type || row?.product_type) !== "老品") {
    return "仅老品支持";
  }
  if (!text(row?.m3u8_url)) return "等待 Worker 抓取视频链接";
  return "等待有效 ASIN";
}

function editSelectColumn(column) {
  const options = editOptions.value || {};
  if (column.field === "product_type") {
    return { ...column, options: options.productTypes };
  }
  if (column.field === "brand") {
    return { ...column, options: options.brands };
  }
  if (column.field === "sample_source") {
    return { ...column, options: options.sampleSources };
  }
  if (column.field === "original_country") {
    return { ...column, options: options.sourceCountries };
  }
  if (
    column.type === "select" &&
    Array.isArray(column.options) &&
    column.options.includes("开") &&
    column.options.includes("关")
  ) {
    return { ...column, options: options.switchOptions };
  }
  return column;
}

function canResetGeneratedGroup(group, row) {
  if (!group || editResetLoading[group]) return false;
  if (group === "rpa-upload-store") {
    return (
      auth.hasPermission(ONLINE_ACTIONS.uploadStoreReset) &&
      hasResettableUploadResult(row, "upload_result")
    );
  }
  if (group === "rpa-upload-video") {
    return (
      auth.hasPermission(ONLINE_ACTIONS.uploadVideoReset) &&
      hasResettableUploadResult(row, "upload_video_result")
    );
  }
  if (group === "ad-open") {
    return (
      auth.hasPermission(ONLINE_ACTIONS.adOpenReset) &&
      (Boolean(text(row?.ad_open_feedback)) ||
        adColumnTasks.some(
          (task) => text(row?.[task.campaign.feedbackField]),
        ))
    );
  }
  if (group === "rpa-restock") {
    return (
      auth.hasPermission(ONLINE_ACTIONS.restockTestReset) &&
      (Boolean(text(row?.restock_test_result)) &&
        text(row?.restock_test_result).toLowerCase() !== "idle" ||
        hasAnyEditValue([
          "restock_test_asin",
          "restock_test_fnsku",
          "restock_test_storage_type",
        ]))
    );
  }
  if (group === "worker-listing") {
    return (
      canManageRows.value &&
      text(row?.ai_listing) === "开" &&
      hasAnyEditValue([...MANUAL_LISTING_FIELD_NAMES])
    );
  }
  if (group === "worker-images") {
    return (
      canManageRows.value &&
      text(row?.upload_store) === "开" &&
      text(editForm.product_type) === "老品" &&
      hasAnyEditValue(imageLinkFieldNames)
    );
  }
  return false;
}

const rpaUnifiedEditColumns = computed(() => {
  const row = editingRow.value || {};
  return rpaUnifiedBaseColumns.map((baseColumn) => {
    const column = editSelectColumn(baseColumn);
    const stateField = column.stateField || column.field;
    if (column.type === "action") {
      return {
        ...column,
        action: {
          key: column.actionKey,
          label: column.actionLabel,
          hint: column.actionHint,
          loading: Boolean(editResetLoading[column.actionKey]),
          disabled: !canResetGeneratedGroup(
            column.actionKey,
            row,
          ),
        },
      };
    }
    if (column.requirementKind) {
      const kind = column.requirementKind;
      return {
        ...column,
        requirement: {
          kind,
          ...editRequirementMeta[kind],
        },
      };
    }
    const origin = stateField
      ? productEditFieldOrigin(stateField, editForm, row)
      : "";
    if (!stateField && !origin) return column;
    const autoUploadVideo = stateField === "upload_video";
    const fieldState = stateField
      ? productEditFieldState(stateField, editForm)
      : { disabled: false };
    const kind = autoUploadVideo
      ? "auto-derived"
      : origin || productEditRequirementKind(stateField, editForm);
    const resetGroup = workerResetGroup(stateField, origin);
    return {
      ...column,
      disabled: autoUploadVideo ||
        Boolean(fieldState.disabled || origin),
      hint: autoUploadVideo
        ? "根据发补货 ASIN 和 Worker 抓取到的 m3u8_url 自动开启"
        : origin
          ? origin === "worker-generated"
            ? "该值由 worker 生成，不能直接修改；可清空后重新生成。"
            : "该值由 RPA 上传流程回传，不能直接修改；可清空后重新上传。"
          : productEditFieldHint(stateField, editForm) ||
            column.hint ||
            "",
      derivedValue: autoUploadVideo
        ? uploadVideoAutoValue(editForm, row)
        : column.derivedValue,
      derivedNote: autoUploadVideo
        ? uploadVideoDerivedNote(editForm, row)
        : column.derivedNote,
      requirement: {
        kind,
        ...editRequirementMeta[kind],
      },
      action: resetGroup
        ? {
            key: resetGroup,
            label: "重新生成",
            hint: "立即清空当前数据，并交给 worker 重新生成",
            loading: Boolean(editResetLoading[resetGroup]),
            disabled: !canResetGeneratedGroup(resetGroup, row),
          }
        : undefined,
    };
  });
});

function isSwitchEditColumn(column) {
  if (column.field === "sb_video") return true;
  if (column.type !== "select" || !Array.isArray(column.options)) {
    return false;
  }
  return column.options.includes("开") && column.options.includes("关");
}

function editColumnErrorFields(column) {
  if (column.errorFields?.length) return column.errorFields;
  return column.field ? [column.field] : [];
}

const editWorkspaceSections = computed(() => {
  const availableColumns = rpaUnifiedEditColumns.value;

  return RPA_EDIT_SECTIONS.map((section) => {
    const columns = availableColumns.filter(
      (column) => rpaEditSectionKey(column) === section.key,
    );
    const fieldNames = new Set(
      columns.flatMap(editColumnErrorFields),
    );
    const errorCount = Array.from(fieldNames).filter(
      (field) => Boolean(editErrors.value[field]),
    ).length;
    return {
      ...section,
      columns,
      switchGroup:
        columns.some(isSwitchEditColumn) &&
        columns.filter(isSwitchEditColumn).length >=
          columns.length / 2,
      errorCount,
    };
  }).filter((section) => section.columns.length > 0);
});

const enabledEditProcesses = computed(() =>
  RPA_SUMMARY_TASKS.filter(
    (task) =>
      Object.prototype.hasOwnProperty.call(editForm, task.switchField) &&
      editForm[task.switchField] === "开",
  ).map((task) => ({
    key: task.key,
    label: task.label,
  })),
);

const editErrorItems = computed(() =>
  Object.entries(editErrors.value).map(([field, message]) => ({
    field,
    label: RPA_PRODUCT_EDIT_FIELD_META[field]?.label || field,
    message,
  })),
);

function changeEditOwner(value) {
  applyOwnerRelation(editForm, editOptions.value, value);
}

function changeEditStore(value) {
  applyStoreRelation(editForm, editOptions.value, value);
}

function changeEditField(field, value) {
  if (field === listingPointsEditorField) {
    const limited = String(value ?? "")
      .replace(/\r\n?/g, "\n")
      .split("\n")
      .slice(0, 5)
      .join("\n");
    applyListingPointsEditorText(editForm, limited);
    editForm[field] = limited;
    return;
  }
  if (field === samplePointsEditorField) {
    const limited = String(value ?? "")
      .replace(/\r\n?/g, "\n")
      .split("\n")
      .slice(0, 5)
      .join("\n");
    applySamplePointsEditorText(editForm, limited);
    editForm[field] = limited;
    return;
  }
  if (field === imageLinksEditorField) {
    const limited = String(value ?? "")
      .replace(/\r\n?/g, "\n")
      .split("\n")
      .slice(0, 9)
      .join("\n");
    applyImageLinksEditorText(editForm, limited);
    editForm[field] = limited;
    return;
  }
  editForm[field] = value;
  if (/^manual_listing_point_[1-5]$/.test(field)) {
    syncListingPointsEditorField();
  } else if (/^sample_point_[1-5]$/.test(field)) {
    syncSamplePointsEditorField();
  } else if (/^image_link_[1-9]$/.test(field)) {
    syncImageLinksEditorField();
  }
}

function applyEditingRowReset(patch) {
  if (!editingRow.value) return;
  editingRow.value = buildSummaryRow({
    ...editingRow.value,
    ...patch,
  });
}

async function performEditGeneratedReset(group) {
  const row = editingRow.value;
  if (!row || !canResetGeneratedGroup(group, row)) return;
  editResetLoading[group] = true;
  try {
    let successMessage = "结果已清空，等待流程重新生成";
    let patch = {};
    if (group === "worker-listing") {
      await updateAmazonProductSummary(row.id, {
        reset_worker_listing: true,
      });
      MANUAL_LISTING_FIELD_NAMES.forEach((field) => {
        editForm[field] = "";
      });
      syncListingPointsEditorField();
      patch = {
        ai_listing_selected: null,
        manual_listing_data: null,
        upload_listing: null,
        ai_listing_candidates: null,
        ai_listing_task_status:
          text(editForm.ai_listing) === "开" ? "pending" : null,
        upload_result: "未上传",
        upload_file_name: "",
        upload_time: null,
      };
      successMessage = "Listing 结果已清空，等待 worker 重新生成";
    } else if (group === "worker-images") {
      await updateAmazonProductSummary(row.id, {
        regenerate_worker_images: true,
      });
      imageLinkFieldNames.forEach((field) => {
        editForm[field] = "";
      });
      syncImageLinksEditorField();
      patch = {
        image_links: [],
        image_scrape_status: "pending",
        image_scrape_error: "",
        upload_result: "未上传",
        upload_file_name: "",
        upload_time: null,
      };
      successMessage = "图片链接已清空，等待 worker 重新抓取";
    } else if (group === "rpa-upload-store") {
      await resetAmazonProductUpload(row.id);
      patch = {
        upload_result: "未上传",
        upload_file_name: "",
        upload_time: null,
      };
      successMessage = "上传店铺结果已清空，等待 RPA 重新上传";
    } else if (group === "rpa-upload-video") {
      await resetAmazonProductUploadVideo(row.id);
      patch = {
        upload_video_result: "未上传",
        upload_video_file_name: "",
        upload_video_time: null,
      };
      successMessage = "上传视频结果已清空，等待 RPA 重新上传";
    } else if (group === "rpa-restock") {
      await resetAmazonProductRestockTest(row.id);
      editForm.restock_test_asin = "";
      editForm.restock_test_fnsku = "";
      editForm.restock_test_storage_type = "";
      patch = {
        restock_test_asin: "",
        restock_test_fnsku: "",
        restock_test_storage_type: "",
        restock_test_link_status: "idle",
        restock_test_result: "idle",
        restock_test_error: "",
        restock_test_time: null,
        restock_test_updated_at: null,
      };
      successMessage = "发补货测试结果已清空，等待 RPA 重新测试";
    } else if (group === "ad-open") {
      await resetAmazonProductAdOpenFeedback(row.id, []);
      patch = {
        ad_open_feedback: "",
        ad_open_feedback_time: null,
      };
      adColumnTasks.forEach(({ campaign }) => {
        patch[campaign.feedbackField] = "";
        patch[campaign.feedbackTimeField] = null;
      });
      successMessage = "广告创建结果已清空，等待 RPA 重新创建";
    }
    applyEditingRowReset(patch);
    ElMessage.success(successMessage);
    emit("refresh");
  } catch (error) {
    ElMessage.error(
      error?.response?.data?.detail ||
        error?.message ||
        "重新生成操作失败",
    );
  } finally {
    delete editResetLoading[group];
  }
}

function focusFirstEditError() {
  const firstField = Object.keys(editErrors.value)[0];
  if (!firstField) return;
  const column = rpaUnifiedEditColumns.value.find(
    (item) =>
      item.field === firstField ||
      item.errorFields?.includes(firstField),
  );
  if (!column) return;
  const sectionKey = rpaEditSectionKey(column);
  void nextTick(() => {
    document
      .querySelector(
        `.rpa-product-edit-dialog [data-edit-section="${sectionKey}"]`,
      )
      ?.scrollIntoView({ behavior: "smooth", block: "start" });
  });
}

async function saveProductEdit() {
  if (!editingRow.value || editSaving.value) return;
  if (Object.keys(editErrors.value).length) {
    focusFirstEditError();
    ElMessage.warning("请先修正弹窗中标记的字段");
    return;
  }
  editSaving.value = true;
  try {
    const payload = buildProductEditPayload(editForm);
    await updateAmazonProductSummary(editingRow.value.id, payload);
    ElMessage.success("商品数据已更新");
    editVisible.value = false;
    emit("refresh");
  } catch (error) {
    ElMessage.error(
      error?.response?.data?.detail ||
        error?.message ||
        "商品数据更新失败",
    );
  } finally {
    editSaving.value = false;
  }
}

async function confirmDeleteProduct(row) {
  if (!canDeleteRows.value || deletingId.value) return;
  try {
    await ElMessageBox.confirm(
      `确定删除商品「${row.msku}」吗？该商品的 Listing、任务、样本和缓存会一并删除，此操作不可恢复。`,
      "删除商品",
      {
        type: "warning",
        confirmButtonText: "确认删除",
        cancelButtonText: "取消",
        confirmButtonClass: "el-button--danger",
      },
    );
  } catch {
    return;
  }
  deletingId.value = row.id;
  try {
    await deleteAmazonProductSummary(row.id);
    ElMessage.success(`商品 ${row.msku} 已删除`);
    emit("refresh");
  } catch (error) {
    ElMessage.error(
      error?.response?.data?.detail ||
        error?.message ||
        "商品删除失败",
    );
  } finally {
    deletingId.value = null;
  }
}

function feedbackClass(label) {
  return rpaSummaryFeedbackClass(label);
}

function feedbackIcon(label) {
  return {
    运行成功: CircleCheckFilled,
    运行失败: CircleCloseFilled,
    人工介入: WarningFilled,
    等待运行: Clock,
  }[label] || null;
}

function overallFeedbackClass(value) {
  return feedbackClass(overallFeedbackLabel(value));
}

function overallFeedbackLabel(value) {
  return value.replace(/\(\d+\/\d+\)$/, "");
}

function overallFeedbackIcon(value) {
  return feedbackIcon(overallFeedbackLabel(value));
}

clockTimer = window.setInterval(() => {
  now.value = Date.now();
}, 60_000);

watch(
  rows,
  async () => {
    await nextTick();
    syncTableScrollPositions();
    refreshTableColumnLayouts();
  },
  { flush: "post", immediate: true },
);

onActivated(() => {
  componentActive.value = true;
  if (!clockTimer) {
    clockTimer = window.setInterval(() => {
      now.value = Date.now();
    }, 60_000);
  }
});

onDeactivated(() => {
  componentActive.value = false;
  if (clockTimer) {
    window.clearInterval(clockTimer);
    clockTimer = null;
  }
});

onBeforeUnmount(() => {
  if (clockTimer) window.clearInterval(clockTimer);
});
</script>

<template>
  <div class="rpa-summary-sheet">
    <AmazonListingFilterBar
      :filters="filterState"
      :filter-config="effectiveFilterConfig"
      :options="columnFilterOptions"
      :search-options="effectiveSearchOptions"
      :search-type="searchType"
      :search-text="searchText"
      :batch-search-applied="batchSearchApplied"
      @update:search-type="searchType = $event"
      @update:search-text="searchText = $event"
      @update:batch-search-applied="batchSearchApplied = $event"
      @update:filters="(next) => Object.assign(filterState, next)"
      @search-input="handleSearchInput"
      @reset="resetFilters"
    >
      <template #filter-options-error>
        <OnlineFilterOptionsNotice
          v-if="filterOptionsLoadFailed"
          :loading="filterOptionsLoading"
          @retry="loadFilterRows"
        />
      </template>
      <template #actions>
        <OnlineTableTools
          v-model:hidden-keys="summaryHiddenColumns"
          v-model:export-hidden-keys="summaryExportHiddenColumns"
          v-model:pinned-keys="summaryPinnedColumns"
          v-model:right-pinned-keys="summaryRightPinnedColumns"
          v-model:column-order="summaryColumnOrder"
          v-model:column-widths="summaryColumnWidths"
          :column-controls="columnControls"
          :column-control-columns="columnControlColumns"
          :default-column-controls="defaultColumnControls"
          :default-pinned-keys="summaryDefaultPinnedColumns"
          :default-right-pinned-keys="summaryDefaultRightPinnedColumns"
          :default-column-order="summaryDefaultColumnOrder"
          :default-column-widths="summaryColumnWidthDefaults"
          :columns="rpaSummaryColumnOptions"
          :rows="rows"
          :total-rows="totalRows"
          :get-value="rpaSummaryExportValue"
          :load-rows="loadExportRows"
          template-key="rpa-summary-compact-v6"
          file-name="全自动化总表"
          sheet-name="总表"
          @update:column-controls="setColumnControls"
        />
      </template>
    </AmazonListingFilterBar>
    <el-table
      ref="tableRef"
      v-online-row-selection
      v-online-column-resize
      :data="rows"
      row-key="id"
      height="100%"
      border
      size="small"
      scrollbar-always-on
      class="rpa-summary-table online-data-table"
      empty-text="暂无总表数据"
    >
      <el-table-column
        v-if="isSummaryColumnVisible('msku')"
        prop="msku"
        label="MSKU"
        width="148"
        :fixed="isSummaryColumnFixed('msku')"
      />
      <el-table-column
        v-if="isSummaryColumnVisible('owner_name')"
        prop="owner_name"
        label="归属人"
        width="84"
        :fixed="isSummaryColumnFixed('owner_name')"
      />
      <el-table-column
        v-if="isSummaryColumnVisible('department')"
        prop="department"
        label="部门"
        width="100"
        :fixed="isSummaryColumnFixed('department')"
      />
      <el-table-column
        v-if="isSummaryColumnVisible('group_name')"
        prop="group_name"
        label="组名"
        width="62"
        align="center"
        :fixed="isSummaryColumnFixed('group_name')"
      />
      <el-table-column
        v-if="isSummaryColumnVisible('store')"
        prop="store"
        label="店铺"
        width="100"
        :fixed="isSummaryColumnFixed('store')"
      />
      <el-table-column
        v-if="isSummaryColumnVisible('country')"
        prop="country"
        label="国家"
        width="64"
        align="center"
        :fixed="isSummaryColumnFixed('country')"
      />
      <el-table-column
        v-if="isSummaryColumnVisible('product_type')"
        prop="product_type"
        label="新/老品"
        width="90"
        align="center"
        :fixed="isSummaryColumnFixed('product_type')"
      />
      <el-table-column
        v-for="task in visibleSummarySwitchTasks"
        :key="`switch-${task.key}`"
        :label="summarySwitchColumnLabel(task)"
        width="96"
        align="center"
        :fixed="isSummaryColumnFixed(`switch:${task.key}`)"
      >
        <template #default="{ row }">
          <el-switch
            :model-value="taskSwitchValue(row, task) === '开'"
            :loading="Boolean(switchLoading[switchKey(row, task)])"
            :disabled="taskSwitchDisabled(task)"
            size="small"
            style="--el-switch-on-color: #3f9c5a"
            :before-change="() => beforeTaskSwitchChange(row, task)"
            @change="(value) => changeTaskSwitch(row, task, value)"
          />
        </template>
      </el-table-column>

      <el-table-column
        v-if="adGroupedSwitchVisible"
        label="广告总开关"
        width="108"
        align="center"
      >
        <template #default="{ row }">
          <el-popover
            placement="bottom"
            :width="360"
            trigger="click"
            popper-class="rpa-ad-popover"
          >
            <template #reference>
              <button
                type="button"
                class="rpa-ad-master-trigger"
                :class="{ 'is-on': adEnabledCount(row) > 0 }"
                @click.stop
              >
                <span class="rpa-ad-master-track">
                  <span class="rpa-ad-master-thumb"></span>
                </span>
                <span>{{ adSwitchSummary(row) }}</span>
                <el-icon><ArrowDown /></el-icon>
              </button>
            </template>
            <div class="rpa-ad-popover-panel" @click.stop>
              <header>
                <div>
                  <strong>广告类型开关</strong>
                  <span>
                    {{ adEnabledCount(row) }} /
                    {{ adColumnTasks.length }} 项已开启
                  </span>
                </div>
                <small>各广告类型独立控制</small>
              </header>
              <label
                v-for="task in adColumnTasks"
                :key="`ad-switch-${task.key}`"
                class="rpa-ad-switch-row"
              >
                <span>{{ summaryAdTaskLabel(task) }}</span>
                <span
                  v-if="task.campaign?.disabled"
                  class="rpa-disabled-flow-value"
                >
                  暂不允许填写
                </span>
                <el-switch
                  v-else
                  :model-value="taskSwitchValue(row, task) === '开'"
                  :loading="
                    Boolean(switchLoading[switchKey(row, task)])
                  "
                  :disabled="taskSwitchDisabled(task)"
                  size="small"
                  style="--el-switch-on-color: #3f9c5a"
                  :before-change="
                    () => beforeTaskSwitchChange(row, task)
                  "
                  @change="
                    (value) => changeTaskSwitch(row, task, value)
                  "
                />
              </label>
            </div>
          </el-popover>
        </template>
      </el-table-column>

      <el-table-column
        v-for="task in visibleSummaryVideoTasks.filter(
          (item) => isSummaryColumnVisible(`switch:${item.key}`),
        )"
        :key="`switch-${task.key}`"
        :label="summarySwitchColumnLabel(task)"
        width="96"
        align="center"
        :fixed="isSummaryColumnFixed(`switch:${task.key}`)"
      >
        <template #default="{ row }">
          <el-switch
            :model-value="taskSwitchValue(row, task) === '开'"
            :loading="Boolean(switchLoading[switchKey(row, task)])"
            :disabled="taskSwitchDisabled(task)"
            size="small"
            style="--el-switch-on-color: #3f9c5a"
            :before-change="() => beforeTaskSwitchChange(row, task)"
            @change="(value) => changeTaskSwitch(row, task, value)"
          />
        </template>
      </el-table-column>

      <el-table-column
        v-if="isSummaryColumnVisible('overall_feedback')"
        prop="overallFeedback"
        label="综合反馈"
        width="130"
        align="center"
        :fixed="isSummaryColumnFixed('overall_feedback')"
      >
        <template #default="{ row }">
          <span
            class="rpa-feedback-value"
            :class="overallFeedbackClass(row.overallFeedback)"
          >
            <el-icon
              v-if="overallFeedbackIcon(row.overallFeedback)"
              class="rpa-feedback-icon"
            >
              <component
                :is="overallFeedbackIcon(row.overallFeedback)"
              />
            </el-icon>
            {{ row.overallFeedback }}
          </span>
        </template>
      </el-table-column>

      <el-table-column
        v-for="task in visibleSummaryFeedbackTasks"
        :key="`feedback-${task.key}`"
        :label="`${task.label}-反馈`"
        width="108"
        align="center"
        :fixed="isSummaryColumnFixed(`feedback:${task.key}`)"
      >
        <template #default="{ row }">
          <span
            class="rpa-feedback-value"
            :class="feedbackClass(row.feedbackValues[task.key])"
          >
            <el-icon
              v-if="feedbackIcon(row.feedbackValues[task.key])"
              class="rpa-feedback-icon"
            >
              <component
                :is="feedbackIcon(row.feedbackValues[task.key])"
              />
            </el-icon>
            {{ row.feedbackValues[task.key] }}
          </span>
        </template>
      </el-table-column>

      <el-table-column
        v-if="adFeedbackVisible"
        label="广告反馈"
        width="118"
        align="center"
        :fixed="isSummaryColumnFixed('ad_feedback')"
      >
        <template #default="{ row }">
          <el-popover
            placement="bottom"
            :width="360"
            trigger="click"
            popper-class="rpa-ad-popover"
          >
            <template #reference>
              <button
                type="button"
                class="rpa-grouped-feedback-trigger"
                :class="
                  row.adOverallFeedback === '未开启'
                    ? 'is-disabled'
                    : overallFeedbackClass(row.adOverallFeedback)
                "
                @click.stop
              >
                <el-icon
                  v-if="overallFeedbackIcon(row.adOverallFeedback)"
                  class="rpa-feedback-icon"
                >
                  <component
                    :is="overallFeedbackIcon(row.adOverallFeedback)"
                  />
                </el-icon>
                <span>{{ row.adOverallFeedback }}</span>
                <el-icon class="rpa-grouped-feedback-arrow">
                  <ArrowDown />
                </el-icon>
              </button>
            </template>
            <div class="rpa-ad-popover-panel feedback" @click.stop>
              <header>
                <div>
                  <strong>广告运行结果</strong>
                  <span>{{ row.adOverallFeedback }}</span>
                </div>
                <small>各广告类型的具体反馈</small>
              </header>
              <div
                v-for="task in adSummaryTasks"
                :key="`ad-feedback-${task.key}`"
                class="rpa-ad-feedback-row"
              >
                <span>{{ task.label }}</span>
                <span
                  class="rpa-feedback-value"
                  :class="
                    adFeedbackLabel(row, task) === '未开启'
                      ? 'is-disabled'
                      : feedbackClass(adFeedbackLabel(row, task))
                  "
                >
                  {{ adFeedbackLabel(row, task) }}
                </span>
              </div>
            </div>
          </el-popover>
        </template>
      </el-table-column>

      <el-table-column
        v-for="task in visibleSummaryVideoTasks.filter(
          (item) => isSummaryColumnVisible(`feedback:${item.key}`),
        )"
        :key="`feedback-${task.key}`"
        :label="`${task.label}-反馈`"
        width="108"
        align="center"
        :fixed="isSummaryColumnFixed(`feedback:${task.key}`)"
      >
        <template #default="{ row }">
          <span
            class="rpa-feedback-value"
            :class="feedbackClass(row.feedbackValues[task.key])"
          >
            <el-icon
              v-if="feedbackIcon(row.feedbackValues[task.key])"
              class="rpa-feedback-icon"
            >
              <component
                :is="feedbackIcon(row.feedbackValues[task.key])"
              />
            </el-icon>
            {{ row.feedbackValues[task.key] }}
          </span>
        </template>
      </el-table-column>

      <el-table-column
        v-if="isSummaryColumnVisible('import_date')"
        prop="importDate"
        label="导入日期"
        width="92"
        :fixed="isSummaryColumnFixed('import_date')"
      />
      <el-table-column
        v-if="isSummaryColumnVisible('id')"
        prop="id"
        label="ID"
        width="54"
        align="center"
        :fixed="isSummaryColumnFixed('id')"
      />
      <el-table-column
        v-for="column in visibleSummaryDataColumns"
        :key="column.key"
        :label="column.label"
        :width="['chinese_keyword', 'english_keyword', 'brand'].includes(column.key) ? 128 : 96"
        :fixed="isSummaryColumnFixed(column.key)"
      >
        <template #default="{ row }">
          {{ uploadedValue(row, column) }}
        </template>
      </el-table-column>

      <el-table-column
        v-if="isSummaryColumnVisible('listing_title')"
        prop="listingTitle"
        label="Listing标题"
        width="240"
        :fixed="isSummaryColumnFixed('listing_title')"
      />

      <el-table-column
        v-for="index in visibleSummaryListingPointIndexes"
        :key="`point-${index}`"
        :label="`Listing五点${index}`"
        width="240"
        :fixed="
          isSummaryColumnFixed(`listing_point:${index}`)
        "
      >
        <template #default="{ row }">
          {{ listingPoint(row, index - 1) }}
        </template>
      </el-table-column>

      <el-table-column
        v-if="isSummaryColumnVisible('listing_keywords')"
        prop="listingKeywords"
        label="Listing ST词"
        width="200"
        :fixed="isSummaryColumnFixed('listing_keywords')"
      />

      <el-table-column
        v-for="index in visibleSummaryImageIndexes"
        :key="`image-${index}`"
        :label="`图片${index}`"
        width="180"
        :fixed="
          isSummaryColumnFixed(`image:${index}`)
        "
      >
        <template #default="{ row }">
          {{ imageLink(row, index - 1) }}
        </template>
      </el-table-column>

      <el-table-column
        v-if="isSummaryColumnVisible('restock_asin')"
        prop="restock_test_asin"
        label="ASIN"
        width="100"
        :fixed="isSummaryColumnFixed('restock_asin')"
      />
      <el-table-column
        v-if="isSummaryColumnVisible('restock_fnsku')"
        prop="restock_test_fnsku"
        label="FNSKU"
        width="110"
        :fixed="isSummaryColumnFixed('restock_fnsku')"
      />
      <el-table-column
        v-if="isSummaryColumnVisible('restock_storage')"
        prop="restock_test_storage_type"
        label="仓储类型"
        width="96"
        :fixed="isSummaryColumnFixed('restock_storage')"
      />

      <el-table-column
        v-if="isSummaryColumnVisible('actions')"
        label="操作"
        width="86"
        align="center"
        :fixed="isSummaryColumnFixed('actions')"
      >
        <template #default="{ row }">
          <div class="rpa-row-actions">
            <el-button
              link
              type="primary"
              :disabled="!canManageRows"
              @click="openEditDialog(row)"
            >
              编辑
            </el-button>
            <el-button
              link
              type="danger"
              :loading="deletingId === row.id"
              :disabled="!canDeleteRows || Boolean(deletingId)"
              @click="confirmDeleteProduct(row)"
            >
              {{ deletingId === row.id ? "删除中" : "删除" }}
            </el-button>
          </div>
        </template>
      </el-table-column>
      <el-table-column
        label=""
        min-width="1"
        class-name="online-table-flex-spacer"
      />
    </el-table>

    <el-dialog
      v-model="editVisible"
      width="1480px"
      class="rpa-product-edit-dialog"
      align-center
      :close-on-click-modal="false"
    >
      <template #header>
        <div class="rpa-edit-dialog-header">
          <div class="rpa-edit-dialog-identity">
            <span class="rpa-edit-dialog-eyebrow">编辑商品资料</span>
            <div class="rpa-edit-dialog-title">
              <h3>{{ editingRow?.msku || "未填写 MSKU" }}</h3>
              <span class="rpa-edit-identity-chip">
                {{ editingRow?.store || "未设置店铺" }}
              </span>
              <span
                v-if="editForm.product_type"
                class="rpa-edit-identity-chip is-soft"
              >
                {{ editForm.product_type }}
              </span>
            </div>
            <p>
              单页连续编辑；字段按业务关系合并为 {{ editWorkspaceSections.length }} 组，默认只显示当前流程需要填写的内容，关闭流程的历史数据仍会保留。
            </p>
          </div>
          <div
            class="rpa-edit-dialog-status"
            :class="{ 'is-error': editErrorItems.length > 0 }"
          >
            <span class="rpa-edit-status-dot"></span>
            <div>
              <strong>
                {{
                  editErrorItems.length
                    ? `${editErrorItems.length} 项待修正`
                    : "资料校验通过"
                }}
              </strong>
              <small>
                {{
                  editErrorItems.length
                    ? "保存时会自动定位到问题分区"
                    : "检查完成后即可保存"
                }}
              </small>
            </div>
          </div>
        </div>
      </template>

      <div class="rpa-edit-layout">
        <el-form
          label-position="top"
          class="rpa-edit-main-panel"
          @submit.prevent
        >
          <div
            v-if="editWarnings.length"
            class="rpa-edit-global-warning"
          >
            <p v-for="warning in editWarnings" :key="warning">
              <el-icon><WarningFilled /></el-icon>
              {{ warning }}
            </p>
          </div>

          <div class="rpa-edit-field-guide">
            <div class="rpa-edit-requirement-legend">
              <span class="is-fixed-required">固定必填</span>
              <span class="is-fixed-optional">固定选填</span>
              <span class="is-fixed-disabled">固定禁用</span>
              <span class="is-dynamic-disabled">当前不需要，可保留</span>
              <span class="is-dynamic-required">动态必填</span>
              <span class="is-dynamic-optional">动态选填</span>
              <span class="is-worker-generated">worker生成</span>
              <span class="is-rpa-uploaded">RPA上传</span>
              <span class="is-auto-derived">自动带出</span>
            </div>
          </div>

          <RpaProductFullDataForm
            :form="editForm"
            :row="editingRow"
            :options="editOptions"
            :errors="editErrors"
            :sections="editWorkspaceSections"
            @field-change="changeEditField"
            @owner-change="changeEditOwner"
            @store-change="changeEditStore"
            @action="performEditGeneratedReset"
          />
        </el-form>

        <aside class="rpa-edit-side">
          <div class="rpa-edit-side-card">
            <div class="rpa-edit-side-title">
              资料关系
            </div>
            <div class="rpa-relation-row">
              <span>归属</span>
              <strong>{{ editForm.owner_name || "未设置" }}</strong>
              <small>
                {{ editForm.department || "部门缺失" }} ·
                {{ editForm.group_name || "组名缺失" }}
              </small>
            </div>
            <div class="rpa-relation-row">
              <span>店铺</span>
              <strong>{{ editForm.store || "未设置" }}</strong>
              <small>{{ editForm.country || "国家缺失" }}</small>
            </div>
            <p
              v-if="editWarnings.length"
              class="rpa-side-warning"
            >
              归属或店铺配置未唯一匹配，请查看左侧提示。
            </p>
          </div>

          <div class="rpa-edit-side-card">
            <div class="rpa-edit-side-title">
              已开启流程
              <span>{{ enabledEditProcesses.length }}</span>
            </div>
            <div
              v-if="enabledEditProcesses.length"
              class="rpa-flow-chips"
            >
              <span
                v-for="item in enabledEditProcesses"
                :key="item.key"
              >
                {{ item.label }}
              </span>
            </div>
            <p v-else class="rpa-side-empty">
              当前没有开启流程
            </p>
            <p class="rpa-side-note">
              关闭流程只影响校验，不会清空已有数据。
            </p>
          </div>
        </aside>
      </div>

      <template #footer>
        <div class="rpa-edit-footer">
          <div class="rpa-edit-footer-status">
            <template v-if="editErrorItems.length">
              <span class="rpa-edit-footer-warning">
                还有 {{ editErrorItems.length }} 个字段需要修正
              </span>
              <el-button link type="primary" @click="focusFirstEditError">
                定位第一处问题
              </el-button>
            </template>
            <span v-else class="rpa-edit-footer-ready">
              资料校验通过
            </span>
          </div>
          <div class="rpa-edit-footer-actions">
            <el-button :disabled="editSaving" @click="editVisible = false">
              取消
            </el-button>
            <el-button
              type="primary"
              :loading="editSaving"
              @click="saveProductEdit"
            >
              保存商品资料
            </el-button>
          </div>
        </div>
      </template>
    </el-dialog>
  </div>
</template>

<style scoped>
.rpa-summary-sheet {
  display: flex;
  flex: 1 1 auto;
  flex-direction: column;
  min-width: 0;
  min-height: 0;
}

.rpa-summary-table {
  flex: 1 1 auto;
  width: 100%;
  min-width: 0;
  min-height: 0;
}

.rpa-feedback-value {
  display: inline-flex;
  align-items: center;
  gap: 4px;
  font-size: 12px;
  font-weight: 500;
}

.rpa-feedback-icon {
  flex: 0 0 auto;
  color: currentColor;
  font-size: 14px;
}

.rpa-feedback-value.is-success {
  color: #15803d;
}

.rpa-feedback-value.is-failed {
  color: #dc2626;
}

.rpa-feedback-value.is-manual {
  color: #b45309;
}

.rpa-feedback-value.is-waiting {
  color: #2563eb;
}

.rpa-feedback-value.is-disabled {
  color: #98a2b3;
}

.rpa-disabled-flow-value {
  color: var(--erp-color-text-muted);
  font-size: 11px;
}

.rpa-ad-master-trigger,
.rpa-grouped-feedback-trigger {
  display: inline-flex;
  max-width: 100%;
  align-items: center;
  justify-content: center;
  gap: 5px;
  padding: 2px 4px;
  border: 0;
  border-radius: 5px;
  background: transparent;
  color: var(--erp-color-text-muted);
  font: inherit;
  font-size: 11px;
  line-height: 1.3;
  white-space: nowrap;
  cursor: pointer;
}

.rpa-ad-master-trigger:hover,
.rpa-grouped-feedback-trigger:hover {
  background: var(--erp-color-primary-soft);
}

.rpa-ad-master-trigger.is-on {
  color: #15803d;
}

.rpa-ad-master-track {
  position: relative;
  display: inline-flex;
  width: 28px;
  height: 16px;
  flex: 0 0 28px;
  align-items: center;
  padding: 2px;
  border-radius: 999px;
  background: #cbd5e1;
  transition: background-color 0.16s ease;
}

.rpa-ad-master-thumb {
  width: 12px;
  height: 12px;
  border-radius: 50%;
  background: #fff;
  box-shadow: 0 1px 2px rgba(15, 23, 42, 0.22);
  transition: transform 0.16s ease;
}

.rpa-ad-master-trigger.is-on .rpa-ad-master-track {
  background: #3f9c5a;
}

.rpa-ad-master-trigger.is-on .rpa-ad-master-thumb {
  transform: translateX(12px);
}

.rpa-grouped-feedback-trigger.is-success {
  color: #15803d;
}

.rpa-grouped-feedback-trigger.is-failed {
  color: #dc2626;
}

.rpa-grouped-feedback-trigger.is-manual {
  color: #b45309;
}

.rpa-grouped-feedback-trigger.is-waiting {
  color: #2563eb;
}

.rpa-grouped-feedback-trigger.is-disabled {
  color: #98a2b3;
}

.rpa-grouped-feedback-arrow {
  color: currentColor;
  font-size: 11px;
}

.rpa-ad-popover-panel {
  display: flex;
  flex-direction: column;
  gap: 4px;
}

.rpa-ad-popover-panel header {
  display: flex;
  align-items: flex-start;
  justify-content: space-between;
  gap: 12px;
  margin-bottom: 4px;
  padding-bottom: 8px;
  border-bottom: 1px solid var(--erp-color-border-soft);
}

.rpa-ad-popover-panel header > div {
  display: flex;
  flex-direction: column;
  gap: 2px;
}

.rpa-ad-popover-panel header strong {
  color: var(--erp-color-text);
  font-size: 13px;
}

.rpa-ad-popover-panel header span {
  color: var(--erp-color-text-secondary);
  font-size: 11px;
}

.rpa-ad-popover-panel header small {
  max-width: 150px;
  color: var(--erp-color-text-muted);
  font-size: 10px;
  line-height: 1.4;
  text-align: right;
}

.rpa-ad-switch-row,
.rpa-ad-feedback-row {
  display: grid;
  grid-template-columns: minmax(0, 1fr) auto;
  align-items: center;
  gap: 12px;
  min-height: 30px;
  padding: 4px 6px;
  border-radius: 5px;
  color: var(--erp-color-text-secondary);
  font-size: 11px;
}

.rpa-ad-switch-row:hover,
.rpa-ad-feedback-row:hover {
  background: var(--erp-color-surface-subtle);
}

.rpa-ad-switch-row > span,
.rpa-ad-feedback-row > span:first-child {
  min-width: 0;
  overflow: hidden;
  text-overflow: ellipsis;
  white-space: nowrap;
}

.rpa-ad-feedback-row .rpa-feedback-value {
  justify-self: end;
  white-space: nowrap;
}

.rpa-row-actions {
  display: flex;
  align-items: center;
  justify-content: space-between;
  gap: 8px;
}

.rpa-row-actions .el-button + .el-button {
  margin-left: 0;
}

.rpa-edit-dialog-header {
  display: flex;
  align-items: flex-start;
  justify-content: space-between;
  gap: 24px;
  min-width: 0;
  padding-right: 32px;
}

.rpa-edit-dialog-identity {
  min-width: 0;
}

.rpa-edit-dialog-eyebrow,
.rpa-edit-stage-eyebrow {
  color: var(--erp-color-primary);
  font-size: 11px;
  font-weight: 700;
  letter-spacing: 0.1em;
}

.rpa-edit-dialog-title {
  display: flex;
  align-items: center;
  flex-wrap: wrap;
  gap: 8px;
  margin: 5px 0 6px;
}

.rpa-edit-dialog-header h3 {
  margin: 0;
  color: var(--erp-color-text);
  font-size: 22px;
  font-weight: 700;
  line-height: 1.25;
}

.rpa-edit-identity-chip {
  display: inline-flex;
  max-width: 240px;
  align-items: center;
  padding: 3px 9px;
  border: 1px solid var(--erp-color-border);
  border-radius: 999px;
  background: #fff;
  color: var(--erp-color-text-secondary);
  font-size: 11px;
  font-weight: 600;
  line-height: 1.45;
  overflow: hidden;
  text-overflow: ellipsis;
  white-space: nowrap;
}

.rpa-edit-identity-chip.is-soft {
  border-color: #bfdbfe;
  background: var(--erp-color-primary-soft);
  color: var(--erp-color-primary);
}

.rpa-edit-dialog-header p {
  margin: 0;
  color: var(--erp-color-text-secondary);
  font-size: 12px;
  line-height: 1.55;
}

.rpa-edit-dialog-status {
  display: flex;
  flex: 0 0 auto;
  align-items: center;
  gap: 9px;
  min-width: 172px;
  padding: 9px 12px;
  border: 1px solid #bbf7d0;
  border-radius: 10px;
  background: #f0fdf4;
}

.rpa-edit-dialog-status.is-error {
  border-color: #fed7aa;
  background: #fff7ed;
}

.rpa-edit-status-dot {
  width: 8px;
  height: 8px;
  flex: 0 0 8px;
  border-radius: 50%;
  background: #22a45a;
  box-shadow: 0 0 0 4px rgba(34, 164, 90, 0.12);
}

.rpa-edit-dialog-status.is-error .rpa-edit-status-dot {
  background: #ea580c;
  box-shadow: 0 0 0 4px rgba(234, 88, 12, 0.12);
}

.rpa-edit-dialog-status div {
  display: flex;
  flex-direction: column;
  gap: 1px;
}

.rpa-edit-dialog-status strong {
  color: #166534;
  font-size: 12px;
  font-weight: 700;
}

.rpa-edit-dialog-status.is-error strong {
  color: #c2410c;
}

.rpa-edit-dialog-status small {
  color: var(--erp-color-text-secondary);
  font-size: 10px;
  line-height: 1.4;
}

.rpa-edit-layout {
  display: grid;
  grid-template-columns: minmax(0, 1fr) 290px;
  gap: 18px;
  height: min(650px, calc(100vh - 250px));
  min-height: 460px;
}

.rpa-edit-nav {
  display: flex;
  min-height: 0;
  flex-direction: column;
  padding: 16px 12px 14px;
  border-right: 1px solid var(--erp-color-border);
  background: #f8fafc;
}

.rpa-edit-nav-heading {
  display: flex;
  align-items: center;
  justify-content: space-between;
  margin: 0 4px 10px;
  color: var(--erp-color-text-secondary);
  font-size: 11px;
  font-weight: 700;
  letter-spacing: 0.08em;
}

.rpa-edit-nav-heading small {
  display: inline-grid;
  min-width: 20px;
  height: 20px;
  place-items: center;
  border-radius: 999px;
  background: var(--erp-color-surface-subtle);
  color: var(--erp-color-text-secondary);
  font-size: 10px;
  letter-spacing: 0;
}

.rpa-edit-nav-item {
  position: relative;
  display: grid;
  width: 100%;
  grid-template-columns: 8px minmax(0, 1fr) auto;
  align-items: center;
  gap: 9px;
  margin: 0 0 5px;
  padding: 10px 9px;
  border: 1px solid transparent;
  border-radius: 10px;
  background: transparent;
  color: var(--erp-color-text-secondary);
  font: inherit;
  text-align: left;
  cursor: pointer;
  transition:
    border-color 0.16s ease,
    background-color 0.16s ease,
    color 0.16s ease;
}

.rpa-edit-nav-item:hover {
  background: var(--erp-color-surface-subtle);
  color: var(--erp-color-text);
}

.rpa-edit-nav-item:focus-visible {
  outline: 3px solid rgba(37, 99, 235, 0.16);
  outline-offset: 1px;
}

.rpa-edit-nav-item.is-active {
  border-color: #bfdbfe;
  background: var(--erp-color-primary-soft);
  color: var(--erp-color-primary);
}

.rpa-edit-nav-item.has-error:not(.is-active) {
  background: #fffaf5;
}

.rpa-edit-nav-index {
  width: 8px;
  height: 8px;
  border-radius: 50%;
  background: #cbd5e1;
}

.rpa-edit-nav-item.is-active .rpa-edit-nav-index {
  background: var(--erp-color-primary);
}

.rpa-edit-nav-item.has-error:not(.is-active) .rpa-edit-nav-index {
  background: #f97316;
}

.rpa-edit-nav-copy {
  display: flex;
  min-width: 0;
  flex-direction: column;
  gap: 2px;
}

.rpa-edit-nav-copy strong {
  overflow: hidden;
  font-size: 12px;
  font-weight: 700;
  text-overflow: ellipsis;
  white-space: nowrap;
}

.rpa-edit-nav-copy small {
  color: var(--erp-color-text-muted);
  font-size: 10px;
  line-height: 1.35;
}

.rpa-edit-nav-item.has-error .rpa-edit-nav-copy small {
  color: #c2410c;
}

.rpa-edit-nav-badge {
  display: inline-grid;
  min-width: 19px;
  height: 19px;
  place-items: center;
  padding: 0 5px;
  border-radius: 999px;
  background: #dc2626;
  color: #fff;
  font-size: 10px;
  font-weight: 700;
}

.rpa-edit-nav-note {
  margin-top: auto;
  padding: 10px;
  border-radius: 9px;
  background: var(--erp-color-surface-subtle);
  color: var(--erp-color-text-muted);
  font-size: 10px;
  line-height: 1.5;
}

.rpa-edit-main-panel {
  display: flex;
  height: 100%;
  min-width: 0;
  min-height: 0;
  flex-direction: column;
  overflow: hidden;
}

.rpa-edit-side {
  display: flex;
  min-height: 0;
  flex-direction: column;
  gap: 10px;
  overflow-y: auto;
  padding-right: 4px;
  scrollbar-gutter: stable;
}

.rpa-edit-side-card {
  padding: 14px;
  border: 1px solid var(--erp-color-border);
  border-radius: var(--erp-radius-md);
  background: var(--erp-color-surface-subtle);
}

.rpa-edit-side-title {
  display: flex;
  align-items: center;
  justify-content: space-between;
  gap: 8px;
  margin-bottom: 10px;
  color: var(--erp-color-text);
  font-size: 12px;
  font-weight: 700;
}

.rpa-edit-side-title > span {
  display: inline-grid;
  min-width: 19px;
  height: 19px;
  place-items: center;
  padding: 0 5px;
  border-radius: 999px;
  background: var(--erp-color-primary-soft);
  color: var(--erp-color-primary);
  font-size: 10px;
  font-weight: 700;
}

.rpa-relation-row {
  display: grid;
  grid-template-columns: 34px minmax(0, 1fr);
  gap: 2px 8px;
  padding: 8px 9px;
  border-radius: 8px;
  background: #fff;
}

.rpa-relation-row + .rpa-relation-row {
  margin-top: 7px;
}

.rpa-relation-row > span {
  grid-row: span 2;
  align-self: center;
  color: var(--erp-color-text-muted);
  font-size: 10px;
}

.rpa-relation-row strong {
  overflow: hidden;
  color: var(--erp-color-text);
  font-size: 12px;
  font-weight: 600;
  text-overflow: ellipsis;
  white-space: nowrap;
}

.rpa-relation-row small {
  overflow: hidden;
  color: var(--erp-color-text-secondary);
  font-size: 10px;
  line-height: 1.4;
  text-overflow: ellipsis;
  white-space: nowrap;
}

.rpa-side-warning {
  margin: 8px 0 0;
  padding: 7px 8px;
  border-radius: 7px;
  background: #fff7ed;
  color: #c2410c;
  font-size: 10px;
  line-height: 1.5;
}

.rpa-flow-chips {
  display: flex;
  flex-wrap: wrap;
  gap: 5px;
}

.rpa-flow-chips span {
  display: inline-flex;
  align-items: center;
  padding: 3px 7px;
  border: 1px solid #bbf7d0;
  border-radius: 999px;
  background: #f0fdf4;
  color: #15803d;
  font-size: 10px;
  font-weight: 600;
  line-height: 1.35;
}

.rpa-side-empty,
.rpa-side-note {
  margin: 0;
  color: var(--erp-color-text-secondary);
  font-size: 10px;
  line-height: 1.55;
}

.rpa-side-note {
  margin-top: 10px;
  padding-top: 9px;
  border-top: 1px solid var(--erp-color-border-soft);
  color: var(--erp-color-text-muted);
}

.rpa-edit-archive-toggle {
  flex: 0 0 auto;
  min-height: 32px;
  border-radius: 8px;
  background: #fff;
}

.rpa-edit-archive-toggle span {
  display: inline-grid;
  min-width: 18px;
  height: 18px;
  margin-left: 6px;
  place-items: center;
  border-radius: 999px;
  background: var(--erp-color-surface-subtle);
  color: var(--erp-color-text-secondary);
  font-size: 10px;
  font-weight: 700;
}

.rpa-edit-archive-toggle.is-active {
  border-color: #93c5fd;
  background: var(--erp-color-primary-soft);
  color: var(--erp-color-primary);
}

.rpa-edit-global-warning {
  flex: 0 0 auto;
  margin-bottom: 9px;
  padding: 8px 10px;
  border: 1px solid #fde68a;
  border-radius: 8px;
  background: #fffbeb;
}

.rpa-edit-global-warning p {
  display: flex;
  gap: 6px;
  margin: 0;
  color: #b45309;
  font-size: 12px;
  line-height: 1.45;
}

.rpa-edit-global-warning p + p {
  margin-top: 4px;
}

.rpa-edit-field-guide {
  display: flex;
  flex: 0 0 auto;
  align-items: flex-start;
  justify-content: space-between;
  gap: 12px;
  margin-bottom: 10px;
}

.rpa-edit-requirement-legend {
  display: flex;
  min-width: 0;
  flex: 1 1 auto;
  flex-wrap: wrap;
  align-items: center;
  gap: 7px;
}

.rpa-edit-requirement-legend span {
  padding: 3px 8px;
  border-radius: 999px;
  font-size: 11px;
  font-weight: 600;
  line-height: 1.45;
  white-space: nowrap;
}

.rpa-edit-requirement-legend .is-fixed-required {
  background: #fef2f2;
  color: #dc2626;
}

.rpa-edit-requirement-legend .is-fixed-optional {
  background: #eef2f7;
  color: #475569;
}

.rpa-edit-requirement-legend .is-fixed-disabled {
  background: #e5e7eb;
  color: #4b5563;
}

.rpa-edit-requirement-legend .is-dynamic-disabled {
  background: #f3f4f6;
  color: #6b7280;
}

.rpa-edit-requirement-legend .is-dynamic-required {
  background: #fff7ed;
  color: #c2410c;
}

.rpa-edit-requirement-legend .is-dynamic-optional {
  background: #ecfdf5;
  color: #047857;
}

.rpa-edit-requirement-legend .is-worker-generated {
  background: #eff6ff;
  color: #1d4ed8;
}

.rpa-edit-requirement-legend .is-rpa-uploaded {
  background: #f5f3ff;
  color: #6d28d9;
}

.rpa-edit-requirement-legend .is-auto-derived {
  background: #ecfeff;
  color: #0e7490;
}

.rpa-product-edit-form {
  display: flex;
  height: auto;
  min-height: 0;
  min-width: 0;
  flex: 1 1 auto;
  flex-direction: column;
  overflow: hidden;
  padding-right: 0;
}

.rpa-edit-footer {
  display: flex;
  align-items: center;
  justify-content: space-between;
  gap: 16px;
}

.rpa-edit-footer-status,
.rpa-edit-footer-actions {
  display: flex;
  align-items: center;
  gap: 10px;
}

.rpa-edit-footer-warning {
  color: #b45309;
  font-size: 12px;
  font-weight: 600;
}

.rpa-edit-footer-ready {
  color: #15803d;
  font-size: 12px;
  font-weight: 600;
}

@media (max-width: 900px) {
  .rpa-edit-layout {
    grid-template-columns: minmax(0, 1fr);
    grid-template-rows: minmax(0, 1fr) auto;
  }

  .rpa-edit-side {
    display: grid;
    max-height: 170px;
    grid-template-columns: repeat(2, minmax(0, 1fr));
    border-top: 1px solid var(--erp-color-border);
    border-left: 0;
  }
}

@media (max-width: 720px) {
  .rpa-edit-dialog-header {
    flex-direction: column;
    gap: 12px;
  }

  .rpa-edit-dialog-status {
    width: 100%;
  }

  .rpa-edit-layout {
    height: calc(100vh - 270px);
    min-height: 390px;
  }

  .rpa-edit-side {
    grid-template-columns: minmax(0, 1fr);
  }

  .rpa-edit-footer {
    align-items: stretch;
    flex-direction: column;
  }

  .rpa-edit-footer-status {
    justify-content: space-between;
  }

  .rpa-edit-footer-actions {
    justify-content: flex-end;
  }
}
</style>

<style>
.rpa-product-edit-dialog {
  max-width: calc(100vw - 32px);
  display: flex;
  max-height: calc(100vh - 24px);
  flex-direction: column;
  margin: 12px auto !important;
}

.rpa-product-edit-dialog .el-dialog__header {
  flex: 0 0 auto;
  padding: 18px 24px 10px;
}

.rpa-product-edit-dialog .el-dialog__body {
  min-height: 0;
  flex: 1 1 auto;
  overflow: hidden;
  padding: 10px 20px 12px;
}

.rpa-product-edit-dialog .el-dialog__footer {
  flex: 0 0 auto;
  padding: 12px 24px 16px;
  border-top: 1px solid var(--erp-color-border-soft);
  background: #fff;
}
</style>
