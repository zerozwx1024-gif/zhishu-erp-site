import { describe, expect, it } from "vitest";

import {
  aggregateFeedbackOwnerRows,
  aggregateTaskStatusCounts,
  aggregateFeedbackSnapshotRows,
  buildTaskStatusTotals,
  percentage,
  summarizeFeedbackStatusCounts,
  sumOverallStatusCounts,
  sumTaskStateTotal,
} from "./rpa-chart-data";

const snapshots = [
  {
    statusCounts: { manual: 2, success: 5 },
    taskCounts: {
      aiListing: { manual: 1, success: 2 },
      uploadStore: { manual: 1, success: 3 },
    },
  },
  {
    statusCounts: { manual: 1, success: 6 },
    taskCounts: {
      aiListing: { manual: 0, success: 3 },
      uploadStore: { manual: 1, success: 3 },
    },
  },
];

describe("RPA chart data", () => {
  it("aggregates selected task and status counts", () => {
    expect(
      aggregateTaskStatusCounts(
        snapshots[0],
        ["aiListing", "uploadStore"],
        ["manual", "success"],
      ),
    ).toEqual({ manual: 2, success: 5 });
  });

  it("sums overall states across selected snapshots", () => {
    expect(
      sumOverallStatusCounts(snapshots, ["manual", "success"]),
    ).toEqual({ manual: 3, success: 11 });
  });

  it("builds task totals for the horizontal distribution chart", () => {
    expect(
      buildTaskStatusTotals(
        snapshots,
        [
          { key: "aiListing", label: "AI写Listing" },
          { key: "uploadStore", label: "上传店铺" },
        ],
        ["manual", "success"],
      ),
    ).toEqual([
      {
        key: "aiListing",
        label: "AI写Listing",
        counts: { manual: 1, success: 5 },
        total: 6,
      },
      {
        key: "uploadStore",
        label: "上传店铺",
        counts: { manual: 2, success: 6 },
        total: 8,
      },
    ]);
  });

  it("calculates task denominators and percentages", () => {
    expect(
      sumTaskStateTotal(snapshots[0], ["aiListing", "uploadStore"]),
    ).toBe(7);
    expect(percentage(2, 8)).toBe(25);
    expect(percentage(2, 0)).toBe(0);
  });

  it("maps legacy chart states to the four visible feedback values", () => {
    expect(
      summarizeFeedbackStatusCounts({
        manual: 2,
        failed: 3,
        blocked: 4,
        running: 5,
        waiting: 6,
        success: 7,
        disabled: 8,
      }),
    ).toEqual({
      manual: 2,
      failed: 3,
      waiting: 15,
      success: 7,
    });
  });

  it("aggregates date-owner snapshots by hour", () => {
    const result = aggregateFeedbackSnapshotRows([
      {
        snapshotHour: "2026-11-16 20:00:00",
        capturedAt: "2026-11-16 20:01:00",
        productCount: 2,
        enabledTaskCount: 4,
        statusCounts: { success: 1, failed: 1 },
        taskWaitingCounts: { aiListing: 1, adOpen: 2 },
        noFeedbackCount: 1,
        waitingOver5dCount: 1,
        manualOver3dCount: 0,
      },
      {
        snapshotHour: "2026-11-16 20:00:00",
        capturedAt: "2026-11-16 20:02:00",
        productCount: 3,
        enabledTaskCount: 6,
        statusCounts: { manual: 1, waiting: 2 },
        taskWaitingCounts: { aiListing: 2, adOpen: 1 },
        noFeedbackCount: 2,
        waitingOver5dCount: 2,
        manualOver3dCount: 1,
      },
    ]);

    expect(result).toHaveLength(1);
    expect(result[0]).toMatchObject({
      productCount: 5,
      enabledTaskCount: 10,
      statusCounts: {
        success: 1,
        failed: 1,
        manual: 1,
        waiting: 2,
      },
      taskWaitingCounts: { aiListing: 3, adOpen: 3 },
      noFeedbackCount: 3,
      waitingOver5dCount: 3,
      manualOver3dCount: 1,
    });
  });

  it("combines the latest date rows for the same owner", () => {
    const result = aggregateFeedbackOwnerRows([
      {
        importDate: "2026-11-15",
        capturedAt: "2026-11-16 20:01:00",
        ownerName: "张三",
        department: "运营一组",
        groupName: "1.1",
        aiListingWaiting: 1,
        productCount: 2,
        successCount: 1,
        waitingCount: 1,
        noFeedbackCount: 1,
      },
      {
        importDate: "2026-11-16",
        capturedAt: "2026-11-16 20:01:00",
        ownerName: "张三",
        department: "运营二组",
        groupName: "2.1",
        aiListingWaiting: 2,
        productCount: 3,
        successCount: 1,
        manualCount: 1,
        failedCount: 1,
        noFeedbackCount: 1,
      },
      {
        importDate: "2026-11-16",
        capturedAt: "2026-11-16 20:01:00",
        ownerName: "李四",
        department: "运营二组",
        groupName: "2.1",
        productCount: 1,
        successCount: 1,
      },
    ]);

    expect(result).toHaveLength(2);
    expect(result[1]).toMatchObject({
      id: "owner:张三",
      ownerName: "张三",
      department: "运营二组",
      groupName: "2.1",
      aiListingWaiting: 3,
      productCount: 5,
      successCount: 2,
      manualCount: 1,
      failedCount: 1,
      waitingCount: 1,
      noFeedbackCount: 2,
    });
  });
});
