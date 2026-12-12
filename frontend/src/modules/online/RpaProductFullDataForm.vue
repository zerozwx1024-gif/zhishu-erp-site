<script setup>
import { computed } from "vue"

import {
  RPA_PRODUCT_FULL_DATA_SECTIONS,
  productEditRequirementKind,
} from "./rpa-product-edit"
import { RPA_SUMMARY_TASKS } from "./rpa-summary"

const props = defineProps({
  form: {
    type: Object,
    required: true,
  },
  row: {
    type: Object,
    default: () => ({}),
  },
  options: {
    type: Object,
    default: () => ({
      owners: [],
      stores: [],
    }),
  },
  errors: {
    type: Object,
    default: () => ({}),
  },
})

const emit = defineEmits(["field-change", "owner-change", "store-change"])

const requirementMeta = {
  "fixed-required": { label: "固定必填", className: "is-required" },
  "fixed-optional": { label: "固定选填", className: "is-optional" },
  "fixed-disabled": { label: "固定禁用，可保留", className: "is-preserved" },
  "dynamic-required": { label: "当前必填", className: "is-required" },
  "dynamic-optional": { label: "当前选填", className: "is-optional" },
  "dynamic-disabled": { label: "当前不需要，可保留", className: "is-preserved" },
}

const feedbackItems = computed(() =>
  RPA_SUMMARY_TASKS.map((task) => ({
    key: task.key,
    label: task.label,
    value: props.row?.feedbackValues?.[task.key] || "未返回",
  })),
)

function requirement(field) {
  const kind = productEditRequirementKind(field, props.form)
  return {
    kind,
    ...requirementMeta[kind],
  }
}

function setField(field, value) {
  emit("field-change", field, value)
}

function changeOwner(value) {
  setField("owner_name", value)
  emit("owner-change", value)
}

function changeStore(value) {
  setField("store", value)
  emit("store-change", value)
}
</script>

<template>
  <div class="rpa-full-data-form">
    <header class="rpa-full-data-summary">
      <div>
        <span>ID</span>
        <strong>{{ row.id || "-" }}</strong>
      </div>
      <div>
        <span>导入日期</span>
        <strong>{{ row.importDate || row.date_time || "-" }}</strong>
      </div>
      <div>
        <span>综合反馈</span>
        <strong>{{ row.overallFeedback || "-" }}</strong>
      </div>
      <p>
        本页展示总表当前行的全部数据。所有输入项均可编辑，开关不反转时不会删除已有值。
      </p>
    </header>

    <div class="rpa-full-data-scroll">
      <section
        v-for="(section, sectionIndex) in RPA_PRODUCT_FULL_DATA_SECTIONS"
        :key="section.key"
        class="rpa-full-data-section"
      >
        <div class="rpa-full-data-heading">
          <span>{{ String(sectionIndex + 1).padStart(2, "0") }}</span>
          <div>
            <h4>{{ section.title }}</h4>
            <small>{{ section.range }}</small>
          </div>
        </div>

        <div class="rpa-full-data-grid">
          <el-form-item
            v-for="field in section.fields"
            :key="field.field"
            :error="errors[field.field]"
            :class="{ 'is-wide': field.wide }"
          >
            <template #label>
              <span class="rpa-full-data-label">
                {{ field.label }}
                <em :class="requirement(field).className">
                  {{ requirement(field).label }}
                </em>
              </span>
            </template>

            <el-select
              v-if="field.type === 'owner'"
              :model-value="form.owner_name"
              filterable
              allow-create
              default-first-option
              clearable
              placeholder="选择归属人"
              @update:model-value="changeOwner"
            >
              <el-option
                v-for="owner in options.owners || []"
                :key="owner"
                :label="owner"
                :value="owner"
              />
            </el-select>

            <el-select
              v-else-if="field.type === 'store'"
              :model-value="form.store"
              filterable
              allow-create
              default-first-option
              clearable
              placeholder="选择店铺"
              @update:model-value="changeStore"
            >
              <el-option
                v-for="store in options.stores || []"
                :key="store"
                :label="store"
                :value="store"
              />
            </el-select>

            <el-select
              v-else-if="field.type === 'select' && field.options?.length"
              :model-value="form[field.field]"
              clearable
              placeholder="请选择"
              @update:model-value="setField(field.field, $event)"
            >
              <el-option
                v-for="option in field.options"
                :key="option"
                :label="option"
                :value="option"
              />
            </el-select>

            <el-input-number
              v-else-if="field.type === 'number'"
              :model-value="form[field.field]"
              :min="field.min ?? 0"
              :precision="field.field === 'quantity' ? 0 : 2"
              :controls="false"
              placeholder="填写数字"
              @update:model-value="setField(field.field, $event)"
            />

            <el-input
              v-else
              :model-value="form[field.field]"
              :type="field.multiline ? 'textarea' : 'text'"
              :rows="field.multiline ? 3 : 1"
              :placeholder="field.placeholder || `填写${field.label}`"
              clearable
              @update:model-value="setField(field.field, $event)"
            />
          </el-form-item>
        </div>
      </section>

      <section class="rpa-full-data-section is-feedback">
        <div class="rpa-full-data-heading">
          <span>{{ String(RPA_PRODUCT_FULL_DATA_SECTIONS.length + 1).padStart(2, "0") }}</span>
          <div>
            <h4>运行反馈</h4>
            <small>只读</small>
          </div>
        </div>
        <div class="rpa-full-data-feedback-grid">
          <article v-for="item in feedbackItems" :key="item.key">
            <span>{{ item.label }}</span>
            <strong>{{ item.value }}</strong>
          </article>
        </div>
      </section>
    </div>
  </div>
