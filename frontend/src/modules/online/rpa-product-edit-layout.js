export const RPA_EDIT_SECTIONS = Object.freeze([
  {
    key: "basic",
    label: "基本信息",
    description: "维护商品身份、归属关系和经营关键词",
    groups: ["商品基础必填数据", "商品基础选填数据"],
  },
  {
    key: "workflow",
    label: "流程开关",
    description: "直接点选要执行的上传、补货和广告流程",
    groups: ["流程开关", "样本来源"],
  },
  {
    key: "store",
    label: "上架资料",
    description: "补充上传规格、产品属性、原链接和图片",
    groups: ["上传店铺资料", "产品属性", "原链接数据", "新品图片"],
  },
  {
    key: "content",
    label: "AI 与 Listing",
    description: "编辑 Listing 文案、样本 ASIN 和样本内容",
    groups: ["Listing数据", "样本ASIN", "样本内容"],
  },
  {
    key: "results",
    label: "发补货与结果",
    description: "查看回传结果、运行反馈和重新生成入口",
    groups: [
      "发补货测试完成数据",
      "总表补充数据",
      "上传店铺",
      "发补货测试",
      "开广告",
      "上传视频",
    ],
  },
])

const SUBSECTION_META = Object.freeze({
  "商品基础必填数据": {
    title: "身份与归属",
    description: "MSKU、归属人、店铺和新/老品为固定必填；部门和组别会自动带出。",
  },
  "商品基础选填数据": {
    title: "经营关键词",
    description: "关键词和品牌会跟随当前流程自动切换为必填或选填。",
  },
  "流程开关": {
    title: "流程选择",
    description: "点击卡片即可切换开关；关闭流程不会清空已有数据。",
  },
  样本来源: {
    title: "AI 样本来源",
    description: "AI 写 Listing 开启后，选择从样本 ASIN 抓取或直接提供样本。",
  },
  上传店铺资料: {
    title: "上传规格",
    description: "上传店铺开启时，类目、售价和包装数据会动态变为必填。",
  },
  产品属性: {
    title: "产品属性",
    description: "七项属性始终可选，不会阻塞其他流程。",
  },
  原链接数据: {
    title: "老品原链接",
    description: "上传店铺且商品为老品时，填写原链接 ASIN 和国家。",
  },
  新品图片: {
    title: "新品图片",
    description: "每行填写一个图片链接；第一条是新品主图。",
  },
  Listing数据: {
    title: "Listing 文案",
    description: "人工编辑或查看 Worker 回传的标题、五点和 ST 词。",
  },
  样本ASIN: {
    title: "样本 ASIN",
    description: "按国家填写样本位；样本 ASIN 抓取模式下至少填写一个有效 ASIN。",
  },
  样本内容: {
    title: "样本内容",
    description: "直接提供样本时填写品牌、标题和五点；五点按行拆分。",
  },
  发补货测试完成数据: {
    title: "发补货测试数据",
    description: "发补货开启时由 RPA 回写；独立广告流程可能需要手动补充 ASIN。",
  },
  总表补充数据: {
    title: "标识与运行反馈",
    description: "只读标识、综合反馈和 AI 流程运行状态。",
  },
  上传店铺: {
    title: "上传店铺结果",
    description: "查看上传结果，或在需要时清空结果并重新上传。",
  },
  发补货测试: {
    title: "发补货测试结果",
    description: "查看发补货测试状态，或重新生成测试结果。",
  },
  开广告: {
    title: "广告创建结果",
    description: "查看全部广告创建反馈，或统一重置等待重新生成。",
  },
  上传视频: {
    title: "视频上传结果",
    description: "查看视频上传反馈，或清空结果并重新上传。",
  },
})

const GROUP_TO_SECTION = new Map(
  RPA_EDIT_SECTIONS.flatMap((section) =>
    section.groups.map((group) => [group, section.key]),
  ),
)

export function rpaEditSectionKey(column = {}) {
  return GROUP_TO_SECTION.get(column.group) || "results"
}

export function rpaEditSubsectionMeta(group = "") {
  return {
    key: group,
    title: SUBSECTION_META[group]?.title || group || "其他信息",
    description: SUBSECTION_META[group]?.description || "",
  }
}

export function rpaIsArchivedEditColumn(column = {}) {
  return column.requirement?.kind === "dynamic-disabled"
}
