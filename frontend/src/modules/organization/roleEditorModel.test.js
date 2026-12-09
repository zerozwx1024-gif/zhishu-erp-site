import { describe, expect, it } from "vitest";

import {
  emptyRoleForm,
  isRoleDirty,
  normalizeRoleCode,
  roleFormFromRow,
  rolePayload,
  roleSnapshot,
} from "./roleEditorModel";

describe("role editor model", () => {
  it("normalizes role codes to backend-safe uppercase characters", () => {
    expect(normalizeRoleCode(" sales-manager ")).toBe("SALES-MANAGER");
    expect(normalizeRoleCode("ops_manager")).toBe("OPS_MANAGER");
    expect(normalizeRoleCode("crm-v2")).toBe("CRM-V2");
  });

  it("builds a clean payload and unique sorted permissions", () => {
    const form = {
      ...emptyRoleForm(),
      name: " 运营主管 ",
      code: "ops_manager",
      description: "  管理运营流程  ",
      sort: "12",
      permission_codes: ["b", "a", "a"],
    };

    expect(rolePayload(form)).toEqual({
      name: "运营主管",
      code: "OPS_MANAGER",
      description: "管理运营流程",
      status: "active",
      sort: 12,
      permission_codes: ["a", "b"],
    });
  });

  it("tracks changes only within editable role fields", () => {
    const form = roleFormFromRow({
      id: 7,
      name: "运营主管",
      code: "OPS_MANAGER",
      status: "active",
      selected_permission_codes: ["online.view"],
      created_at: "2026-01-01T00:00:00Z",
    });
    const snapshot = roleSnapshot(form);

    expect(isRoleDirty(form, snapshot)).toBe(false);
    form.updated_at = "2026-02-01T00:00:00Z";
    expect(isRoleDirty(form, snapshot)).toBe(false);
    form.permission_codes = ["online.view", "online.import"];
    expect(isRoleDirty(form, snapshot)).toBe(true);
  });
});
