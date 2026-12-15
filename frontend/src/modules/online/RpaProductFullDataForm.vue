<script setup>
import { computed } from "vue"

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
  groups: {
    type: Array,
    default: () => [],
  },
})

const emit = defineEmits([
  "field-change",
  "owner-change",
  "store-change",
  "action",
])

const derivedFields = new Set(["department", "group_name", "country"])

const filledSummary = computed(() => {
  const columns = props.groups.flatMap((group) => group.columns)
  const editable = columns.filter(
    (column) =>
      !column.readonly &&
      column.type !== "action" &&
      !derivedFields.has(column.field),
  )
  return {
    total: columns.length,
    editable: editable.length,
  }
})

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

function isSwitchColumn(column) {
  if (column.field === "sb_video") return true
  if (column.type !== "select" || !Array.isArray(column.options)) {
    return false
  }
  return column.options.includes("开") && column.options.includes("关")
}

function switchOn(column) {
  return props.form[column.field] === "开"
}

function toggleSwitch(column) {
  if (column.disabled) return
  setField(column.field, switchOn(column) ? "关" : "开")
}

function isDerivedColumn(column) {
  return derivedFields.has(column.field)
}

function derivedValue(column) {
  return props.form[column.field] || "待自动带出"
}

function requirementBadge(column) {
  if (isDerivedColumn(column)) {
    return { text: "自动", tone: "derived" }
  }
  const kind = column.requirement?.kind
  if (["fixed-required", "dynamic-required"].includes(kind)) {
    return { text: "必填", tone: "required" }
  }
  if (kind === "worker-generated") {
    return { text: "worker", tone: "worker" }
  }
  if (kind === "rpa-uploaded") {
    return { text: "RPA", tone: "rpa" }
  }
  if (kind === "dynamic-disabled") {
    return { text: "保留", tone: "archived" }
  }
  if (kind === "fixed-disabled") {
    return { text: "不可用", tone: "disabled" }
  }
  return null
}

function requirementTitle(column) {
  return column.requirement?.label || ""
}

function readonlyValue(column) {
  if (column.literalValue !== undefined) return column.literalValue
  const source = column.readonlySource || ""
  if (source.startsWith("feedback:")) {
    return props.row?.feedbackValues?.[source.slice(9)] || "未返回"
  }
  return props.row?.[source] ?? "-"
}

function columnError(column) {
  const fields = column.errorFields?.length
    ? column.errorFields
    : column.field
      ? [column.field]
      : []
  return fields
    .map((field) => props.errors?.[field])
    .filter(Boolean)
    .join("；")
}

function columnHint(column) {
  if (isDerivedColumn(column)) return ""
  if (
    [
      "dynamic-disabled",
      "worker-generated",
      "rpa-uploaded",
    ].includes(column.requirement?.kind)
  ) {
    return ""
  }
  return column.hint || ""
}

function textareaRows(column) {
  return column.rows || (column.multiline ? 3 : 1)
}

function textareaAutosize(column) {
  if (!column.multiline) return false
  const minRows = textareaRows(column)
  return { minRows, maxRows: minRows + 3 }
}

function runColumnAction(column) {
  const action = column.action
  if (!action || action.disabled || action.loading) return
  emit("action", action.key)
}
</script>

