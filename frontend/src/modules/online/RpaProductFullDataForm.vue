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

const emit = defineEmits(["field-change", "owner-change", "store-change"])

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
            :class="{ 'is-wide': column.wide }"
          >
            <template #label>
              <span class="rpa-full-data-label">{{ column.label }}</span>
            </template>

            <div v-if="column.readonly" class="rpa-full-data-readonly">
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
              @update:model-value="setField(column.field, $event)"
            />

            <el-input
              v-else
              :model-value="form[column.field]"
              :type="column.multiline ? 'textarea' : 'text'"
              :rows="column.rows || (column.multiline ? 3 : 1)"
              :placeholder="column.placeholder || `填写${column.label}`"
              clearable
              @update:model-value="setField(column.field, $event)"
            />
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

.rpa-full-data-readonly {
  min-height: 32px;
  padding: 7px 10px;
  border-radius: 7px;
  background: var(--erp-color-surface-subtle);
  color: var(--erp-color-text-secondary);
  font-size: 11px;
}

@media (max-width: 1100px) {
  .rpa-full-data-grid {
    grid-template-columns: repeat(2, minmax(0, 1fr));
  }
}
</style>
