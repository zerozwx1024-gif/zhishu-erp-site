import { beforeEach, describe, expect, it, vi } from "vitest";

const { get } = vi.hoisted(() => ({ get: vi.fn() }));

vi.mock("@/shared/api/http", () => ({
  default: { get },
}));

import {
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
});
