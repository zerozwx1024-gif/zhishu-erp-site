import { describe, expect, it } from "vitest";

import {
  allPermissionCodes,
  flattenPermissionNodes,
  permissionCodesForMenu,
  permissionNodesForMenu,
  permissionNodeKey,
  summarizePermissionSelection,
} from "./rolePermissionModel";

describe("role permission navigation model", () => {
  it("keeps menus without children as a single selectable node", () => {
    const nodes = flattenPermissionNodes([
      {
        key: "system",
        label: "系统配置",
        menus: [
          {
            key: "audit",
            label: "审计日志",
          },
        ],
      },
    ]);

    expect(nodes).toHaveLength(1);
    expect(nodes[0]).toMatchObject({
      key: "audit",
      menuKey: "audit",
      childKey: "",
      label: "审计日志",
    });
  });

  it("creates a selectable node for every third-level category", () => {
    const nodes = flattenPermissionNodes([
      {
        key: "online",
        label: "在线表",
        menus: [
          {
            key: "automation",
            label: "全自动化",
            children: [
              {
                key: "summary",
                label: "总表",
                visibility: "online.summary.view",
              },
              {
                key: "ad-open",
                label: "开广告",
                visibility: "online.ad_open.view",
              },
            ],
          },
        ],
      },
    ]);

    expect(nodes.map((node) => node.key)).toEqual([
      "automation::summary",
      "automation::ad-open",
    ]);
    expect(nodes[1]).toMatchObject({
      groupLabel: "在线表",
      menuLabel: "全自动化",
      childLabel: "开广告",
      label: "开广告",
      permission: {
        visibility: "online.ad_open.view",
      },
    });
  });

  it("builds stable unique node keys", () => {
    expect(permissionNodeKey("automation")).toBe("automation");
    expect(permissionNodeKey("automation", "upload-video")).toBe(
      "automation::upload-video",
    );
  });

  it("collects and summarizes page, action, and field permissions", () => {
    const groups = [
      {
        key: "online",
        label: "在线表",
        menus: [
          {
            key: "automation",
            label: "全自动化",
            children: [
              {
                key: "import-records",
                label: "导入记录",
                visibility: "online.import_records.view",
                actions: [
                  { code: "online.import", label: "导入" },
                  { code: "online.update", label: "修改" },
                ],
                fields: [
                  {
                    code: "online.field.sample",
                    label: "样本",
                  },
                ],
              },
            ],
          },
        ],
      },
    ];

    expect(
      permissionNodesForMenu(groups[0].menus[0]).flatMap(
        permissionCodesForMenu,
      ),
    ).toEqual([
      "online.import_records.view",
      "online.import",
      "online.update",
      "online.field.sample",
    ]);
    expect(allPermissionCodes(groups)).toHaveLength(4);
    expect(
      summarizePermissionSelection(groups, [
        "online.import_records.view",
        "online.update",
      ]),
    ).toMatchObject({
      selectedTotal: 2,
      availableTotal: 4,
      selectedPages: 1,
      availablePages: 1,
      selectedActions: 1,
      availableActions: 2,
      selectedFields: 0,
      availableFields: 1,
    });
  });
});
