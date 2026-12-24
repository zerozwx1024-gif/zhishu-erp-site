import { describe, expect, it } from "vitest";

import { buildUploadStoreCondition } from "./upload-store-condition";

function readyRow(overrides = {}) {
  return {
    upload_store: "开",
    import_status: "可导入",
    date_time: "2026-12-16",
    msku: "MSKU-1",
    owner_name: "张三",
    department: "运营部",
    group_name: "1.1",
    store: "lontime",
    country: "阿联酋",
    product_type: "新品",
    chinese_keyword: "杯子",
    english_keyword: "",
    brand: "Demo",
    category_node: "家居",
    price: 10,
    length_cm: 1,
    width_cm: 1,
    height_cm: 1,
    weight_g: 100,
    upload_listing: {
      title: "Title",
      bullets: ["1", "2", "3", "4", "5"],
      keywords: ["cup"],
    },
    image_links: ["", "https://example.com/detail.jpg"],
    ...overrides,
  };
}

describe("upload store condition", () => {
  it("accepts current backend fields without English core keyword", () => {
    expect(buildUploadStoreCondition(readyRow())).toEqual({
      allowed: true,
      reason: "",
    });
    expect(
      buildUploadStoreCondition(
        readyRow({ chinese_keyword: "" }),
      ),
    ).toEqual({
      allowed: true,
      reason: "",
    });
  });

  it("ignores empty image slots while still requiring an image", () => {
    expect(
      buildUploadStoreCondition(
        readyRow({
          image_links: [
            "",
            "https://example.com/detail.jpg",
            "",
          ],
        }),
      ).allowed,
    ).toBe(true);
    expect(
      buildUploadStoreCondition(
        readyRow({ image_links: ["", ""] }),
      ).reason,
    ).toContain("没有图片链接");
    expect(
      buildUploadStoreCondition(
        readyRow({
          image_links: Array.from(
            { length: 10 },
            (_, index) => `https://example.com/${index}.jpg`,
          ),
        }),
      ).reason,
    ).toContain("图片链接超过 9 张");
  });

  it("requires five non-empty bullets and non-empty ST values", () => {
    expect(
      buildUploadStoreCondition(
        readyRow({
          upload_listing: {
            title: "Title",
            bullets: ["1", "2", "3", "4", ""],
            keywords: ["cup"],
          },
        }),
      ).reason,
    ).toContain("五点5");
    expect(
      buildUploadStoreCondition(
        readyRow({
          upload_listing: {
            title: "Title",
            bullets: ["1", "2", "3", "4", "5"],
            keywords: ["cup", ""],
          },
        }),
      ).reason,
    ).toContain("ST 词包含空值");
  });

  it("checks the switch only for the table condition", () => {
    const row = readyRow({ upload_store: "关" });
    expect(buildUploadStoreCondition(row).reason).toBe(
      "上传店铺开关未开启",
    );
    expect(
      buildUploadStoreCondition(row, { requireSwitch: false }).allowed,
    ).toBe(true);
  });
});
