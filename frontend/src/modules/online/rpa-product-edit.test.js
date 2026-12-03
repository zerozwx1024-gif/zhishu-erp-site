import { describe, expect, it } from "vitest"

import {
  RPA_PRODUCT_EDIT_SECTIONS,
  applyOwnerRelation,
  applyProductEditCausality,
  applyStoreRelation,
  buildProductEditOptions,
  buildProductEditPayload,
  createProductEditForm,
  productEditFieldState,
  productEditRelationWarnings,
  productEditSectionErrors,
  validateProductEditForm,
} from "./rpa-product-edit"

const rows = [
  {
    owner_name: "张三",
    department: "运营部",
    group_name: "一组",
    store: "店铺A",
    country: "美国",
    site: "com",
  },
  {
    owner_name: "张三",
    department: "运营部",
    group_name: "一组",
    store: "店铺B",
    country: "沙特",
    site: "sa",
  },
]

const SWITCHES = {
  ai_listing: "关",
  upload_store: "关",
  restock_test: "关",
  sp_auto_fixed: "关",
  sp_auto_pick: "关",
  sp_manual_asin: "关",
  sp_manual_keyword: "关",
  sb_video: "",
  sd_asin: "关",
  sd_audience: "关",
}

function validForm(overrides = {}) {
  return {
    msku: "SKU-1",
    owner_name: "张三",
    department: "运营部",
    group_name: "一组",
    store: "店铺A",
    country: "美国",
    site: "com",
    product_type: "新品",
    chinese_keyword: "杯子",
    english_keyword: "cup",
    brand: "Demo",
    category_node: "家居",
    price: 10,
    length_cm: 10,
    width_cm: 10,
    height_cm: 10,
    weight_g: 200,
    quantity: 1,
    color: "白色",
    capacity: "",
    size: "",
    product_weight: "",
    power: "",
    other: "",
    manual_listing: "否",
    manual_listing_title: "",
    manual_listing_point_1: "",
    manual_listing_point_2: "",
    manual_listing_point_3: "",
    manual_listing_point_4: "",
    manual_listing_point_5: "",
    manual_listing_keywords: "",
    sample_source: "样本ASIN处抓取",
    sample_asin_1: "B000000001",
    sample_asin_2: "",
    sample_asin_3: "",
    sample_asin_4: "",
    sample_asin_5: "",
    sample_asin_6: "",
    sample_asin_7: "",
    sample_brand: "",
    sample_title: "",
    sample_point_1: "",
    sample_point_2: "",
    sample_point_3: "",
    sample_point_4: "",
    sample_point_5: "",
    manual_upload_store: "否",
    manual_image_link_1: "",
    manual_image_link_2: "",
    manual_image_link_3: "",
    manual_image_link_4: "",
    manual_image_link_5: "",
    manual_image_link_6: "",
    manual_image_link_7: "",
    manual_image_link_8: "",
    manual_image_link_9: "",
    original_asin: "",
    original_country: "",
    image_link_1: "https://example.com/1.jpg",
    image_link_2: "",
    image_link_3: "",
    image_link_4: "",
    image_link_5: "",
    image_link_6: "",
    image_link_7: "",
    image_link_8: "",
    image_link_9: "",
    restock_tested: "否",
    restock_test_asin: "",
    restock_test_fnsku: "",
    restock_test_storage_type: "",
    ...SWITCHES,
    ...overrides,
  }
}

function manualListingForm(overrides = {}) {
  return validForm({
    manual_listing: "是",
    manual_listing_title: "手动标题",
    manual_listing_point_1: "五点一",
    manual_listing_point_2: "五点二",
    manual_listing_point_3: "五点三",
    manual_listing_point_4: "五点四",
    manual_listing_point_5: "五点五",
    manual_listing_keywords: "keyword one\nkeyword two",
    manual_upload_store: "否",
    ...overrides,
  })
}

