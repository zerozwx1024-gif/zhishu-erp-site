import { describe, expect, it } from "vitest"

import {
  RPA_PRODUCT_EDIT_SECTIONS,
  applyImageLinksEditorText,
  applyListingPointsEditorText,
  applyOwnerRelation,
  applyProductEditCausality,
  applySamplePointsEditorText,
  applyStoreRelation,
  buildProductEditOptions,
  buildProductEditPayload,
  createProductEditForm,
  imageLinksEditorText,
  isProductEditFieldVisible,
  isProductEditFieldRequired,
  listingBasicRequired,
  listingPointsEditorText,
  productEditFieldOrigin,
  productEditFieldState,
  productEditRelationWarnings,
  productEditRequirementKind,
  productEditSectionErrors,
  samplePointsEditorText,
  uploadVideoAutoValue,
  validateProductEditForm,
} from "./rpa-product-edit"

const SWITCHES = {
  ai_listing: "关",
  upload_store: "关",
  restock_test: "关",
  sp_auto_pick: "关",
  sp_manual_asin: "关",
  sp_manual_keyword: "关",
  sb_video: "",
  sd_asin: "关",
  sd_audience: "关",
  upload_video: "关",
}

const rows = [
  {
    owner_name: "张三",
    department: "运营部",
    group_name: "一组",
    store: "店铺A",
    country: "美国",
  },
  {
    owner_name: "张三",
    department: "运营部",
    group_name: "一组",
    store: "店铺B",
    country: "沙特",
  },
]

function baseForm(overrides = {}) {
  return {
    msku: "SKU-1",
    owner_name: "张三",
    department: "运营部",
    group_name: "一组",
    store: "店铺A",
    country: "美国",
    product_type: "新品",
    chinese_keyword: "",
    english_keyword: "",
    brand: "",
    category_node: "",
    price: null,
    length_cm: null,
    width_cm: null,
    height_cm: null,
    weight_g: null,
    quantity: "",
    color: "",
    capacity: "",
    size: "",
    product_weight: "",
    power: "",
    other: "",
    sample_source: "",
    sample_asin_1: "",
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
    manual_listing_title: "",
    manual_listing_point_1: "",
    manual_listing_point_2: "",
    manual_listing_point_3: "",
    manual_listing_point_4: "",
    manual_listing_point_5: "",
    manual_listing_keywords: "",
    original_asin: "",
    original_country: "",
    image_link_1: "",
    image_link_2: "",
    image_link_3: "",
    image_link_4: "",
    image_link_5: "",
    image_link_6: "",
    image_link_7: "",
    image_link_8: "",
    image_link_9: "",
    restock_test_asin: "",
    restock_test_fnsku: "",
    restock_test_storage_type: "",
    ...SWITCHES,
    ...overrides,
  }
}

function aiAsinForm(overrides = {}) {
  return baseForm({
    ai_listing: "开",
    sample_source: "样本ASIN处抓取",
    chinese_keyword: "杯子",
    english_keyword: "cup",
    brand: "Demo",
    sample_asin_1: "B012345678",
    ...overrides,
  })
}

function aiDirectForm(overrides = {}) {
  return baseForm({
    ai_listing: "开",
    sample_source: "直接提供样本数据",
    chinese_keyword: "杯子",
    english_keyword: "cup",
    brand: "Demo",
    sample_brand: "Sample",
    sample_title: "Sample title",
    sample_point_1: "1",
    sample_point_2: "2",
    sample_point_3: "3",
    sample_point_4: "4",
    sample_point_5: "5",
    ...overrides,
  })
}

function uploadManualForm(overrides = {}) {
  return baseForm({
    upload_store: "开",
    chinese_keyword: "杯子",
    english_keyword: "cup",
    brand: "Demo",
    category_node: "家居",
    price: 10,
    length_cm: 10,
    width_cm: 10,
    height_cm: 10,
    weight_g: 200,
    manual_listing_title: "标题",
    manual_listing_point_1: "1",
    manual_listing_point_2: "2",
    manual_listing_point_3: "3",
    manual_listing_point_4: "4",
    manual_listing_point_5: "5",
    manual_listing_keywords: "keyword one\nkeyword two",
    image_link_1: "https://example.com/main.jpg",
    ...overrides,
  })
}

function adOnlyForm(overrides = {}) {
  return baseForm({
    sp_auto_pick: "开",
    restock_test_asin: "B012345678",
    ...overrides,
  })
}

