<script setup>
import { ElMessage, ElMessageBox } from "element-plus";
import {
  ArrowDown,
  CircleCheckFilled,
  CircleCloseFilled,
  Clock,
  Connection,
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
import OnlineTableTools from "./OnlineTableTools.vue";
import RpaProductFullDataForm from "./RpaProductFullDataForm.vue";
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
  RPA_PRODUCT_EDIT_SECTIONS,
  applyImageLinksEditorText,
  applyListingPointsEditorText,
  applySamplePointsEditorText,
  applyOwnerRelation,
  applyStoreRelation,
  buildProductEditOptions,
  buildProductEditPayload,
  createProductEditForm,
  imageLinksEditorText,
  isProductEditFieldVisible,
  listingPointsEditorText,
  productEditFieldOrigin,
  productEditFieldHint,
  productEditFieldState,
  productEditRequirementKind,
  productEditSectionErrors,
  productEditRelationWarnings,
  samplePointsEditorText,
  validateProductEditForm,
} from "./rpa-product-edit";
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

const uploadStoreResultColumns = [
  {
    key: "upload_store_result",
    label: "上传店铺结果",
    group: "上传店铺",
    readonly: true,
    readonlySource: "upload_result",
    requirementKind: "rpa-uploaded",
  },
  {
    key: "upload_store_action",
    label: "操作",
    group: "上传店铺",
    type: "action",
    actionKey: "rpa-upload-store",
    actionLabel: "重新上传",
    actionPermission: ONLINE_ACTIONS.uploadStoreReset,
    actionHint: "立即清空当前上传结果，等待 RPA 重新上传",
  },
];
const adOpenActionColumns = [
  {
    key: "ad_open_action",
    label: "操作",
    group: "开广告",
    type: "action",
    actionKey: "ad-open",
    actionLabel: "重新生成",
    actionPermission: ONLINE_ACTIONS.adOpenReset,
    actionHint: "立即清空全部广告创建结果，等待 RPA 重新生成",
  },
];
const uploadVideoResultColumns = [
  {
    key: "upload_video_result",
    label: "上传视频结果",
    group: "上传视频",
    readonly: true,
    readonlySource: "upload_video_result",
    requirementKind: "rpa-uploaded",
  },
  {
    key: "upload_video_action",
    label: "操作",
    group: "上传视频",
    type: "action",
    actionKey: "rpa-upload-video",
    actionLabel: "重新上传",
    actionPermission: ONLINE_ACTIONS.uploadVideoReset,
    actionHint: "立即清空当前上传视频结果，等待 RPA 重新上传",
  },
];
const restockActionColumns = [
  {
    key: "restock_test_action",
    label: "操作",
    group: "发补货测试",
    type: "action",
    actionKey: "rpa-restock",
    actionLabel: "重新生成",
    actionPermission: ONLINE_ACTIONS.restockTestReset,
    actionHint: "立即清空发补货测试结果，等待 RPA 重新生成",
  },
];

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
    "sp_auto_fixed",
    "sp_auto_pick",
    "sp_manual_asin",
    "sp_manual_keyword",
    "sd_asin",
    "sd_audience",
    "sb_video",
  ]),
  ...columnsForGroup("样本来源", ["sample_source"]),
  ...columnsForGroup("商品基础选填数据", [
    "chinese_keyword",
    "english_keyword",
    "brand",
  ]),
  ...columnsForGroup("上传店铺资料", [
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
  productEditColumn("manual_listing_title", "Listing数据"),
  listingPointsEditorColumn,
  productEditColumn("manual_listing_keywords", "Listing数据"),
  ...columnsForGroup(
    "样本ASIN",
    Array.from(
      { length: 7 },
      (_, index) => `sample_asin_${index + 1}`,
    ),
  ),
  ...columnsForGroup("样本内容", ["sample_brand", "sample_title"]),
  { ...samplePointsEditorColumn, group: "样本内容" },
  ...columnsForGroup("原链接数据", [
    "original_asin",
    "original_country",
  ]),
  { ...imageLinksEditorColumn, group: "新品图片" },
  ...columnsForGroup("发补货测试完成数据", ["restock_test_asin"]),
  summaryColumn("id", "总表补充数据"),
  summaryColumn("import_date", "总表补充数据"),
  productEditColumn("upload_video", "总表补充数据"),
  ...columnsForGroup("总表补充数据", [
    "restock_test_fnsku",
    "restock_test_storage_type",
  ]),
  summaryColumn("overall_feedback", "总表补充数据"),
  summaryColumn("feedback:aiListing", "总表补充数据"),
  ...uploadStoreResultColumns,
  summaryColumn("feedback:uploadStore", "上传店铺"),
  summaryColumn("feedback:restockTest", "发补货测试"),
  ...restockActionColumns,
  summaryColumn("ad_feedback", "开广告"),
  ...adOpenActionColumns,
  ...uploadVideoResultColumns,
  summaryColumn("feedback:uploadVideo", "上传视频"),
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
];

const {
  hiddenKeys: summaryHiddenColumns,
  exportHiddenKeys: summaryExportHiddenColumns,
  pinnedKeys: summaryPinnedColumns,
  rightPinnedKeys: summaryRightPinnedColumns,
  columnOrder: summaryColumnOrder,
  defaultPinnedKeys: summaryDefaultPinnedColumns,
  defaultRightPinnedKeys: summaryDefaultRightPinnedColumns,
  defaultColumnOrder: summaryDefaultColumnOrder,
  isVisible: isSummaryColumnVisible,
  fixedPosition: isSummaryColumnFixed,
} = useOnlineTableColumns("rpa-summary-compact-v6", rpaSummaryColumnOptions, {
  defaultPinnedKeys: ["id", "import_date", "msku", "owner_name"],
  defaultColumnOrder: defaultSummaryColumnOrder,
});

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
const searchOptions = [{ label: "MSKU", value: "msku" }];
const filterState = reactive(productBaseFilterState());
const searchType = ref("msku");
const searchText = ref("");
const batchSearchApplied = ref("");
const remoteFilterRows = ref(null);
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
const editActiveSection = ref("product-basic-required");
const editViewMode = ref("details");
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
  searchType.value = "msku";
  searchText.value = "";
  batchSearchApplied.value = "";
}

