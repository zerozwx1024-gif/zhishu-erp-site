<script setup>
import { computed } from "vue"

const props = defineProps({
  modelValue: {
    type: String,
    default: "default",
  },
  defaultLabel: {
    type: String,
    default: "默认模板",
  },
  templates: {
    type: Array,
    default: () => [],
  },
  presets: {
    type: Array,
    default: () => [],
  },
  note: {
    type: String,
    default: "",
  },
  canCreate: {
    type: Boolean,
    default: false,
  },
  canDelete: {
    type: Boolean,
    default: false,
  },
  createLabel: {
    type: String,
    default: "新建模板",
  },
})

const emit = defineEmits(["update:modelValue", "change", "create", "delete"])

const selectedTemplate = computed(() =>
  props.templates.find((template) => template.id === props.modelValue),
)

function handleChange(event) {
  const value = event.target.value
  emit("update:modelValue", value)
  emit("change", value)
}
</script>

<template>
  <div class="online-template-picker">
    <span class="online-template-picker__control">
      <select
        :value="modelValue"
        class="online-template-picker__select"
        aria-label="选择模板"
        @change="handleChange"
      >
        <option value="default">{{ defaultLabel }}</option>
        <option
          v-for="template in templates"
          :key="template.id"
          :value="template.id"
        >
          {{ template.name }}
        </option>
        <option
          v-for="preset in presets"
          :key="preset.id"
          :value="preset.id"
        >
          {{ preset.name }}
        </option>
      </select>
      <svg
        class="online-template-picker__arrow"
        viewBox="0 0 16 16"
        aria-hidden="true"
      >
        <path d="m4 6 4 4 4-4" />
      </svg>
    </span>

    <button
      v-if="canCreate"
      type="button"
      class="online-template-picker__create"
      @click="emit('create')"
    >
      {{ createLabel }}
    </button>

    <button
      v-if="canDelete && selectedTemplate"
      type="button"
      class="online-template-picker__delete"
      :aria-label="`删除模板 ${selectedTemplate.name}`"
      :title="`删除模板 ${selectedTemplate.name}`"
      @click="emit('delete', selectedTemplate)"
    >
      <svg viewBox="0 0 24 24" aria-hidden="true">
        <path d="M4 7h16M9 7V4h6v3m-8 0 1 13h8l1-13M10 11v5m4-5v5" />
      </svg>
    </button>

    <span v-if="note" class="online-template-picker__note">
      {{ note }}
    </span>
  </div>
</template>

<style scoped>
.online-template-picker {
  display: flex;
  min-width: 0;
  align-items: center;
  gap: 10px;
}

.online-template-picker__control {
  position: relative;
  display: inline-flex;
  width: 210px;
  flex: 0 0 210px;
  align-items: center;
}

.online-template-picker__select {
  width: 100%;
  height: 32px;
  padding: 0 32px 0 11px;
  border: 1px solid #dcdfe6;
  border-radius: 4px;
  appearance: none;
  background: #fff;
  color: #303133;
  font: inherit;
  font-size: 13px;
  line-height: 30px;
  outline: none;
  cursor: pointer;
  transition:
    border-color 0.16s ease,
    box-shadow 0.16s ease;
}

.online-template-picker__select:hover {
  border-color: #c0c4cc;
}

.online-template-picker__select:focus-visible {
  border-color: #409eff;
  box-shadow: 0 0 0 2px rgba(64, 158, 255, 0.16);
}

.online-template-picker__arrow {
  position: absolute;
  right: 10px;
  width: 14px;
  height: 14px;
  fill: none;
  stroke: #a8abb2;
  stroke-linecap: round;
  stroke-linejoin: round;
  stroke-width: 1.6;
  pointer-events: none;
}

.online-template-picker__create,
.online-template-picker__delete {
  display: inline-flex;
  height: 32px;
  align-items: center;
  justify-content: center;
  border: 1px solid #dcdfe6;
  border-radius: 4px;
  background: #fff;
  color: #303133;
  font: inherit;
  font-size: 13px;
  cursor: pointer;
}

.online-template-picker__create {
  flex: 0 0 auto;
  padding: 0 14px;
}

.online-template-picker__create:hover {
  border-color: #c6e2ff;
  background: #ecf5ff;
  color: #409eff;
}

.online-template-picker__delete {
  width: 32px;
  flex: 0 0 32px;
  padding: 0;
  color: #98a2b3;
}

.online-template-picker__delete svg {
  width: 15px;
  height: 15px;
  fill: none;
  stroke: currentColor;
  stroke-linecap: round;
  stroke-linejoin: round;
  stroke-width: 1.7;
}

.online-template-picker__delete:hover {
  border-color: #fecaca;
  background: #fef2f2;
  color: #dc2626;
}

.online-template-picker__note {
  min-width: 0;
  flex: 1;
  overflow: hidden;
  color: #7b8491;
  font-size: 12px;
  text-overflow: ellipsis;
  white-space: nowrap;
}
</style>
