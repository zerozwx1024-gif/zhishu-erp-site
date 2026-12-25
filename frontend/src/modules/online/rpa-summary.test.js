import { describe, expect, it } from "vitest";

import {
  RPA_FEEDBACK_STATES,
  RPA_IMPORT_DATA_COLUMNS,
  RPA_SUMMARY_TASKS,
  RPA_TASKS,
  rpaFeedbackAttentionKey,
  rpaTaskFeedback,
  rpaTaskSwitch,
  rpaSummaryFeedbackLabel,
  rpaSummaryImages,
  rpaSummaryListing,
  rpaSummaryOverallFeedback,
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
  it("defines ten tasks and keeps SB video disabled", () => {
    expect(RPA_TASKS).toHaveLength(10);
    expect(RPA_TASKS.filter((task) => task.kind === "adOpen")).toHaveLength(6);
    const sbVideo = RPA_TASKS.find((task) => task.key === "sbVideo");
    expect(rpaTaskSwitch({}, sbVideo)).toBe("禁用");
    expect(rpaTaskFeedback({}, sbVideo).state).toBe(
      RPA_FEEDBACK_STATES.DISABLED,
    );
  });

  it("defines the current import columns and 9 summary tasks", () => {
    expect(RPA_IMPORT_DATA_COLUMNS.map((column) => column.letter)).toEqual(
      [
        "A", "B", "C", "D", "E", "F", "G", "H", "I",
        "J", "K", "L", "T", "U", "V", "W",
        "X", "Y", "Z", "AA", "AB", "AC", "AD", "AE",
        "AF", "AG", "AH", "AI", "AJ",
      ],
    );
    expect(RPA_SUMMARY_TASKS).toHaveLength(9);
    expect(RPA_SUMMARY_TASKS.some((task) => task.key === "sbVideo")).toBe(
      false,
    );
  });

  it("maps every feedback state to one of four summary values", () => {
    expect(
      rpaSummaryFeedbackLabel({ state: RPA_FEEDBACK_STATES.SUCCESS }),
    ).toBe("运行成功");
    expect(
      rpaSummaryFeedbackLabel({ state: RPA_FEEDBACK_STATES.FAILED }),
    ).toBe("运行失败");
    expect(
      rpaSummaryFeedbackLabel({ state: RPA_FEEDBACK_STATES.MANUAL }),
    ).toBe("人工介入");
    for (const state of [
      RPA_FEEDBACK_STATES.WAITING,
      RPA_FEEDBACK_STATES.RUNNING,
      RPA_FEEDBACK_STATES.BLOCKED,
      RPA_FEEDBACK_STATES.DISABLED,
    ]) {
      expect(rpaSummaryFeedbackLabel({ state })).toBe("等待运行");
    }
    expect(
      rpaSummaryFeedbackLabel(
        { state: RPA_FEEDBACK_STATES.SUCCESS },
        false,
      ),
    ).toBe("");
  });

  it("uses the unified listing field and processed image field", () => {
    expect(
      rpaSummaryListing({
        manual_listing_data: { title: "手动标题" },
        ai_listing_selected: { title: "AI标题" },
        upload_listing: { title: "旧快照" },
      }).title,
    ).toBe("旧快照");

    expect(
      rpaSummaryImages({
        manual_image_links: ["manual"],
        image_links: ["processed"],
      }),
    ).toEqual(["processed"]);
    expect(
      rpaSummaryImages({
        manual_image_links: ["manual"],
        image_links: ["processed"],
      }),
    ).toEqual(["processed"]);
    expect(
      rpaSummaryImages({
        manual_image_links: ["legacy"],
        image_links: [],
      }),
    ).toEqual([]);
  });

  it("builds overall feedback from ordered non-empty task results", () => {
    const values = (items) =>
      Object.fromEntries(
        RPA_SUMMARY_TASKS.map((task, index) => [
          task.key,
          items[index] || "",
        ]),
      );

    expect(
      rpaSummaryOverallFeedback(
        values([
          "运行成功",
          "人工介入",
          "运行成功",
          "运行成功",
          "运行成功",
          "运行成功",
          "运行成功",
          "运行成功",
          "",
          "",
        ]),
      ),
    ).toBe("人工介入(2/8)");
    expect(
      rpaSummaryOverallFeedback(
        values([
          "运行成功",
          "运行成功",
          "运行成功",
          "运行成功",
          "运行成功",
          "运行失败",
          "等待运行",
          "人工介入",
          "运行成功",
          "运行成功",
        ]),
      ),
    ).toBe("运行失败(6/9)");
    expect(
      rpaSummaryOverallFeedback(
        values([
          "运行成功",
          "运行成功",
          "运行成功",
          "运行成功",
          "运行成功",
          "运行成功",
          "运行成功",
          "运行成功",
          "",
          "",
        ]),
      ),
    ).toBe("运行成功(8/8)");
    expect(rpaSummaryOverallFeedback(values([]))).toBe("");
  });

  it("marks enabled work without a result as waiting", () => {
    const row = {
      ai_listing: "开",
      upload_store: "关",
      restock_test: "关",
    };
    expect(rpaTaskFeedback(row, RPA_TASKS[0]).label).toBe("等待运行");
  });

  it("turns an AI Listing generation failure into failed", () => {
    const feedback = rpaTaskFeedback(
      {
        ai_listing: "开",
        ai_listing_task_status: "failed",
        ai_listing_task_error: "生成超时",
      },
      RPA_TASKS[0],
    );

    expect(feedback.state).toBe(RPA_FEEDBACK_STATES.FAILED);
    expect(feedback.detail).toBe("生成超时");
  });

  it("asks for manual handling when sample scraping fails", () => {
    const feedback = rpaTaskFeedback(
      {
        ai_listing: "开",
        sample_scrape_status: "failed",
        sample_scrape_error: "样本页面无法访问",
      },
      RPA_TASKS[0],
    );

    expect(feedback.state).toBe(RPA_FEEDBACK_STATES.MANUAL);
    expect(feedback.detail).toBe("样本页面无法访问");
  });

  it("asks for manual handling after AI Listing results are generated", () => {
    for (const row of [
      {
        ai_listing: "开",
        ai_listing_task_status: "success",
        sample_scrape_status: "success",
      },
      {
        ai_listing: "开",
        ai_listing_candidates: [{ title: "候选 Listing" }],
      },
    ]) {
      const feedback = rpaTaskFeedback(row, RPA_TASKS[0]);

      expect(feedback.state).toBe(RPA_FEEDBACK_STATES.MANUAL);
      expect(feedback.detail).toContain("等待运营选择");
    }
  });

  it("keeps a selected AI Listing result successful", () => {
    const feedback = rpaTaskFeedback(
      {
        ai_listing: "开",
        ai_listing_task_status: "failed",
        ai_listing_selected: { title: "已选 Listing" },
      },
      RPA_TASKS[0],
    );

    expect(feedback.state).toBe(RPA_FEEDBACK_STATES.SUCCESS);
  });

  it("waits for restock-managed ASIN when the restock switch is on", () => {
    const task = RPA_TASKS.find((item) => item.key === "spAutoPick");
    const feedback = rpaTaskFeedback(
      {
        ai_listing: "关",
        upload_store: "关",
        sp_auto_pick: "开",
        restock_test: "开",
        restock_test_result: "idle",
        msku: "MSKU-1",
        date_time: "2026-10-23",
        owner_name: "王丹",
        department: "运营部",
        group_name: "1.1",
        store: "kulsa",
        country: "沙特",
        product_type: "老品",
        chinese_keyword: "情人节贺卡",
      },
      task,
    );

    expect(feedback.state).toBe(RPA_FEEDBACK_STATES.BLOCKED);
    expect(feedback.detail).toContain("流程回写");
  });

  it("asks for manual handling when restock fails without an ASIN", () => {
    const task = RPA_TASKS.find((item) => item.key === "spAutoPick");
    const row = {
      ai_listing: "关",
      upload_store: "关",
      restock_test: "开",
      sp_auto_pick: "开",
      restock_test_result: "idle",
      restock_test_asin: "B012345678",
      msku: "MSKU-1",
      date_time: "2026-10-23",
      owner_name: "王丹",
      department: "运营部",
      group_name: "1.1",
      store: "kulsa",
      country: "沙特",
      product_type: "老品",
      chinese_keyword: "情人节贺卡",
    };
    expect(rpaTaskFeedback(row, task).state).toBe(
      RPA_FEEDBACK_STATES.WAITING,
    );

    row.restock_test_result = "failed";
    row.restock_test_error = "搜索不到MSKU";
    row.restock_test_asin = "-";
    const failedFeedback = rpaTaskFeedback(row, task);
    expect(failedFeedback.state).toBe(
      RPA_FEEDBACK_STATES.MANUAL,
    );
    expect(failedFeedback.detail).toBe("发补货测试失败且未获取ASIN");
    expect(failedFeedback.detail).not.toContain("搜索不到MSKU");
    expect(
      rpaSummaryFeedbackLabel(failedFeedback),
    ).toBe("人工介入");

    row.restock_test_asin = "B012345678";
    expect(rpaTaskFeedback(row, task).state).toBe(
      RPA_FEEDBACK_STATES.WAITING,
    );
  });

  it("reports manual intervention for all enabled ads after failed restock", () => {
    const row = {
      ai_listing: "开",
      upload_store: "开",
      restock_test: "开",
      restock_test_result: "failed",
      restock_test_error: "搜索不到MSKU",
      restock_test_asin: "",
      sp_auto_pick: "开",
      sp_manual_asin: "开",
      sp_manual_keyword: "开",
      sd_asin: "开",
      sd_audience: "开",
    };
    const enabledAdTasks = RPA_SUMMARY_TASKS.filter(
      (task) => task.kind === "adOpen",
    );
    const feedbacks = Object.fromEntries(
      enabledAdTasks.map((task) => [
        task.key,
        rpaTaskFeedback(row, task),
      ]),
    );

    expect(
      Object.values(feedbacks).every(
        (feedback) => feedback.state === RPA_FEEDBACK_STATES.MANUAL,
      ),
    ).toBe(true);

    const summaryValues = Object.fromEntries(
      enabledAdTasks.map((task) => [
        task.key,
        rpaSummaryFeedbackLabel(feedbacks[task.key], true),
      ]),
    );
    expect(
      rpaSummaryOverallFeedback(summaryValues, enabledAdTasks),
    ).toBe("人工介入(1/5)");
  });

  it("does not require restock in the independent-ad flow", () => {
    const task = RPA_TASKS.find((item) => item.key === "spAutoPick");
    const row = {
      ai_listing: "关",
      upload_store: "关",
      restock_test: "关",
      sp_auto_pick: "开",
      restock_test_result: "idle",
      restock_test_asin: "B012345678",
      msku: "MSKU-1",
      date_time: "2026-10-23",
      owner_name: "王丹",
      department: "运营部",
      group_name: "1.1",
      store: "kulsa",
      country: "沙特",
      product_type: "老品",
      chinese_keyword: "情人节贺卡",
      english_keyword: "valentine card",
      brand: "Demo",
    };

    expect(rpaTaskFeedback(row, task).state).toBe(
      RPA_FEEDBACK_STATES.WAITING,
    );
  });

  it("allows upload video after a failed restock when ASIN was captured", () => {
    const task = RPA_TASKS.find((item) => item.key === "uploadVideo");
    const row = {
      product_type: "老品",
      m3u8_url: "https://video.example.com/a.m3u8",
      restock_test_result: "failed",
      restock_test_asin: "B012345678",
      upload_video: "开",
      upload_video_result: "",
      brand: "Demo",
      english_keyword: "fan",
    };

    expect(rpaTaskFeedback(row, task).state).toBe(
      RPA_FEEDBACK_STATES.WAITING,
    );
    row.restock_test_asin = "-";
    expect(rpaTaskFeedback(row, task).state).toBe(
      RPA_FEEDBACK_STATES.MANUAL,
    );
  });

  it("shows an assigned restock task as running", () => {
    const task = RPA_TASKS.find((item) => item.key === "restockTest");
    expect(
      rpaTaskFeedback(
        {
          restock_test: "开",
          restock_test_result: "assigned",
        },
        task,
      ).state,
    ).toBe(RPA_FEEDBACK_STATES.RUNNING);
  });

  it("marks upload video as manual when switch is on without brand or English keyword", () => {
    const task = RPA_TASKS.find((item) => item.key === "uploadVideo");
    const ready = {
      product_type: "老品",
      m3u8_url: "https://video.example.com/a.m3u8",
      restock_test_result: "failed",
      restock_test_asin: "B012345678",
      upload_video: "开",
      upload_video_result: "已上传",
      brand: "Demo",
      english_keyword: "fan",
    };

    expect(rpaTaskFeedback(ready, task).state).toBe(
      RPA_FEEDBACK_STATES.SUCCESS,
    );
    expect(
      rpaTaskFeedback({ ...ready, brand: "" }, task).state,
    ).toBe(RPA_FEEDBACK_STATES.MANUAL);
    expect(
      rpaTaskFeedback({ ...ready, english_keyword: "" }, task).state,
    ).toBe(RPA_FEEDBACK_STATES.MANUAL);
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
        sp_auto_pick: "开",
        upload_video: "开",
      },
      feedbackMap({
        restockTest: {
          state: RPA_FEEDBACK_STATES.FAILED,
          label: "失败",
        },
        spAutoPick: {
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
        sp_auto_pick: "开",
        upload_video: "开",
      },
      feedbackMap({
        spAutoPick: {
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
