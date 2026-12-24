// @vitest-environment jsdom

import { flushPromises, mount } from "@vue/test-utils";
import { beforeEach, describe, expect, it, vi } from "vitest";

const { confirm } = vi.hoisted(() => ({
  confirm: vi.fn(() => Promise.resolve("confirm")),
}));

vi.mock("element-plus", async (importOriginal) => {
  const actual = await importOriginal();
  return {
    ...actual,
    ElMessage: {
      error: vi.fn(),
      success: vi.fn(),
      warning: vi.fn(),
    },
    ElMessageBox: {
      confirm,
      prompt: vi.fn(),
    },
  };
});

vi.mock("@/modules/auth/auth.store", () => ({
  useAuthStore: () => ({
    account: { id: "test-user" },
  }),
}));

import OnlineColumnWidthDialog from "./OnlineColumnWidthDialog.vue";

describe("OnlineColumnWidthDialog", () => {
  beforeEach(() => {
    localStorage.clear();
    confirm.mockClear();
  });

  it("applies the system defaults immediately after deleting the selected template", async () => {
    localStorage.setItem(
      "erp:online-column-width-templates:v1:test-user:restock",
      JSON.stringify([
        {
          id: "test-template",
          name: "测试",
          columnWidths: { id: 100, msku: 100 },
        },
      ]),
    );
    const wrapper = mount(OnlineColumnWidthDialog, {
      props: {
        modelValue: true,
        columns: [
          { key: "id", label: "ID" },
          { key: "msku", label: "MSKU" },
        ],
        columnWidths: { id: 100, msku: 100 },
        defaultColumnWidths: { id: 45, msku: 150 },
        templateKey: "restock",
      },
      global: {
        stubs: {
          teleport: true,
          "el-button": true,
          "el-drawer": {
            template:
              "<div><slot /><slot name='footer' /></div>",
          },
          "el-empty": true,
          "el-input": true,
        },
      },
    });

    await wrapper
      .get(".online-template-picker__delete")
      .trigger("click");
    await flushPromises();

    expect(confirm).toHaveBeenCalledOnce();
    expect(wrapper.emitted("save")).toEqual([
      [{ columnWidths: { id: 45, msku: 150 } }],
    ]);
    expect(wrapper.emitted("update:modelValue")).toEqual([[false]]);
  });
});
