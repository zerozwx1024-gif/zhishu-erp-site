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
        manual_listing: "是",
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

  it("blocks the disabled SB video task", () => {
    const task = RPA_TASKS.find((item) => item.key === "sbVideo");
    expect(validateRpaSwitchChange({}, task).allowed).toBe(false);
  });

  it("blocks store upload and restock test toggles in the manual chain", () => {
    const uploadTask = RPA_TASKS.find((item) => item.key === "uploadStore");
    expect(
      validateRpaSwitchChange(
        {
          upload_store: "关",
          manual_upload_store: "是",
        },
        uploadTask,
      ).allowed,
    ).toBe(false);

    const restockTask = RPA_TASKS.find((item) => item.key === "restockTest");
    expect(
      validateRpaSwitchChange(
        {
          restock_test: "关",
          restock_tested: "是",
        },
        restockTask,
      ).allowed,
    ).toBe(false);
  });

  it("requires a completed restock test and its ASIN before ads can start", () => {
    const task = RPA_TASKS.find((item) => item.key === "spAutoPick");

    const notTested = validateRpaSwitchChange(
      {
        sp_auto_pick: "关",
        restock_test_result: "idle",
        restock_test_asin: "",
      },
      task,
    );
    expect(notTested.allowed).toBe(false);
    expect(notTested.message).toContain("尚未进行");

    const missingAsin = validateRpaSwitchChange(
      {
        sp_auto_pick: "关",
        restock_test_result: "failed",
        restock_test_asin: "-",
      },
      task,
    );
    expect(missingAsin.allowed).toBe(false);
    expect(missingAsin.message).toContain("未抓取到 ASIN");

    expect(
      validateRpaSwitchChange(
        {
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
          sp_auto_pick: "关",
          restock_test_result: "success",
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