describe("rpa product edit template groups", () => {
  it("uses all current third-row merged ranges in template order", () => {
    expect(
      RPA_PRODUCT_EDIT_SECTIONS.map(({ title, range }) => [title, range]),
    ).toEqual([
      ["商品基础必填数据", "C-I"],
      ["流程开关", "J-S"],
      ["样本来源", "T"],
      ["商品基础选填数据", "U-W"],
      ["上传店铺资料", "X-AC"],
      ["产品属性（选填）", "AD-AJ"],
      [
        "Listing数据（AI写listing关闭+上传店铺开启）",
        "AK-AQ",
      ],
      ["样本ASIN（AI写listing开启+ASIN抓取）", "AR-AX"],
      ["样本内容（AI写listing开启+直接提供）", "AY-BE"],
      ["原链接（上传开+老品）", "BF-BG"],
      ["新品图片（上传开+新品）", "BH-BP"],
      ["发补货测试完成数据", "BQ"],
    ])
  })

  it("contains the editable template columns without deleted legacy inputs", () => {
    const fields = RPA_PRODUCT_EDIT_SECTIONS.flatMap((section) =>
      section.fields.map((field) => field.field),
    )

    expect(fields).toHaveLength(68)
    expect(fields).not.toContain("site")
    expect(fields).not.toContain("manual_listing")
    expect(fields).not.toContain("manual_upload_store")
    expect(fields).not.toContain("restock_tested")
    expect(fields.some((field) => field.startsWith("manual_image_link_"))).toBe(
      false,
    )
  })

  it("classifies fixed, dynamic and disabled fields", () => {
    expect(productEditRequirementKind("ai_listing", baseForm())).toBe(
      "fixed-required",
    )
    expect(productEditRequirementKind("quantity", baseForm())).toBe(
      "fixed-optional",
    )
    expect(productEditRequirementKind("sb_video", baseForm())).toBe(
      "fixed-disabled",
    )
    expect(productEditRequirementKind("chinese_keyword", baseForm())).toBe(
      "dynamic-optional",
    )
    expect(
      productEditRequirementKind("chinese_keyword", aiAsinForm()),
    ).toBe("dynamic-optional")
    expect(
      productEditRequirementKind("chinese_keyword", adOnlyForm()),
    ).toBe("dynamic-required")
    expect(productEditRequirementKind("sample_source", baseForm())).toBe(
      "dynamic-disabled",
    )
    expect(productEditRequirementKind("manual_listing_title", uploadManualForm())).toBe(
      "dynamic-required",
    )
    expect(productEditRequirementKind("image_link_1", uploadManualForm())).toBe(
      "dynamic-required",
    )
    expect(productEditRequirementKind("image_link_2", uploadManualForm())).toBe(
      "dynamic-optional",
    )
    expect(productEditRequirementKind("restock_test_fnsku", adOnlyForm())).toBe(
      "dynamic-optional",
    )
    expect(
      productEditRequirementKind("restock_test_storage_type", adOnlyForm()),
    ).toBe("dynamic-optional")
    expect(
      productEditRequirementKind("restock_test_asin", adOnlyForm()),
    ).toBe("dynamic-required")
    expect(
      productEditRequirementKind("restock_test_asin", baseForm()),
    ).toBe("dynamic-disabled")
    expect(
      productEditRequirementKind("chinese_keyword", uploadManualForm()),
    ).toBe("dynamic-optional")
    expect(
      productEditRequirementKind("english_keyword", uploadManualForm()),
    ).toBe("dynamic-required")
    expect(
      productEditRequirementKind("english_keyword", adOnlyForm()),
    ).toBe("dynamic-optional")
    expect(productEditRequirementKind("brand", adOnlyForm())).toBe(
      "dynamic-optional",
    )
    const videoOnly = baseForm({
      upload_video: "开",
      english_keyword: "",
      brand: "",
    })
    expect(
      productEditRequirementKind("english_keyword", videoOnly),
    ).toBe("dynamic-required")
    expect(productEditRequirementKind("brand", videoOnly)).toBe(
      "dynamic-required",
    )
    expect(isProductEditFieldVisible("english_keyword", videoOnly)).toBe(true)
    expect(isProductEditFieldVisible("brand", videoOnly)).toBe(true)
    expect(productEditFieldState("english_keyword", videoOnly).disabled).toBe(
      false,
    )
    expect(productEditFieldState("brand", videoOnly).disabled).toBe(false)
    expect(
      productEditFieldState("chinese_keyword", uploadManualForm()).disabled,
    ).toBe(false)
    expect(productEditFieldState("brand", adOnlyForm()).disabled).toBe(false)

    const aiAndUpload = baseForm({
      ai_listing: "开",
      upload_store: "开",
      chinese_keyword: "杯子",
      english_keyword: "cup",
      brand: "Demo",
    })
    expect(
      productEditRequirementKind("english_keyword", aiAndUpload),
    ).toBe("dynamic-required")
    expect(productEditRequirementKind("brand", aiAndUpload)).toBe(
      "dynamic-required",
    )
    expect(
      productEditRequirementKind(
        "brand",
        baseForm({
          ai_listing: "开",
          upload_store: "关",
          english_keyword: "cup",
          brand: "Demo",
        }),
      ),
    ).toBe("dynamic-required")
    expect(
      productEditRequirementKind(
        "brand",
        baseForm({ upload_store: "开", brand: "Demo" }),
      ),
    ).toBe("dynamic-required")

    const restockOn = adOnlyForm({ restock_test: "开" })
    expect(
      productEditRequirementKind("restock_test_asin", restockOn),
    ).toBe("dynamic-disabled")
    expect(
      productEditRequirementKind("restock_test_fnsku", restockOn),
    ).toBe("dynamic-disabled")
  })

  it("marks generated fields by their actual data source", () => {
    const form = baseForm({
      ai_listing: "开",
      upload_store: "开",
      restock_test: "开",
      product_type: "老品",
      original_asin: "B012345678",
      manual_listing_title: "AI title",
      image_link_1: "https://example.com/worker.jpg",
      restock_test_asin: "B012345678",
    })

    expect(
      productEditFieldOrigin("manual_listing_title", form, {
        ai_listing_selected: { title: "AI title" },
      }),
    ).toBe("worker-generated")
    expect(
      productEditFieldOrigin("manual_listing_title", form, {
        manual_listing_data: { title: "Manual title" },
      }),
    ).toBe("worker-generated")
    expect(
      productEditFieldOrigin(
        "manual_listing_title",
        { ...form, ai_listing: "关", upload_store: "开" },
        { ai_listing_selected: { title: "AI title" } },
      ),
    ).toBe("")
    expect(
      productEditFieldOrigin("image_link_1", form, {
        product_type: "老品",
        original_asin: "B012345678",
      }),
    ).toBe("worker-generated")
    expect(
      productEditFieldOrigin(
        "image_link_1",
        { ...form, product_type: "新品" },
        {},
      ),
    ).toBe("")
    expect(
      productEditFieldOrigin(
        "image_link_1",
        { ...form, upload_store: "关" },
        {},
      ),
    ).toBe("")
    expect(
      productEditFieldOrigin("restock_test_asin", form, {}),
    ).toBe("rpa-uploaded")
    expect(
      productEditFieldOrigin(
        "restock_test_asin",
        { ...form, restock_test: "关" },
        {},
      ),
    ).toBe("")
  })

  it("switches field editability with the current flow rules", () => {
    const uploadManual = baseForm({
      ai_listing: "关",
      upload_store: "开",
      chinese_keyword: "杯子",
      english_keyword: "cup",
      brand: "Demo",
      category_node: "家居",
      price: 10,
      length_cm: 10,
      width_cm: 10,
      height_cm: 10,
      weight_g: 200,
      manual_listing_title: "保留标题",
      manual_listing_point_1: "1",
      manual_listing_point_2: "2",
      manual_listing_point_3: "3",
      manual_listing_point_4: "4",
      manual_listing_point_5: "5",
      manual_listing_keywords: "cup",
      image_link_1: "https://example.com/1.jpg",
    })
    expect(
      productEditFieldOrigin(
        "manual_listing_title",
        uploadManual,
        { ai_listing_selected: { title: "历史 AI 标题" } },
      ),
    ).toBe("")
    expect(
      productEditFieldState("manual_listing_title", uploadManual).disabled,
    ).toBe(false)

    const uploadOff = {
      ...uploadManual,
      upload_store: "关",
    }
    expect(productEditFieldState("category_node", uploadOff).disabled).toBe(
      true,
    )
    expect(productEditFieldState("image_link_1", uploadOff).disabled).toBe(
      true,
    )
    expect(uploadOff.manual_listing_title).toBe("保留标题")
    expect(uploadOff.image_link_1).toBe("https://example.com/1.jpg")

    const aiOff = {
      ...aiAsinForm(),
      ai_listing: "关",
      sample_source: "样本ASIN处抓取",
      sample_brand: "保留品牌",
      sample_title: "保留标题",
      sample_point_1: "保留五点",
    }
    expect(
      productEditFieldOrigin("sample_brand", aiOff, {
        sample_data: [
          { source_type: "asin", capture_source: "rpa" },
        ],
      }),
    ).toBe("")
    expect(productEditFieldState("sample_brand", aiOff).disabled).toBe(true)
    expect(aiOff.sample_brand).toBe("保留品牌")
    expect(aiOff.sample_point_1).toBe("保留五点")
  })

  it("derives the upload video switch from ASIN and m3u8 automatically", () => {
    const ready = baseForm({
      product_type: "老品",
      restock_test: "关",
      restock_test_result: "failed",
      restock_test_asin: "B012345678",
    })
    expect(
      uploadVideoAutoValue(ready, {
        m3u8_url: "https://video.example.com/a.m3u8",
      }),
    ).toBe("开")
    expect(
      uploadVideoAutoValue(ready, { m3u8_url: "" }),
    ).toBe("关")
    expect(
      uploadVideoAutoValue({ ...ready, restock_test_asin: "" }, {
        m3u8_url: "https://video.example.com/a.m3u8",
      }),
    ).toBe("关")
    expect(
      uploadVideoAutoValue(
        { ...ready, product_type: "新品" },
        { m3u8_url: "https://video.example.com/a.m3u8" },
      ),
    ).toBe("关")
    expect(
      productEditFieldState("upload_video", ready).disabled,
    ).toBe(true)
    expect(
      productEditRequirementKind("upload_video", ready),
    ).toBe("dynamic-disabled")
    expect(
      buildProductEditPayload(ready),
    ).not.toHaveProperty("upload_video")
  })

  it("marks ASIN-captured sample fields as worker or RPA results", () => {
    const form = aiAsinForm()
    const workerRow = {
      sample_data: [
        { source_type: "asin", capture_source: "worker" },
      ],
    }
    const rpaRow = {
      sample_data: [
        { source_type: "asin", capture_source: "rpa" },
      ],
    }

    for (const field of [
      "sample_brand",
      "sample_title",
      "sample_point_1",
    ]) {
      expect(productEditFieldOrigin(field, form, workerRow)).toBe(
        "worker-generated",
      )
      expect(productEditFieldOrigin(field, form, rpaRow)).toBe(
        "rpa-uploaded",
      )
    }

    expect(
      productEditFieldOrigin("sample_point_1", form, {
        sample_data: [
          { source_type: "asin", capture_source: "worker" },
          { source_type: "asin", capture_source: "rpa" },
        ],
      }),
    ).toBe("rpa-uploaded")
    expect(
      productEditFieldOrigin("sample_brand", form, {
        sample_data: [{ source_type: "manual", capture_source: "manual" }],
      }),
    ).toBe("worker-generated")
    expect(
      productEditFieldOrigin("sample_brand", aiDirectForm(), {}),
    ).toBe("")
    expect(
      productEditFieldOrigin(
        "sample_brand",
        baseForm({
          ai_listing: "关",
          sample_source: "样本ASIN处抓取",
        }),
        {},
      ),
    ).toBe("")
  })

  it("combines sample points into a five-line editor", () => {
    const form = baseForm()
    applySamplePointsEditorText(form, "一\n二\n三\n四\n五\n六")

    expect(samplePointsEditorText(form)).toBe("一\n二\n三\n四\n五")
    expect(form.sample_point_5).toBe("五")
  })

  it("derives listing basics from the enabled flows", () => {
    expect(listingBasicRequired(aiAsinForm())).toEqual({
      chinese_keyword: false,
      english_keyword: true,
      brand: true,
    });
    expect(listingBasicRequired(uploadManualForm())).toEqual({
      chinese_keyword: false,
      english_keyword: true,
      brand: true,
    });
    expect(listingBasicRequired(adOnlyForm())).toEqual({
      chinese_keyword: true,
      english_keyword: false,
      brand: false,
    });
  })
})

