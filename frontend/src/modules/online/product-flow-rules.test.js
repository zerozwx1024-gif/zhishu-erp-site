import { describe, expect, it } from "vitest"

import {
  adOnlyEnabled,
  manualListingEnabled,
  normalizeProductAsin,
  productFlowMode,
} from "./product-flow-rules"

describe("product flow rules", () => {
  it("recognizes the AI, upload, restock and independent-ad flows", () => {
    expect(productFlowMode({ ai_listing: "开" })).toBe("ai")
    expect(
      productFlowMode({
        ai_listing: "关",
        upload_store: "开",
        restock_test: "关",
      }),
    ).toBe("upload")
    expect(
      productFlowMode({
        ai_listing: "关",
        upload_store: "关",
        restock_test: "开",
      }),
    ).toBe("restock")
    expect(
      productFlowMode({
        ai_listing: "关",
        upload_store: "关",
        restock_test: "关",
        sp_auto_fixed: "开",
      }),
    ).toBe("ad")
  })

  it("derives only the upload flow as manual listing", () => {
    expect(
      manualListingEnabled({
        ai_listing: "关",
        upload_store: "开",
      }),
    ).toBe(true)
    expect(
      manualListingEnabled({
        ai_listing: "开",
        upload_store: "开",
      }),
    ).toBe(false)
    expect(
      adOnlyEnabled({
        ai_listing: "关",
        upload_store: "关",
        restock_test: "关",
        sd_audience: "开",
      }),
    ).toBe(true)
  })

  it("normalizes only valid product ASINs", () => {
    expect(normalizeProductAsin(" b012345678 ")).toBe("B012345678")
    expect(normalizeProductAsin("-")).toBe("")
    expect(normalizeProductAsin("A012345678")).toBe("")
  })
})