<template>
  <div class="rpa-full-data-form">
    <div class="rpa-full-data-scroll">
      <section
        v-for="(group, groupIndex) in groups"
        :key="group.key"
        class="rpa-data-card"
        :class="{ 'is-switch-group': group.switchGroup }"
      >
        <header class="rpa-data-card-head">
          <div class="rpa-data-card-heading">
            <span class="rpa-data-card-index">
              {{ String(groupIndex + 1).padStart(2, "0") }}
            </span>
            <div>
              <h4>{{ group.title }}</h4>
              <p v-if="group.description">
                {{ group.description }}
              </p>
            </div>
          </div>
          <span class="rpa-data-card-count">
            {{ group.columns.length }} 项
          </span>
        </header>

        <div
          class="rpa-full-data-grid"
          :class="{ 'is-switch-grid': group.switchGroup }"
        >
          <template v-for="column in group.columns" :key="column.key">
            <el-form-item
              v-if="isSwitchColumn(column)"
              class="rpa-switch-item"
              :error="columnError(column)"
            >
              <button
                type="button"
                class="rpa-switch-card"
                :class="{
                  'is-on': switchOn(column),
                  'is-disabled': column.disabled,
                }"
                role="switch"
                :aria-checked="switchOn(column)"
                :aria-label="`${column.label}，当前${switchOn(column) ? '已开启' : '已关闭'}`"
                :disabled="Boolean(column.disabled)"
                @click="toggleSwitch(column)"
              >
                <span class="rpa-switch-copy">
                  <strong>{{ column.label }}</strong>
                  <small>
                    {{
                      column.disabled
                        ? column.hint || "当前不可填写"
                        : switchOn(column)
                          ? "已开启"
                          : "已关闭"
                    }}
                  </small>
                </span>
                <span class="rpa-switch-side" aria-hidden="true">
                  <span class="rpa-switch-track">
                    <span class="rpa-switch-thumb"></span>
                  </span>
                </span>
              </button>
            </el-form-item>

            <el-form-item
              v-else
              :error="columnError(column)"
              :class="{
                'is-wide': column.wide,
                'is-disabled-field': column.disabled,
              }"
            >
              <template #label>
                <span
                  class="rpa-full-data-label"
                  :title="requirementTitle(column)"
                >
                  <span>{{ column.label }}</span>
                  <em
                    v-if="requirementBadge(column)"
                    :class="`is-${requirementBadge(column).tone}`"
                  >
                    {{ requirementBadge(column).text }}
                  </em>
                </span>
              </template>

              <div
                v-if="column.type === 'action'"
                class="rpa-full-data-action"
              >
                <el-tooltip
                  :content="column.action?.hint || ''"
                  placement="top"
                >
                  <span>
                    <el-button
                      link
                      type="warning"
                      :loading="Boolean(column.action?.loading)"
                      :disabled="Boolean(column.action?.disabled)"
                      @click="runColumnAction(column)"
                    >
                      {{ column.action?.label || "重新生成" }}
                    </el-button>
                  </span>
                </el-tooltip>
              </div>

              <div
                v-else-if="isDerivedColumn(column)"
                class="rpa-derived-value"
              >
                <strong>{{ derivedValue(column) }}</strong>
                <span>自动带出</span>
              </div>

              <div
                v-else-if="column.readonly"
                class="rpa-full-data-readonly"
              >
                {{ readonlyValue(column) }}
              </div>

              <el-select
                v-else-if="column.type === 'owner'"
                :model-value="form.owner_name"
                filterable
                allow-create
                default-first-option
                clearable
                placeholder="选择归属人"
                :disabled="Boolean(column.disabled)"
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
                v-else-if="column.type === 'store'"
                :model-value="form.store"
                filterable
                allow-create
                default-first-option
                clearable
                placeholder="选择店铺"
                :disabled="Boolean(column.disabled)"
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
                v-else-if="column.type === 'select' && column.options?.length"
                :model-value="form[column.field]"
                clearable
                placeholder="请选择"
                :disabled="Boolean(column.disabled)"
                @update:model-value="setField(column.field, $event)"
              >
                <el-option
                  v-for="option in column.options"
                  :key="option"
                  :label="option"
                  :value="option"
                />
              </el-select>

              <el-input-number
                v-else-if="column.type === 'number'"
                :model-value="form[column.field]"
                :min="column.min ?? 0"
                :precision="column.field === 'quantity' ? 0 : 2"
                :controls="false"
                placeholder="填写数字"
                :disabled="Boolean(column.disabled)"
                @update:model-value="setField(column.field, $event)"
              />

              <el-input
                v-else
                :model-value="form[column.field]"
                :type="column.multiline ? 'textarea' : 'text'"
                :rows="textareaRows(column)"
                :autosize="textareaAutosize(column)"
                resize="none"
                :placeholder="column.placeholder || `填写${column.label}`"
                clearable
                :disabled="Boolean(column.disabled)"
                @update:model-value="setField(column.field, $event)"
              />

              <div
                v-if="columnHint(column)"
                class="rpa-full-data-hint"
              >
                {{ columnHint(column) }}
              </div>
            </el-form-item>
          </template>
        </div>
      </section>

      <p class="rpa-full-data-summary">
        当前分区共 {{ filledSummary.total }} 个字段，其中
        {{ filledSummary.editable }} 个可编辑字段。
      </p>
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

.rpa-full-data-scroll {
  min-height: 0;
  flex: 1 1 auto;
  overflow-y: auto;
  padding: 2px 6px 20px 2px;
  scrollbar-gutter: stable;
}

