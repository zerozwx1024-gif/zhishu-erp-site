import { describe, expect, it } from "vitest"

import {
  canRunOnlineAutoRefresh,
  ONLINE_AUTO_REFRESH_INTERVAL_MS,
  shouldRefreshParentSheet,
} from "./online-auto-refresh"

describe("online auto refresh", () => {
  it("uses a short visible-page refresh interval", () => {
    expect(ONLINE_AUTO_REFRESH_INTERVAL_MS).toBe(10_000)
  })

  it("refreshes an active visible data sheet", () => {
    expect(
      canRunOnlineAutoRefresh({
        componentActive: true,
        visibilityState: "visible",
        sheetKey: "temp-sheet",
      }),
    ).toBe(true)
  })

  it("skips hidden, inactive and busy pages", () => {
    expect(
      canRunOnlineAutoRefresh({
        componentActive: true,
        visibilityState: "hidden",
        sheetKey: "temp-sheet",
      }),
    ).toBe(false)
    expect(
      canRunOnlineAutoRefresh({
        componentActive: false,
        visibilityState: "visible",
        sheetKey: "temp-sheet",
      }),
    ).toBe(false)
    expect(
      canRunOnlineAutoRefresh({
        componentActive: true,
        visibilityState: "visible",
        loading: true,
        sheetKey: "temp-sheet",
      }),
    ).toBe(false)
    expect(
      canRunOnlineAutoRefresh({
        componentActive: true,
        visibilityState: "visible",
        refreshing: true,
        sheetKey: "temp-sheet",
      }),
    ).toBe(false)
    expect(
      canRunOnlineAutoRefresh({
        componentActive: true,
        visibilityState: "visible",
        uploading: true,
        sheetKey: "temp-sheet",
      }),
    ).toBe(false)
    expect(
      canRunOnlineAutoRefresh({
        componentActive: true,
        visibilityState: "visible",
        sheetKey: "ad-open",
      }),
    ).toBe(true)
    expect(
      canRunOnlineAutoRefresh({
        componentActive: true,
        visibilityState: "visible",
        sheetKey: "rpa-charts",
      }),
    ).toBe(true)
  })

  it("lets charts own their refresh while every data sheet polls", () => {
    expect(shouldRefreshParentSheet("ad-open")).toBe(true)
    expect(shouldRefreshParentSheet("restock-test")).toBe(true)
    expect(shouldRefreshParentSheet("rpa-charts")).toBe(false)
  })
})
