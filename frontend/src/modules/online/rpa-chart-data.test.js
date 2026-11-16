import { describe, expect, it } from "vitest";

import {
  aggregateTaskStatusCounts,
  buildTaskStatusTotals,
  percentage,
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
});