.rpa-data-card {
  padding: 18px;
  border: 1px solid var(--erp-color-border);
  border-radius: 12px;
  background: #fff;
  box-shadow: 0 1px 2px rgba(15, 23, 42, 0.03);
}

.rpa-data-card + .rpa-data-card {
  margin-top: 14px;
}

.rpa-data-card-head {
  display: flex;
  align-items: flex-start;
  justify-content: space-between;
  gap: 16px;
  margin-bottom: 16px;
  padding-bottom: 13px;
  border-bottom: 1px solid var(--erp-color-border-soft);
}

.rpa-data-card-heading {
  display: flex;
  align-items: flex-start;
  gap: 11px;
  min-width: 0;
}

.rpa-data-card-index {
  display: inline-grid;
  width: 28px;
  height: 28px;
  flex: 0 0 28px;
  place-items: center;
  border-radius: 8px;
  background: var(--erp-color-primary-soft);
  color: var(--erp-color-primary);
  font-size: 11px;
  font-weight: 700;
  letter-spacing: 0.04em;
}

.rpa-data-card-heading h4 {
  margin: 1px 0 3px;
  color: var(--erp-color-text);
  font-size: 14px;
  font-weight: 700;
}

.rpa-data-card-heading p {
  margin: 0;
  color: var(--erp-color-text-secondary);
  font-size: 12px;
  line-height: 1.5;
}

.rpa-data-card-count {
  flex: 0 0 auto;
  padding: 3px 8px;
  border-radius: 999px;
  background: var(--erp-color-surface-subtle);
  color: var(--erp-color-text-secondary);
  font-size: 11px;
  font-weight: 600;
}

.rpa-full-data-grid {
  display: grid;
  grid-template-columns: repeat(3, minmax(0, 1fr));
  gap: 16px;
}

.rpa-full-data-grid.is-switch-grid {
  grid-template-columns: repeat(3, minmax(0, 1fr));
  gap: 12px;
}

.rpa-full-data-grid :deep(.el-form-item) {
  min-width: 0;
  margin: 0;
}

.rpa-full-data-grid :deep(.is-wide) {
  grid-column: span 2;
}

.rpa-full-data-grid :deep(.el-form-item__label) {
  height: auto;
  margin-bottom: 8px;
  padding: 0;
  line-height: 1.35;
}

.rpa-full-data-grid :deep(.el-form-item__content) {
  min-width: 0;
  line-height: 1.4;
}

.rpa-full-data-label {
  display: inline-flex;
  align-items: center;
  gap: 6px;
  color: var(--erp-color-text);
  font-size: 12px;
  font-weight: 600;
}

.rpa-full-data-label em {
  padding: 1px 6px;
  border-radius: 999px;
  font-size: 10px;
  font-style: normal;
  font-weight: 600;
  line-height: 1.55;
  white-space: nowrap;
}

.rpa-full-data-label em.is-required {
  background: #fef2f2;
  color: #dc2626;
}

.rpa-full-data-label em.is-worker {
  background: #eff6ff;
  color: #1d4ed8;
}

.rpa-full-data-label em.is-rpa {
  background: #f5f3ff;
  color: #6d28d9;
}

.rpa-full-data-label em.is-archived {
  background: #f1f5f9;
  color: #64748b;
}

.rpa-full-data-label em.is-disabled {
  background: #e5e7eb;
  color: #4b5563;
}

.rpa-full-data-label em.is-derived {
  background: #eef2f7;
  color: #475569;
}

.rpa-switch-item {
  min-width: 0;
}

.rpa-switch-card {
  display: flex;
  width: 100%;
  min-height: 70px;
  align-items: center;
  justify-content: space-between;
  gap: 12px;
  padding: 12px 14px;
  border: 1px solid var(--erp-color-border);
  border-radius: 10px;
  background: #fff;
  color: var(--erp-color-text);
  text-align: left;
  cursor: pointer;
  transition:
    border-color 0.16s ease,
    background-color 0.16s ease,
    box-shadow 0.16s ease,
    transform 0.16s ease;
}

.rpa-switch-card:hover:not(:disabled) {
  border-color: color-mix(
    in srgb,
    var(--erp-color-primary) 55%,
    var(--erp-color-border)
  );
  box-shadow: 0 4px 12px rgba(37, 99, 235, 0.08);
  transform: translateY(-1px);
}

.rpa-switch-card:focus-visible {
  outline: 3px solid rgba(37, 99, 235, 0.18);
  outline-offset: 2px;
}

