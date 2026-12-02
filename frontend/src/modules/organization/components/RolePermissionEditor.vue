<script setup>
import {
  ArrowDown,
  Document,
  OfficeBuilding,
  Setting,
} from '@element-plus/icons-vue'
import { computed, ref, watch } from 'vue'

const props = defineProps({
  groups: {
    type: Array,
    default: () => [],
  },
  modelValue: {
    type: Array,
    default: () => [],
  },
})

const emit = defineEmits(['update:modelValue'])
const selectedMenuKey = ref('')
const expandedGroupKey = ref('')

const groupIcons = {
  organization: OfficeBuilding,
  online: Document,
  system: Setting,
}

const assignedCodes = computed(() => new Set(props.modelValue))
const allMenus = computed(() =>
  props.groups.flatMap((group) =>
    group.menus.map((menu) => ({
      ...menu,
      groupKey: group.key,
      groupLabel: group.label,
    })),
  ),
)
const selectedMenu = computed(
  () =>
    allMenus.value.find((menu) => menu.key === selectedMenuKey.value) ||
    allMenus.value[0] ||
    null,
)
const navGroups = computed(() =>
  props.groups.map((group) => {
    const menus = group.menus.map((menu) => {
      const visible = assignedCodes.value.has(menu.visibility)
      const actionCount = menu.actions.filter((action) =>
        assignedCodes.value.has(action.code),
      ).length
      const fieldCount = (menu.fields || []).filter((field) =>
        assignedCodes.value.has(field.code),
      ).length
      return {
        ...menu,
        visible,
        actionCount,
        fieldCount,
        permissionCount: actionCount + fieldCount,
      }
    })
    return {
      ...group,
      icon: groupIcons[group.key] || Setting,
      visible: menus.some((menu) => menu.visible),
      menus,
    }
  }),
)

watch(
  [() => props.modelValue, allMenus],
  ([codes, menus]) => {
    const next = new Set(codes)
    for (const menu of menus) {
      if (next.has(menu.visibility)) continue
      for (const action of menu.actions) next.delete(action.code)
      for (const field of menu.fields || []) next.delete(field.code)
    }
    if (
      next.size !== codes.length ||
      [...next].some((code) => !codes.includes(code))
    ) {
      updateCodes(next)
    }
  },
  { immediate: true, deep: true },
)

watch(
  allMenus,
  (menus) => {
    if (!menus.some((menu) => menu.key === selectedMenuKey.value)) {
      selectedMenuKey.value = menus[0]?.key || ''
      expandedGroupKey.value = menus[0]?.groupKey || ''
    }
  },
  { immediate: true },
)

watch(
  selectedMenu,
  (menu) => {
    if (menu) expandedGroupKey.value = menu.groupKey
  },
  { immediate: true },
)

function hasCode(code) {
  return assignedCodes.value.has(code)
}

function updateCodes(nextCodes) {
  emit('update:modelValue', Array.from(new Set(nextCodes)).sort())
}

function toggleVisibility(menu, visible) {
  const next = new Set(assignedCodes.value)
  if (visible) {
    next.add(menu.visibility)
  } else {
    next.delete(menu.visibility)
    for (const action of menu.actions) {
      next.delete(action.code)
    }
    for (const field of menu.fields || []) {
      next.delete(field.code)
    }
  }
  updateCodes(next)
}

function toggleAction(menu, code, checked) {
  const next = new Set(assignedCodes.value)
  if (checked) {
    next.add(code)
    next.add(menu.visibility)
  } else {
    next.delete(code)
  }
  updateCodes(next)
}

function toggleField(menu, code, checked) {
  const next = new Set(assignedCodes.value)
  if (checked) {
    next.add(code)
    next.add(menu.visibility)
  } else {
    next.delete(code)
  }
  updateCodes(next)
}

function toggleGroup(groupKey) {
  expandedGroupKey.value =
    expandedGroupKey.value === groupKey ? '' : groupKey
}

function selectMenu(menu) {
  selectedMenuKey.value = menu.key
  expandedGroupKey.value = menu.groupKey
}
</script>