describe("rpa product edit template sections", () => {
  it("uses the nine exact third-row template ranges", () => {
    expect(
      RPA_PRODUCT_EDIT_SECTIONS.map(({ title, range }) => [title, range]),
    ).toEqual([
      ["商品基础", "A-M"],
      ["物流尺寸", "N-Q"],
      ["产品属性", "R-X"],
      ["手动 Listing 数据", "Y-AF"],
      ["样本数据", "AG-AU"],
      ["手动上传店铺图片", "AV-BE"],
      ["图片数据", "BF-BP"],
      ["发补货测试数据", "BQ-BT"],
      ["流程开关", "BU-CD"],
    ])
  })

  it("maps samples, listing and both image groups into the edit form", () => {
    const form = createProductEditForm({
      manual_listing: "否",
      sample_source: "样本ASIN处抓取",
      sample_asins: [
        { sample_index: 1, asin: "B000000001", marketplace: "com" },
        { sample_index: 4, asin: "b000000004", marketplace: "sa" },
      ],
      image_links: ["normal-1", "normal-2"],
      manual_image_links: ["manual-1"],
      manual_upload_store: "否",
      product_type: "新品",
    })

    expect(form.sample_asin_1).toBe("B000000001")
    expect(form.sample_asin_4).toBe("B000000004")
    expect(form.image_link_1).toBe("normal-1")
    expect(form.image_link_2).toBe("normal-2")
    expect(form.manual_image_link_1).toBe("")
  })
})

