// @vitest-environment jsdom

import { describe, expect, it } from "vitest";

import {
  TABLE_COLUMN_WIDTHS,
  distributeColumnWidths,
  hasTagContent,
  hasDirectTextContent,
  hasStructuredCellContent,
  hasTextOnlyContent,
  getCellDisplayText,
  isElementTextTruncated,
  protectShortHeaderWidth,
  selectTableColumnWidth,
} from "./tableTextOverflow";

describe("table text overflow", () => {
  it("uses eight width buckets from 60 in steps of 20", () => {
    expect(TABLE_COLUMN_WIDTHS).toEqual([
      60, 80, 100, 120, 140, 160, 180, 200,
    ]);
  });

  it("detects content wider than its visible box", () => {
    const element = document.createElement("div");
    element.textContent = "Long cell content";
    Object.defineProperty(element, "clientWidth", { value: 80 });
    Object.defineProperty(element, "scrollWidth", { value: 160 });

    expect(isElementTextTruncated(element)).toBe(true);
  });

  it("normalizes line breaks in cell text", () => {
    const element = document.createElement("div");
    element.textContent = " Brand \n Product title ";

    expect(getCellDisplayText(element)).toBe("Brand Product title");
  });

  it("detects structured component content instead of plain text", () => {
    const plainCell = document.createElement("td");
    plainCell.innerHTML = "<div class=\"cell\">Plain text</div>";
    expect(hasStructuredCellContent(plainCell)).toBe(false);

    const tagCell = document.createElement("td");
    tagCell.innerHTML = "<div class=\"cell\"><span class=\"el-tag\">启用</span></div>";
    expect(hasStructuredCellContent(tagCell)).toBe(true);
    expect(hasTagContent(tagCell)).toBe(true);

    const buttonCell = document.createElement("td");
    buttonCell.innerHTML = "<div class=\"cell\"><button>编辑</button></div>";
    expect(hasStructuredCellContent(buttonCell)).toBe(true);
  });

  it("only treats elements with direct text as popover candidates", () => {
    const container = document.createElement("div");
    container.innerHTML = "<span>Text</span>";
    const textElement = container.querySelector("span");

    expect(hasDirectTextContent(container)).toBe(false);
    expect(hasDirectTextContent(textElement)).toBe(true);
    expect(hasTextOnlyContent(container)).toBe(true);
  });

  it("chooses the first width bucket that fits", () => {
    expect(selectTableColumnWidth(50)).toBe(60);
    expect(selectTableColumnWidth(60)).toBe(60);
    expect(selectTableColumnWidth(61)).toBe(80);
    expect(selectTableColumnWidth(80)).toBe(80);
    expect(selectTableColumnWidth(81)).toBe(100);
    expect(selectTableColumnWidth(101)).toBe(120);
    expect(selectTableColumnWidth(181)).toBe(200);
    expect(selectTableColumnWidth(200)).toBe(200);
    expect(selectTableColumnWidth(700)).toBe(200);
  });

  it("promotes only short columns when their header would be truncated", () => {
    expect(protectShortHeaderWidth(60, 90)).toBe(120);
    expect(protectShortHeaderWidth(80, 100)).toBe(120);
    expect(protectShortHeaderWidth(100, 105)).toBe(120);
    expect(protectShortHeaderWidth(60, 55)).toBe(60);
    expect(protectShortHeaderWidth(100, 500)).toBe(120);
    expect(protectShortHeaderWidth(120, 500)).toBe(120);
  });

  it("fills remaining container width proportionally", () => {
    const widths = distributeColumnWidths([60, 80], 300);
    expect(widths).toEqual([129, 171]);
    expect(widths.reduce((sum, width) => sum + width, 0)).toBe(300);
    expect(distributeColumnWidths([100, 120], 180)).toEqual([100, 120]);
  });

});
