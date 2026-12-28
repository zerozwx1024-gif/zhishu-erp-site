import { describe, expect, it } from "vitest";

import {
  columnConfigSignature,
  columnTemplateConfig,
  createDefaultTemplateConfig,
  currentTemplateConfig,
  matchingUserTemplate,
  normalizeColumnTemplate,
  resolveColumnConfig,
} from "./online-column-template-model";

const columns = ["a", "b", "c", "d"].map((key) => ({ key }));

describe("online column template model", () => {
  it("normalizes hidden, pinned and order keys", () => {
    expect(
      resolveColumnConfig(columns, {
        hiddenKeys: ["b", "missing"],
        pinnedKeys: ["a", "b", "missing"],
        rightPinnedKeys: ["a", "d"],
        columnOrder: ["c", "missing", "a"],
      }),
    ).toEqual({
      hiddenKeys: ["b"],
      pinnedKeys: ["a"],
      rightPinnedKeys: ["d"],
      columnOrder: ["c", "a", "b", "d"],
    });
    expect(
      columnConfigSignature(columns, {
        hiddenKeys: ["b"],
        pinnedKeys: ["a", "b"],
        rightPinnedKeys: ["a", "d"],
        columnOrder: ["c"],
      }),
    ).toBe(
      columnConfigSignature(columns, {
        hiddenKeys: ["b", "x"],
        pinnedKeys: ["a"],
        rightPinnedKeys: ["d"],
        columnOrder: ["c", "a"],
      }),
    );
  });

  it("keeps default and current template shapes stable", () => {
    expect(
      createDefaultTemplateConfig(columns, {
        mode: "columns",
        defaultPinnedKeys: ["a"],
        defaultRightPinnedKeys: ["d"],
        defaultColumnOrder: ["b", "a"],
      }),
    ).toEqual({
      hiddenKeys: [],
      pinnedKeys: ["a"],
      rightPinnedKeys: ["d"],
      columnOrder: ["b", "a", "c", "d"],
    });
    expect(createDefaultTemplateConfig(columns, { mode: "export" }))
      .toEqual({
        hiddenKeys: [],
        pinnedKeys: [],
        rightPinnedKeys: [],
        columnOrder: [],
      });
    expect(
      currentTemplateConfig(
        {
          hiddenKeys: ["b"],
          pinnedKeys: ["a"],
          rightPinnedKeys: ["d"],
          columnOrder: ["c", "a"],
        },
        { mode: "columns" },
      ),
    ).toEqual({
      hiddenKeys: ["b"],
      pinnedKeys: ["a"],
      rightPinnedKeys: ["d"],
      columnOrder: ["c", "a"],
    });
  });

  it("keeps local and remote template normalization separate", () => {
    expect(
      normalizeColumnTemplate(
        {
          id: 1,
          name: "local",
          hiddenKeys: ["b"],
          pinnedKeys: ["a"],
          updatedAt: "local-time",
        },
        { columns, mode: "columns", source: "local" },
      ),
    ).toEqual({
      id: "1",
      name: "local",
      hiddenKeys: ["b"],
      pinnedKeys: ["a"],
      rightPinnedKeys: [],
      columnOrder: ["a", "b", "c", "d"],
      updatedAt: "local-time",
    });
    expect(
      normalizeColumnTemplate(
        {
          id: 2,
          name: "remote",
          config: {
            hiddenKeys: ["b"],
            pinnedKeys: ["a"],
            columnOrder: ["c"],
          },
          updated_at: "remote-time",
        },
        { columns, mode: "columns", source: "remote" },
      ),
    ).toEqual({
      id: "2",
      name: "remote",
      hiddenKeys: ["b"],
      pinnedKeys: ["a"],
      rightPinnedKeys: [],
      columnOrder: ["c", "a", "b", "d"],
      updatedAt: "remote-time",
    });
  });

  it("finds matching templates and keeps export configs minimal", () => {
    const templates = [
      {
        id: "t1",
        hiddenKeys: ["b"],
        pinnedKeys: ["a"],
        rightPinnedKeys: [],
        columnOrder: ["c", "a", "b", "d"],
      },
    ];
    expect(
      matchingUserTemplate(templates, columns, {
        hiddenKeys: ["b"],
        pinnedKeys: ["a"],
        columnOrder: ["c", "a", "b", "d"],
      })?.id,
    ).toBe("t1");
    expect(
      columnTemplateConfig(
        {
          hiddenKeys: ["b"],
          pinnedKeys: ["a"],
        },
        { columns, mode: "export" },
      ),
    ).toEqual({
      hiddenKeys: ["b"],
      pinnedKeys: [],
      rightPinnedKeys: [],
      columnOrder: [],
    });
  });
});
