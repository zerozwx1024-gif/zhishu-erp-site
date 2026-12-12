import { describe, expect, it } from "vitest"

import {
  ONLINE_COLUMN_GROUP_ORDER,
  onlineColumnGroup,
  onlineColumnGroupRank,
  onlineColumnGroups,
} from "./online-column-groups"

describe("online column groups", () => {
  it("follows the import template merged sections", () => {
    expect(onlineColumnGroup({ key: "msku", label: "MSKU" })).toBe(
      "商品基础",
    )
    expect(
      onlineColumnGroup({ key: "data:N", label: "长(cm)" }),
    ).toBe("物流尺寸")
    expect(
      onlineColumnGroup({ key: "data:R", label: "数量" }),
    ).toBe("产品属性")
    expect(
      onlineColumnGroup({
        key: "listing_point:1",
        label: "五点1",
      }),
    ).toBe("手动 Listing 数据")
    expect(
      onlineColumnGroup({
        key: "data:AG",
        label: "样本 ASIN 1",
      }),
    ).toBe("样本数据")
    expect(
      onlineColumnGroup({
        key: "data:AV",
        label: "手动上传图片 1",
      }),
    ).toBe("手动上传店铺图片")
    expect(
      onlineColumnGroup({ key: "image:1", label: "图片1" }),
    ).toBe("图片数据")
    expect(
      onlineColumnGroup({
        key: "restock_asin",
        label: "ASIN",
      }),
    ).toBe("发补货测试数据")
    expect(
      onlineColumnGroup({
        key: "switch:aiListing",
        label: "AI写Listing-开关",
      }),
    ).toBe("流程开关")
    expect(
      onlineColumnGroup({
        key: "condition:spAutoPick",
        label: "SP-自动-捡-广告创建条件",
      }),
    ).toBe("创建条件")
    expect(
      onlineColumnGroup({
        key: "result:spAutoPick",
        label: "SP-自动-捡-广告创建结果",
      }),
    ).toBe("创建反馈")
  })

  it("groups fields that cannot match the template by type", () => {
    expect(
      onlineColumnGroup({ key: "import_date", label: "导入日期" }),
    ).toBe("商品基础")
    expect(
      onlineColumnGroup({
        key: "feedback:uploadStore",
        label: "上传店铺-反馈",
      }),
    ).toBe("运行反馈")
    expect(
      onlineColumnGroup({ key: "actions", label: "操作" }),
    ).toBe("操作")
    expect(
      onlineColumnGroup({ key: "custom", label: "自定义字段" }),
    ).toBe("其他信息")
  })

  it("keeps visible groups in template order", () => {
    expect(
      onlineColumnGroupRank({
        key: "feedback:aiListing",
        label: "反馈",
      }),
    ).toBeLessThan(
      onlineColumnGroupRank({ key: "actions", label: "操作" }),
    )
    expect(ONLINE_COLUMN_GROUP_ORDER.slice(0, 8)).toEqual([
      "基础数据",
      "上传数据",
      "产品属性",
      "Listing数据",
      "图片链接",
      "流程开关",
      "运行反馈",
      "发补货测试数据",
    ])
    expect(ONLINE_COLUMN_GROUP_ORDER.at(-1)).toBe("其他信息")
    expect(
      onlineColumnGroup({
        key: "custom-column",
        label: "自定义字段",
        group: "上传数据",
      }),
    ).toBe("上传数据")
  })

  it("supports route-specific group order and shared fields", () => {
    const sharedColumn = {
      key: "original_link",
      label: "原链接网址",
      groups: ["原链接数据", "运行反馈"],
      groupRanks: {
        原链接数据: 1,
        运行反馈: 3,
      },
    }
    expect(onlineColumnGroups(sharedColumn)).toEqual([
      "原链接数据",
      "运行反馈",
    ])
    expect(
      onlineColumnGroupRank(sharedColumn, "原链接数据"),
    ).toBe(1)
    expect(
      onlineColumnGroupRank(sharedColumn, "运行反馈"),
    ).toBe(3)
  })
})
