import { describe, expect, it } from "vitest";

import {
  adColumnTasks,
  adSummaryTasks,
  buildFullDataColumn,
  coreSummaryTasks,
  defaultSummaryColumnOrder,
  imageLinkFieldNames,
  keepGroupedAdColumnAfterCoreSwitches,
  MANUAL_LISTING_FIELD_NAMES,
  rpaFullDataColumns,
  rpaSummaryColumnOptions,
  rpaSummaryDialogColumns,
  rpaUnifiedBaseColumns,
  summaryAdTaskLabel,
  summaryColumnWidthDefaults,
  summarySwitchColumnLabel,
  summaryTaskLabel,
  videoSummaryTasks,
} from "./rpa-summary-columns";

describe("RPA summary column metadata", () => {
  it("keeps the compact column options and dialog projection stable", () => {
    expect(rpaSummaryColumnOptions).toHaveLength(62);
    expect(new Set(rpaSummaryColumnOptions.map((column) => column.key)).size)
      .toBe(rpaSummaryColumnOptions.length);
    expect(rpaSummaryColumnOptions.slice(0, 3)).toEqual([
      { key: "id", label: "ID", group: "基础数据" },
      { key: "import_date", label: "导入日期", group: "基础数据" },
      { key: "msku", label: "MSKU", group: "基础数据" },
    ]);
    expect(rpaSummaryColumnOptions.slice(-3)).toEqual([
      { key: "restock_fnsku", label: "FNSKU", group: "发补货测试数据" },
      { key: "restock_storage", label: "仓储类型", group: "发补货测试数据" },
      { key: "actions", label: "操作", group: "操作" },
    ]);
    expect(rpaSummaryDialogColumns).toEqual(
      rpaSummaryColumnOptions.filter((column) => column.key !== "ad_switch"),
    );
  });

  it("preserves task grouping and special column labels", () => {
    expect(adSummaryTasks.every((task) => task.kind === "adOpen")).toBe(true);
    expect(adColumnTasks.every((task) => task.kind === "adOpen")).toBe(true);
    expect(videoSummaryTasks.every((task) => task.kind === "uploadVideo"))
      .toBe(true);
    expect(
      coreSummaryTasks.every(
        (task) => task.kind !== "adOpen" && task.kind !== "uploadVideo",
      ),
    ).toBe(true);
    expect(
      summaryTaskLabel({
        key: "spManualAsin",
        label: "原始标签",
      }),
    ).toBe("SP-手动-捡-asin品类");
    expect(summarySwitchColumnLabel({ key: "sbVideo", label: "SB-视频" }))
      .toBe("SB-视频（暂不允许填写）");
    expect(summaryAdTaskLabel({ key: "sbVideo", label: "SB-视频" }))
      .toBe("SB-视频");
  });

  it("keeps the full-data editor columns and readonly projections stable", () => {
    const byKey = new Map(
      rpaFullDataColumns.map((column) => [column.key, column]),
    );

    expect(byKey.get("id")).toMatchObject({
      readonly: true,
      readonlySource: "id",
    });
    expect(byKey.get("import_date")).toMatchObject({
      readonly: true,
      readonlySource: "importDate",
    });
    expect(byKey.has("actions")).toBe(false);
    expect(byKey.has("listing_points_editor")).toBe(true);
    expect(byKey.has("image_links_editor")).toBe(true);
    expect(byKey.has("listing_point:2")).toBe(false);
    expect(byKey.has("image:2")).toBe(false);
    expect(byKey.get("switch:sbVideo")).toMatchObject({
      readonly: true,
      literalValue: "暂不允许填写",
    });
  });

  it("keeps unified edit columns and form field boundaries stable", () => {
    const keys = rpaUnifiedBaseColumns.map((column) => column.key);

    expect(keys).toContain("sample_points_editor");
    expect(keys).toContain("listing_points_editor");
    expect(keys).toContain("image_links_editor");
    expect(keys).toContain("business:uploadStore:result");
    expect(keys).toContain("business:uploadStore:retry");
    expect(keys).toContain("business:adOpen:result");
    expect(keys).toContain("business:uploadVideo:retry");
    expect(imageLinkFieldNames).toHaveLength(9);
    expect(MANUAL_LISTING_FIELD_NAMES.has("manual_listing_title")).toBe(true);
    expect(MANUAL_LISTING_FIELD_NAMES.has("manual_listing_keywords")).toBe(
      true,
    );
    expect(MANUAL_LISTING_FIELD_NAMES.has("manual_listing_point_5")).toBe(true);
  });

  it("keeps default order and width metadata aligned with the displayed columns", () => {
    expect(defaultSummaryColumnOrder).toEqual(
      rpaSummaryColumnOptions.map((column) => column.key),
    );
    expect(summaryColumnWidthDefaults).toMatchObject({
      id: 45,
      msku: 150,
      "listing_point:1": 140,
      "image:9": 140,
      "switch:aiListing": 120,
      "feedback:aiListing": 120,
      actions: 90,
    });
  });

  it("keeps the ad switch grouped after the last core switch", () => {
    expect(
      keepGroupedAdColumnAfterCoreSwitches([
        "id",
        "switch:aiListing",
        "msku",
        "ad_switch",
        "switch:uploadStore",
        "actions",
      ]),
    ).toEqual([
      "id",
      "switch:aiListing",
      "msku",
      "switch:uploadStore",
      "ad_switch",
      "actions",
    ]);
    expect(keepGroupedAdColumnAfterCoreSwitches(["id", "actions"])).toEqual([
      "ad_switch",
      "id",
      "actions",
    ]);
  });

  it("keeps the disabled SB-video column projection readonly by task key", () => {
    expect(buildFullDataColumn({ key: "switch:sbVideo" })).toMatchObject({
      key: "switch:sbVideo",
      readonly: true,
      literalValue: "暂不允许填写",
    });
    expect(buildFullDataColumn(null)).toBeNull();
  });
});
