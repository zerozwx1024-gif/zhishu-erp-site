import { describe, expect, it } from "vitest";

import {
  bulletOf,
  bulletsOf,
  currencyOf,
  detailHtml,
  imageOf,
  imageScrapeMeta,
  keywordsOf,
  normalizeNumber,
  numberText,
  originalLinkOf,
  priceOf,
  stWordsOf,
  text,
  titleOf,
  uploadImages,
  uploadListing,
} from "./amazon-upload-store-view";

describe("Amazon upload-store row view", () => {
  const row = {
    upload_listing: {
      title: " Title ",
      points: ["point-1"],
      bullets: ["bullet-1"],
      keywords: "key-1, key-2",
    },
    image_links: [" image-1 "],
    original_asin: "B000000001",
    original_country: "美国",
    country: "沙特",
    price: "12.5",
    image_scrape_status: "success",
  };

  it("keeps listing projections and points precedence stable", () => {
    expect(text(null)).toBe("");
    expect(text(" value ")).toBe("value");
    expect(uploadListing(row)).toBe(row.upload_listing);
    expect(uploadListing({})).toBeNull();
    expect(bulletsOf(row.upload_listing)).toEqual(["point-1"]);
    expect(titleOf(row)).toBe("Title");
    expect(bulletOf(row, 0)).toBe("point-1");
    expect(keywordsOf(row)).toEqual(["key-1", "key-2"]);
    expect(stWordsOf(row)).toBe("key-1、key-2");
    expect(uploadImages(row)).toEqual([" image-1 "]);
    expect(uploadImages({})).toEqual([]);
  });

  it("keeps URLs, numbers and currency formatting stable", () => {
    expect(numberText(0)).toBe("0");
    expect(numberText(null)).toBe("");
    expect(originalLinkOf(row)).toBe(
      "https://www.amazon.com/dp/B000000001",
    );
    expect(originalLinkOf({ original_asin: "B000000001" }))
      .toBe("B000000001");
    expect(normalizeNumber(" 12.5 ", "价格")).toBe(12.5);
    expect(normalizeNumber("", "价格")).toBeNull();
    expect(() => normalizeNumber("-1", "价格")).toThrow(
      "价格必须是大于或等于 0 的数字",
    );
    expect(currencyOf(row)).toBe("SAR");
    expect(currencyOf({ country: "AE" })).toBe("AED");
    expect(currencyOf({ country: "美国" })).toBe("");
    expect(priceOf(row)).toBe("12.50");
    expect(priceOf({ price: "invalid" })).toBe("invalid");
  });

  it("keeps detail HTML, images and image-scrape metadata stable", () => {
    expect(detailHtml(row)).toBe(
      "<p>point-1</p><p><br></p><p></p><p><br></p><p></p><p><br></p><p></p><p><br></p><p></p>",
    );
    expect(detailHtml({})).toBe("");
    expect(imageOf(row, 0)).toBe("image-1");
    expect(imageOf(row, 1)).toBe("");
    expect(imageScrapeMeta(row).label).toBe("成功");
  });
});
