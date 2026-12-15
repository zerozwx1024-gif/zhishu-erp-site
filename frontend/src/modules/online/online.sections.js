export const ONLINE_SECTIONS = Object.freeze([
  {
    key: "operations",
    label: "运营工作台",
    description: "集中处理总表、上传店铺、发补货、开广告和上传视频。",
    defaultSheet: "rpa-summary",
    sheets: [
      "rpa-summary",
      "upload-store",
      "restock-test",
      "ad-open",
      "upload-video",
    ],
  },
  {
    key: "ai",
    label: "AI 生成",
    description: "生成、比较并选择商品 Listing 文案。",
    defaultSheet: "temp-sheet",
    sheets: ["temp-sheet"],
  },
  {
    key: "insights",
    label: "数据看板",
    description: "查看自动化反馈走势和商品导入记录。",
    defaultSheet: "rpa-charts",
    sheets: ["rpa-charts", "product-data"],
  },
])

const SECTION_BY_SHEET = new Map(
  ONLINE_SECTIONS.flatMap((section) =>
    section.sheets.map((sheetKey) => [sheetKey, section]),
  ),
)

export function onlineSectionForSheet(sheetKey) {
  return SECTION_BY_SHEET.get(String(sheetKey || "")) || null
}

export function onlineSectionForPath(path) {
  const match = /^\/online\/([^/]+)\/([^/?#]+)/.exec(String(path || ""))
  if (!match) return null
  const section = onlineSectionForSheet(match[2])
  return section
    ? {
        tableKey: match[1],
        sheetKey: match[2],
        section,
        groupKey: `online:${match[1]}:${section.key}`,
      }
    : null
}
