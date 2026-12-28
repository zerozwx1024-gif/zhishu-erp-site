import { describe, expect, it } from "vitest";

import { adCampaigns } from "./amazon-ad-open-columns";
import {
  adOpenCampaignResultOptions,
  adOpenTimeText,
} from "./amazon-ad-open-presentation";

describe("Amazon ad-open presentation", () => {
  it("keeps feedback time formatting stable", () => {
    expect(adOpenTimeText("")).toBe("");
    expect(adOpenTimeText("2026-01-02 03:04:05")).toBe(
      "01-02 03:04",
    );
    expect(adOpenTimeText("not-a-date")).toBe("not-a-date");
  });

  it("projects every campaign with a stable result option", () => {
    const options = adOpenCampaignResultOptions({});

    expect(options).toHaveLength(adCampaigns.length);
    for (const option of options) {
      expect(option.campaign).toBeTruthy();
      expect(option).toHaveProperty("label");
      expect(option).toHaveProperty("type");
      expect(option).toHaveProperty("hasValue");
      expect(option).toHaveProperty("time");
    }
  });
});
