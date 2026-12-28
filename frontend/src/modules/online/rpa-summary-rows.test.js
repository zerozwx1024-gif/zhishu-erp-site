import { describe, expect, it } from "vitest";

import {
  adColumnTasks,
} from "./rpa-summary-columns";
import {
  adFeedbackLabelForRow,
  adSwitchSummaryForRow,
  buildRpaSummaryExportValue,
  buildRpaSummaryRow,
  countEnabledAdTasks,
  imageLinks,
  listingKeywords,
  listingPoints,
  overallFeedbackLabel,
  summaryListingKeywords,
  summaryListingPoints,
  switchKey,
  text,
} from "./rpa-summary-rows";

describe("RPA summary row projections", () => {
  it("keeps text, switch keys and listing projections stable", () => {
    expect(text(null)).toBe("");
    expect(text(" value ")).toBe("value");
    expect(switchKey({ id: 7 }, { key: "aiListing" })).toBe("7:aiListing");
    expect(
      summaryListingPoints({
        upload_listing: {
          bullets: [" one ", "two"],
        },
      }),
    ).toEqual(["one", "two", "", "", ""]);
    expect(
      listingPoints({
        points: ["point-1"],
        bullets: ["bullet-1"],
      }),
    ).toEqual(["bullet-1", "", "", "", ""]);
    expect(
      summaryListingKeywords({
        upload_listing: { keywords: [" key-1 ", "key-2"] },
      }),
    ).toBe("key-1、key-2");
    expect(listingKeywords({ keywords: "key-1\n key-2 " }))
      .toBe("key-1、key-2");
    expect(imageLinks({ image_links: [" image-1 "] })).toEqual([
      "image-1",
      "",
      "",
      "",
      "",
      "",
      "",
      "",
      "",
    ]);
  });

  it("keeps the summary row projection and feedback maps stable", () => {
    const row = {
      id: 11,
      date_time: "2026/1/2",
      upload_listing: {
        title: " Listing title ",
        bullets: [" one ", "two"],
        keywords: ["key-1", "key-2"],
      },
      image_links: ["image-1"],
    };
    const projected = buildRpaSummaryRow(row, Date.now(), () => "关");

    expect(projected.id).toBe(11);
    expect(projected.importDate).toBe("2026-01-02");
    expect(projected.listingTitle).toBe("Listing title");
    expect(projected.listingPoints).toEqual(["one", "two", "", "", ""]);
    expect(projected.listingKeywords).toBe("key-1、key-2");
    expect(projected.imageLinks[0]).toBe("image-1");
    expect(Object.keys(projected.feedbacks).length).toBeGreaterThan(0);
    expect(projected.overallFeedback).toBe("");
    expect(projected.adOverallFeedback).toBe("未开启");
  });

  it("keeps export mappings for listing, switch, feedback and metadata", () => {
    const row = {
      id: 12,
      date_time: "2026/1/2",
      upload_listing: {
        title: " Listing title ",
        bullets: ["one", "two"],
        keywords: ["key-1", "key-2"],
      },
      image_links: ["image-1"],
      feedbackValues: {
        aiListing: "运行成功",
      },
      overallFeedback: "运行成功(1/1)",
      adOverallFeedback: "运行成功(1/1)",
      restock_test_asin: "B000000001",
      restock_test_fnsku: "FNSKU-1",
      restock_test_storage_type: "FBA",
      fallback: "value",
    };
    const taskSwitchValue = (_row, task) =>
      task.key === "aiListing" ? "开" : "关";

    expect(
      buildRpaSummaryExportValue(
        row,
        { key: "listing_point:2" },
        taskSwitchValue,
      ),
    ).toBe("two");
    expect(
      buildRpaSummaryExportValue(
        row,
        { key: "image:1" },
        taskSwitchValue,
      ),
    ).toBe("image-1");
    expect(
      buildRpaSummaryExportValue(
        row,
        { key: "switch:aiListing" },
        taskSwitchValue,
      ),
    ).toBe("开");
    expect(
      buildRpaSummaryExportValue(
        row,
        { key: "feedback:aiListing" },
        taskSwitchValue,
      ),
    ).toBe("运行成功");
    expect(
      buildRpaSummaryExportValue(
        row,
        { key: "ad_feedback" },
        taskSwitchValue,
      ),
    ).toBe("运行成功(1/1)");
    expect(
      buildRpaSummaryExportValue(
        row,
        { key: "overall_feedback" },
        taskSwitchValue,
      ),
    ).toBe("运行成功");
    expect(
      buildRpaSummaryExportValue(
        row,
        { key: "restock_asin" },
        taskSwitchValue,
      ),
    ).toBe("B000000001");
    expect(
      buildRpaSummaryExportValue(
        row,
        { key: "actions" },
        taskSwitchValue,
      ),
    ).toBe("编辑/删除");
    expect(
      buildRpaSummaryExportValue(
        row,
        { key: "fallback" },
        taskSwitchValue,
      ),
    ).toBe("value");
    expect(overallFeedbackLabel("运行成功(3/5)")).toBe("运行成功");
  });

  it("keeps optimistic task-switch projections for ad summaries", () => {
    const firstTask = adColumnTasks[0];
    const taskSwitchValue = (_row, task) =>
      task.key === firstTask.key ? "开" : "关";

    expect(countEnabledAdTasks({}, taskSwitchValue)).toBe(1);
    expect(adSwitchSummaryForRow({}, taskSwitchValue)).toBe(
      `开 1/${adColumnTasks.length}`,
    );
    expect(
      adFeedbackLabelForRow({}, firstTask, taskSwitchValue),
    ).toBe("等待运行");
    expect(
      adFeedbackLabelForRow(
        { feedbackValues: { [firstTask.key]: "运行成功" } },
        firstTask,
        taskSwitchValue,
      ),
    ).toBe("运行成功");
  });

  it("accepts empty row projections without throwing", () => {
    expect(summaryListingPoints()).toEqual(["", "", "", "", ""]);
    expect(summaryListingKeywords()).toBe("");
    expect(listingPoints()).toEqual(["", "", "", "", ""]);
    expect(listingKeywords()).toBe("");
    expect(imageLinks()).toHaveLength(9);
    expect(overallFeedbackLabel(null)).toBe("");
    expect(buildRpaSummaryRow()).toMatchObject({
      listingTitle: "",
      listingKeywords: "",
      imageLinks: Array(9).fill(""),
    });
    expect(buildRpaSummaryExportValue()).toBe(
      undefined,
    );
  });
});