<template>
  <div class="permission-editor">
    <aside class="nav-preview" aria-label="左侧导航权限预览">
      <div class="preview-heading">
        <span class="preview-eyebrow">权限导航</span>
        <strong>左侧导航预览</strong>
        <span>选择页面后配置访问与操作</span>
      </div>

      <section
        v-for="group in navGroups"
        :key="group.key"
        class="preview-group"
        :class="{ 'is-hidden': !group.visible }"
      >
        <button
          type="button"
          class="preview-group-title"
          :class="{ 'is-expanded': expandedGroupKey === group.key }"
          @click="toggleGroup(group.key)"
        >
          <span class="group-icon">
            <el-icon><component :is="group.icon" /></el-icon>
          </span>
          <span class="group-label">{{ group.label }}</span>
          <small v-if="!group.visible">未显示</small>
          <el-icon
            class="group-arrow"
            :class="{ 'is-expanded': expandedGroupKey === group.key }"
          >
            <ArrowDown />
          </el-icon>
        </button>
        <div v-show="expandedGroupKey === group.key" class="preview-submenu">
          <button
            v-for="menu in group.menus"
            :key="menu.key"
            type="button"
            class="preview-menu"
            :class="{
              'is-selected': selectedMenu?.key === menu.key,
              'is-hidden': !menu.visible,
            }"
            @click="selectMenu(menu)"
          >
            <span>{{ menu.label }}</span>
            <span
              v-if="menu.permissionCount"
              class="permission-count"
            >
              {{ menu.permissionCount }}
            </span>
            <span v-else-if="!menu.visible" class="muted">隐藏</span>
            <span v-else class="muted">仅查看</span>
          </button>
        </div>
      </section>

      <div class="base-page-note">
        <span>基础页面</span>
        <strong>环境概览始终显示</strong>
      </div>
    </aside>

    <section v-if="selectedMenu" class="menu-permissions">
      <header class="permission-heading">
        <div class="permission-heading-main">
          <span class="permission-path">{{ selectedMenu.groupLabel }}</span>
          <div class="permission-title-row">
            <h4>{{ selectedMenu.label }}</h4>
          </div>
        </div>
        <div class="visibility-switch">
          <span>在左侧导航显示</span>
          <el-switch
            :model-value="hasCode(selectedMenu.visibility)"
            @update:model-value="
              toggleVisibility(selectedMenu, $event)
            "
          />
          <small :class="{ 'is-visible': hasCode(selectedMenu.visibility) }">
            {{ hasCode(selectedMenu.visibility) ? "显示中" : "已隐藏" }}
          </small>
        </div>
      </header>

      <div class="permission-section">
        <div class="section-title">
          <span class="section-mark"></span>
          <strong>页面访问</strong>
          <span>{{ selectedMenu.visibility_label }}</span>
        </div>
        <el-checkbox
          :model-value="hasCode(selectedMenu.visibility)"
          @update:model-value="
            toggleVisibility(selectedMenu, $event)
          "
        >
          查看并进入该页面
        </el-checkbox>
      </div>

      <div class="permission-section">
        <div class="section-title">
          <span class="section-mark"></span>
          <strong>页面操作</strong>
          <span>管理权限会自动包含页面访问权限</span>
        </div>
        <div v-if="selectedMenu.actions.length" class="action-grid">
          <el-checkbox
            v-for="action in selectedMenu.actions"
            :key="action.code"
            :model-value="hasCode(action.code)"
            @update:model-value="
              toggleAction(selectedMenu, action.code, $event)
            "
          >
            {{ action.label }}
          </el-checkbox>
        </div>
        <el-alert
          v-else
          type="info"
          :closable="false"
          show-icon
          title="该页面没有独立的管理操作权限，页面访问开关即为完整权限。"
        />
      </div>

      <div
        v-if="selectedMenu.fields?.length"
        class="permission-section"
      >
        <div class="section-title">
          <span class="section-mark"></span>
          <strong>特殊列与敏感数据</strong>
          <span>只控制查看，不会自动授予编辑权限</span>
        </div>
        <div class="action-grid">
          <el-checkbox
            v-for="field in selectedMenu.fields"
            :key="field.code"
            :model-value="hasCode(field.code)"
            @update:model-value="
              toggleField(selectedMenu, field.code, $event)
            "
          >
            {{ field.label }}
          </el-checkbox>
        </div>
      </div>
    </section>
  </div>
</template>

<style scoped>
.permission-editor {
  display: grid;
  grid-template-columns: 25% 75%;
  box-sizing: border-box;
  width: 100%;
  height: 440px;
  overflow: hidden;
  background: #ffffff;
  border: 1px solid #e5e7eb;
  border-radius: 8px;
}

.nav-preview {
  position: relative;
  padding: 16px 10px 14px;
  overflow-y: auto;
  background: #182230;
  color: #e5e7eb;
  scrollbar-width: thin;
  scrollbar-color: #3b4f6c transparent;
}

.preview-heading {
  display: flex;
  flex-direction: column;
  gap: 4px;
  margin: 0 3px 12px;
  padding: 0 3px 12px;
  border-bottom: 1px solid rgba(148, 163, 184, 0.16);
}

.preview-eyebrow {
  color: #93a4b8 !important;
  font-size: 9px !important;
  font-weight: 500;
  letter-spacing: 0.08em;
}

.preview-heading strong {
  color: #ffffff;
  font-size: 14px;
  line-height: 1.25;
}

.preview-heading span,
.preview-group-title small,
.preview-menu .muted {
  color: #8b98aa;
  font-size: 10px;
  line-height: 1.3;
}

.preview-group {
  margin-bottom: 4px;
}

.preview-group-title {
  display: flex;
  align-items: center;
  gap: 7px;
  width: 100%;
  padding: 5px 5px;
  color: #c9d2df;
  font-size: 14px;
  line-height: 1.25;
  text-align: left;
  background: transparent;
  border: 0;
  border-radius: 5px;
  cursor: pointer;
  transition:
    color 0.16s ease,
    background 0.16s ease;
}

