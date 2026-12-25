import { describe, expect, it } from "vitest";

import {
  uploadVideoAutoOpenCondition,
  uploadVideoCondition,
} from "./upload-video-condition";

function readyRow(overrides = {}) {
  return {
    product_type: "老品",
    m3u8_url: "https://video.example.com/a.m3u8",
    restock_test_asin: "B012345678",
    upload_video: "关",
    english_keyword: "",
    brand: "",
    ...overrides,
  };
}

describe("upload video condition", () => {
  it("allows the switch to open before brand and English keyword exist", () => {
    expect(uploadVideoCondition(readyRow())).toEqual({
      allowed: true,
      permanent: false,
      reason: "",
    });
    expect(
      uploadVideoAutoOpenCondition(
        readyRow({ upload_video: "开" }),
      ).allowed,
    ).toBe(true);
  });

  it("requires brand and English keyword after the switch is open", () => {
    const missing = uploadVideoCondition(
      readyRow({ upload_video: "开" }),
    );

    expect(missing.allowed).toBe(false);
    expect(missing.reason).toContain("品牌");
    expect(missing.reason).toContain("英文核心关键词");
    expect(missing.reason).toBe("缺少品牌、英文核心关键词");
    expect(
      uploadVideoCondition(
        readyRow({
          upload_video: "开",
          brand: "Demo",
          english_keyword: "fan",
        }),
      ).allowed,
    ).toBe(true);
  });
});
