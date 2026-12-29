import {
  displayListing,
  generationStatusMeta,
  listingDataLabel,
  productSampleSourceLabel,
  rowSamples,
} from "./amazon-listing-flow";
import { formatDateOnly } from "./online.date";
import { onlineStatusMeta } from "./online.status";

const promptSectionMeta = [
  ["learning", "竞品学习"],
  ["title", "标题生成"],
  ["bullets", "五点生成"],
  ["keywords", "关键词生成"],
];

export function parsePromptObject(raw) {
  if (!raw) return null;
  if (typeof raw === "object") return raw;
  try {
    return JSON.parse(raw);
  } catch {
    return null;
  }
}

export function promptSectionsFromRaw(raw) {
  const prompt = parsePromptObject(raw);
  if (!prompt || typeof prompt !== "object") return [];
  return promptSectionMeta
    .map(([key, label]) => ({
      key,
      label,
      text: String(prompt[key] || "")
        .replace(/\n{3,}/g, "\n\n")
        .trim(),
    }))
    .filter((section) => section.text);
}

export function listingPoints(listing) {
  if (!listing) return [];
  if (Array.isArray(listing.points)) return listing.points;
  if (Array.isArray(listing.bullets)) return listing.bullets;
  return [];
}

export function previewKeywordsText(listing) {
  const keywords = listing?.keywords;
  if (Array.isArray(keywords)) {
    return keywords
      .map((keyword) => String(keyword || "").trim())
      .filter(Boolean)
      .join("\n");
  }
  return String(keywords || "")
    .split(/\r?\n|、|，|,/)
    .map((keyword) => keyword.trim())
    .filter(Boolean)
    .join("\n");
}

function listingCandidates(row) {
  const candidates = row?.ai_listing_candidates
  return Array.isArray(candidates) ? candidates : []
}

function candidateByIndex(row, index) {
  return (
    listingCandidates(row).find(
      (candidate) => Number(candidate?.index) === Number(index),
    ) || null
  )
}

function reviewTextByIndex(row, index) {
  const candidates = Array.isArray(row?.ai_listing_review?.candidates)
    ? row.ai_listing_review.candidates
    : []
  return (
    candidates.find((item) => Number(item?.index) === Number(index))?.text ||
    ""
  )
}

export const listingExportExpansions = {
  result_selection: [
    {
      key: "review_1",
      label: "候选1审核意见",
      getValue: (row) => String(reviewTextByIndex(row, 1)).trim(),
    },
    {
      key: "title_1",
      label: "候选1标题",
      getValue: (row) => candidateByIndex(row, 1)?.title || "",
    },
    ...Array.from({ length: 5 }, (_, pointIndex) => {
      return {
        key: `point_1_${pointIndex + 1}`,
        label: `候选1五点${pointIndex + 1}`,
        getValue: (row) =>
          listingPoints(candidateByIndex(row, 1))[pointIndex] || "",
      }
    }),
    {
      key: "keywords_1",
      label: "候选1 ST词",
      getValue: (row) => previewKeywordsText(candidateByIndex(row, 1)),
    },
    {
      key: "review_2",
      label: "候选2审核意见",
      getValue: (row) => String(reviewTextByIndex(row, 2)).trim(),
    },
    {
      key: "title_2",
      label: "候选2标题",
      getValue: (row) => candidateByIndex(row, 2)?.title || "",
    },
    ...Array.from({ length: 5 }, (_, pointIndex) => {
      return {
        key: `point_2_${pointIndex + 1}`,
        label: `候选2五点${pointIndex + 1}`,
        getValue: (row) =>
          listingPoints(candidateByIndex(row, 2))[pointIndex] || "",
      }
    }),
    {
      key: "keywords_2",
      label: "候选2 ST词",
      getValue: (row) => previewKeywordsText(candidateByIndex(row, 2)),
    },
  ],
  result_preview: [
    {
      key: "title",
      label: "标题",
      getValue: (row) => displayListing(row)?.title || "",
    },
    ...Array.from({ length: 5 }, (_, index) => ({
      key: `point_${index + 1}`,
      label: `五点${index + 1}`,
      getValue: (row) => listingPoints(displayListing(row))[index] || "",
    })),
    {
      key: "keywords",
      label: "ST",
      getValue: (row) => previewKeywordsText(displayListing(row)),
    },
  ],
};

export function createAmazonListingPresenter({
  getDecision,
  selectionCellState,
  getPromptSource = (row) => row.ai_listing_prompt,
}) {
  function promptObject(row) {
    return parsePromptObject(getPromptSource(row));
  }

  function promptSections(row) {
    return promptSectionsFromRaw(promptObject(row));
  }

  function listingExportValue(row, column) {
    if (column.key.startsWith("attribute:")) {
      return row[column.key.slice("attribute:".length)];
    }
    return {
      date_time: formatDateOnly(row.date_time),
      sample_status: onlineStatusMeta(row.sample_scrape_status).label,
      sample_preview: rowSamples(row)
        .map((sample) => sample.title || sample.brand || sample.asin)
        .filter(Boolean)
        .join("\n"),
      sample_source: productSampleSourceLabel(row),
      decision: getDecision(row).reason,
      prompt_preview: promptSections(row)
        .map((section) => `${section.label}\n${section.text}`)
        .join("\n\n"),
      generation_status: generationStatusMeta(row).label,
      result_selection: selectionCellState(row).label,
      result_preview: displayListing(row)?.title || "",
      confirmed: listingDataLabel(row),
    }[column.key] ?? row[column.key];
  }

  return {
    listingExportValue,
    promptSections,
  };
}
