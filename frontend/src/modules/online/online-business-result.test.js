import { describe, expect, it } from "vitest";

import { AD_OPEN_CAMPAIGNS } from "./ad-open";
import {
  adOpenCampaignFeedbackMeta,
  businessResultFailureReason,
  businessResultMeta,
} from "./online-business-result";

describe("online business result meta", () => {
  it("normalizes upload success and failure with time", () => {
    expect(
      businessResultMeta(
        {
          upload_result: "已上传",
          upload_time: "2026-12-15 09:30:00",
        },
        "uploadStore",
      ),
    ).toMatchObject({
      label: "上传成功",
      type: "success",
      time: "2026-12-15 09:30:00",
    });

    expect(
      businessResultMeta(
        {
          upload_result: "上传失败：文件名不存在",
          upload_time: "2026-12-15 10:00:00",
        },
        "uploadStore",
      ),
    ).toMatchObject({
      label: "上传失败",
      reason: "文件名不存在",
      type: "danger",
    });
  });

  it("merges restock failure reason into the result status", () => {
    expect(
      businessResultMeta(
        {
          restock_test: "开",
          restock_test_result: "failed",
          restock_test_error: "链接已被禁止",
          restock_test_time: "2026-12-15 11:00:00",
        },
        "restockTest",
      ),
    ).toMatchObject({
      label: "测试失败",
      reason: "链接已被禁止",
      type: "danger",
      time: "2026-12-15 11:00:00",
    });
    expect(
      businessResultMeta(
        {
          restock_test: "开",
          restock_test_result: "assigned",
          restock_test_time: "2026-12-15 11:05:00",
        },
        "restockTest",
      ),
    ).toMatchObject({
      label: "测试中",
      type: "warning",
    });
  });

  it("aggregates ad campaign feedback into one create result", () => {
    expect(
      businessResultMeta(
        {
          sp_auto_pick: "开",
          sp_auto_pick_feedback: "failed: 缺少关键词",
          sp_auto_pick_feedback_time: "2026-12-15 12:00:00",
        },
        "adOpen",
      ),
    ).toMatchObject({
      label: "创建失败",
      reason: "SP-自动-捡：缺少关键词",
      type: "danger",
      time: "2026-12-15 12:00:00",
    });

    expect(
      businessResultMeta(
        {
          sp_auto_pick: "开",
          sp_auto_pick_feedback: "success",
          sp_auto_pick_feedback_time: "2026-12-15 12:05:00",
        },
        "adOpen",
      ),
    ).toMatchObject({
      label: "创建成功",
      type: "success",
      time: "2026-12-15 12:05:00",
    });
  });

  it("keeps each failed ad type and its reason distinct", () => {
    const row = {
      sp_auto_pick: "开",
      sp_auto_pick_feedback: "failed: 缺少关键词",
      sd_audience: "开",
      sd_audience_feedback: "创建失败：受众不存在",
      sb_video_feedback: "创建失败：视频链接失效",
    };
    const meta = businessResultMeta(row, "adOpen");

    expect(meta.reason).toContain("SP-自动-捡：缺少关键词");
    expect(meta.reason).toContain("SD-转化量-受众：受众不存在");
    expect(meta.reason).toContain("SB-视频-固定：视频链接失效");
    expect(businessResultFailureReason(row, "adOpen")).toBe(meta.reason);
    expect(businessResultFailureReason({}, "adOpen")).toBe("");
    expect(
      adOpenCampaignFeedbackMeta(row, AD_OPEN_CAMPAIGNS[0]),
    ).toMatchObject({
      label: "创建失败",
      reason: "缺少关键词",
      type: "danger",
    });
  });

  it("normalizes upload video failure reasons", () => {
    expect(
      businessResultMeta(
        {
          upload_video_result: "上传失败，视频链接失效",
          upload_video_time: "2026-12-15 13:00:00",
        },
        "uploadVideo",
      ),
    ).toMatchObject({
      label: "上传失败",
      reason: "视频链接失效",
      type: "danger",
    });
  });
});
