import { describe, expect, it } from "vitest";

import { onlineTables } from "./online.config";
import onlineRoutes from "./online.routes";
import {
  ONLINE_ACTIONS,
  ONLINE_PERMISSIONS,
  ONLINE_SHEET_PERMISSIONS,
} from "./online.permissions";

describe("online component permissions", () => {
  it("assigns every visible sheet its own unique view permission", () => {
    const sheets = onlineTables.flatMap((table) =>
      table.sheets.filter((sheet) => sheet.placement !== "dialog"),
    );
    const assigned = sheets.map((sheet) => sheet.permission);

    expect(sheets).toHaveLength(8);
    expect(assigned).toEqual(
      Object.values(ONLINE_SHEET_PERMISSIONS),
    );
    expect(new Set(assigned).size).toBe(assigned.length);
  });

  it("keeps component actions separate from the legacy module code", () => {
    const actionCodes = Object.values(ONLINE_ACTIONS);

    expect(new Set(actionCodes).size).toBe(actionCodes.length);
    expect(actionCodes).not.toContain("online.update");
    expect(actionCodes.every((code) => code.startsWith("online."))).toBe(
      true,
    );
    expect(ONLINE_PERMISSIONS.view).toBe("online.view");
  });

  it("guards every online route with the matching sheet permission", () => {
    const sheetRoutes = onlineRoutes.filter(
      (route) => route.meta?.onlineSheetKey,
    );

    expect(
      Object.fromEntries(
        sheetRoutes.map((route) => [
          route.meta.onlineSheetKey,
          route.meta.permission,
        ]),
      ),
    ).toEqual(ONLINE_SHEET_PERMISSIONS);
  });
});
