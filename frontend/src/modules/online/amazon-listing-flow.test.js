import { describe, expect, it } from "vitest";

import {
  computeDecision,
  computeSelectionCellState,
  createAmazonListingFlow,
  displayListing,
  generationStatusMeta,
  hasListingData,
  listingDataLabel,
  listingForUpload,
  manualSample,
  productSampleSourceLabel,
  rowSamples,
  sampleContentComplete,
  sampleSourceLabel,
  selectedListing,
} from "./amazon-listing-flow";

function aiRow(overrides = {}) {
  return {
    import_status: "可导入",
    ai_listing: "开",
    upload_store: "关",
    restock_test: "关",
    chinese_keyword: "keyword",
    english_keyword: "keyword",
    brand: "brand",
    sample_source: "样本ASIN处抓取",
    sample_asins: ["B000000001"],
    ai_listing_task_status: "",
    sample_scrape_status: "idle",
    ...overrides,
  };
}

describe("Amazon listing row flow", () => {
  it("preserves manual sample detection and completeness rules", () => {
    const complete = {
      source_type: "manual",
      brand: " Brand ",
      title: " Title ",
      points: ["1", "2", "3", "4", "5"],
    };
    const row = {
      sample_data: [
        { source_type: "asin", title: "ignored" },
        complete,
      ],
    };

    expect(manualSample(row)).toBe(complete);
    expect(sampleContentComplete(row)).toBe(true);
    expect(
      sampleContentComplete({
        sample_data: [{ ...complete, points: ["1", "2", "3", "4", " "] }],
      }),
    ).toBe(false);
    expect(sampleContentComplete({ sample_data: [] })).toBe(false);
  });

  it("keeps selected and upload listing projections separate", () => {
    const selected = { title: "selected" };
    const upload = { title: "upload" };
    const row = {
      ai_listing_selected: selected,
      upload_listing: upload,
    };

    expect(selectedListing(row)).toBe(selected);
    expect(displayListing(row)).toBe(selected);
    expect(listingForUpload(row)).toBe(upload);
    expect(hasListingData(row)).toBe(true);
    expect(listingDataLabel(row)).toBe("已确认");
    expect(listingDataLabel({})).toBe("未确认");
  });

  it("keeps import and manual-listing decision branches stable", () => {
    expect(
      computeDecision({
        import_status: "不可导入",
      }),
    ).toEqual({
      canStart: "否",
      reason: "导入校验未通过，不能继续处理",
      canContinue: "否",
    });

    const manual = {
      import_status: "可导入",
      ai_listing: "关",
      upload_store: "开",
      restock_test: "关",
      upload_listing: {
        title: "Title",
        bullets: ["1", "2", "3", "4", "5"],
        keywords: ["keyword"],
      },
    };
    expect(computeDecision(manual)).toEqual({
      canStart: "否",
      canContinue: "是",
      reason: "已使用手动 Listing 数据，可进入上传流程",
    });
    expect(
      computeDecision({
        ...manual,
        upload_listing: { ...manual.upload_listing, bullets: ["1"] },
      }),
    ).toEqual({
      canStart: "否",
      canContinue: "否",
      reason: "手动 Listing 数据不完整（需标题、5 个五点、ST 词）",
    });
  });

  it("keeps disabled-generation sample-source reasons stable", () => {
    expect(
      computeDecision({
        import_status: "可导入",
        ai_listing: "关",
        upload_store: "关",
        restock_test: "关",
      }),
    ).toEqual({
      canStart: "否",
      reason: "生成开关未开启，无法继续",
      canContinue: "否",
    });
    expect(
      computeDecision({
        import_status: "可导入",
        ai_listing: "关",
        upload_store: "关",
        restock_test: "关",
        sample_source: "样本ASIN处抓取",
        sample_asins: ["B000000001"],
      }),
    ).toEqual({
      canStart: "否",
      reason: "样本 ASIN 已填写，开启生成开关后将抓取样本",
      canContinue: "否",
    });
    expect(
      computeDecision({
        import_status: "可导入",
        ai_listing: "关",
        upload_store: "关",
        restock_test: "关",
        sample_source: "直接提供样本数据",
        sample_data: [
          {
            source_type: "manual",
            brand: "Brand",
            title: "Title",
            points: ["1", "2", "3", "4", "5"],
          },
        ],
      }),
    ).toEqual({
      canStart: "否",
      reason: "手动样本已提供，开启生成开关后将创建 AI 任务",
      canContinue: "否",
    });
  });

  it("keeps generation validation and task decisions stable", () => {
    expect(
      computeDecision(aiRow({ brand: " " })),
    ).toEqual({
      canStart: "否",
      reason: "缺少：品牌",
      canContinue: "否",
    });
    expect(
      computeDecision(
        aiRow({
          sample_source: "直接提供样本数据",
          sample_data: [],
        }),
      ),
    ).toEqual({
      canStart: "否",
      reason: "直接提供样本时，需完整填写样本品牌、标题和5个五点",
      canContinue: "否",
    });
    expect(
      computeDecision(
        aiRow({ ai_listing_task_status: "pending" }),
      ),
    ).toEqual({
      canStart: "否",
      reason: "AI Listing 正在后台生成，请等待",
      canContinue: "是",
    });
    expect(
      computeDecision(aiRow({ ai_listing_task_status: "failed" })),
    ).toEqual({
      canStart: "是",
      reason: "AI Listing 生成失败，可重新生成",
      canContinue: "否",
    });
    expect(
      computeDecision(
        aiRow({ ai_listing_candidates: [{ index: 1 }, { index: 2 }] }),
      ),
    ).toEqual({
      canStart: "否",
      reason: "AI Listing 已生成 2 份候选，请选择结果",
      canContinue: "是",
    });
    expect(
      computeDecision(
        aiRow({ sample_scrape_status: "success" }),
      ),
    ).toEqual({
      canStart: "是",
      reason: "样本已就绪，可以生成 AI Listing",
      canContinue: "是",
    });
  });

  it("keeps selection-cell states and per-instance caching stable", () => {
    expect(
      computeSelectionCellState({
        ai_listing_task_status: "running",
      }),
    ).toEqual({
      label: "等待中",
      type: "warning",
      disabled: true,
      action: "",
    });
    expect(
      computeSelectionCellState(aiRow(), {
        canStart: "是",
      }),
    ).toEqual({
      label: "待创建",
      type: "info",
      disabled: true,
      action: "",
    });

    const row = aiRow({ sample_scrape_status: "success" });
    const firstFlow = createAmazonListingFlow();
    const secondFlow = createAmazonListingFlow();
    const firstDecision = firstFlow.getDecision(row);
    expect(firstFlow.getDecision(row)).toBe(firstDecision);
    expect(secondFlow.getDecision(row)).not.toBe(firstDecision);
    expect(firstFlow.selectionCellState(row)).toBe(
      firstFlow.selectionCellState(row),
    );
    expect(secondFlow.selectionCellState(row)).not.toBe(
      firstFlow.selectionCellState(row),
    );
  });

  it("keeps row-sample limits and presentation labels stable", () => {
    const samples = Array.from({ length: 10 }, (_, index) => ({
      source_type: "asin",
      title: `title-${index + 1}`,
      marketplace: "com",
    }));
    samples.splice(2, 0, { title: "" });

    expect(rowSamples({ sample_data: samples })).toHaveLength(8);
    expect(sampleSourceLabel({ source_type: "manual" })).toBe("运营提供");
    expect(
      sampleSourceLabel({ source_type: "asin", marketplace: "de" }),
    ).toBe("ASIN 抓取（DE）");
    expect(productSampleSourceLabel({ sample_source: "样本ASIN处抓取" }))
      .toBe("ASIN 抓取");
    expect(
      generationStatusMeta({ ai_listing_task_status: "success" }).label,
    ).toBe("成功");
  });
});
