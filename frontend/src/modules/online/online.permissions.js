export const ONLINE_PERMISSIONS = Object.freeze({
  view: "online.view",
  importData: "online.import",
  importDetail: "online.import_records.detail",
  generateAi: "online.ai_generate",
  viewSample: "online.field.sample",
  viewPrompt: "online.field.prompt",
  viewListing: "online.field.listing",
})

export const ONLINE_SHEET_PERMISSIONS = Object.freeze({
  "product-data": "online.import_records.view",
  "rpa-charts": "online.dashboard.view",
  "rpa-summary": "online.summary.view",
  "temp-sheet": "online.ai_listing.view",
  "upload-store": "online.upload_store.view",
  "restock-test": "online.restock_test.view",
  "ad-open": "online.ad_open.view",
  "upload-video": "online.upload_video.view",
})

export const ONLINE_ACTIONS = Object.freeze({
  summaryUpdate: "online.summary.update",
  summaryDelete: "online.summary.delete",
  aiListingUpdate: "online.ai_listing.update",
  aiListingSelect: "online.ai_listing.select",
  aiListingSampleSource: "online.ai_listing.sample_source",
  aiListingExport: "online.ai_listing.export",
  uploadStoreUpdate: "online.upload_store.update",
  uploadStoreReset: "online.upload_store.reset",
  restockTestUpdate: "online.restock_test.update",
  restockTestReset: "online.restock_test.reset",
  adOpenUpdate: "online.ad_open.update",
  adOpenKeywords: "online.ad_open.keywords",
  adOpenReset: "online.ad_open.reset",
  uploadVideoUpdate: "online.upload_video.update",
  uploadVideoReset: "online.upload_video.reset",
})