describe("rpa product edit causality", () => {
  it("serializes listing points and image links as line-based text", () => {
    const form = baseForm({
      manual_listing_point_1: "one",
      manual_listing_point_3: "three",
      image_link_1: "https://example.com/1.jpg",
      image_link_9: "https://example.com/9.jpg",
    });

    expect(listingPointsEditorText(form)).toBe(
      "one\n\nthree\n\n",
    );
    expect(imageLinksEditorText(form)).toBe(
      "https://example.com/1.jpg\n\n\n\n\n\n\n\nhttps://example.com/9.jpg",
    );

    applyListingPointsEditorText(
      form,
      " first \nsecond\nthird\nfourth\nfifth",
    );
    expect(form.manual_listing_point_1).toBe("first");
    expect(form.manual_listing_point_5).toBe("fifth");

    applyImageLinksEditorText(
      form,
      "u1\nu2\nu3\nu4\nu5\nu6\nu7\nu8\nu9",
    );
    expect(form.image_link_1).toBe("u1");
    expect(form.image_link_9).toBe("u9");
  })

  it("preserves every sample value when switches change", () => {
    const asinForm = aiAsinForm({
      sample_brand: "应清空",
      sample_title: "应清空",
      sample_point_1: "应清空",
    })
    applyProductEditCausality(asinForm)
    expect(asinForm.sample_asin_1).toBe("B012345678")
    expect(asinForm.sample_brand).toBe("应清空")
    expect(asinForm.sample_point_1).toBe("应清空")

    const directForm = aiDirectForm({ sample_asin_1: "B012345678" })
    applyProductEditCausality(directForm)
    expect(directForm.sample_asin_1).toBe("B012345678")
    expect(directForm.sample_brand).toBe("Sample")

    const disabledForm = baseForm({
      sample_source: "样本ASIN处抓取",
      sample_asin_1: "B012345678",
    })
    applyProductEditCausality(disabledForm)
    expect(disabledForm.sample_source).toBe("样本ASIN处抓取")
    expect(disabledForm.sample_asin_1).toBe("B012345678")
  })

  it("keeps product attributes optional and enabled in every flow", () => {
    const form = baseForm({ quantity: 7, color: "白色" })
    expect(validateProductEditForm(form)).toEqual({})
    expect(productEditFieldState("quantity", form).disabled).toBe(false)
    expect(productEditFieldState("color", form).disabled).toBe(false)
  })

  it("preserves upload fields when store upload is off", () => {
    const form = baseForm({
      category_node: "家居",
      price: 10,
      length_cm: 1,
      width_cm: 1,
      height_cm: 1,
      weight_g: 2,
      original_asin: "B012345678",
      original_country: "美国",
      image_link_1: "https://example.com/1.jpg",
    })
    applyProductEditCausality(form)
    expect(form.category_node).toBe("家居")
    expect(form.price).toBe(10)
    expect(form.weight_g).toBe(2)
    expect(form.original_asin).toBe("B012345678")
    expect(form.image_link_1).toBe("https://example.com/1.jpg")
  })
})

