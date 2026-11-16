<script setup>
import { computed } from "vue";

const props = defineProps({
  text: {
    type: [String, Number],
    default: "",
  },
  href: {
    type: String,
    default: "",
  },
  width: {
    type: Number,
    default: 480,
  },
  mono: {
    type: Boolean,
    default: false,
  },
});

const displayText = computed(() => String(props.text ?? "").trim());
</script>

<template>
  <a
    v-if="displayText && href"
    class="upload-store-cell-text"
    :href="href"
    target="_blank"
    rel="noopener noreferrer"
  >
    {{ displayText }}
  </a>
  <span
    v-else-if="displayText"
    class="upload-store-cell-text"
  >
    {{ displayText }}
  </span>
  <span v-else class="upload-store-cell-empty">-</span>
</template>

<style scoped>
.upload-store-cell-text {
  display: block;
  width: 100%;
  overflow: hidden;
  color: inherit;
  line-height: 22px;
  text-decoration: none;
  text-overflow: ellipsis;
  white-space: nowrap;
  cursor: default;
}

a.upload-store-cell-text {
  color: var(--el-color-primary);
  cursor: pointer;
}

.upload-store-cell-empty {
  color: #c0c4cc;
}
</style>