describe("rpa product edit form causality", () => {
  it("derives owner and store relationships from existing product options", () => {
    const form = createProductEditForm()
    const options = buildProductEditOptions(rows)

    applyOwnerRelation(form, options, "张三")
    applyStoreRelation(form, options, "店铺B")

    expect(form.department).toBe("运营部")
    expect(form.group_name).toBe("一组")
    expect(form.country).toBe("沙特")
    expect(form.site).toBe("sa")
    expect(productEditRelationWarnings(form, options)).toEqual([])
  })

  it("requires upload fields only when store upload is enabled", () => {
    const disabled = validForm({
      upload_store: "关",
      category_node: "",
      price: null,
      length_cm: null,
      width_cm: null,
      height_cm: null,
      weight_g: null,
    })
    expect(validateProductEditForm(disabled)).toEqual({})

    const enabled = { ...disabled, upload_store: "开" }
    expect(validateProductEditForm(enabled).category_node).toContain("类目节点")
  })

  it("forces manual listing dependencies and clears the sample area", () => {
    const form = manualListingForm({
      sample_source: "样本ASIN处抓取",
      sample_asin_1: "B000000001",
      ai_listing: "开",
    })

    applyProductEditCausality(form)

    expect(form.ai_listing).toBe("关")
    expect(form.sample_source).toBe("")
    expect(form.sample_asin_1).toBe("")
    expect(productEditFieldState("sample_asin_1", form).disabled).toBe(true)
  })

  it("switches between ASIN and direct sample inputs without keeping stale values", () => {
    const asinForm = validForm()
    expect(productEditFieldState("sample_asin_1", asinForm).disabled).toBe(false)
    expect(productEditFieldState("sample_brand", asinForm).disabled).toBe(true)

    const directForm = validForm({
      sample_source: "直接提供样本数据",
      sample_asin_1: "B000000001",
      sample_brand: "Sample",
      sample_title: "Sample title",
    })
    applyProductEditCausality(directForm)

    expect(directForm.sample_asin_1).toBe("")
    expect(directForm.sample_brand).toBe("Sample")
    expect(productEditFieldState("sample_asin_1", directForm).disabled).toBe(true)
    expect(productEditFieldState("sample_title", directForm).disabled).toBe(false)
  })

  it("requires nine manual images and disables normal image inputs", () => {
    const imageFields = Object.fromEntries(
      Array.from({ length: 9 }, (_, index) => [
        `manual_image_link_${index + 1}`,
        `https://example.com/manual-${index + 1}.jpg`,
      ]),
    )
    const form = manualListingForm({
      manual_upload_store: "是",
      upload_store: "开",
      image_link_1: "https://example.com/normal.jpg",
      original_asin: "B000000002",
      original_country: "美国",
      ...imageFields,
    })

    applyProductEditCausality(form)
    expect(validateProductEditForm(form)).toEqual({})
    expect(form.upload_store).toBe("关")
    expect(form.image_link_1).toBe("")
    expect(form.original_asin).toBe("")
    expect(productEditFieldState("manual_image_link_1", form).disabled).toBe(false)
  })

  it("reports incomplete manual image sets", () => {
    const form = manualListingForm({
      manual_upload_store: "是",
      manual_image_link_1: "https://example.com/1.jpg",
    })
    expect(validateProductEditForm(form).manual_image_links).toContain("缺少 8 张")
  })

  it("enforces product-type image and original-link rules", () => {
    const newMissingImage = validForm({ image_link_1: "" })
    expect(validateProductEditForm(newMissingImage).image_links).toContain("至少")

    const oldMissingSource = validForm({
      product_type: "老品",
      image_link_1: "https://example.com/normal.jpg",
    })
    applyProductEditCausality(oldMissingSource)
    const errors = validateProductEditForm(oldMissingSource)
    expect(oldMissingSource.image_link_1).toBe("")
    expect(errors.original_asin).toContain("不能为空")
    expect(errors.original_country).toContain("不能为空")
  })

  it("allows restock testing only after manual listing and manual upload", () => {
    const blocked = validForm({
      restock_tested: "是",
      restock_test_asin: "B000000003",
      restock_test_fnsku: "X000000001",
      restock_test_storage_type: "标准仓",
    })
    applyProductEditCausality(blocked)
    expect(blocked.restock_tested).toBe("否")
    expect(blocked.restock_test_asin).toBe("")
  })

  it("validates ASIN format and duplicate sample ASINs", () => {
    const invalid = validForm({ sample_asin_1: "A123456789" })
    expect(validateProductEditForm(invalid).sample_asin_1).toContain("B 开头")

    const duplicate = validForm({
      sample_asin_1: "B000000001",
      sample_asin_2: "B000000001",
    })
    expect(validateProductEditForm(duplicate).sample_source).toContain("不能重复")
  })

  it("preserves zero and normalizes the full editable payload", () => {
    const form = createProductEditForm({
      msku: " SKU-1 ",
      price: 0,
      width_cm: "12.5",
      manual_listing: "否",
      sample_source: "样本ASIN处抓取",
      sample_asins: [
        { sample_index: 1, asin: "B000000001", marketplace: "com" },
      ],
      image_links: ["normal-1"],
      manual_upload_store: "否",
      product_type: "新品",
    })
    const payload = buildProductEditPayload(form)

    expect(payload).toMatchObject({
      msku: "SKU-1",
      price: 0,
      width_cm: 12.5,
      sample_asins: [
        { sample_index: 1, asin: "B000000001", marketplace: "com" },
      ],
    })
    expect(payload.image_links).toHaveLength(9)
    expect(payload.manual_image_links).toHaveLength(9)
  })

  it("rejects negative numeric values", () => {
    const form = createProductEditForm({ price: -1 })
    expect(validateProductEditForm(form).price).toContain("大于或等于 0")
  })

  it("maps validation errors to their owning edit section", () => {
    const errors = {
      category_node: "类目节点不能为空",
      image_links: "新品至少填写 1 个普通图片链接",
      original_country: "原链接国家不能为空",
    }
    const basic = RPA_PRODUCT_EDIT_SECTIONS.find(
      (section) => section.key === "basic",
    )
    const images = RPA_PRODUCT_EDIT_SECTIONS.find(
      (section) => section.key === "images",
    )
    const logistics = RPA_PRODUCT_EDIT_SECTIONS.find(
      (section) => section.key === "logistics",
    )

    expect(productEditSectionErrors(basic, errors)).toEqual([
      "类目节点不能为空",
    ])
    expect(productEditSectionErrors(images, errors)).toEqual([
      "新品至少填写 1 个普通图片链接",
      "原链接国家不能为空",
    ])
    expect(productEditSectionErrors(logistics, errors)).toEqual([])
  })
})
