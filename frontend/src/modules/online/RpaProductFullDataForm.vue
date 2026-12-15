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
  columns: {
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

const groupedColumns = computed(() => {
  const groups = []
  for (const column of props.columns) {
    const group = column.group || "其他信息"
    let current = groups.at(-1)
    if (!current || current.name !== group) {
      current = { name: group, columns: [] }
      groups.push(current)
    }
    current.columns.push(column)
  }
  return groups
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
        v-for="group in groupedColumns"
        :key="group.name"
        class="rpa-full-data-group"
      >
        <h4>{{ group.name }}</h4>
        <div class="rpa-full-data-grid">
          <el-form-item
            v-for="column in group.columns"
            :key="column.key"
            :error="columnError(column)"
            :class="{
              'is-wide': column.wide,
              'is-disabled-field': column.disabled,
            }"
          >
            <template #label>
              <span class="rpa-full-data-label">
                {{ column.label }}
                <em
                  v-if="column.requirement"
                  :class="column.requirement.className"
                >
                  {{ column.requirement.label }}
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

            <div v-else-if="column.readonly" class="rpa-full-data-readonly">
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
              :rows="column.rows || (column.multiline ? 3 : 1)"
              :autosize="
                column.multiline
                  ? { minRows: column.rows || 3 }
                  : false
              "
              resize="none"
              :placeholder="column.placeholder || `填写${column.label}`"
              clearable
              :disabled="Boolean(column.disabled)"
              @update:model-value="setField(column.field, $event)"
            />

            <div v-if="column.hint" class="rpa-full-data-hint">
              {{ column.hint }}
            </div>
          </el-form-item>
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

.rpa-full-data-scroll {
  min-height: 0;
  flex: 1 1 auto;
  overflow-y: auto;
  padding: 10px 4px 18px 0;
}

.rpa-full-data-grid {
  display: grid;
  grid-template-columns: repeat(4, minmax(0, 1fr));
  gap: 10px 12px;
}

.rpa-full-data-group + .rpa-full-data-group {
  margin-top: 12px;
}

.rpa-full-data-group h4 {
  margin: 0 0 8px;
  padding-bottom: 6px;
  border-bottom: 1px solid var(--erp-color-border-soft);
  color: var(--erp-color-text);
  font-size: 13px;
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
  border-radius: 4px;
  font-size: 10px;
  font-style: normal;
  font-weight: 500;
}

.rpa-full-data-label em.is-fixed-required {
  background: #fef2f2;
  color: #dc2626;
}

.rpa-full-data-label em.is-fixed-optional {
  background: #eef2f7;
  color: #475569;
}

.rpa-full-data-label em.is-fixed-disabled {
  background: #e5e7eb;
  color: #4b5563;
}

.rpa-full-data-label em.is-dynamic-required {
  background: #fff7ed;
  color: #c2410c;
}

.rpa-full-data-label em.is-dynamic-optional {
  background: #ecfdf5;
  color: #047857;
}

.rpa-full-data-label em.is-dynamic-disabled {
  background: #f3f4f6;
  color: #6b7280;
}

.rpa-full-data-label em.is-worker-generated {
  background: #eff6ff;
  color: #1d4ed8;
}

.rpa-full-data-label em.is-rpa-uploaded {
  background: #f5f3ff;
  color: #6d28d9;
}

.rpa-full-data-readonly {
  min-height: 32px;
  padding: 7px 10px;
  border-radius: 7px;
  background: var(--erp-color-surface-subtle);
  color: var(--erp-color-text-secondary);
  font-size: 11px;
}

.rpa-full-data-action {
  display: flex;
  align-items: center;
  min-height: 32px;
  padding: 0 4px;
}

.rpa-full-data-hint {
  margin-top: 5px;
  color: var(--erp-color-text-muted);
  font-size: 11px;
  line-height: 1.4;
}

.rpa-full-data-grid :deep(.is-disabled-field .el-input__wrapper),
.rpa-full-data-grid :deep(.is-disabled-field .el-select__wrapper),
.rpa-full-data-grid :deep(.is-disabled-field .el-input-number) {
  background: var(--erp-color-surface-subtle);
}

.rpa-full-data-grid :deep(.el-textarea__inner) {
  resize: none;
  overflow-y: hidden;
}

@media (max-width: 1100px) {
  .rpa-full-data-grid {
    grid-template-columns: repeat(2, minmax(0, 1fr));
  }
}
</style>
