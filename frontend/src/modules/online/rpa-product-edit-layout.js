export const RPA_EDIT_SECTIONS = Object.freeze([
  {
    key: "product",
    label: "商品资料",
    description: "维护基础信息、上架规格、产品属性、Listing 与样本",
    groups: [
      "商品基础必填数据",
      "商品基础选填数据",
      "上传店铺资料",
      "产品属性",
      "原链接数据",
      "新品图片",
      "Listing数据",
      "样本ASIN",
      "样本内容",
    ],
  },
  {
    key: "workflow",
    label: "流程配置",
    description: "选择需要执行的流程和 AI 样本来源",
    groups: ["流程开关", "样本来源"],
  },
  {
    key: "results",
    label: "运行结果",
    description: "查看任务回传、运行反馈和重新生成入口",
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

const GROUP_TO_SECTION = new Map(
  RPA_EDIT_SECTIONS.flatMap((section) =>
    section.groups.map((group) => [group, section.key]),
  ),
)

export function rpaEditSectionKey(column = {}) {
  return GROUP_TO_SECTION.get(column.group) || "results"
}

export function rpaIsArchivedEditColumn(column = {}) {
  return column.requirement?.kind === "dynamic-disabled"
}
