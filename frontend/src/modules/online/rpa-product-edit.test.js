import { describe, expect, it } from "vitest"

import {
  applyOwnerRelation,
  applyStoreRelation,
  buildProductEditOptions,
  buildProductEditPayload,
  createProductEditForm,
  productEditRelationWarnings,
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
    const form = {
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
      category_node: "",
      price: 0,
      length_cm: 10,
      width_cm: 10,
      height_cm: 10,
      weight_g: 200,
    }

    expect(validateProductEditForm(form, { uploadStore: "关" })).toEqual({})
    expect(
      validateProductEditForm(form, { uploadStore: "开" }).category_node,
    ).toContain("类目节点")
  })

  it("preserves zero and normalizes the editable payload", () => {
    const form = createProductEditForm({
      msku: " SKU-1 ",
      price: 0,
      width_cm: "12.5",
    })
    expect(buildProductEditPayload(form)).toMatchObject({
      msku: "SKU-1",
      price: 0,
      width_cm: 12.5,
    })
  })

  it("rejects negative numeric values", () => {
    const form = createProductEditForm({ price: -1 })
    expect(validateProductEditForm(form).price).toContain("大于或等于 0")
  })
})
