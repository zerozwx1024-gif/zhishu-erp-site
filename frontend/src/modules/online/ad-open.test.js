import { describe, expect, it } from "vitest";

import {
  adCampaignId,
  adOpenCanReset,
  adOpenCampaignNames,
  adOpenColumnGroupName,
  adOpenFeedbackMeta,
  adOpenFeedbackTime,
  adOpenKeywords,
  adOpenKeywordsText,
  adOpenRowHasFeedback,
  adStoreId,
  AD_OPEN_CAMPAIGNS,
  buildAdConfigLookup,
  buildAdOpenCondition,
  formatAdOpenDate,
  resolveAdOpenAsin,
} from "./ad-open";

describe("ad-open helpers", () => {
  it("groups all campaign feedback columns with the creation result", () => {
    expect(adOpenColumnGroupName({ key: "switch:spAutoPick" })).toBe(
      "流程开关",
    );
    expect(adOpenColumnGroupName({ key: "condition:spAutoPick" })).toBe(
      "创建反馈",
    );
    expect(adOpenColumnGroupName({ key: "condition:sdAudience" })).toBe(
      "创建反馈",
    );
    expect(adOpenColumnGroupName({ key: "result" })).toBe("创建反馈");
    expect(adOpenColumnGroupName({ key: "reset" })).toBe("操作");
  });

  it("matches campaign ids by store, owner and normalized campaign type", () => {
    const lookup = buildAdConfigLookup([
      {
        owner_name: "王丹",
        store_name: "lontime",
        campaign_type: "SP-自动-捡-广告组",
        campaign_id: "wang-id",
      },
      {
        owner_name: "朱燕涛",
        store_name: "lontime",
        campaign_type: "SP-自动-捡",
        campaign_id: "zhu-id",
      },
      {
        owner_name: "李四",
        store_name: "kulsa",
        campaign_type: "SB-视频\n\n(禁用)",
        campaign_id: "video-id",
      },
    ]);

    expect(
      adCampaignId(lookup, "lontime", "SP-自动-捡", "王丹"),
    ).toBe("wang-id");
    expect(
      adCampaignId(lookup, "lontime", "SP-自动-捡", "朱燕涛"),
    ).toBe("zhu-id");
    expect(
      adCampaignId(lookup, "kulsa", "SB-视频", "李四"),
    ).toBe("video-id");
    expect(
      adCampaignId(lookup, "peakupo", "SP-自动-捡", "王丹"),
    ).toBe("");
  });

  it("formats dates and only uses the restock-test ASIN", () => {
    expect(formatAdOpenDate("2026-08-28 00:00:00")).toBe("20260828");
    expect(formatAdOpenDate("2026/08/28")).toBe("20260828");
    expect(formatAdOpenDate("")).toBe("");
    expect(
      resolveAdOpenAsin({
        restock_test_asin: "",
        original_asin: "B0FFSJ8LRD",
      }),
    ).toBe("");
    expect(
      resolveAdOpenAsin({
        restock_test_asin: "B0TESTASIN",
        original_asin: "B0FFSJ8LRD",
      }),
    ).toBe("B0TESTASIN");
  });

  it("builds campaign and ad group names without exposing the connector", () => {
    const row = {
      owner_name: "王丹",
      chinese_keyword: "情人节贺卡",
      date_time: "2026-10-23",
      original_asin: "B0FFSJ8LRD",
      restock_test_asin: "B0FFSJ8LRD",
    };
    const autoPick = AD_OPEN_CAMPAIGNS.find(
      (campaign) => campaign.key === "spAutoPick",
    );

    expect(adOpenCampaignNames(row, autoPick)).toEqual({
      campaignName: "王丹-SP-自动-捡",
      adGroupName:
        "B0FFSJ8LRD-SP-自动-捡-情人节贺卡-20261023",
    });
    expect(autoPick.hasCampaignId).toBe(true);
  });

  it("keeps the first five unique listing keywords", () => {
    expect(
      adOpenKeywords({
        ad_open_keywords: [
          "Yoga Strap",
          "Yoga Strap",
          "حزام اليوغا",
          "yoga strap 6ft",
          "polyester strap",
          "adjustable strap",
          "ignored",
        ],
        ai_listing_selected: {
          keywords: ["listing keyword must be ignored"],
        },
      }),
    ).toEqual([
      "Yoga Strap",
      "حزام اليوغا",
      "yoga strap 6ft",
      "polyester strap",
      "adjustable strap",
    ]);
  });

  it("maps store ids and joins the first five keywords with ideographic commas", () => {
    expect(
      adStoreId(
        [{ store_name: "kulsa", store_id: "3205703656445860" }],
        "kulsa",
      ),
    ).toBe("3205703656445860");
    expect(
      adOpenKeywordsText({
        ad_open_keywords: ["one", "two", "three", "four", "five", "six"],
      }),
    ).toBe("one、two、three、four、five");
  });

  it("detects feedback from every ad type for whole-row reset", () => {
    expect(adOpenRowHasFeedback({})).toBe(false);
    expect(
      adOpenRowHasFeedback({
        sb_video_feedback: "创建成功",
      }),
    ).toBe(true);
    expect(
      adOpenRowHasFeedback({
        ad_open_feedback: "整体创建失败",
      }),
    ).toBe(true);
  });

  it("reads each campaign feedback time independently", () => {
    const row = {
      sp_auto_pick_feedback_time: "2026-12-15 12:00:00",
      sd_audience_feedback_time: "2026-12-15 12:08:30",
    };

    expect(
      adOpenFeedbackTime(
        row,
        AD_OPEN_CAMPAIGNS.find((campaign) => campaign.key === "spAutoPick"),
      ),
    ).toBe("2026-12-15 12:00:00");
    expect(
      adOpenFeedbackTime(
        row,
        AD_OPEN_CAMPAIGNS.find((campaign) => campaign.key === "sdAudience"),
      ),
    ).toBe("2026-12-15 12:08:30");
  });

  it("builds creation conditions and reset eligibility like test progress", () => {
    const autoPick = AD_OPEN_CAMPAIGNS.find(
      (campaign) => campaign.key === "spAutoPick",
    );
    const row = {
      msku: "MSKU-1",
      owner_name: "王丹",
      department: "运营部",
      group_name: "1.1",
      chinese_keyword: "情人节贺卡",
      english_keyword: "valentine card",
      brand: "Demo",
      date_time: "2026-10-23",
      original_asin: "B0FFSJ8LRD",
      restock_test_asin: "B0FFSJ8LRD",
      restock_test_result: "success",
      store: "kulsa",
      country: "沙特",
      product_type: "老品",
      ai_listing: "关",
      upload_store: "关",
      restock_test: "开",
      sp_auto_pick: "开",
    };

    expect(
      buildAdOpenCondition(row, autoPick, "").label,
    ).toBe("前置数据缺失");
    const waiting = buildAdOpenCondition(
      row,
      autoPick,
      "523464082224200",
    );
    expect(waiting.label).toBe("等待创建");
    expect(waiting.type).toBe("success");

    row.sp_auto_pick_feedback = "运行失败";
    expect(adOpenFeedbackMeta(row, autoPick).type).toBe("danger");
    expect(adOpenCanReset(row, autoPick)).toBe(true);

    row.sp_auto_pick_feedback = "创建成功";
    const created = buildAdOpenCondition(row, autoPick, "");
    expect(created.label).toBe("已经创建");
    expect(created.type).toBe("primary");
    expect(adOpenCanReset(row, autoPick)).toBe(false);

    row.sp_auto_pick_feedback = "success";
    expect(adOpenFeedbackMeta(row, autoPick).label).toBe("成功");
    row.sp_auto_pick_feedback = "partial";
    expect(adOpenFeedbackMeta(row, autoPick).label).toBe("部分成功");
    row.sp_auto_pick_feedback = "failed";
    expect(adOpenFeedbackMeta(row, autoPick).label).toBe("失败");
    row.sp_auto_pick_feedback = "idle";
    expect(adOpenFeedbackMeta(row, autoPick).label).toBe("未开始");
  });

  it("uses the restock flow only when it is the active business flow", () => {
    const autoPick = AD_OPEN_CAMPAIGNS.find(
      (campaign) => campaign.key === "spAutoPick",
    );
    const row = {
      msku: "MSKU-1",
      owner_name: "王丹",
      department: "运营部",
      group_name: "1.1",
      chinese_keyword: "情人节贺卡",
      english_keyword: "valentine card",
      brand: "Demo",
      date_time: "2026-10-23",
      store: "kulsa",
      country: "沙特",
      product_type: "老品",
      ai_listing: "关",
      upload_store: "关",
      restock_test: "开",
      sp_auto_pick: "开",
    };

    const missingAsin = buildAdOpenCondition(row, autoPick, "campaign-id");
    expect(missingAsin.label).toBe("等待发补货测试回写 ASIN");
    expect(missingAsin.detail).toContain("流程回写");

    row.restock_test_result = "failed";
    row.restock_test_error = "搜索不到MSKU";
    row.restock_test_asin = "-";
    const failed = buildAdOpenCondition(
      row,
      autoPick,
      "campaign-id",
    );
    expect(failed).toMatchObject({
      label: "发补货测试失败",
      type: "danger",
    });
    expect(failed.detail).toBe("发补货测试失败且未获取ASIN");
    expect(failed.detail).not.toContain("搜索不到MSKU");

    row.restock_test_asin = "B0TESTASIN";
    const waiting = buildAdOpenCondition(row, autoPick, "campaign-id");
    expect(waiting.label).toBe("等待创建");
  });

  it("accepts upload and independent-ad ASIN sources without restock", () => {
    const autoPick = AD_OPEN_CAMPAIGNS.find(
      (campaign) => campaign.key === "spAutoPick",
    );
    const base = {
      msku: "MSKU-1",
      owner_name: "王丹",
      department: "运营部",
      group_name: "1.1",
      chinese_keyword: "情人节贺卡",
      english_keyword: "valentine card",
      brand: "Demo",
      date_time: "2026-10-23",
      store: "kulsa",
      country: "沙特",
      product_type: "老品",
      restock_test_result: "idle",
      sp_auto_pick: "开",
    };

    const uploadRow = {
      ...base,
      ai_listing: "关",
      upload_store: "开",
      restock_test: "关",
      restock_test_asin: "B012345678",
    };
    expect(
      buildAdOpenCondition(uploadRow, autoPick, "campaign-id").label,
    ).toBe("等待创建");

    const uploadMissingAsin = { ...uploadRow, restock_test_asin: "" };
    expect(
      buildAdOpenCondition(uploadMissingAsin, autoPick, "campaign-id"),
    ).toMatchObject({
      label: "等待上传生成 ASIN",
      type: "info",
    });

    const adRow = {
      ...base,
      ai_listing: "关",
      upload_store: "关",
      restock_test: "关",
      restock_test_asin: "B012345678",
    };
    expect(
      buildAdOpenCondition(adRow, autoPick, "campaign-id").label,
    ).toBe("等待创建");

    const missingChinese = {
      ...adRow,
      chinese_keyword: "",
    };
    expect(
      buildAdOpenCondition(missingChinese, autoPick, "campaign-id").detail,
    ).toContain("中文核心关键词");
    expect(
      buildAdOpenCondition(
        adRow,
        autoPick,
        "campaign-id",
        "",
      ).detail,
    ).toContain("店铺ID");

    adRow.restock_test_asin = "";
    expect(buildAdOpenCondition(adRow, autoPick, "campaign-id")).toMatchObject(
      {
        label: "前置数据缺失",
        detail: "缺少：ASIN",
      },
    );
  });
});