describe("rpa product edit field visibility", () => {
  it("hides fields that the current switches do not require", () => {
    const base = baseForm()
    expect(isProductEditFieldVisible("chinese_keyword", base)).toBe(false)
    expect(isProductEditFieldVisible("english_keyword", base)).toBe(false)
    expect(isProductEditFieldVisible("category_node", base)).toBe(false)
    expect(isProductEditFieldVisible("manual_listing_title", base)).toBe(false)
    expect(isProductEditFieldVisible("image_link_1", base)).toBe(false)
    expect(isProductEditFieldVisible("sample_source", base)).toBe(false)
    expect(isProductEditFieldVisible("sb_video", base)).toBe(false)

    const oldUpload = uploadManualForm({ product_type: "老品" })
    expect(isProductEditFieldVisible("original_asin", oldUpload)).toBe(true)
    expect(isProductEditFieldVisible("image_link_1", oldUpload)).toBe(false)
  })
})

describe("rpa product edit validation", () => {
  it("requires only fixed fields when no workflow or ad switch is open", () => {
    const form = baseForm({
      chinese_keyword: "",
      english_keyword: "",
      brand: "",
      quantity: "",
    })
    expect(validateProductEditForm(form)).toEqual({})
  })

  it("requires English keyword and brand only after upload video opens", () => {
    const errors = validateProductEditForm(
      baseForm({
        upload_video: "开",
        english_keyword: "",
        brand: "",
      }),
    )

    expect(errors.english_keyword).toContain("不能为空")
    expect(errors.brand).toContain("不能为空")
    expect(validateProductEditForm(baseForm({ upload_video: "关" }))).toEqual({})
  })

  it("validates AI ASIN and direct sample branches", () => {
    const missing = aiAsinForm()
    missing.sample_asin_1 = ""
    expect(validateProductEditForm(missing).sample_source).toContain("至少填写 1 个")

    const directMissing = aiDirectForm()
    directMissing.sample_point_5 = ""
    expect(validateProductEditForm(directMissing).sample_point_5).toContain(
      "不能为空",
    )
  })

  it("validates the required data for every enabled switch together", () => {
    const aiAndAd = aiDirectForm({
      restock_test_asin: "B0HY6V8T12",
      sp_auto_pick: "开",
    })
    const missingSample = {
      ...aiAndAd,
      sample_brand: "",
      sample_title: "",
      sample_point_1: "",
      sample_point_2: "",
      sample_point_3: "",
      sample_point_4: "",
      sample_point_5: "",
    }

    expect(validateProductEditForm(aiAndAd)).toEqual({})
    expect(validateProductEditForm(missingSample).sample_point_1).toContain(
      "不能为空",
    )
    expect(productEditRequirementKind("sample_point_1", aiAndAd)).toBe(
      "dynamic-required",
    )
    expect(buildProductEditPayload(aiAndAd).sample_points).toEqual([
      "1",
      "2",
      "3",
      "4",
      "5",
    ])

    const aiUploadAndAd = aiDirectForm({
      restock_test_asin: "B0HY6V8T12",
      sp_auto_pick: "开",
      upload_store: "开",
      category_node: "",
      price: null,
      length_cm: null,
      width_cm: null,
      height_cm: null,
      weight_g: null,
      image_link_1: "",
    })
    const uploadErrors = validateProductEditForm(aiUploadAndAd)
    expect(uploadErrors.category_node).toContain("不能为空")
    expect(uploadErrors.price).toContain("不能为空")
    expect(uploadErrors.image_link_1).toContain("主图")

    expect(
      validateProductEditForm({
        ...aiUploadAndAd,
        category_node: "家居",
        price: 10,
        length_cm: 10,
        width_cm: 10,
        height_cm: 10,
        weight_g: 200,
        image_link_1: "https://example.com/main.jpg",
      }),
    ).toEqual({})
  })

  it("requires manual listing, upload data and the first new-product image", () => {
    const form = uploadManualForm()
    form.manual_listing_point_3 = ""
    form.price = null
    form.image_link_1 = ""
    const errors = validateProductEditForm(form)
    expect(errors.manual_listing_point_3).toContain("不能为空")
    expect(errors.price).toContain("上传店铺开启时")
    expect(errors.image_link_1).toContain("主图")
  })

  it("requires old-product original data only in the upload flow", () => {
    const form = uploadManualForm({ product_type: "老品", image_link_1: "" })
    const errors = validateProductEditForm(form)
    expect(errors.original_asin).toContain("老品")
    expect(errors.original_country).toContain("老品")
  })

  it("keeps worker images for an old product instead of rejecting them", () => {
    const form = uploadManualForm({
      product_type: "老品",
      original_asin: "B012345678",
      original_country: "沙特",
      image_link_1: "https://example.com/worker-image.jpg",
    })
    expect(validateProductEditForm(form)).toEqual({})
  })

  it("ignores extra data that the current switches do not require", () => {
    const form = baseForm({
      original_asin: "B012345678",
      image_link_1: "https://example.com/worker-image.jpg",
      manual_listing_title: "历史 Listing 数据",
      sample_source: "样本ASIN处抓取",
      sample_asin_1: "B012345678",
      sb_video: "开",
      restock_test_asin: "worker-note",
    })
    expect(validateProductEditForm(form)).toEqual({})
  })

  it("requires ASIN only in the independent ad flow", () => {
    const form = adOnlyForm({ restock_test_asin: "" })
    expect(validateProductEditForm(form).restock_test_asin).toContain(
      "ASIN不能为空",
    )

    expect(
      validateProductEditForm(baseForm({ restock_test_asin: "" })),
    ).toEqual({})
  })

  it("requires Chinese keyword but keeps English keyword and brand optional in the independent ad flow", () => {
    const errors = validateProductEditForm(
      adOnlyForm({
        chinese_keyword: "",
        english_keyword: "",
        brand: "",
      }),
    )
    expect(errors.chinese_keyword).toContain("不能为空")
    expect(errors.english_keyword).toBeUndefined()
    expect(errors.brand).toBeUndefined()

    expect(
      validateProductEditForm(
        adOnlyForm({ chinese_keyword: "风扇" }),
      ),
    ).toEqual({})
  })

  it("only reports requirements belonging to enabled switches", () => {
    const adFields = [
      "sp_auto_pick",
      "sp_manual_asin",
      "sp_manual_keyword",
      "sd_asin",
      "sd_audience",
    ]
    const sampleValues = {
      sample_brand: "Sample brand",
      sample_title: "Sample title",
      sample_point_1: "1",
      sample_point_2: "2",
      sample_point_3: "3",
      sample_point_4: "4",
      sample_point_5: "5",
    }
    const uploadFields = [
      "category_node",
      "price",
      "length_cm",
      "width_cm",
      "height_cm",
      "weight_g",
      "image_link_1",
    ]
    const manualValues = {
      manual_listing_title: "Listing title",
      manual_listing_point_1: "1",
      manual_listing_point_2: "2",
      manual_listing_point_3: "3",
      manual_listing_point_4: "4",
      manual_listing_point_5: "5",
      manual_listing_keywords: "keyword",
    }

    for (const aiListing of ["关", "开"]) {
      for (const uploadStore of ["关", "开"]) {
        for (const restockTest of ["关", "开"]) {
          for (const video of ["关", "开"]) {
            for (const adField of [null, ...adFields]) {
              const overrides = {
                ai_listing: aiListing,
                upload_store: uploadStore,
                restock_test: restockTest,
                upload_video: video,
                sample_source: "直接提供样本数据",
              }
              if (adField) overrides[adField] = "开"
              const expected = new Set()
              if (aiListing === "开") {
                Object.keys(sampleValues).forEach((field) => expected.add(field))
              }
              if (uploadStore === "开") {
                uploadFields.forEach((field) => expected.add(field))
                if (aiListing === "关") {
                  Object.keys(manualValues).forEach((field) =>
                    expected.add(field),
                  )
                }
              }
              if (
                aiListing === "开" ||
                uploadStore === "开" ||
                video === "开"
              ) {
                expected.add("brand")
              }
              if (
                aiListing === "开" ||
                uploadStore === "开" ||
                video === "开"
              ) {
                expected.add("english_keyword")
              }
              if (adField) {
                expected.add("chinese_keyword")
                if (restockTest === "关") {
                  expected.add("restock_test_asin")
                }
              }

              const incomplete = baseForm(overrides)
              expect(
                Object.keys(validateProductEditForm(incomplete)).sort(),
                JSON.stringify(overrides),
              ).toEqual([...expected].sort())
              const flowFields = [
                ...Object.keys(sampleValues),
                ...uploadFields,
                ...Object.keys(manualValues),
                "brand",
                "english_keyword",
                "chinese_keyword",
                "restock_test_asin",
              ]
              for (const field of flowFields) {
                expect(
                  isProductEditFieldRequired(field, incomplete),
                  `${JSON.stringify(overrides)} required marker: ${field}`,
                ).toBe(expected.has(field))
              }

              const complete = {
                ...incomplete,
                ...(aiListing === "开" ? sampleValues : {}),
                ...(uploadStore === "开"
                  ? {
                      category_node: "家居",
                      price: 10,
                      length_cm: 10,
                      width_cm: 10,
                      height_cm: 10,
                      weight_g: 200,
                      image_link_1: "https://example.com/main.jpg",
                      ...(aiListing === "关" ? manualValues : {}),
                    }
                  : {}),
                ...(expected.has("brand") ? { brand: "Demo" } : {}),
                ...(expected.has("english_keyword")
                  ? { english_keyword: "cup" }
                  : {}),
                ...(expected.has("chinese_keyword")
                  ? { chinese_keyword: "杯子" }
                  : {}),
                ...(expected.has("restock_test_asin")
                  ? { restock_test_asin: "B0HY6V8T12" }
                  : {}),
              }

              expect(
                validateProductEditForm(complete),
                JSON.stringify(overrides),
              ).toEqual({})
            }
          }
        }
      }
    }
  })

  it("rejects invalid ASINs but allows duplicate sample ASINs", () => {
    const invalid = aiAsinForm({ sample_asin_1: "A123456789" })
    expect(validateProductEditForm(invalid).sample_asin_1).toContain("B 开头")

    const duplicate = aiAsinForm({
      sample_asin_1: "B012345678",
      sample_asin_2: "B012345678",
    })
    expect(validateProductEditForm(duplicate)).toEqual({})
    expect(buildProductEditPayload(duplicate).sample_asins).toEqual([
      { sample_index: 1, asin: "B012345678", marketplace: "com" },
      { sample_index: 2, asin: "B012345678", marketplace: "com" },
    ])
  })
})

