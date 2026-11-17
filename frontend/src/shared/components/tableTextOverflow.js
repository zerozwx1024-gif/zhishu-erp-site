const STRUCTURED_CONTENT_SELECTOR = [
  "a",
  "button",
  "img",
  "input",
  "select",
  "textarea",
  "svg",
  ".el-button",
  ".el-checkbox",
  ".el-icon",
  ".el-progress",
  ".el-rate",
  ".el-switch",
  ".el-tag",
].join(",");

export const TABLE_COLUMN_WIDTH_START = 60
export const TABLE_COLUMN_WIDTH_STEP = 20
export const TABLE_COLUMN_WIDTH_COUNT = 8

export const TABLE_COLUMN_WIDTHS = Array.from(
  { length: TABLE_COLUMN_WIDTH_COUNT },
  (_, index) =>
    TABLE_COLUMN_WIDTH_START + index * TABLE_COLUMN_WIDTH_STEP,
)

export function selectTableColumnWidth(requiredWidth) {
  return (
    TABLE_COLUMN_WIDTHS.find((width) => requiredWidth <= width) ||
    TABLE_COLUMN_WIDTHS[TABLE_COLUMN_WIDTHS.length - 1]
  );
}

export function distributeColumnWidths(widths, containerWidth) {
  const totalWidth = widths.reduce((sum, width) => sum + width, 0);
  if (totalWidth <= 0 || containerWidth <= totalWidth) return widths;

  const distributed = widths.map((width) =>
    Math.floor((width / totalWidth) * containerWidth),
  );
  let remainder =
    containerWidth - distributed.reduce((sum, width) => sum + width, 0);
  for (let index = 0; index < distributed.length && remainder > 0; index += 1) {
    distributed[index] += 1;
    remainder -= 1;
  }
  return distributed;
}

export function isElementTextTruncated(element) {
  if (!element || element.clientWidth <= 0) return false
  if (!String(element.textContent || "").trim()) return false

  return element.scrollWidth > element.clientWidth + 1
}

export function hasDirectTextContent(element) {
  return Array.from(element?.childNodes || []).some(
    (node) =>
      node.nodeType === Node.TEXT_NODE &&
      Boolean(String(node.textContent || "").trim()),
  )
}

export function protectShortHeaderWidth(
  selectedWidth,
  headerRequiredWidth,
) {
  const shortWidths = TABLE_COLUMN_WIDTHS.slice(0, 3)
  if (
    shortWidths.includes(selectedWidth) &&
    headerRequiredWidth > selectedWidth
  ) {
    return TABLE_COLUMN_WIDTHS[3]
  }
  return selectedWidth
}

export function hasTextOnlyContent(element) {
  if (!element || !String(element.textContent || "").trim()) return false;
  return !element.querySelector(STRUCTURED_CONTENT_SELECTOR);
}

export function findTruncatedElement(cell) {
  if (!cell) return null

  const candidates = [cell, ...cell.querySelectorAll("*")]
  return (
    candidates.find((element) => {
      const carriesText =
        hasDirectTextContent(element) ||
        (element.matches(".cell") && hasTextOnlyContent(element));
      if (!carriesText) return false;
      const style = window.getComputedStyle(element)
      const clipsContent =
        style.overflow !== "visible" ||
        style.overflowX !== "visible" ||
        style.textOverflow === "ellipsis"

      return clipsContent && isElementTextTruncated(element)
    }) || null
  )
}

export function hasStructuredCellContent(cell) {
  const content = cell?.querySelector(":scope > .cell");
  if (!content) return false;
  if (content.querySelector(STRUCTURED_CONTENT_SELECTOR)) return true;

  return Array.from(content.children).some(
    (child) =>
      !child.matches("span") ||
      child.children.length > 0,
  );
}

export function hasTagContent(cell) {
  return Boolean(cell?.querySelector(".el-tag"));
}

export function applyStructuredCellClass(cell) {
  if (!cell) return false;
  const structured = hasStructuredCellContent(cell);
  const tagValue = hasTagContent(cell);
  cell.classList.toggle("table-cell--structured", structured);
  cell.classList.toggle("table-cell--tag-value", tagValue);
  return structured;
}

export function getCellDisplayText(cell) {
  const source = cell?.innerText || cell?.textContent || ""
  return source
    .replace(/\u00a0/g, " ")
    .replace(/\s*\n+\s*/g, " ")
    .replace(/\s+/g, " ")
    .trim()
}