function handleSearchInput(value) {
  if (value) batchSearchApplied.value = "";
}

onMounted(async () => {
  try {
    remoteFilterRows.value = await fetchAmazonProductFilterOptions();
  } catch {
    remoteFilterRows.value = null;
  }
});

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

const tableRef = ref(null);
watch(
  [
    summaryColumnOrder,
    summaryHiddenColumns,
    summaryPinnedColumns,
    summaryRightPinnedColumns,
    rows,
  ],
  () => {
    void applyTableColumnOrder(
      tableRef,
      rpaSummaryColumnOptions,
      summaryColumnOrder.value,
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
  editActiveSection.value = "product-basic-required";
  editViewMode.value = "details";
  editVisible.value = true;
}

const editOptions = computed(() =>
  buildProductEditOptions(
    remoteFilterRows.value || props.products,
    editingRow.value,
  ),
);

const editErrors = computed(() => validateProductEditForm(editForm));

const visibleEditSections = computed(() =>
  RPA_PRODUCT_EDIT_SECTIONS.map((section) => {
    let fields = section.fields.filter((field) =>
      isProductEditFieldVisible(field.field, editForm),
    );
    if (
      section.key === "manual-listing" &&
      fields.some((field) =>
        listingPointFieldNames.includes(field.field),
      )
    ) {
      const pointField = fields.find(
        (field) => field.field === listingPointFieldNames[0],
      );
      fields = fields.flatMap((field) => {
        if (field.field === listingPointFieldNames[0]) {
          return [
            {
              ...field,
              label: "Listing五点",
              multiline: true,
              rows: 5,
              wide: true,
              editor: "listing-points",
              errorFields: listingPointFieldNames,
            },
          ];
        }
        return listingPointFieldNames.includes(field.field) ? [] : [field];
      });
      if (!pointField) {
        fields = section.fields.filter((field) =>
          isProductEditFieldVisible(field.field, editForm),
        );
      }
    }
    if (
      section.key === "new-images" &&
      fields.some((field) => imageLinkFieldNames.includes(field.field))
    ) {
      const imageField = fields.find(
        (field) => field.field === imageLinkFieldNames[0],
      );
      fields = fields.flatMap((field) => {
        if (field.field === imageLinkFieldNames[0]) {
          return [
            {
              ...field,
              label: "图片链接",
              multiline: true,
              rows: 9,
              wide: true,
              editor: "image-links",
              errorFields: imageLinkFieldNames,
            },
          ];
        }
        return imageLinkFieldNames.includes(field.field) ? [] : [field];
      });
      if (!imageField) {
        fields = section.fields.filter((field) =>
          isProductEditFieldVisible(field.field, editForm),
        );
      }
    }
    return { ...section, fields };
  }).filter((section) => section.fields.length > 0),
);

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
      adColumnTasks.some(
        (task) => text(row?.[task.campaign.feedbackField]),
      )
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
  return rpaUnifiedBaseColumns.map((column) => {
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
    const fieldState = stateField
      ? productEditFieldState(stateField, editForm)
      : { disabled: false };
    const kind = origin || productEditRequirementKind(stateField, editForm);
    const resetGroup = workerResetGroup(stateField, origin);
    return {
      ...column,
      disabled: Boolean(fieldState.disabled || origin),
      hint: origin
        ? origin === "worker-generated"
          ? "该值由 worker 生成，不能直接修改；可清空后重新生成。"
          : "该值由 RPA 上传流程回传，不能直接修改；可清空后重新上传。"
        : productEditFieldHint(stateField, editForm),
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

const editProcessItems = computed(() =>
  RPA_SUMMARY_TASKS.filter((task) =>
    Object.prototype.hasOwnProperty.call(editForm, task.switchField),
  ).map((task) => ({
    key: task.key,
    label: task.label,
    value: editForm[task.switchField] || "关",
  })),
);

const editErrorItems = computed(() =>
  Object.entries(editErrors.value).map(([field, message]) => ({
    field,
    label: RPA_PRODUCT_EDIT_FIELD_META[field]?.label || field,
    message,
  })),
);

const editValidationRows = computed(() => {
  const errorCount = editErrorItems.value.length;
  const status = errorCount ? "需修正" : "可导入";
  return [
    {
      key: "unique",
      label: "唯一键",
      value: `${editForm.msku || "缺少 MSKU"} / ${editForm.store || "缺少店铺"}`,
      state: editForm.msku && editForm.store ? "ready" : "error",
    },
    {
      key: "required",
      label: "必填检查",
      value: errorCount ? `${errorCount} 项待修正` : "通过",
      state: errorCount ? "error" : "ready",
    },
    {
      key: "duplicate",
      label: "重复检查",
      value: "保存时校验 MSKU + 店铺唯一性",
      state: "info",
    },
    {
      key: "dependency",
      label: "联动必填检查",
      value: editErrors.value.sample_source ||
        editErrors.value.restock_test_asin ||
        "按当前流程开关实时校验",
      state:
        editErrors.value.sample_source || editErrors.value.restock_test_asin
          ? "error"
          : "ready",
    },
    {
      key: "format",
      label: "格式检查",
      value:
        editErrors.value.original_asin ||
        editErrors.value.restock_test_asin ||
        "通过",
      state:
        editErrors.value.original_asin || editErrors.value.restock_test_asin
          ? "error"
          : "ready",
    },
    {
      key: "retention",
      label: "数据保留",
      value: "开关切换和保存都不会清空已有数据",
      state: "info",
    },
    {
      key: "import-status",
      label: "导入状态",
      value: status,
      state: errorCount ? "error" : "ready",
    },
    {
      key: "correction",
      label: "修正提示",
      value: errorCount
        ? editErrorItems.value.slice(0, 3).map((item) => item.message).join("；")
        : "自动校验通过",
      state: errorCount ? "error" : "ready",
    },
  ];
});

function editFieldRequirement(field) {
  const kind = productEditRequirementKind(field, editForm);
  return {
    kind,
    ...editRequirementMeta[kind],
  };
}

function editFieldError(field) {
  if (field === listingPointFieldNames[0]) {
    return listingPointFieldNames
      .map((name) => editErrors.value[name])
      .filter(Boolean)
      .join("；");
  }
  if (field === imageLinkFieldNames[0]) {
    return imageLinkFieldNames
      .map((name) => editErrors.value[name])
      .filter(Boolean)
      .join("；");
  }
  return editErrors.value[field] || "";
}

function editFieldDisabled(field) {
  return productEditFieldState(field, editForm).disabled;
}

function editFieldHint(field) {
  return productEditFieldHint(field, editForm);
}

function editSectionErrors(section) {
  if (section.key === "validation") {
    return editErrorItems.value.map((item) => item.message);
  }
  return productEditSectionErrors(section, editErrors.value);
}

function editSectionHasErrors(section) {
  return editSectionErrors(section).length > 0;
}

function editSectionWarningText(section) {
  return `${section.title}还有 ${editSectionErrors(section).length} 个字段需要修正`;
}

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
      successMessage = "发补货测试结果已清空，等待 RPA 重新生成";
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
      successMessage = "广告创建结果已清空，等待 RPA 重新生成";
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
  const section = RPA_PRODUCT_EDIT_SECTIONS.find((item) =>
    item.fields.some((field) => field.field === firstField),
  );
  if (section) editActiveSection.value = section.key;
  editViewMode.value = "details";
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
      :filter-config="filterConfig"
      :options="filterOptions"
      :search-options="searchOptions"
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
      <template #actions>
        <OnlineTableTools
          v-model:hidden-keys="summaryHiddenColumns"
          v-model:export-hidden-keys="summaryExportHiddenColumns"
          v-model:pinned-keys="summaryPinnedColumns"
          v-model:right-pinned-keys="summaryRightPinnedColumns"
          v-model:column-order="summaryColumnOrder"
          :default-pinned-keys="summaryDefaultPinnedColumns"
          :default-right-pinned-keys="summaryDefaultRightPinnedColumns"
          :default-column-order="summaryDefaultColumnOrder"
          :columns="rpaSummaryDialogColumns"
          :rows="rows"
          :total-rows="totalRows"
          :get-value="rpaSummaryExportValue"
          :load-rows="loadExportRows"
          template-key="rpa-summary-compact-v6"
          file-name="全自动化总表"
          sheet-name="总表"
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
      class="rpa-summary-table"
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
        fixed="right"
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
      width="1280px"
      class="rpa-product-edit-dialog"
      align-center
      :close-on-click-modal="false"
    >
      <template #header>
        <div class="rpa-edit-dialog-header">
          <div>
            <span class="rpa-edit-dialog-eyebrow">商品资料</span>
            <h3>
              编辑商品 · {{ editingRow?.msku || "" }} ·
              {{ editingRow?.store || "未设置店铺" }}
            </h3>
            <p>统一编辑商品资料；当前流程不需要的已有数据会保留并显示，所有流程开关可直接调整。</p>
          </div>
        </div>
      </template>

      <div class="rpa-edit-layout">
        <el-form
          label-position="top"
          class="rpa-product-edit-form"
          @submit.prevent
        >
          <div v-if="false" class="rpa-edit-view-switch">
            <button
              type="button"
              :class="{ 'is-active': editViewMode === 'details' }"
              @click="editViewMode = 'details'"
            >
              导入详情
            </button>
            <button
              type="button"
              :class="{ 'is-active': editViewMode === 'all-data' }"
              @click="editViewMode = 'all-data'"
            >
              总表数据
            </button>
          </div>

          <div v-if="editWarnings.length" class="rpa-edit-global-warning">
            <p v-for="warning in editWarnings" :key="warning">
              <el-icon><WarningFilled /></el-icon>
              {{ warning }}
            </p>
          </div>

          <div class="rpa-edit-requirement-legend">
            <span class="is-fixed-required">固定必填</span>
            <span class="is-fixed-optional">固定选填</span>
            <span class="is-fixed-disabled">固定禁用</span>
            <span class="is-dynamic-disabled">当前不需要，可保留</span>
            <span class="is-dynamic-required">动态必填</span>
            <span class="is-dynamic-optional">动态选填</span>
            <span class="is-worker-generated">worker生成</span>
            <span class="is-rpa-uploaded">RPA上传</span>
          </div>

          <template v-if="false">
            <div class="rpa-edit-requirement-legend">
              <span class="is-fixed-required">固定必填</span>
              <span class="is-fixed-optional">固定选填</span>
              <span class="is-fixed-disabled">固定禁用</span>
              <span class="is-dynamic-disabled">当前不需要，可保留</span>
              <span class="is-dynamic-required">动态必填</span>
              <span class="is-dynamic-optional">动态选填</span>
            </div>

            <el-tabs
              v-model="editActiveSection"
              class="rpa-edit-tabs"
            >
              <el-tab-pane
                v-for="(section, sectionIndex) in visibleEditSections"
                :key="section.key"
                :name="section.key"
              >
                <template #label>
                  <span class="rpa-edit-tab-label">
                    {{ section.title }}
                    <small>{{ section.range }}</small>
                  </span>
                  <el-tooltip
                    v-if="editSectionHasErrors(section)"
                    :content="editSectionWarningText(section)"
                    placement="top"
                  >
                    <span
                      class="rpa-edit-tab-warning"
                      role="img"
                      tabindex="0"
                      :aria-label="editSectionWarningText(section)"
                    >
                      <el-icon><WarningFilled /></el-icon>
                    </span>
                  </el-tooltip>
                </template>
                <section class="rpa-edit-section">
                  <div class="rpa-edit-section-heading">
                    <span class="rpa-edit-section-index">
                      {{ String(sectionIndex + 1).padStart(2, "0") }}
                    </span>
                    <div>
                      <h4>
                        {{ section.title }}
                        <small>{{ section.range }}</small>
                      </h4>
                      <p>{{ section.description }}</p>
                    </div>
                  </div>

                  <div
                    v-if="!section.readonly && editSectionErrors(section).length"
                    class="rpa-edit-section-errors"
                  >
                    <p
                      v-for="message in editSectionErrors(section)"
                      :key="message"
                    >
                      <el-icon><WarningFilled /></el-icon>
                      {{ message }}
                    </p>
                  </div>

                  <div
                    v-if="section.readonly"
                    class="rpa-edit-validation-panel"
                  >
                    <div class="rpa-edit-validation-grid">
                      <article
                        v-for="item in editValidationRows"
                        :key="item.key"
                        :class="`is-${item.state}`"
                      >
                        <span>{{ item.label }}</span>
                        <strong>{{ item.value }}</strong>
                      </article>
                    </div>
                    <div v-if="editErrorItems.length" class="rpa-edit-detail-errors">
                      <article
                        v-for="item in editErrorItems"
                        :key="item.field"
                      >
                        <span>{{ item.label }}</span>
                        <p>{{ item.message }}</p>
                      </article>
                    </div>
                  </div>

                  <div
                    v-else
                    class="rpa-edit-field-grid"
                    :class="{
                      'is-three-column':
                        section.layout === 'three',
                    }"
                  >
                    <el-form-item
                      v-for="field in section.fields"
                      :key="field.field"
                      :error="editFieldError(field.field)"
                      :class="{
                        'is-wide-field': field.wide,
                        'is-readonly-field': field.readonly,
                        'is-disabled-field': editFieldDisabled(field.field),
                      }"
                    >
                      <template #label>
                        <span class="rpa-edit-field-label">
                          {{ field.label }}
                          <em
                            :class="editFieldRequirement(field.field).className"
                          >
                            {{ editFieldRequirement(field.field).label }}
                          </em>
                        </span>
                      </template>

                      <el-select
                        v-if="field.type === 'owner'"
                        v-model="editForm.owner_name"
                        filterable
                        allow-create
                        default-first-option
                        clearable
                        placeholder="选择归属人"
                        :disabled="editFieldDisabled(field.field)"
                        @change="changeEditOwner"
                      >
                        <el-option
                          v-for="owner in editOptions.owners"
                          :key="owner"
                          :label="owner"
                          :value="owner"
                        />
                      </el-select>

                      <el-select
                        v-else-if="field.type === 'store'"
                        v-model="editForm.store"
                        filterable
                        allow-create
                        default-first-option
                        clearable
                        placeholder="选择店铺"
                        :disabled="editFieldDisabled(field.field)"
                        @change="changeEditStore"
                      >
                        <el-option
                          v-for="store in editOptions.stores"
                          :key="store"
                          :label="store"
                          :value="store"
                        />
                      </el-select>

                      <el-select
                        v-else-if="field.type === 'select'"
                        v-model="editForm[field.field]"
                        placeholder="请选择"
                        :disabled="editFieldDisabled(field.field)"
                      >
                        <el-option
                          v-for="option in field.options"
                          :key="option"
                          :label="option"
                          :value="option"
                        />
                      </el-select>

                      <el-input-number
                        v-else-if="field.type === 'number'"
                        v-model="editForm[field.field]"
                        :min="field.min ?? 0"
                        :precision="field.field === 'quantity' ? 0 : 2"
                        :controls="false"
                        placeholder="填写数字"
                        :disabled="editFieldDisabled(field.field)"
                      />

                      <el-input
                        v-else-if="field.editor === 'listing-points'"
                        :model-value="editForm[listingPointsEditorField]"
                        type="textarea"
                        :rows="field.rows || 5"
                        :disabled="editFieldDisabled(field.field)"
                        placeholder="每行填写一条五点，共5行"
                        clearable
                        @update:model-value="
                          changeEditField(
                            listingPointsEditorField,
                            $event,
                          )
                        "
                      />

                      <el-input
                        v-else-if="field.editor === 'image-links'"
                        :model-value="editForm[imageLinksEditorField]"
                        type="textarea"
                        :rows="field.rows || 9"
                        :disabled="editFieldDisabled(field.field)"
                        placeholder="每行填写一个图片链接，共9行"
                        clearable
                        @update:model-value="
                          changeEditField(
                            imageLinksEditorField,
                            $event,
                          )
                        "
                      />

                      <el-input
                        v-else
                        v-model="editForm[field.field]"
                        :type="field.multiline ? 'textarea' : 'text'"
                        :rows="field.multiline ? 4 : 1"
                        :readonly="field.readonly"
                        :disabled="editFieldDisabled(field.field)"
                        :placeholder="
                          field.readonly
                            ? '自动带出'
                            : field.placeholder || `填写${field.label}`
                        "
                        clearable
                      >
                        <template v-if="field.readonly" #suffix>
                          <el-icon><Connection /></el-icon>
                        </template>
                      </el-input>

                      <div
                        v-if="editFieldHint(field.field)"
                        class="rpa-edit-field-hint"
                      >
                        {{ editFieldHint(field.field) }}
                      </div>
                    </el-form-item>
                  </div>
                </section>
              </el-tab-pane>
            </el-tabs>
          </template>

          <RpaProductFullDataForm
            v-else
            :form="editForm"
            :row="editingRow"
            :options="editOptions"
            :errors="editErrors"
            :columns="rpaUnifiedEditColumns"
            @field-change="changeEditField"
            @owner-change="changeEditOwner"
            @store-change="changeEditStore"
            @action="performEditGeneratedReset"
          />
        </el-form>

        <aside class="rpa-edit-side">
          <div class="rpa-edit-side-card">
            <div class="rpa-edit-side-title">
              <el-icon><Connection /></el-icon>
              关联校验
            </div>
            <div class="rpa-edit-relation">
              <span>归属人</span>
              <strong>{{ editForm.owner_name || "未设置" }}</strong>
              <el-icon><Connection /></el-icon>
              <span>{{ editForm.department || "部门缺失" }} · {{ editForm.group_name || "组名缺失" }}</span>
            </div>
            <div class="rpa-edit-relation">
              <span>店铺</span>
              <strong>{{ editForm.store || "未设置" }}</strong>
              <el-icon><Connection /></el-icon>
              <span>{{ editForm.country || "国家缺失" }}</span>
            </div>
            <div v-if="editWarnings.length" class="rpa-edit-warning-list">
              <p v-for="warning in editWarnings" :key="warning">
                <el-icon><WarningFilled /></el-icon>
                {{ warning }}
              </p>
            </div>
            <div v-else class="rpa-edit-success-note">
              <el-icon><CircleCheckFilled /></el-icon>
              归属与店铺关系匹配
            </div>
          </div>

          <div class="rpa-edit-side-card">
            <div class="rpa-edit-side-title">
              当前流程开关
            </div>
            <div class="rpa-edit-process-grid">
              <span
                v-for="item in editProcessItems"
                :key="item.key"
                :class="{ 'is-on': item.value === '开' }"
              >
                {{ item.label }}
                <strong>{{ item.value }}</strong>
              </span>
            </div>
            <p class="rpa-edit-side-copy">
              保存时只检查当前流程缺少的数据；当前不需要或额外保留的数据不会被清空。
            </p>
          </div>
        </aside>
      </div>
      <template #footer>
        <div class="rpa-edit-footer">
          <span v-if="Object.keys(editErrors).length" class="rpa-edit-footer-warning">
            还有 {{ Object.keys(editErrors).length }} 个字段需要修正
          </span>
          <span v-else class="rpa-edit-footer-ready">
            资料校验通过
          </span>
          <div>
            <el-button :disabled="editSaving" @click="editVisible = false">
              取消
            </el-button>
            <el-button
              type="primary"
              :loading="editSaving"
              :disabled="Object.keys(editErrors).length > 0"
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

.rpa-summary-table :deep(.el-table__cell) {
  padding: 4px 0;
}

.rpa-summary-table :deep(.el-table__header .el-table__cell) {
  padding: 5px 0;
}

.rpa-summary-table :deep(.cell) {
  padding: 0 6px;
  line-height: 1.35;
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
  padding-right: 32px;
}

.rpa-edit-dialog-eyebrow {
  color: var(--erp-color-primary);
  font-size: 11px;
  font-weight: 700;
  letter-spacing: 0.12em;
}

.rpa-edit-dialog-header h3 {
  margin: 4px 0 6px;
  color: var(--erp-color-text);
  font-size: 20px;
}

.rpa-edit-dialog-header p {
  margin: 0;
  color: var(--erp-color-text-secondary);
  font-size: 12px;
}

.rpa-edit-layout {
  display: grid;
  grid-template-columns: minmax(0, 1fr) 290px;
  gap: 18px;
  height: min(650px, calc(100vh - 250px));
  min-height: 460px;
}

.rpa-product-edit-form {
  display: flex;
  height: 100%;
  min-height: 0;
  min-width: 0;
  flex-direction: column;
  overflow: hidden;
  padding-right: 0;
}

.rpa-edit-view-switch {
  display: inline-flex;
  flex: 0 0 auto;
  align-self: flex-start;
  gap: 4px;
  margin-bottom: 10px;
  padding: 3px;
  border: 1px solid var(--erp-color-border-soft);
  border-radius: 8px;
  background: var(--erp-color-surface-subtle);
}

.rpa-edit-view-switch button {
  padding: 6px 16px;
  border: 0;
  border-radius: 6px;
  background: transparent;
  color: var(--erp-color-text-secondary);
  font: inherit;
  font-size: 12px;
  font-weight: 600;
  cursor: pointer;
}

.rpa-edit-view-switch button.is-active {
  background: var(--erp-color-surface);
  color: var(--erp-color-primary);
  box-shadow: 0 1px 3px rgba(15, 23, 42, 0.12);
}

.rpa-edit-requirement-legend {
  display: flex;
  flex: 0 0 auto;
  flex-wrap: wrap;
  gap: 7px;
  margin-bottom: 10px;
}

.rpa-edit-requirement-legend span {
  padding: 3px 8px;
  border-radius: 999px;
  font-size: 11px;
  font-weight: 600;
}

.rpa-edit-global-warning {
  flex: 0 0 auto;
  margin-bottom: 10px;
  padding: 8px 10px;
  border: 1px solid #fde68a;
  border-radius: var(--erp-radius-sm);
  background: #fffbeb;
}

.rpa-edit-global-warning p {
  display: flex;
  gap: 6px;
  margin: 0;
  color: #b45309;
  font-size: 12px;
}

.rpa-edit-global-warning p + p {
  margin-top: 4px;
}

.rpa-edit-tabs {
  display: flex;
  min-height: 0;
  flex: 1 1 auto;
  flex-direction: column;
}

.rpa-edit-tabs :deep(.el-tabs__header) {
  flex: 0 0 auto;
  margin-bottom: var(--erp-space-3);
}

.rpa-edit-tabs :deep(.el-tabs__nav-wrap),
.rpa-edit-tabs :deep(.el-tabs__nav-scroll) {
  overflow: visible;
}

.rpa-edit-tabs :deep(.el-tabs__nav-wrap) {
  padding: 0;
}

.rpa-edit-tabs :deep(.el-tabs__nav) {
  box-sizing: border-box;
  display: grid;
  float: none;
  grid-template-columns: repeat(3, minmax(0, 1fr));
  gap: 7px;
  transform: none !important;
  white-space: normal;
}

.rpa-edit-tab-warning {
  display: inline-flex;
  width: 18px;
  height: 18px;
  flex: 0 0 18px;
  align-items: center;
  justify-content: center;
  border-radius: 50%;
  background: #fef3c7;
  color: #b45309;
  cursor: help;
  outline: none;
}

.rpa-edit-tab-warning:focus-visible {
  box-shadow: 0 0 0 2px rgba(180, 83, 9, 0.24);
}

.rpa-edit-tab-warning .el-icon {
  font-size: 14px;
}

.rpa-edit-tabs :deep(.el-tabs__nav-wrap::after) {
  height: 1px;
  background: var(--erp-color-border-soft);
}

.rpa-edit-tabs :deep(.el-tabs__header .el-tabs__nav > .el-tabs__item) {
  display: flex;
  justify-content: space-between;
  gap: 8px;
  min-height: 42px;
  height: auto;
  margin: 0;
  padding: 6px 10px;
  border: 1px solid var(--erp-color-border-soft);
  border-radius: var(--erp-radius-sm);
  background: #fff;
  color: var(--erp-color-text-secondary);
  font-size: 11px;
  font-weight: var(--erp-font-weight-medium);
  white-space: normal;
}

.rpa-edit-tabs
  :deep(.el-tabs__header .el-tabs__nav > .el-tabs__item.is-active) {
  border-color: color-mix(
    in srgb,
    var(--erp-color-primary) 45%,
    var(--erp-color-border-soft)
  );
  background: var(--erp-color-primary-soft);
  color: var(--erp-color-primary);
  font-weight: var(--erp-font-weight-semibold);
}

.rpa-edit-tabs :deep(.el-tabs__active-bar) {
  display: none;
}

.rpa-edit-tabs :deep(.el-tabs__nav-prev),
.rpa-edit-tabs :deep(.el-tabs__nav-next) {
  display: none;
}

.rpa-edit-tabs :deep(.el-tabs__content) {
  min-height: 0;
  flex: 1 1 auto;
  overflow-x: hidden;
  overflow-y: auto;
  padding-right: 0;
  scrollbar-gutter: stable;
}

.rpa-edit-tabs :deep(.el-tab-pane) {
  min-height: 100%;
}

.rpa-edit-tab-label {
  display: inline-flex;
  align-items: center;
  flex-wrap: wrap;
  gap: 5px;
  line-height: 1.35;
  white-space: normal;
}

.rpa-edit-tab-label small,
.rpa-edit-section-heading h4 small {
  color: var(--erp-color-text-muted);
  font-size: 10px;
  font-weight: 500;
}

.rpa-edit-section {
  min-height: 100%;
  padding: 16px;
  border: 1px solid var(--erp-color-border-soft);
  border-radius: var(--erp-radius-md);
  background: #fff;
}

.rpa-edit-section + .rpa-edit-section {
  margin-top: 12px;
}

.rpa-edit-section-heading {
  display: flex;
  align-items: flex-start;
  gap: 12px;
  margin-bottom: 14px;
  padding-bottom: 12px;
  border-bottom: 1px solid var(--erp-color-border-soft);
}

.rpa-edit-section-index {
  display: inline-grid;
  flex: 0 0 30px;
  width: 30px;
  height: 30px;
  place-items: center;
  border-radius: 9px;
  background: var(--erp-color-primary-soft);
  color: var(--erp-color-primary);
  font-size: 11px;
  font-weight: 700;
}

.rpa-edit-section-heading h4 {
  margin: 1px 0 4px;
  color: var(--erp-color-text);
  font-size: 14px;
}

.rpa-edit-section-heading p {
  margin: 0;
  color: var(--erp-color-text-secondary);
  font-size: 12px;
  line-height: 1.55;
}

.rpa-edit-field-grid {
  display: grid;
  grid-template-columns: repeat(2, minmax(0, 1fr));
  gap: 2px 14px;
}

.rpa-edit-field-grid.is-three-column {
  grid-template-columns: repeat(3, minmax(0, 1fr));
}

.rpa-edit-field-grid .is-wide-field {
  grid-column: 1 / -1;
}

.rpa-edit-field-label {
  display: inline-flex;
  align-items: center;
  gap: 7px;
  color: var(--erp-color-text);
  font-weight: 600;
}

.rpa-edit-field-label em {
  padding: 1px 5px;
  border-radius: 4px;
  font-size: 10px;
  font-style: normal;
  font-weight: 500;
}

.rpa-edit-field-label em.is-fixed-required,
.rpa-edit-requirement-legend .is-fixed-required {
  background: #fef2f2;
  color: #dc2626;
}

.rpa-edit-field-label em.is-fixed-optional,
.rpa-edit-requirement-legend .is-fixed-optional {
  background: #eef2f7;
  color: #475569;
}

.rpa-edit-field-label em.is-fixed-disabled,
.rpa-edit-requirement-legend .is-fixed-disabled {
  background: #e5e7eb;
  color: #4b5563;
}

.rpa-edit-field-label em.is-dynamic-required,
.rpa-edit-requirement-legend .is-dynamic-required {
  background: #fff7ed;
  color: #c2410c;
}

.rpa-edit-field-label em.is-dynamic-optional,
.rpa-edit-requirement-legend .is-dynamic-optional {
  background: #ecfdf5;
  color: #047857;
}

.rpa-edit-field-label em.is-dynamic-disabled,
.rpa-edit-requirement-legend .is-dynamic-disabled {
  background: #f3f4f6;
  color: #6b7280;
}

.rpa-edit-field-label em.is-worker-generated,
.rpa-edit-requirement-legend .is-worker-generated {
  background: #eff6ff;
  color: #1d4ed8;
}

.rpa-edit-field-label em.is-rpa-uploaded,
.rpa-edit-requirement-legend .is-rpa-uploaded {
  background: #f5f3ff;
  color: #6d28d9;
}

.rpa-edit-section-errors {
  margin: 0 0 12px;
  padding: 9px 11px;
  border: 1px solid #fde68a;
  border-radius: var(--erp-radius-sm);
  background: #fffbeb;
}

.rpa-edit-section-errors p {
  display: flex;
  align-items: flex-start;
  gap: 6px;
  margin: 0;
  color: #b45309;
  font-size: 12px;
  line-height: 1.5;
}

.rpa-edit-section-errors p + p {
  margin-top: 4px;
}

.rpa-edit-validation-panel {
  display: grid;
  gap: 14px;
}

.rpa-edit-validation-grid {
  display: grid;
  grid-template-columns: repeat(4, minmax(0, 1fr));
  gap: 10px;
}

.rpa-edit-validation-grid article {
  min-height: 76px;
  padding: 12px;
  border: 1px solid var(--erp-color-border-soft);
  border-radius: var(--erp-radius-sm);
  background: #fff;
}

.rpa-edit-validation-grid span {
  display: block;
  color: var(--erp-color-text-muted);
  font-size: 11px;
}

.rpa-edit-validation-grid strong {
  display: block;
  margin-top: 8px;
  color: var(--erp-color-text);
  font-size: 12px;
  font-weight: 600;
  line-height: 1.55;
  overflow-wrap: anywhere;
}

.rpa-edit-validation-grid article.is-ready {
  border-color: #bbf7d0;
  background: #f0fdf4;
}

.rpa-edit-validation-grid article.is-ready strong {
  color: #15803d;
}

.rpa-edit-validation-grid article.is-error {
  border-color: #fecaca;
  background: #fef2f2;
}

.rpa-edit-validation-grid article.is-error strong {
  color: #b91c1c;
}

.rpa-edit-validation-grid article.is-info {
  background: #f8fafc;
}

.rpa-edit-detail-errors {
  display: grid;
  gap: 7px;
}

.rpa-edit-detail-errors article {
  display: grid;
  grid-template-columns: 140px minmax(0, 1fr);
  gap: 10px;
  padding: 9px 11px;
  border: 1px solid #fecaca;
  border-radius: var(--erp-radius-sm);
  background: #fff7f7;
}

.rpa-edit-detail-errors span {
  color: #991b1b;
  font-size: 12px;
  font-weight: 600;
}

.rpa-edit-detail-errors p {
  margin: 0;
  color: #b91c1c;
  font-size: 12px;
}

.rpa-product-edit-form :deep(.el-form-item) {
  margin-bottom: 13px;
}

.rpa-product-edit-form :deep(.el-form-item__label) {
  height: auto;
  margin-bottom: 6px;
  line-height: 1.35;
}

.rpa-product-edit-form :deep(.el-select),
.rpa-product-edit-form :deep(.el-input-number),
.rpa-product-edit-form :deep(.el-input) {
  width: 100%;
}

.rpa-product-edit-form :deep(.is-readonly-field .el-input__wrapper) {
  background: var(--erp-color-surface-subtle);
}

.rpa-product-edit-form :deep(.is-disabled-field .el-input__wrapper),
.rpa-product-edit-form :deep(.is-disabled-field .el-select__wrapper),
.rpa-product-edit-form :deep(.is-disabled-field .el-input-number) {
  background: var(--erp-color-surface-subtle);
}

.rpa-edit-field-hint {
  margin-top: 5px;
  color: var(--erp-color-text-muted);
  font-size: 11px;
  line-height: 1.4;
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
  gap: 7px;
  margin-bottom: 10px;
  color: var(--erp-color-text);
  font-size: 13px;
  font-weight: 700;
}

.rpa-edit-side-title .el-icon {
  color: var(--erp-color-primary);
}

.rpa-edit-relation {
  display: grid;
  grid-template-columns: 1fr auto;
  align-items: center;
  gap: 4px 8px;
  padding: 9px 10px;
  border-radius: 6px;
  background: #fff;
  font-size: 11px;
}

.rpa-edit-relation + .rpa-edit-relation {
  margin-top: 7px;
}

.rpa-edit-relation > span:first-child {
  color: var(--erp-color-text-muted);
}

.rpa-edit-relation > strong {
  color: var(--erp-color-text);
  font-size: 12px;
}

.rpa-edit-relation > .el-icon {
  color: var(--erp-color-primary);
}

.rpa-edit-relation > span:last-child {
  color: var(--erp-color-text-secondary);
  text-align: right;
}

.rpa-edit-warning-list {
  margin-top: 10px;
  padding: 9px 10px;
  border-radius: 6px;
  background: #fffbeb;
}

.rpa-edit-warning-list p {
  display: flex;
  align-items: flex-start;
  gap: 6px;
  margin: 0;
  color: #92400e;
  font-size: 11px;
  line-height: 1.55;
}

.rpa-edit-warning-list p + p {
  margin-top: 5px;
}

.rpa-edit-warning-list .el-icon {
  flex: 0 0 auto;
  margin-top: 2px;
}

.rpa-edit-success-note {
  display: flex;
  align-items: center;
  gap: 6px;
  margin-top: 10px;
  color: #15803d;
  font-size: 11px;
}

.rpa-edit-side-copy {
  margin: 0;
  color: var(--erp-color-text-secondary);
  font-size: 11px;
  line-height: 1.6;
}

.rpa-edit-side-copy strong {
  color: var(--erp-color-text);
}

.rpa-edit-process-grid {
  display: grid;
  grid-template-columns: 1fr 1fr;
  gap: 5px;
  margin-bottom: 10px;
}

.rpa-edit-process-grid > span {
  display: flex;
  align-items: center;
  justify-content: space-between;
  gap: 6px;
  padding: 5px 7px;
  border: 1px solid var(--erp-color-border);
  border-radius: 5px;
  background: #fff;
  color: var(--erp-color-text-secondary);
  font-size: 10px;
}

.rpa-edit-process-grid strong {
  color: var(--erp-color-text-muted);
}

.rpa-edit-process-grid > span.is-on {
  border-color: #bbf7d0;
  background: #f0fdf4;
}

.rpa-edit-process-grid > span.is-on strong {
  color: #15803d;
}

.rpa-edit-footer {
  display: flex;
  align-items: center;
  justify-content: space-between;
  gap: 16px;
}

.rpa-edit-footer > div {
  display: flex;
  gap: 8px;
}

.rpa-edit-footer-warning {
  color: #b45309;
  font-size: 12px;
}

.rpa-edit-footer-ready {
  color: #15803d;
  font-size: 12px;
}

@media (max-width: 980px) {
  .rpa-edit-layout {
    grid-template-columns: 1fr;
    max-height: calc(100vh - 250px);
  }

  .rpa-edit-side {
    display: grid;
    grid-template-columns: repeat(2, minmax(0, 1fr));
  }
}

@media (max-width: 680px) {
  .rpa-edit-dialog-header {
    flex-direction: column;
  }

  .rpa-edit-field-grid {
    grid-template-columns: 1fr;
  }

  .rpa-edit-side {
    grid-template-columns: 1fr;
  }

  .rpa-edit-tabs :deep(.el-tabs__nav),
  .rpa-edit-validation-grid {
    grid-template-columns: repeat(2, minmax(0, 1fr));
  }

  .rpa-edit-footer {
    align-items: stretch;
    flex-direction: column;
  }

  .rpa-edit-footer > div {
    justify-content: flex-end;
  }
}
</style>

<style>
.rpa-product-edit-dialog {
  max-width: calc(100vw - 32px);
  margin-top: 3vh !important;
  margin-bottom: 3vh !important;
}

.rpa-product-edit-dialog .el-dialog__body {
  overflow: hidden;
}

.rpa-product-edit-dialog .el-dialog__footer {
  padding-top: 12px;
  border-top: 1px solid var(--erp-color-border-soft);
  background: #fff;
}
</style>
