export const RPA_EDIT_SECTIONS = Object.freeze([
  {
    key: "required-basic",
    label: "商品基础必填数据",
    description: "MSKU、归属人、店铺及新/老品等固定必填信息。",
    groups: ["商品基础必填数据"],
  },
  {
    key: "flows",
    label: "流程开关",
    description: "控制 AI、上传店铺、发补货、广告和视频流程。",
    groups: ["流程开关"],
  },
  {
    key: "optional-basic",
    label: "商品基础选填数据",
    description: "关键词和品牌会跟随当前流程动态变为必填或选填。",
    groups: ["商品基础选填数据"],
  },
  {
    key: "setup",
    label: "上架数据",
    description: "类目、售价、包装尺寸和重量。",
    groups: ["上架数据"],
  },
  {
    key: "attributes",
    label: "产品属性",
    description: "生成 Listing Prompt 时使用，不影响其他流程。",
    groups: ["产品属性"],
  },
  {
    key: "samples",
    label: "样本与采集",
    description: "按样本来源填写样本 ASIN，或直接提供一份样本数据。",
    groups: ["样本与采集"],
  },
  {
    key: "listing",
    label: "Listing 文案",
    description: "AI 关闭且上传开启时人工填写；AI 开启时显示 Worker 结果。",
    groups: ["Listing 文案"],
  },
  {
    key: "images",
    label: "图片与链接",
    description: "新品填写图片链接；老品填写原链接，由 Worker 或 RPA 抓取。",
    groups: ["图片与链接"],
  },
  {
    key: "feedback",
    label: "总表反馈结果",
    description: "与反馈数据看板一致的总表实时反馈结果。",
    groups: ["总表反馈结果"],
  },
  {
    key: "business",
    label: "业务执行与重试",
    description: "四个业务表的结果、重试入口及上传文件名、发补货补充信息。",
    groups: ["业务执行与重试"],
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
