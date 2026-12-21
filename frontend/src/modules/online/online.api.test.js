import { beforeEach, describe, expect, it, vi } from "vitest";

const { get, post } = vi.hoisted(() => ({
  get: vi.fn(),
  post: vi.fn(),
}));

vi.mock("@/shared/api/http", () => ({
  default: { get, post },
}));

import http from "@/shared/api/http";
import {
  fetchAllAmazonProductPages,
  fetchAmazonImportDropdownOptions,
  fetchAmazonImportView,
  fetchAmazonProductRevision,
  getCachedAmazonImportView,
  invalidateAmazonImportViewCache,
  resetAmazonProductAdOpenFeedback,
  watchAmazonProductRevisions,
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

  it("passes an abort signal for cancellable table loads", async () => {
    const controller = new AbortController();
    get.mockResolvedValue(productResponse(3));

    await fetchAmazonImportView({
      page: 1,
      pageSize: 200,
      view: "ad-open",
      signal: controller.signal,
    });

    expect(get.mock.calls[0][1]).toMatchObject({
      timeout: 20000,
      signal: controller.signal,
    });
  });

  it("reads the lightweight product revision endpoint", async () => {
    get.mockResolvedValue({ data: { revision: "abc123" } });
    const controller = new AbortController();

    await expect(
      fetchAmazonProductRevision({ signal: controller.signal }),
    ).resolves.toBe("abc123");
    expect(get).toHaveBeenCalledWith(
      expect.stringContaining("/amazon-products/revision/"),
      { timeout: 5000, signal: controller.signal },
    );
  });

  it("reads revision changes from the long-lived stream", async () => {
    const encoder = new TextEncoder();
    const chunks = [
      { value: encoder.encode('{"revision":"rev-1"}\n{"revision":'), done: false },
      { value: encoder.encode('"rev-2"}\n'), done: false },
      { value: new Uint8Array(), done: true },
    ];
    const getReader = vi.fn(() => ({
      read: vi.fn()
        .mockResolvedValueOnce(chunks[0])
        .mockResolvedValueOnce(chunks[1])
        .mockResolvedValueOnce(chunks[2]),
    }));
    const fetchMock = vi.fn().mockResolvedValue({
      ok: true,
      body: { getReader },
    });
    vi.stubGlobal("fetch", fetchMock);
    vi.stubGlobal("sessionStorage", {
      getItem: vi.fn(() => "test-token"),
    });
    const onRevision = vi.fn();
    const controller = new AbortController();
    http.defaults = { baseURL: "https://api.example.com/api" };

    try {
      await watchAmazonProductRevisions({
        signal: controller.signal,
        onRevision,
      });
    } finally {
      delete http.defaults;
      vi.unstubAllGlobals();
    }

    expect(fetchMock).toHaveBeenCalledWith(
      "https://api.example.com/api/online/amazon-products/revision-stream/",
      expect.objectContaining({
        cache: "no-store",
        signal: controller.signal,
      }),
    );
    expect(onRevision.mock.calls).toEqual([["rev-1"], ["rev-2"]]);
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

describe("ad-open feedback reset payload", () => {
  beforeEach(() => {
    post.mockReset();
    post.mockResolvedValue({ data: {} });
  });

  it("uses the singular field accepted by older backends for one type", async () => {
    await resetAmazonProductAdOpenFeedback(276, ["SP-自动-捡"]);

    expect(post).toHaveBeenCalledWith(
      "/online/amazon-products/276/ad-open-reset/",
      { campaign_type: "SP-自动-捡" },
      { timeout: 20000 },
    );
  });

  it("uses the plural field only when multiple types are requested", async () => {
    await resetAmazonProductAdOpenFeedback(276, [
      "SP-自动-捡",
      "SB-视频",
    ]);

    expect(post).toHaveBeenCalledWith(
      "/online/amazon-products/276/ad-open-reset/",
      { campaign_types: ["SP-自动-捡", "SB-视频"] },
      { timeout: 20000 },
    );
  });
});

describe("import dropdown options", () => {
  beforeEach(() => {
    get.mockReset();
  });

  it("loads canonical options from the import template endpoint", async () => {
    get.mockResolvedValue({
      data: {
        owners: ["刘琛"],
        stores: ["lumix"],
        source_countries: ["美国", "沙特", "阿联酋", "土耳其"],
      },
    });

    const options = await fetchAmazonImportDropdownOptions();

    expect(get).toHaveBeenCalledWith(
      "/online/amazon-import-dropdown-options/",
      { timeout: 30000 },
    );
    expect(options.owners).toContain("刘琛");
    expect(options.source_countries).toContain("土耳其");
  });
});
