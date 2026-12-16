import { describe, expect, it } from "vitest";

import { RPA_TASKS } from "./rpa-summary";
import { validateRpaSwitchChange } from "./online-switch-guard";

describe("online switch guards", () => {
  it("blocks AI Listing when sample ASIN data is missing", () => {
    const task = RPA_TASKS.find((item) => item.key === "aiListing");
    const result = validateRpaSwitchChange(
      {
        ai_listing: "关",
        sample_source: "样本ASIN处抓取",
        sample_asins: [],
      },
      task,
    );

    expect(result.allowed).toBe(false);
    expect(result.message).toContain("样本 ASIN");
  });

  it("blocks AI Listing when listing data is uploaded manually", () => {
    const task = RPA_TASKS.find((item) => item.key === "aiListing");
    const result = validateRpaSwitchChange(
      {
        ai_listing: "关",
        upload_store: "开",
      },
      task,
    );

    expect(result.allowed).toBe(false);
    expect(result.message).toContain("手动上传");
  });

  it("blocks upload when required upload data is incomplete", () => {
    const task = RPA_TASKS.find((item) => item.key === "uploadStore");
    const result = validateRpaSwitchChange(
      {
        upload_store: "关",
        import_status: "可导入",
      },
      task,
    );

    expect(result.allowed).toBe(false);
    expect(result.message).toContain("Listing 数据");
  });

  it("uses current upload conditions without requiring English core keyword", () => {
    const task = RPA_TASKS.find((item) => item.key === "uploadStore");
    const base = {
      ai_listing: "关",
      upload_store: "关",
      restock_test: "关",
      import_status: "可导入",
      date_time: "2026-11-12",
      msku: "MSKU-1",
      owner_name: "张三",
      department: "运营部",
      group_name: "1.1",
      store: "kulsa",
      country: "沙特",
      product_type: "新品",
      chinese_keyword: "杯子",
      english_keyword: "cup",
      brand: "Demo",
      category_node: "家居",
      price: 10,
      length_cm: 1,
      width_cm: 1,
      height_cm: 1,
      weight_g: 100,
      upload_listing: {
        title: "标题",
        bullets: ["1", "2", "3", "4", "5"],
        keywords: ["cup"],
      },
      image_links: ["https://example.com/main.jpg"],
    };

    expect(validateRpaSwitchChange(base, task).allowed).toBe(true);
    expect(
      validateRpaSwitchChange(
        { ...base, english_keyword: "" },
        task,
      ).allowed,
    ).toBe(true);
    expect(
      validateRpaSwitchChange(
        {
          ...base,
          image_links: ["", "https://example.com/detail.jpg"],
        },
        task,
      ).allowed,
    ).toBe(true);
    expect(
      validateRpaSwitchChange(
        { ...base, image_links: [] },
        task,
      ).allowed,
    ).toBe(false);
    expect(
      validateRpaSwitchChange(
        {
          ...base,
          product_type: "老品",
          image_links: [],
          original_asin: "B012345678",
          original_country: "沙特",
        },
        task,
      ).allowed,
    ).toBe(false);
    expect(
      validateRpaSwitchChange(
        {
          ...base,
          product_type: "老品",
          original_asin: "B012345678",
          original_country: "沙特",
        },
        task,
      ).allowed,
    ).toBe(true);
  });

  it("blocks the disabled SB video task", () => {
    const task = RPA_TASKS.find((item) => item.key === "sbVideo");
    expect(validateRpaSwitchChange({}, task).allowed).toBe(false);
  });

  it("does not block restock toggles with derived legacy data", () => {
    const restockTask = RPA_TASKS.find((item) => item.key === "restockTest");
    expect(
      validateRpaSwitchChange(
        {
          restock_test: "关",
        },
        restockTask,
      ).allowed,
    ).toBe(true);
  });

  it("requires ASIN without requiring a completed restock result", () => {
    const task = RPA_TASKS.find((item) => item.key === "spAutoPick");

    const missingAsin = validateRpaSwitchChange(
      {
        ai_listing: "关",
        upload_store: "关",
        restock_test: "开",
        sp_auto_pick: "关",
        restock_test_result: "idle",
        restock_test_asin: "",
      },
      task,
    );
    expect(missingAsin.allowed).toBe(false);
    expect(missingAsin.message).toContain("流程回写");

    expect(
      validateRpaSwitchChange(
        {
          ai_listing: "关",
          upload_store: "关",
          restock_test: "开",
          sp_auto_pick: "关",
          restock_test_result: "idle",
          restock_test_asin: "B012345678",
        },
        task,
      ).allowed,
    ).toBe(true);

    const placeholderAsin = validateRpaSwitchChange(
      {
        ai_listing: "关",
        upload_store: "关",
        restock_test: "开",
        sp_auto_pick: "关",
        restock_test_result: "failed",
        restock_test_asin: "-",
      },
      task,
    );
    expect(placeholderAsin.allowed).toBe(false);
    expect(placeholderAsin.message).toContain("发补货测试失败");

    expect(
      validateRpaSwitchChange(
        {
          ai_listing: "关",
          upload_store: "关",
          restock_test: "开",
          sp_auto_pick: "关",
          restock_test_result: "failed",
          restock_test_asin: "B012345678",
        },
        task,
      ).allowed,
    ).toBe(true);
    expect(
      validateRpaSwitchChange(
        {
          ai_listing: "关",
          upload_store: "关",
          restock_test: "开",
          sp_auto_pick: "关",
          restock_test_result: "success",
          restock_test_asin: "B012345678",
        },
        task,
      ).allowed,
    ).toBe(true);
  });

  it("allows upload and independent-ad ASIN sources without restock", () => {
    const task = RPA_TASKS.find((item) => item.key === "spAutoPick");
    expect(
      validateRpaSwitchChange(
        {
          ai_listing: "关",
          upload_store: "开",
          restock_test: "关",
          sp_auto_pick: "关",
          restock_test_asin: "B012345678",
        },
        task,
      ).allowed,
    ).toBe(true);

    expect(
      validateRpaSwitchChange(
        {
          ai_listing: "关",
          upload_store: "关",
          restock_test: "关",
          sp_auto_pick: "关",
          restock_test_asin: "B012345678",
        },
        task,
      ).allowed,
    ).toBe(true);
  });

  it("blocks upload video until old product video data is ready", () => {
    const task = RPA_TASKS.find((item) => item.key === "uploadVideo");
    expect(
      validateRpaSwitchChange(
        {
          product_type: "老品",
          m3u8_url: "",
          restock_test_result: "success",
          restock_test_asin: "B012345678",
          upload_video: "关",
        },
        task,
      ).allowed,
    ).toBe(false);
    expect(
      validateRpaSwitchChange(
        {
          product_type: "老品",
          m3u8_url: "https://video.example.com/a.m3u8",
          restock_test_result: "failed",
          restock_test_asin: "B012345678",
          upload_video: "关",
        },
        task,
      ).allowed,
    ).toBe(true);
    expect(
      validateRpaSwitchChange(
        {
          product_type: "老品",
          m3u8_url: "https://video.example.com/a.m3u8",
          restock_test_result: "failed",
          restock_test_asin: "-",
          upload_video: "关",
        },
        task,
      ).allowed,
    ).toBe(false);
  });

  it("explains that new products have no video source", () => {
    const task = RPA_TASKS.find((item) => item.key === "uploadVideo");
    const result = validateRpaSwitchChange(
      {
        product_type: "新品",
        upload_video: "关",
      },
      task,
    );

    expect(result.allowed).toBe(false);
    expect(result.message).toContain("新品没有视频来源");
  });
});