</template>

<style scoped>
.rpa-full-data-form {
  display: flex;
  min-height: 0;
  flex: 1 1 auto;
  flex-direction: column;
  overflow: hidden;
}

.rpa-full-data-summary {
  display: grid;
  grid-template-columns: repeat(3, minmax(120px, 0.7fr)) minmax(260px, 1.8fr);
  gap: 10px;
  padding: 10px 12px;
  border: 1px solid var(--erp-color-border-soft);
  border-radius: 8px;
  background: var(--erp-color-surface-subtle);
}

.rpa-full-data-summary > div {
  display: flex;
  flex-direction: column;
  gap: 2px;
}

.rpa-full-data-summary span,
.rpa-full-data-summary p {
  color: var(--erp-color-text-muted);
  font-size: 11px;
}

.rpa-full-data-summary strong {
  color: var(--erp-color-text);
  font-size: 13px;
}

.rpa-full-data-summary p {
  align-self: center;
  margin: 0;
  line-height: 1.5;
}

.rpa-full-data-scroll {
  min-height: 0;
  flex: 1 1 auto;
  overflow-y: auto;
  padding: 10px 4px 18px 0;
}

.rpa-full-data-section {
  padding: 12px 14px 4px;
  border-bottom: 1px solid var(--erp-color-border-soft);
}

.rpa-full-data-section:last-child {
  border-bottom: 0;
}

.rpa-full-data-heading {
  display: flex;
  align-items: flex-start;
  gap: 10px;
  margin-bottom: 10px;
}

.rpa-full-data-heading > span {
  display: inline-flex;
  width: 28px;
  height: 28px;
  align-items: center;
  justify-content: center;
  border-radius: 7px;
  background: var(--erp-color-primary-soft);
  color: var(--erp-color-primary);
  font-size: 11px;
  font-weight: 700;
}

.rpa-full-data-heading h4 {
  margin: 0;
  color: var(--erp-color-text);
  font-size: 14px;
}

.rpa-full-data-heading small {
  color: var(--erp-color-text-muted);
  font-size: 10px;
}

.rpa-full-data-grid {
  display: grid;
  grid-template-columns: repeat(4, minmax(0, 1fr));
  gap: 10px 12px;
}

.rpa-full-data-grid :deep(.el-form-item) {
  margin-bottom: 10px;
}

.rpa-full-data-grid :deep(.is-wide) {
  grid-column: span 2;
}

.rpa-full-data-label {
  display: inline-flex;
  align-items: center;
  gap: 6px;
  font-size: 12px;
  font-weight: 600;
}

.rpa-full-data-label em {
  padding: 1px 5px;
  border-radius: 999px;
  font-size: 9px;
  font-style: normal;
  font-weight: 600;
}

.rpa-full-data-label em.is-required {
  background: #fee2e2;
  color: #b91c1c;
}

.rpa-full-data-label em.is-optional {
  background: #e0f2fe;
  color: #0369a1;
}

.rpa-full-data-label em.is-preserved {
  background: #f1f5f9;
  color: #64748b;
}

.rpa-full-data-feedback-grid {
  display: grid;
  grid-template-columns: repeat(3, minmax(0, 1fr));
  gap: 8px;
}

.rpa-full-data-feedback-grid article {
  display: flex;
  align-items: center;
  justify-content: space-between;
  gap: 12px;
  padding: 8px 10px;
  border-radius: 7px;
  background: var(--erp-color-surface-subtle);
  color: var(--erp-color-text-secondary);
  font-size: 11px;
}

.rpa-full-data-feedback-grid strong {
  color: var(--erp-color-text);
  font-weight: 600;
}

@media (max-width: 1100px) {
  .rpa-full-data-summary,
  .rpa-full-data-grid {
    grid-template-columns: repeat(2, minmax(0, 1fr));
  }

  .rpa-full-data-summary p {
    grid-column: 1 / -1;
  }
}
</style>
