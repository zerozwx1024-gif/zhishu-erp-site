import { onlineStatusMeta } from "./online.status";

export function text(value) {
  return value === null || value === undefined ? "" : String(value).trim();
}

export function uploadListing(row) {
  return row.upload_listing || null;
}

export function uploadImages(row) {
  const images = row.image_links;
  return Array.isArray(images) ? images : [];
}

export function bulletsOf(listing) {
  if (!listing) return [];
  if (Array.isArray(listing.points)) return listing.points;
  if (Array.isArray(listing.bullets)) return listing.bullets;
  return [];
}

export function titleOf(row) {
  return text(uploadListing(row)?.title);
}

export function bulletOf(row, index) {
  return text(bulletsOf(uploadListing(row))[index]);
}

export function keywordsOf(row) {
  const raw = uploadListing(row)?.keywords;
  if (Array.isArray(raw)) {
    return raw.map((item) => text(item)).filter(Boolean);
  }
  if (typeof raw === "string") {
    return raw
      .split(/\r?\n|、|，|,/)
      .map((item) => text(item))
      .filter(Boolean);
  }
  return [];
}

export function stWordsOf(row) {
  return keywordsOf(row).join("、");
}

export function numberText(value) {
  return value === null || value === undefined ? "" : String(value);
}

export function originalLinkOf(row) {
  const asin = text(row.original_asin);
  if (!asin) return "";
  const country = text(row.original_country);
  const domain =
    country === "沙特"
      ? "amazon.sa"
      : country === "阿联酋"
        ? "amazon.ae"
        : country === "美国"
          ? "amazon.com"
          : "";
  return domain ? `https://www.${domain}/dp/${asin}` : asin;
}

export function imageScrapeMeta(row) {
  return onlineStatusMeta(row.image_scrape_status);
}

export function normalizeNumber(value, label) {
  const raw = text(value);
  if (!raw) return null;
  const numeric = Number(raw);
  if (!Number.isFinite(numeric) || numeric < 0) {
    throw new Error(`${label}必须是大于或等于 0 的数字`);
  }
  return numeric;
}

export function currencyOf(row) {
  const country = text(row.country).toUpperCase();
  if (country.includes("沙特") || country === "SA") return "SAR";
  if (country.includes("阿联酋") || country === "AE") return "AED";
  return "";
}

export function priceOf(row) {
  if (row.price === null || row.price === undefined || row.price === "") {
    return "";
  }
  const value = Number(row.price);
  return Number.isFinite(value) ? value.toFixed(2) : text(row.price);
}

export function detailHtml(row) {
  if (!uploadListing(row)) return "";
  return Array.from(
    { length: 5 },
    (_, index) => `<p>${bulletOf(row, index)}</p>`,
  ).join("<p><br></p>");
}

export function imageOf(row, index) {
  const images = uploadImages(row);
  return text(images[index]);
}
