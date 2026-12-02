import { readFileSync } from "node:fs"

import { describe, expect, it } from "vitest"

const TABLE_COMPONENTS = [
  "AmazonListingTable.vue",
  "AmazonUploadStoreTable.vue",
  "AmazonRestockTestTable.vue",
  "AmazonAdOpenTable.vue",
  "AmazonUploadVideoTable.vue",
]

describe("online table adaptive column widths", () => {
  it.each(TABLE_COMPONENTS)(
    "configures an explicit width for every column in %s",
    (fileName) => {
      const source = readFileSync(
        new URL(`./${fileName}`, import.meta.url),
        "utf8",
      )
      const columns = [
        ...source.matchAll(/<el-table-column\b[\s\S]*?>/g),
      ].map(([tag]) => tag)
      const unconfigured = columns.filter(
        (tag) => !/\bwidth=|\bmin-width=/.test(tag),
      )

      expect(unconfigured).toEqual([])
    },
  )
})
