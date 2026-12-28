import { describe, expect, it, vi } from "vitest";

import {
  createAmazonListingPresenter,
  listingExportExpansions,
  listingPoints,
  parsePromptObject,
  previewKeywordsText,
  promptSectionsFromRaw,
} from "./amazon-listing-presentation";

describe("Amazon listing presentation", () => {
  it("keeps listing point precedence and empty fallbacks stable", () => {
    expect(
      listingPoints({
        points: ["point-1"],
        bullets: ["bullet-1"],
      }),
    ).toEqual(["point-1"]);
    expect(listingPoints({ bullets: ["bullet-1"] })).toEqual(["bullet-1"]);
    expect(listingPoints({})).toEqual([]);
    expect(listingPoints(null)).toEqual([]);
  });

  it("normalizes keyword arrays and delimited strings to one per line", () => {
    expect(previewKeywordsText({ keywords: [" one ", "", "two"] }))
      .toBe("one\ntwo");
    expect(
      previewKeywordsText({
        keywords: "one, two、three，four\nfive",
      }),
    ).toBe("one\ntwo\nthree\nfour\nfive");
    expect(previewKeywordsText({})).toBe("");
  });

  it("keeps prompt object parsing and section formatting stable", () => {
    const objectPrompt = {
      learning: " first\n\n\n second ",
      title: "",
      bullets: "bullet text",
    };
    expect(parsePromptObject("")).toBeNull();
    expect(parsePromptObject("{bad")).toBeNull();
    expect(parsePromptObject(objectPrompt)).toBe(objectPrompt);
    expect(parsePromptObject(JSON.stringify(objectPrompt))).toEqual(
      objectPrompt,
    );
    expect(promptSectionsFromRaw(objectPrompt)).toEqual([
      {
        key: "learning",
        label: "竞品学习",
        text: "first\n\n second",
      },
      {
        key: "bullets",
        label: "五点生成",
        text: "bullet text",
      },
    ]);
  });

  it("keeps result preview export expansions stable", () => {
    const row = {
      ai_listing_selected: {
        title: "Title",
        points: ["one", "two"],
        keywords: ["key-1", "key-2"],
      },
    };
    const expansions = listingExportExpansions.result_preview;

    expect(expansions.map(({ key, label }) => ({ key, label }))).toEqual([
      { key: "title", label: "标题" },
      { key: "point_1", label: "五点1" },
      { key: "point_2", label: "五点2" },
      { key: "point_3", label: "五点3" },
      { key: "point_4", label: "五点4" },
      { key: "point_5", label: "五点5" },
      { key: "keywords", label: "ST" },
    ]);
    expect(expansions.map((item) => item.getValue(row))).toEqual([
      "Title",
      "one",
      "two",
      "",
      "",
      "",
      "key-1\nkey-2",
    ]);
  });

  it("builds column export values from injected row projections", () => {
    const getDecision = vi.fn(() => ({
      reason: "decision reason",
      canStart: "是",
    }));
    const selectionCellState = vi.fn(() => ({ label: "待创建" }));
    const getPromptSource = vi.fn(() => ({
      title: "Prompt title",
    }));
    const presenter = createAmazonListingPresenter({
      getDecision,
      selectionCellState,
      getPromptSource,
    });
    const row = {
      id: 1,
      quantity: 7,
      date_time: "2026/1/2",
      sample_scrape_status: "success",
      sample_source: "直接提供样本数据",
      sample_data: [
        { title: "Sample title", points: ["a", "b", "c", "d", "e"] },
      ],
      ai_listing_task_status: "success",
      ai_listing_selected: { title: "Selected title" },
      upload_listing: { title: "Upload title" },
      custom_value: "fallback",
    };

    expect(presenter.listingExportValue(row, { key: "attribute:quantity" }))
      .toBe(7);
    expect(presenter.listingExportValue(row, { key: "date_time" }))
      .toBe("2026-01-02");
    expect(presenter.listingExportValue(row, { key: "sample_status" }))
      .toBe("成功");
    expect(presenter.listingExportValue(row, { key: "sample_preview" }))
      .toBe("Sample title");
    expect(presenter.listingExportValue(row, { key: "sample_source" }))
      .toBe("手动提供");
    expect(presenter.listingExportValue(row, { key: "decision" }))
      .toBe("decision reason");
    expect(presenter.listingExportValue(row, { key: "prompt_preview" }))
      .toBe("标题生成\nPrompt title");
    expect(presenter.listingExportValue(row, { key: "generation_status" }))
      .toBe("成功");
    expect(presenter.listingExportValue(row, { key: "result_selection" }))
      .toBe("待创建");
    expect(presenter.listingExportValue(row, { key: "result_preview" }))
      .toBe("Selected title");
    expect(presenter.listingExportValue(row, { key: "confirmed" }))
      .toBe("已确认");
    expect(presenter.listingExportValue(row, { key: "custom_value" }))
      .toBe("fallback");
    expect(getDecision).toHaveBeenCalledWith(row);
    expect(selectionCellState).toHaveBeenCalledWith(row);
    expect(getPromptSource).toHaveBeenCalledWith(row);
  });
});