.preview-group-title small {
  margin-left: auto;
  color: #77859a;
  font-size: 10px;
}

.group-icon {
  display: inline-grid;
  flex: none;
  width: 18px;
  height: 18px;
  color: #95a3b6;
  background: transparent;
  place-items: center;
}

.group-label {
  flex: 1;
  min-width: 0;
}

.preview-group-title .group-arrow {
  margin-left: auto;
  color: #77859a;
  transition: transform 0.16s ease;
}

.preview-group-title .group-arrow.is-expanded {
  transform: rotate(180deg);
}

.preview-group-title:hover {
  color: #ffffff;
  background: rgba(255, 255, 255, 0.06);
}

.preview-group-title.is-expanded {
  color: #ffffff;
  background: rgba(255, 255, 255, 0.04);
}

.preview-submenu {
  position: relative;
  padding: 2px 0 2px 25px;
}

.preview-submenu::before {
  position: absolute;
  top: 4px;
  bottom: 4px;
  left: 16px;
  width: 1px;
  background: rgba(148, 163, 184, 0.14);
  content: "";
}

.preview-menu {
  display: flex;
  align-items: center;
  justify-content: space-between;
  width: 100%;
  min-height: 31px;
  margin: 1px 0;
  padding: 4px 7px;
  color: #c7d1df;
  font: inherit;
  font-size: 14px;
  line-height: 1.25;
  text-align: left;
  background: transparent;
  border: 0;
  border-radius: 5px;
  cursor: pointer;
  transition:
    color 0.16s ease,
    background 0.16s ease;
}

.preview-menu:hover {
  color: #ffffff;
  background: rgba(255, 255, 255, 0.06);
}

.preview-menu.is-selected {
  color: #ffffff;
  background: #285fbe;
}

.preview-menu.is-hidden {
  opacity: 0.42;
}

.permission-count {
  display: inline-flex;
  flex: none;
  min-width: 14px;
  height: 16px;
  padding: 0 2px;
  color: #aab8cb;
  font-size: 10px;
  line-height: 16px;
  background: transparent;
  place-items: center;
}

.preview-menu.is-selected .permission-count {
  color: #dbeafe;
}

.base-page-note {
  display: flex;
  flex-direction: column;
  gap: 2px;
  margin-top: 16px;
  padding: 12px 4px 3px;
  color: #78869a;
  font-size: 10px;
  line-height: 1.3;
  border-top: 1px solid rgba(148, 163, 184, 0.16);
}

.base-page-note strong {
  color: #d1d9e5;
  font-size: 11px;
}

.menu-permissions {
  height: 100%;
  padding: 0;
  overflow-y: auto;
  background: #ffffff;
  font-size: 14px;
  line-height: 1.35;
  scrollbar-width: thin;
  scrollbar-color: #cbd5e1 transparent;
}

.permission-heading {
  display: flex;
  align-items: flex-start;
  justify-content: space-between;
  gap: 12px;
  padding: 14px 16px 12px;
  background: #ffffff;
  border-bottom: 1px solid #eef1f5;
}

.permission-heading-main {
  min-width: 0;
}

.permission-path {
  color: #8b96a8;
  font-size: 10px;
  font-weight: 500;
}

.permission-title-row {
  display: flex;
  align-items: center;
  gap: 7px;
}

.permission-heading h4 {
  margin: 2px 0 0;
  color: #172033;
  font-size: 16px;
  line-height: 1.15;
}

.visibility-switch {
  display: flex;
  flex-direction: column;
  align-items: flex-end;
  gap: 2px;
  padding: 2px 0;
  background: transparent;
  border: 0;
}

.visibility-switch span {
  color: #64748b;
  font-size: 10px;
}

.visibility-switch small {
  color: #94a3b8;
  font-size: 9px;
}

.visibility-switch small.is-visible {
  color: #16865a;
}

.permission-section {
  margin: 0;
  padding: 11px 16px 12px;
  border-bottom: 1px solid #f0f2f5;
}

.permission-section:last-child {
  border-bottom: 0;
}

.section-title {
  display: flex;
  align-items: center;
  gap: 7px;
  margin-bottom: 6px;
}

.section-mark {
  width: 2px;
  height: 12px;
  background: #3b82f6;
}

.section-title strong {
  color: #243247;
  font-size: 13px;
}

.section-title span {
  color: #8c99aa;
  font-size: 10px;
}

.menu-permissions :deep(.el-checkbox__label) {
  font-size: 14px;
  line-height: 1.3;
}

.menu-permissions :deep(.el-checkbox) {
  min-height: 24px;
  margin-right: 0;
}

.action-grid {
  display: flex;
  flex-wrap: wrap;
  align-items: center;
  gap: 3px 22px;
}

@media (max-width: 760px) {
  .permission-editor {
    grid-template-columns: 1fr;
    height: 620px;
  }

  .nav-preview {
    max-height: 260px;
    overflow-y: auto;
  }

}
</style>