describe("rpa product edit form mapping", () => {
  it("maps owner and store relations from existing rows", () => {
    const form = createProductEditForm()
    const options = buildProductEditOptions(rows)

    applyOwnerRelation(form, options, "张三")
    applyStoreRelation(form, options, "店铺B")

    expect(form.department).toBe("运营部")
    expect(form.group_name).toBe("一组")
    expect(form.country).toBe("沙特")
    expect(productEditRelationWarnings(form, options)).toEqual([])
  })

  it("uses import template options instead of only current table values", () => {
    const options = buildProductEditOptions(
      rows,
      {
        owner_name: "张三",
        store: "店铺A",
        department: "运营部",
        group_name: "一组",
        country: "美国",
      },
      {
        owners: ["刘琛", "全思思", "张三"],
        stores: ["lumix", "MagicDragon_ksa", "店铺A"],
        owner_departments: {
          刘琛: "运营一部",
          全思思: "运营一部",
          张三: "运营部",
        },
        owner_groups: {
          刘琛: "1.1",
          全思思: "1.2",
          张三: "一组",
        },
        store_countries: {
          lumix: "沙特",
          MagicDragon_ksa: "沙特",
          店铺A: "美国",
        },
        product_types: ["新品", "老品"],
        switch_options: ["开", "关"],
        source_countries: ["美国", "沙特", "阿联酋", "土耳其"],
        sample_sources: ["样本ASIN处抓取", "直接提供样本数据"],
        brands: ["Aputue", "Arabest"],
      },
    )

    expect(options.owners).toEqual(
      expect.arrayContaining(["刘琛", "全思思", "张三"]),
    )
    expect(options.stores).toEqual(
      expect.arrayContaining(["lumix", "MagicDragon_ksa", "店铺A"]),
    )
    const form = createProductEditForm()
    applyOwnerRelation(form, options, "全思思")
    applyStoreRelation(form, options, "MagicDragon_ksa")
    expect(form.department).toBe("运营一部")
    expect(form.group_name).toBe("1.2")
    expect(form.country).toBe("沙特")
    expect(options.sourceCountries).toContain("土耳其")
    expect(options.brands).toEqual(
      expect.arrayContaining(["Aputue", "Arabest"]),
    )
  })

  it("maps sample, listing and image data into the payload", () => {
    const form = createProductEditForm({
      ...aiAsinForm(),
      manual_listing_data: {
        title: "保留标题",
        bullets: ["1", "2", "3", "4", "5"],
        keywords: ["one", "two"],
      },
      sample_asins: [
        { sample_index: 1, asin: "B012345678", marketplace: "com" },
      ],
      image_links: ["https://example.com/1.jpg"],
    })
    const payload = buildProductEditPayload(form)

    expect(payload.sample_asins).toEqual([
      { sample_index: 1, asin: "B012345678", marketplace: "com" },
    ])
    expect(payload).not.toHaveProperty("manual_listing")
    expect(payload).not.toHaveProperty("manual_upload_store")
    expect(payload).not.toHaveProperty("restock_tested")
    expect(payload.image_links).toHaveLength(9)
  })

  it("fills sample content from the active sample source", () => {
    const asinForm = createProductEditForm({
      ...baseForm({
        ai_listing: "开",
        sample_source: "样本ASIN处抓取",
      }),
      sample_data: [
        {
          sample_index: 1,
          source_type: "asin",
          brand: "",
          title: "",
          points: [],
          status: "pending",
        },
        {
          sample_index: 2,
          source_type: "asin",
          brand: "抓取品牌",
          title: "抓取标题",
          points: ["五点1", "五点2", "五点3", "五点4", "五点5"],
          status: "success",
        },
      ],
    })

    expect(asinForm.sample_brand).toBe("抓取品牌")
    expect(asinForm.sample_title).toBe("抓取标题")
    expect(asinForm.sample_point_1).toBe("五点1")
    expect(asinForm.sample_point_5).toBe("五点5")

    const directForm = createProductEditForm({
      ...baseForm({
        ai_listing: "开",
        sample_source: "直接提供样本数据",
      }),
      sample_data: [
        {
          sample_index: 0,
          source_type: "manual",
          brand: "手动品牌",
          title: "手动标题",
          points: ["一", "二", "三", "四", "五"],
          status: "success",
        },
        {
          sample_index: 1,
          source_type: "asin",
          brand: "抓取品牌",
          title: "抓取标题",
          points: ["A", "B", "C", "D", "E"],
          status: "success",
        },
      ],
    })

    expect(directForm.sample_brand).toBe("手动品牌")
    expect(directForm.sample_title).toBe("手动标题")
    expect(directForm.sample_point_1).toBe("一")
    expect(directForm.sample_point_5).toBe("五")
    expect(buildProductEditPayload(directForm).sample_points).toEqual([
      "一",
      "二",
      "三",
      "四",
      "五",
    ])
  })

  it("falls back to ASIN sample data when sample_asins is missing", () => {
    const form = createProductEditForm({
      ...baseForm({
        ai_listing: "开",
        sample_source: "样本ASIN处抓取",
      }),
      sample_data: [
        {
          sample_index: 4,
          source_type: "asin",
          asin: "B0SA000001",
          marketplace: "sa",
          brand: "Sample",
          title: "Title",
          points: ["1", "2", "3", "4", "5"],
        },
      ],
    })

    expect(form.sample_asin_4).toBe("B0SA000001")
    expect(buildProductEditPayload(form).sample_asins).toEqual([
      {
        sample_index: 4,
        asin: "B0SA000001",
        marketplace: "sa",
      },
    ])
  })

  it("shows and preserves listing data even when the current flow does not use it", () => {
    const form = createProductEditForm({
      ...baseForm({ ai_listing: "关", upload_store: "关" }),
      upload_listing: {
        title: "Worker selected listing",
        bullets: ["1", "2", "3", "4", "5"],
        keywords: ["worker", "keyword"],
      },
    })
    const payload = buildProductEditPayload(form)

    expect(form.manual_listing_title).toBe("Worker selected listing")
    expect(payload.manual_listing_title).toBe("Worker selected listing")
    expect(payload.manual_listing_point_1).toBe("1")
    expect(payload.manual_listing_keywords).toBe("worker\nkeyword")
  })

  it("shows the listing source that belongs to the current flow", () => {
    const aiForm = createProductEditForm({
      ...baseForm({
        ai_listing: "开",
        upload_store: "开",
        chinese_keyword: "杯子",
        english_keyword: "cup",
        brand: "Demo",
      }),
      ai_listing_selected: {
        title: "当前 AI 标题",
        bullets: ["A1", "A2", "A3", "A4", "A5"],
        keywords: ["ai", "keyword"],
      },
      manual_listing_data: {
        title: "历史手动标题",
        bullets: ["M1", "M2", "M3", "M4", "M5"],
        keywords: ["manual"],
      },
    })
    expect(aiForm.manual_listing_title).toBe("当前 AI 标题")
    expect(aiForm.manual_listing_point_1).toBe("A1")
    expect(aiForm.manual_listing_keywords).toBe("ai\nkeyword")

    const manualForm = createProductEditForm({
      ...baseForm({
        ai_listing: "关",
        upload_store: "开",
        chinese_keyword: "杯子",
        english_keyword: "cup",
        brand: "Demo",
      }),
      ai_listing_selected: {
        title: "历史 AI 标题",
        bullets: ["A1", "A2", "A3", "A4", "A5"],
        keywords: ["ai"],
      },
      manual_listing_data: {
        title: "当前手动标题",
        bullets: ["M1", "M2", "M3", "M4", "M5"],
        keywords: ["manual"],
      },
    })
    expect(manualForm.manual_listing_title).toBe("当前手动标题")
    expect(manualForm.manual_listing_point_1).toBe("M1")
    expect(manualForm.manual_listing_keywords).toBe("manual")
  })

  it("routes errors to the owning template tab", () => {
    const errors = {
      chinese_keyword: "中文核心关键词不能为空",
      image_link_1: "新品图片链接1为主图，不能为空",
      original_country: "老品必须填写原链接国家",
    }
    const basic = RPA_PRODUCT_EDIT_SECTIONS.find(
      (section) => section.key === "product-basic-optional",
    )
    const images = RPA_PRODUCT_EDIT_SECTIONS.find(
      (section) => section.key === "new-images",
    )
    const original = RPA_PRODUCT_EDIT_SECTIONS.find(
      (section) => section.key === "original-link",
    )

    expect(productEditSectionErrors(basic, errors)).toEqual([
      "中文核心关键词不能为空",
    ])
    expect(productEditSectionErrors(images, errors)).toEqual([
      "新品图片链接1为主图，不能为空",
    ])
    expect(productEditSectionErrors(original, errors)).toEqual([
      "老品必须填写原链接国家",
    ])
  })
})
