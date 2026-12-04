// @vitest-environment jsdom
import { beforeEach, describe, expect, it } from "vitest"

import {
  readOnlineColumnTemplates,
  writeOnlineColumnTemplates,
} from "./online-column-templates"

describe("online column templates", () => {
  beforeEach(() => {
    localStorage.clear()
  })

  it("stores templates independently for each user and table", () => {
    writeOnlineColumnTemplates("user-1", "summary", [
      {
        id: "daily",
        name: "日常视图",
        hiddenKeys: ["id"],
        pinnedKeys: ["msku"],
        rightPinnedKeys: ["actions"],
        columnOrder: ["msku", "actions", "id"],
      },
    ])

    expect(readOnlineColumnTemplates("user-1", "summary")).toEqual([
      {
        id: "daily",
        name: "日常视图",
        hiddenKeys: ["id"],
        pinnedKeys: ["msku"],
        rightPinnedKeys: ["actions"],
        columnOrder: ["msku", "actions", "id"],
        updatedAt: "",
      },
    ])
    expect(readOnlineColumnTemplates("user-2", "summary")).toEqual([])
    expect(readOnlineColumnTemplates("user-1", "upload")).toEqual([])
  })

  it("ignores malformed template data", () => {
    localStorage.setItem(
      "erp:online-column-templates:v1:user-1:summary",
      "{bad json",
    )
    expect(readOnlineColumnTemplates("user-1", "summary")).toEqual([])
  })
})
