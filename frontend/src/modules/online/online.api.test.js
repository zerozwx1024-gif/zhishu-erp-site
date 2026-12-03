import { beforeEach, describe, expect, it, vi } from "vitest";

const { get } = vi.hoisted(() => ({ get: vi.fn() }));

vi.mock("@/shared/api/http", () => ({
  default: { get },
}));

import {
  fetchAllAmazonProductPages,
  fetchAmazonImportView,
  getCachedAmazonImportView,
  invalidateAmazonImportViewCache,
} from "./online.api";

function productResponse(id = 1) {
  return {
    data: {
      count: 1,
      results: [{ id, msku: `MSKU-${id}` }],
    },
  };
}

describe("online import view cache", () => {
  beforeEach(() => {
    get.mockReset();
    invalidateAmazonImportViewCache();
  });

  it("stores successful view responses for a short cache hit", async () => {
    get.mockResolvedValue(productResponse());

    await fetchAmazonImportView({
      page: 1,
      pageSize: 200,
      view: "restock-test",
    });

    expect(
      getCachedAmazonImportView({
        page: 1,
        pageSize: 200,
        view: "restock-test",
      }),
    ).toMatchObject({
      productCount: 1,
      products: [{ id: 1, msku: "MSKU-1" }],
    });
    expect(
      getCachedAmazonImportView({
        page: 1,
        pageSize: 200,
        view: "ad-open",
      }),
    ).toBeNull();
  });

  it("deduplicates concurrent requests with identical filters", async () => {
    let resolveRequest;
    get.mockReturnValue(
      new Promise((resolve) => {
        resolveRequest = resolve;
      }),
    );

    const first = fetchAmazonImportView({
      page: 1,
      pageSize: 100,
      filters: { store: "Demo", owner_name: "Alice" },
      view: "upload-store",
    });
    const second = fetchAmazonImportView({
      page: 1,
      pageSize: 100,
      filters: { owner_name: "Alice", store: "Demo" },
      view: "upload-store",
    });

    expect(get).toHaveBeenCalledTimes(1);
    resolveRequest(productResponse(2));
    await expect(Promise.all([first, second])).resolves.toEqual([
      expect.objectContaining({ productCount: 1 }),
      expect.objectContaining({ productCount: 1 }),
    ]);
  });

  it("loads every page for an export and reports progress", async () => {
    get
      .mockResolvedValueOnce({
        data: {
          count: 3,
          results: [{ id: 1 }, { id: 2 }],
        },
      })
      .mockResolvedValueOnce({
        data: {
          count: 3,
          results: [{ id: 3 }],
        },
      });
    const progress = vi.fn();

    const result = await fetchAllAmazonProductPages({
      filters: { store: "Demo" },
      view: "upload-store",
      pageSize: 2,
      onProgress: progress,
    });

    expect(result).toEqual({
      rows: [{ id: 1 }, { id: 2 }, { id: 3 }],
      total: 3,
      truncated: false,
    });
    expect(progress).toHaveBeenLastCalledWith({
      page: 2,
      loaded: 3,
      total: 3,
    });
    expect(get).toHaveBeenNthCalledWith(
      2,
      "/online/amazon-products/",
      expect.objectContaining({
        headers: expect.objectContaining({
          "Cache-Control": "no-cache",
          Pragma: "no-cache",
        }),
        params: expect.objectContaining({
          _ts: expect.any(Number),
          page: 2,
          page_size: 2,
          store: "Demo",
          view: "upload-store",
        }),
      }),
    );
  });

  it("caps export rows and marks a truncated result", async () => {
    get.mockResolvedValue({
      data: {
        count: 6,
        results: [{ id: 1 }, { id: 2 }, { id: 3 }],
      },
    });

    const result = await fetchAllAmazonProductPages({
      pageSize: 3,
      maxRows: 3,
      view: "ad-open",
    });

    expect(result.rows).toHaveLength(3);
    expect(result.truncated).toBe(true);
  });
});