.rpa-switch-card.is-on {
  border-color: #86efac;
  background: #f0fdf4;
}

.rpa-switch-card.is-disabled {
  border-style: dashed;
  background: var(--erp-color-surface-subtle);
  color: var(--erp-color-text-secondary);
  cursor: not-allowed;
  opacity: 0.86;
}

.rpa-switch-copy {
  display: flex;
  min-width: 0;
  flex: 1 1 auto;
  flex-direction: column;
  gap: 4px;
}

.rpa-switch-copy strong {
  overflow: hidden;
  font-size: 12px;
  font-weight: 700;
  line-height: 1.35;
  text-overflow: ellipsis;
  white-space: nowrap;
}

.rpa-switch-copy small {
  color: var(--erp-color-text-secondary);
  font-size: 11px;
  line-height: 1.35;
}

.rpa-switch-card.is-on .rpa-switch-copy small {
  color: #15803d;
  font-weight: 600;
}

.rpa-switch-side {
  display: flex;
  flex: 0 0 auto;
  align-items: center;
}

.rpa-switch-track {
  position: relative;
  display: inline-flex;
  width: 34px;
  height: 20px;
  align-items: center;
  padding: 2px;
  border-radius: 999px;
  background: #cbd5e1;
  transition: background-color 0.16s ease;
}

.rpa-switch-thumb {
  width: 16px;
  height: 16px;
  border-radius: 50%;
  background: #fff;
  box-shadow: 0 1px 3px rgba(15, 23, 42, 0.24);
  transition: transform 0.16s ease;
}

.rpa-switch-card.is-on .rpa-switch-track {
  background: #22a45a;
}

.rpa-switch-card.is-on .rpa-switch-thumb {
  transform: translateX(14px);
}

.rpa-full-data-grid :deep(.el-select),
.rpa-full-data-grid :deep(.el-input-number),
.rpa-full-data-grid :deep(.el-input) {
  width: 100%;
}

.rpa-full-data-grid :deep(.el-input__wrapper),
.rpa-full-data-grid :deep(.el-select__wrapper) {
  min-height: 34px;
}

.rpa-derived-value {
  display: flex;
  min-height: 34px;
  align-items: center;
  justify-content: space-between;
  gap: 8px;
  padding: 6px 10px;
  border: 1px dashed var(--erp-color-border);
  border-radius: 6px;
  background: var(--erp-color-surface-subtle);
}

.rpa-derived-value strong {
  overflow: hidden;
  color: var(--erp-color-text);
  font-size: 12px;
  font-weight: 600;
  text-overflow: ellipsis;
  white-space: nowrap;
}

.rpa-derived-value span {
  flex: 0 0 auto;
  color: var(--erp-color-text-muted);
  font-size: 10px;
}

.rpa-full-data-readonly {
  display: flex;
  min-height: 34px;
  align-items: center;
  padding: 7px 10px;
  border-radius: 6px;
  background: var(--erp-color-surface-subtle);
  color: var(--erp-color-text-secondary);
  font-size: 12px;
  line-height: 1.4;
  overflow-wrap: anywhere;
}

.rpa-full-data-action {
  display: flex;
  min-height: 34px;
  align-items: center;
}

.rpa-full-data-hint {
  margin-top: 5px;
  color: var(--erp-color-text-muted);
  font-size: 11px;
  line-height: 1.45;
}

.rpa-full-data-grid :deep(.is-disabled-field .el-input__wrapper),
.rpa-full-data-grid :deep(.is-disabled-field .el-select__wrapper),
.rpa-full-data-grid :deep(.is-disabled-field .el-input-number) {
  background: var(--erp-color-surface-subtle);
}

.rpa-full-data-grid :deep(.el-textarea__inner) {
  padding: 8px 10px;
  line-height: 1.55;
}

.rpa-full-data-summary {
  margin: 14px 2px 0;
  color: var(--erp-color-text-muted);
  font-size: 11px;
  text-align: right;
}

@media (max-width: 1180px) {
  .rpa-full-data-grid,
  .rpa-full-data-grid.is-switch-grid {
    grid-template-columns: repeat(2, minmax(0, 1fr));
  }
}

@media (max-width: 720px) {
  .rpa-data-card {
    padding: 14px;
  }

  .rpa-full-data-grid,
  .rpa-full-data-grid.is-switch-grid {
    grid-template-columns: minmax(0, 1fr);
  }

  .rpa-full-data-grid :deep(.is-wide) {
    grid-column: auto;
  }
}
</style>
