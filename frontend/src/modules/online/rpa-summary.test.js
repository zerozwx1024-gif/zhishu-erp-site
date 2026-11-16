import { describe, expect, it } from "vitest";

import {
  RPA_FEEDBACK_STATES,
  RPA_TASKS,
  rpaFeedbackAttentionKey,
  rpaTaskFeedback,
  rpaTaskSwitch,
  summarizeRpaWorkflow,
} from "./rpa-summary";

function feedbackMap(overrides = {}) {
  const feedbacks = Object.fromEntries(
    RPA_TASKS.map((task) => [
      task.key,
      { state: RPA_FEEDBACK_STATES.SUCCESS, label: "成功" },
    ]),
  );
  return { ...feedbacks, ...overrides };
}

describe("RPA summary", () => {
  it("defines eleven tasks and keeps SB video disabled", () => {
    expect(RPA_TASKS).toHaveLength(11);
    expect(RPA_TASKS.filter((task) => task.kind === "adOpen")).toHaveLength(7);
    const sbVideo = RPA_TASKS.find((task) => task.key === "sbVideo");
    expect(rpaTaskSwitch({}, sbVideo)).toBe("禁用");
    expect(rpaTaskFeedback({}, sbVideo).state).toBe(
      RPA_FEEDBACK_STATES.DISABLED,
    );
  });

  it("marks enabled work without a result as waiting", () => {
    const row = {
      ai_listing: "开",
      upload_store: "关",
      restock_test: "关",
    };
    expect(rpaTaskFeedback(row, RPA_TASKS[0]).label).toBe("等待运行");
  });

  it("turns an AI Listing progress error into manual handling", () => {
    const feedback = rpaTaskFeedback(
      {
        ai_listing: "开",
        ai_listing_task_status: "failed",
        ai_listing_task_error: "生成超时",
      },
      RPA_TASKS[0],
    );

    expect(feedback.state).toBe(RPA_FEEDBACK_STATES.MANUAL);
    expect(feedback.detail).toBe("生成超时");
  });

  it("leaves dependent ad feedback empty while restock is pending", () => {
    const task = RPA_TASKS.find((item) => item.key === "spAutoPick");
    const feedback = rpaTaskFeedback(
      {
        sp_auto_pick: "开",
        restock_test: "开",
        restock_test_result: "idle",
        has_listing_data: true,
        upload_result: "未上传",
        date_time: "2026-10-23",
        owner_name: "王丹",
        store: "kulsa",
        country: "沙特",
        chinese_keyword: "情人节贺卡",
      },
      task,
    );

    expect(feedback.state).toBe(RPA_FEEDBACK_STATES.BLOCKED);
    expect(feedback.label).toBe("");
    expect(feedback.detail).toContain("等待发补货测试完成并回传 ASIN");
  });

  it("selects the earliest problem feedback by task order", () => {
    const feedbacks = Object.fromEntries(
      RPA_TASKS.map((task) => [
        task.key,
        { state: RPA_FEEDBACK_STATES.SUCCESS, label: "成功" },
      ]),
    );
    feedbacks[RPA_TASKS[2].key] = {
      state: RPA_FEEDBACK_STATES.BLOCKED,
      label: "",
    };
    feedbacks[RPA_TASKS[4].key] = {
      state: RPA_FEEDBACK_STATES.RUNNING,
      label: "运行中",
    };
    feedbacks[RPA_TASKS[7].key] = {
      state: RPA_FEEDBACK_STATES.MANUAL,
      label: "人工处理",
    };

    expect(rpaFeedbackAttentionKey(feedbacks)).toBe(RPA_TASKS[2].key);
  });

  it("points later downstream problems to disabled upload store", () => {
    const feedbacks = Object.fromEntries(
      RPA_TASKS.map((task) => [
        task.key,
        { state: RPA_FEEDBACK_STATES.SUCCESS, label: "成功" },
      ]),
    );
    feedbacks.uploadStore = {
      state: RPA_FEEDBACK_STATES.DISABLED,
      label: "未开启",
    };
    feedbacks.restockTest = {
      state: RPA_FEEDBACK_STATES.MANUAL,
      label: "人工处理",
    };

    expect(rpaFeedbackAttentionKey(feedbacks)).toBe("uploadStore");
  });

  it("uses the AI Listing stage as the first causal blocker", () => {
    const summary = summarizeRpaWorkflow(
      {
        ai_listing: "开",
        upload_store: "开",
        restock_test: "开",
        upload_video: "关",
      },
      feedbackMap({
        aiListing: {
          state: RPA_FEEDBACK_STATES.MANUAL,
          label: "人工处理",
        },
        uploadStore: {
          state: RPA_FEEDBACK_STATES.BLOCKED,
          label: "",
        },
        restockTest: {
          state: RPA_FEEDBACK_STATES.BLOCKED,
          label: "",
        },
      }),
    );

    expect(summary.label).toBe("AI写Listing：人工处理");
  });

  it("does not let restock run ahead of a failed upload", () => {
    const summary = summarizeRpaWorkflow(
      {
        ai_listing: "关",
        upload_store: "开",
        restock_test: "开",
        upload_video: "关",
      },
      feedbackMap({
        uploadStore: {
          state: RPA_FEEDBACK_STATES.FAILED,
          label: "失败",
        },
        restockTest: {
          state: RPA_FEEDBACK_STATES.BLOCKED,
          label: "",
        },
      }),
    );

    expect(summary.label).toBe("上传店铺：失败");
  });

  it("blocks ads and video until restock succeeds", () => {
    const summary = summarizeRpaWorkflow(
      {
        ai_listing: "关",
        upload_store: "关",
        restock_test: "开",
        sp_auto_fixed: "开",
        upload_video: "开",
      },
      feedbackMap({
        restockTest: {
          state: RPA_FEEDBACK_STATES.FAILED,
          label: "失败",
        },
        spAutoFixed: {
          state: RPA_FEEDBACK_STATES.BLOCKED,
          label: "",
        },
        uploadVideo: {
          state: RPA_FEEDBACK_STATES.BLOCKED,
          label: "",
        },
      }),
    );

    expect(summary.label).toBe("发补货测试：失败");
  });

  it("keeps ads and video independent after successful restock", () => {
    const summary = summarizeRpaWorkflow(
      {
        ai_listing: "关",
        upload_store: "关",
        restock_test: "关",
        sp_auto_fixed: "开",
        upload_video: "开",
      },
      feedbackMap({
        spAutoFixed: {
          state: RPA_FEEDBACK_STATES.FAILED,
          label: "失败",
        },
        uploadVideo: {
          state: RPA_FEEDBACK_STATES.WAITING,
          label: "等待上传",
        },
      }),
    );

    expect(summary.label).toBe(
      "广告失败(1/1)；视频等待上传",
    );
    expect(summary.state).toBe(RPA_FEEDBACK_STATES.FAILED);
  });

});
