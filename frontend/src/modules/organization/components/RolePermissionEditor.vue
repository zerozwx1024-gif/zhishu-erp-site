<script setup>
import {
  ArrowDown,
  ArrowRight,
  Document,
  OfficeBuilding,
  Search,
  Setting,
} from '@element-plus/icons-vue'
import { computed, ref, watch } from 'vue'

import {
  allPermissionCodes,
  flattenPermissionNodes,
  permissionCodesForMenu,
  permissionNodesForMenu,
  permissionNodeKey,
  summarizePermissionSelection,
} from '../rolePermissionModel'

const props = defineProps({
  groups: {
    type: Array,
    default: () => [],
  },
  modelValue: {
    type: Array,
    default: () => [],
  },
  grantableCodes: {
    type: Array,
    default: null,
  },
  loading: {
    type: Boolean,
    default: false,
  },
})

const emit = defineEmits(['update:modelValue'])
const selectedNodeKey = ref('')
const keyword = ref('')
const selectedOnly = ref(false)
const expandedGroupKeys = ref(new Set())
const expandedMenuKeys = ref(new Set())

const groupIcons = {
  organization: OfficeBuilding,
  online: Document,
  system: Setting,
}

const assignedCodes = computed(() => new Set(props.modelValue))
const permissionTargets = computed(() =>
  props.groups.flatMap((group) =>
    (group.menus || []).flatMap((menu) =>
      permissionNodesForMenu(menu),
    ),
  ),
)
const allNodes = computed(() => flattenPermissionNodes(props.groups))
const selectedNode = computed(
  () =>
    allNodes.value.find((node) => node.key === selectedNodeKey.value) ||
    allNodes.value[0] ||
    null,
)
const selectedMenu = computed(
  () =>
    selectedNode.value?.menu ||
    props.groups[0]?.menus?.[0] ||
    null,
)
const selectedPermission = computed(
  () =>
    selectedNode.value?.permission ||
    selectedMenu.value ||
    null,
)
const selectedMenuKey = computed(() => selectedNode.value?.menuKey || '')
const normalizedKeyword = computed(() =>
  keyword.value.trim().toLowerCase(),
)
function menuHasSelection(menu) {
  return permissionNodesForMenu(menu).some((permission) =>
    permissionCodesForMenu(permission).some((code) =>
      assignedCodes.value.has(code),
    ),
  )
}

function menuMatches(menu, group) {
  if (selectedOnly.value && !menuHasSelection(menu)) return false
  if (!normalizedKeyword.value) return true

  const searchText = [
    group.key,
    group.label,
    menu.key,
    menu.label,
    menu.visibility,
    menu.visibility_label,
    ...(menu.children || []).flatMap((child) => [
      child.key,
      child.label,
      child.visibility,
      child.visibility_label,
      ...(child.actions || []).flatMap((action) => [
        action.code,
        action.label,
      ]),
      ...(child.fields || []).flatMap((field) => [
        field.code,
        field.label,
      ]),
    ]),
    ...(menu.actions || []).flatMap((action) => [
      action.code,
      action.label,
    ]),
    ...(menu.fields || []).flatMap((field) => [
      field.code,
      field.label,
    ]),
  ]
    .filter(Boolean)
    .join(' ')
    .toLowerCase()

  return searchText.includes(normalizedKeyword.value)
}

const filteredGroups = computed(() =>
  props.groups
    .map((group) => ({
      ...group,
      menus: (group.menus || []).filter((menu) =>
        menuMatches(menu, group),
      ),
    }))
    .filter((group) => group.menus.length),
)

const navGroups = computed(() =>
  filteredGroups.value.map((group) => {
    const menus = group.menus.map((menu) => {
      const children = (menu.children || []).map((child) => {
        const selectedCodes = permissionCodesForMenu(
          child,
        ).filter((code) => assignedCodes.value.has(code))
        return {
          ...child,
          nodeKey: permissionNodeKey(menu.key, child.key),
          visible: assignedCodes.value.has(child.visibility),
          permissionCount: selectedCodes.filter(
            (code) => code !== child.visibility,
          ).length,
        }
      })
      const directSelectedCodes = permissionCodesForMenu(
        menu,
      ).filter((code) => assignedCodes.value.has(code))
      const visible = children.length
        ? children.some((child) => child.visible)
        : assignedCodes.value.has(menu.visibility)
      return {
        ...menu,
        visible,
        permissionCount: children.length
          ? children.reduce(
              (sum, child) =>
                sum + child.permissionCount,
              0,
            )
          : directSelectedCodes.filter(
              (code) => code !== menu.visibility,
            ).length,
        nodeKey: permissionNodeKey(menu.key),
        children,
      }
    })
    const groupSummary = permissionSummary.value.groups.find(
      (item) => item.key === group.key,
    )
    return {
      ...group,
      icon: groupIcons[group.key] || Setting,
      menus,
      selectedCount: groupSummary?.selectedCount || 0,
      availableCount: groupSummary?.availableCount || 0,
      visible: menus.some((menu) => menu.visible),
    }
  }),
)

const permissionSummary = computed(() =>
  summarizePermissionSelection(props.groups, props.modelValue),
)
const allCodes = computed(() => allPermissionCodes(props.groups))
const grantableSet = computed(
  () =>
    props.grantableCodes === null
      ? null
      : new Set(props.grantableCodes),
)
const grantableAvailableCodes = computed(() =>
  allCodes.value.filter((code) => isGrantable(code)),
)
const currentMenuCodes = computed(() =>
  selectedPermission.value
    ? permissionCodesForMenu(selectedPermission.value)
    : [],
)
const currentMenuSelectedCount = computed(
  () =>
    currentMenuCodes.value.filter((code) =>
      assignedCodes.value.has(code),
    ).length,
)
const currentMenuAllSelected = computed(
  () =>
    currentMenuCodes.value.length > 0 &&
    currentMenuCodes.value.every((code) =>
      assignedCodes.value.has(code),
    ),
)
const currentMenuIndeterminate = computed(
  () =>
    currentMenuSelectedCount.value > 0 &&
    !currentMenuAllSelected.value,
)
const hasAnyGrantableCode = computed(
  () => grantableAvailableCodes.value.length > 0,
)
const selectedCount = computed(() => assignedCodes.value.size)

watch(
  [() => props.modelValue, permissionTargets],
  ([codes, permissions]) => {
    const next = new Set(codes)
    for (const permission of permissions) {
      if (next.has(permission.visibility)) continue
      for (const action of permission.actions || []) {
        next.delete(action.code)
      }
      for (const field of permission.fields || []) {
        next.delete(field.code)
      }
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
  allNodes,
  (nodes) => {
    if (nodes.some((node) => node.key === selectedNodeKey.value)) return
    const firstNode = nodes[0]
    selectedNodeKey.value = firstNode?.key || ''
    expandedMenuKeys.value = new Set(
      props.groups.flatMap((group) =>
        group.menus
          .filter((menu) => menu.children?.length)
          .map((menu) => menu.key),
      ),
    )
    if (firstNode) {
      expandGroup(firstNode.groupKey)
      if (firstNode.childKey) expandMenu(firstNode.menuKey)
    }
  },
  { immediate: true },
)

watch(
  selectedNode,
  (node) => {
    if (!node) return
    expandGroup(node.groupKey)
    if (node.childKey) expandMenu(node.menuKey)
  },
  { immediate: true },
)

watch(
  [normalizedKeyword, selectedOnly, filteredGroups],
  ([query, onlySelected]) => {
    if (!query && !onlySelected) return
    const groupKeys = new Set(
      navGroups.value.map((group) => group.key),
    )
    expandedGroupKeys.value = groupKeys
    const menuKeys = new Set(
      navGroups.value.flatMap((group) =>
        group.menus
          .filter((menu) => menu.children.length)
          .map((menu) => menu.key),
      ),
    )
    expandedMenuKeys.value = menuKeys
  },
)

function hasCode(code) {
  return assignedCodes.value.has(code)
}

function isGrantable(code) {
  if (props.grantableCodes === null) return true
  return grantableSet.value?.has(code) || false
}

function isCodeDisabled(code) {
  return !isGrantable(code) && !hasCode(code)
}

function updateCodes(nextCodes) {
  emit(
    'update:modelValue',
    Array.from(new Set(nextCodes)).sort(),
  )
}

function toggleVisibility(menu, visible) {
  const next = new Set(assignedCodes.value)
  if (visible) {
    next.add(menu.visibility)
  } else {
    for (const code of permissionCodesForMenu(menu)) {
      next.delete(code)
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

function toggleCurrentMenu(checked) {
  const next = new Set(assignedCodes.value)
  for (const code of currentMenuCodes.value) {
    if (checked) {
      if (isGrantable(code)) next.add(code)
    } else {
      next.delete(code)
    }
  }
  updateCodes(next)
}

function selectAllGrantable() {
  const next = new Set(assignedCodes.value)
  for (const code of grantableAvailableCodes.value) next.add(code)
  updateCodes(next)
}

function clearAll() {
  updateCodes([])
}

function replaceSet(target, nextValues) {
  target.value = new Set(nextValues)
}

function expandGroup(groupKey) {
  if (expandedGroupKeys.value.has(groupKey)) return
  replaceSet(expandedGroupKeys, [
    ...expandedGroupKeys.value,
    groupKey,
  ])
}

function expandMenu(menuKey) {
  if (expandedMenuKeys.value.has(menuKey)) return
  replaceSet(expandedMenuKeys, [
    ...expandedMenuKeys.value,
    menuKey,
  ])
}

function toggleGroup(groupKey) {
  const next = new Set(expandedGroupKeys.value)
  if (next.has(groupKey)) next.delete(groupKey)
  else next.add(groupKey)
  expandedGroupKeys.value = next
}

function toggleMenuChildren(menu) {
  const next = new Set(expandedMenuKeys.value)
  const willExpand = !next.has(menu.key)
  if (willExpand) next.add(menu.key)
  else next.delete(menu.key)
  expandedMenuKeys.value = next

  if (willExpand && selectedMenuKey.value !== menu.key) {
    selectChild(menu, menu.children[0])
  }
}

function activateMenu(menu) {
  if (menu.children.length) {
    toggleMenuChildren(menu)
    return
  }
  selectMenu(menu)
}

function expandVisibleTree() {
  expandedGroupKeys.value = new Set(
    navGroups.value.map((group) => group.key),
  )
  expandedMenuKeys.value = new Set(
    navGroups.value.flatMap((group) =>
      group.menus
        .filter((menu) => menu.children.length)
        .map((menu) => menu.key),
    ),
  )
}

function collapseTree() {
  expandedGroupKeys.value = new Set()
  expandedMenuKeys.value = new Set()
}

function selectMenu(menu) {
  selectedNodeKey.value = permissionNodeKey(menu.key)
  expandGroup(menu.groupKey)
}

function selectChild(menu, child) {
  selectedNodeKey.value = permissionNodeKey(menu.key, child.key)
  expandGroup(menu.groupKey)
  expandMenu(menu.key)
}
</script>

<template>
  <div
    v-loading="loading"
    class="permission-editor"
    aria-label="角色功能权限配置"
  >
    <div class="permission-toolbar">
      <div class="permission-toolbar-main">
        <el-input
          v-model="keyword"
          class="permission-search"
          placeholder="搜索页面、操作或权限码"
          clearable
        >
          <template #prefix>
            <el-icon><Search /></el-icon>
          </template>
        </el-input>
        <el-checkbox v-model="selectedOnly" class="selected-only">
          仅看已选
        </el-checkbox>
        <div class="tree-actions">
          <el-button link type="primary" @click="expandVisibleTree">
            展开全部
          </el-button>
          <el-button link @click="collapseTree">
            收起全部
          </el-button>
        </div>
      </div>
      <div class="permission-toolbar-actions">
        <span
          v-if="grantableCodes !== null"
          class="grant-scope-note"
          title="未授予的权限会显示为不可选"
        >
          可授予范围受限
        </span>
        <el-button
          plain
          :disabled="loading || selectedCount === 0"
          @click="clearAll"
        >
          清空已选
        </el-button>
        <el-button
          type="primary"
          plain
          :disabled="loading || !hasAnyGrantableCode"
          @click="selectAllGrantable"
        >
          全选可授予
        </el-button>
      </div>
    </div>

    <div class="permission-overview">
      <div class="overview-item is-total">
        <strong>{{ permissionSummary.selectedTotal }}</strong>
        <span>/ {{ permissionSummary.availableTotal }} 项权限</span>
      </div>
      <div class="overview-item">
        <strong>{{ permissionSummary.selectedPages }}</strong>
        <span>/ {{ permissionSummary.availablePages }} 个页面</span>
      </div>
      <div class="overview-item">
        <strong>{{ permissionSummary.selectedActions }}</strong>
        <span>/ {{ permissionSummary.availableActions }} 项操作</span>
      </div>
      <div class="overview-item">
        <strong>{{ permissionSummary.selectedFields }}</strong>
        <span>/ {{ permissionSummary.availableFields }} 个敏感字段</span>
      </div>
    </div>

    <div class="permission-workspace">
      <aside
        class="nav-preview"
        aria-label="角色权限导航结构"
      >
        <header class="preview-heading">
          <div class="preview-heading-copy">
            <strong>权限导航</strong>
            <span>与左侧导航保持相同的三级结构</span>
          </div>
        </header>
        <div class="level-legend" aria-label="权限导航层级说明">
          <span><b>1</b> 一级类目</span>
          <span><b>2</b> 二级页面/分类</span>
          <span><b>3</b> 三级工作表</span>
        </div>

        <template v-if="!navGroups.length">
          <div class="tree-empty">
            <el-icon><Document /></el-icon>
            <strong>没有匹配的权限</strong>
            <span>清除搜索条件或关闭“仅看已选”后再试。</span>
          </div>
        </template>

        <template v-else>
          <section
            v-for="group in navGroups"
            :key="group.key"
            class="preview-group"
          >
            <button
              type="button"
              class="preview-group-title"
              :class="{
                'is-expanded': expandedGroupKeys.has(group.key),
                'is-hidden': !group.visible,
              }"
              :aria-expanded="expandedGroupKeys.has(group.key)"
              @click="toggleGroup(group.key)"
            >
              <span class="group-icon">
                <el-icon><component :is="group.icon" /></el-icon>
              </span>
              <span class="group-label">{{ group.label }}</span>
              <small>
                {{ group.selectedCount }}/{{ group.availableCount }}
              </small>
              <el-icon
                class="group-arrow"
                :class="{
                  'is-expanded': expandedGroupKeys.has(group.key),
                }"
              >
                <ArrowDown />
              </el-icon>
            </button>

            <div
              v-show="expandedGroupKeys.has(group.key)"
              class="preview-submenu"
            >
              <div
                v-for="menu in group.menus"
                :key="menu.key"
                class="preview-menu-block"
                :class="{ 'is-hidden': !menu.visible }"
              >
                <div
                  class="preview-menu-row"
                  :class="{
                    'is-current': selectedMenuKey === menu.key,
                    'is-selected': selectedNodeKey === menu.nodeKey,
                    'is-category': menu.children.length,
                    'is-page': !menu.children.length,
                  }"
                >
                  <button
                    type="button"
                    class="preview-menu-main"
                    @click="activateMenu(menu)"
                  >
                    <span class="preview-menu-marker"></span>
                    <span class="preview-menu-label">
                      {{ menu.label }}
                    </span>
                    <span
                      v-if="menu.children.length"
                      class="menu-kind"
                    >
                      分类
                    </span>
                    <span
                      v-if="menu.permissionCount"
                      class="permission-count"
                    >
                      {{ menu.permissionCount }}
                    </span>
                    <span
                      v-else-if="!menu.visible"
                      class="menu-state"
                    >
                      隐藏
                    </span>
                    <span v-else class="menu-state">仅查看</span>
                  </button>
                  <button
                    v-if="menu.children.length"
                    type="button"
                    class="preview-menu-toggle"
                    :class="{
                      'is-expanded': expandedMenuKeys.has(menu.key),
                    }"
                    :aria-label="`展开或收起${menu.label}子类目`"
                    @click="toggleMenuChildren(menu)"
                  >
                    <el-icon><ArrowDown /></el-icon>
                  </button>
                </div>

                <div
                  v-if="menu.children.length"
                  v-show="expandedMenuKeys.has(menu.key)"
                  class="preview-children"
                >
                  <button
                    v-for="child in menu.children"
                    :key="child.nodeKey"
                    type="button"
                    class="preview-child"
                    :class="{
                      'is-selected':
                        selectedNodeKey === child.nodeKey,
                    }"
                    @click="selectChild(menu, child)"
                  >
                    <span class="preview-child-dot"></span>
                    <span class="preview-child-label">
                      {{ child.label }}
                    </span>
                    <span
                      v-if="child.permissionCount"
                      class="permission-count"
                    >
                      {{ child.permissionCount }}
                    </span>
                    <span class="preview-child-state">三级</span>
                  </button>
                </div>
              </div>
            </div>
          </section>
        </template>

        <div class="base-page-note">
          <span>基础页面</span>
          <strong>环境概览对所有已登录账号显示</strong>
        </div>
      </aside>

      <section v-if="selectedMenu" class="menu-permissions">
        <header class="permission-heading">
          <div class="permission-heading-main">
            <nav class="permission-path" aria-label="当前权限路径">
              <span>{{ selectedNode?.groupLabel }}</span>
              <el-icon><ArrowRight /></el-icon>
              <span>{{ selectedNode?.menuLabel }}</span>
              <template v-if="selectedNode?.childLabel">
                <el-icon><ArrowRight /></el-icon>
                <span class="is-current">
                  {{ selectedNode.childLabel }}
                </span>
              </template>
            </nav>
            <div class="permission-title-row">
              <h4>
                {{ selectedNode?.childLabel || selectedMenu.label }}
              </h4>
              <span
                v-if="selectedNode?.childLabel"
                class="inheritance-badge"
              >
                三级页面 · 沿用分类权限
              </span>
            </div>
            <p
              v-if="selectedNode?.childLabel"
              class="permission-description"
            >
              正在配置「{{ selectedNode.childLabel }}」，该三级页面沿用二级分类“{{
                selectedMenu.label
              }}”的访问与操作权限。
            </p>
          </div>
          <div class="visibility-switch">
            <span>在左侧导航显示</span>
            <el-switch
              :model-value="hasCode(selectedPermission.visibility)"
              :disabled="
                loading ||
                  isCodeDisabled(selectedPermission.visibility)
              "
              @update:model-value="
                toggleVisibility(selectedPermission, $event)
              "
            />
            <small
              :class="{
                'is-visible': hasCode(
                  selectedPermission.visibility,
                ),
              }"
            >
              {{
                hasCode(selectedPermission.visibility)
                  ? "显示中"
                  : "已隐藏"
              }}
            </small>
          </div>
        </header>

        <div class="page-selection-bar">
          <el-checkbox
            :model-value="currentMenuAllSelected"
            :indeterminate="currentMenuIndeterminate"
            :disabled="loading || !currentMenuCodes.length"
            @update:model-value="toggleCurrentMenu"
          >
            全选当前页面权限
          </el-checkbox>
          <span>
            已选 {{ currentMenuSelectedCount }} /
            {{ currentMenuCodes.length }}
          </span>
        </div>

        <div class="permission-section">
          <div class="section-title">
            <span class="section-mark"></span>
            <strong>页面访问</strong>
            <span>{{ selectedPermission.visibility_label }}</span>
          </div>
          <el-checkbox
            :model-value="hasCode(selectedPermission.visibility)"
            :disabled="
              loading ||
                isCodeDisabled(selectedPermission.visibility)
            "
            @update:model-value="
              toggleVisibility(selectedPermission, $event)
            "
          >
            <span class="option-copy">
              <span>查看并进入该页面</span>
              <code>{{ selectedPermission.visibility }}</code>
            </span>
          </el-checkbox>
        </div>

        <div class="permission-section">
          <div class="section-title">
            <span class="section-mark"></span>
            <strong>页面操作</strong>
            <span>选择操作时会自动包含页面访问权限</span>
          </div>
          <div
            v-if="selectedPermission.actions?.length"
            class="action-grid"
          >
            <el-checkbox
              v-for="action in selectedPermission.actions"
              :key="action.code"
              :model-value="hasCode(action.code)"
              :disabled="loading || isCodeDisabled(action.code)"
              @update:model-value="
                toggleAction(
                  selectedPermission,
                  action.code,
                  $event,
                )
              "
            >
              <span class="option-copy">
                <span>{{ action.label }}</span>
                <code>{{ action.code }}</code>
              </span>
            </el-checkbox>
          </div>
          <div v-else class="section-empty">
            该页面没有独立操作权限，页面访问即为完整权限。
          </div>
        </div>

        <div
          v-if="selectedPermission.fields?.length"
          class="permission-section"
        >
          <div class="section-title">
            <span class="section-mark"></span>
            <strong>特殊列与敏感数据</strong>
            <span>只控制查看，不会自动授予编辑权限</span>
          </div>
          <div class="action-grid">
            <el-checkbox
              v-for="field in selectedPermission.fields"
              :key="field.code"
              :model-value="hasCode(field.code)"
              :disabled="loading || isCodeDisabled(field.code)"
              @update:model-value="
                toggleField(
                  selectedPermission,
                  field.code,
                  $event,
                )
              "
            >
              <span class="option-copy">
                <span>{{ field.label }}</span>
                <code>{{ field.code }}</code>
              </span>
            </el-checkbox>
          </div>
        </div>
      </section>

      <section v-else class="menu-permissions menu-permissions-empty">
        <el-icon><Document /></el-icon>
        <strong>暂无可配置权限</strong>
        <span>权限配置尚未加载或当前筛选没有匹配结果。</span>
      </section>
    </div>
  </div>
</template>

<style scoped>
.permission-editor {
  display: flex;
  box-sizing: border-box;
  width: 100%;
  min-height: 560px;
  flex-direction: column;
  overflow: hidden;
  background: var(--erp-color-surface);
  border: var(--erp-border-width) solid var(--erp-color-border);
  border-radius: var(--erp-radius-md);
  box-shadow: var(--erp-shadow-sm);
}

.permission-toolbar {
  display: flex;
  flex: 0 0 auto;
  flex-wrap: wrap;
  align-items: center;
  justify-content: space-between;
  gap: var(--erp-space-2);
  padding: var(--erp-space-3);
  background: var(--erp-color-surface);
  border-bottom: var(--erp-border-width) solid var(--erp-color-border-soft);
}

.permission-toolbar-main,
.permission-toolbar-actions,
.tree-actions {
  display: flex;
  flex-wrap: wrap;
  align-items: center;
  gap: var(--erp-space-2);
}

.permission-toolbar-main {
  min-width: 0;
  flex: 1;
}

.permission-search {
  width: min(300px, 100%);
}

.selected-only {
  margin-right: 0;
}

.tree-actions {
  gap: var(--erp-space-1);
}

.permission-toolbar-actions {
  flex: 0 0 auto;
}

.grant-scope-note {
  color: var(--erp-color-text-muted);
  font-size: 10px;
  white-space: nowrap;
}

.permission-overview {
  display: grid;
  grid-template-columns: repeat(4, minmax(0, 1fr));
  flex: 0 0 auto;
  gap: 1px;
  padding: 1px;
  background: var(--erp-color-border-soft);
}

.overview-item {
  display: flex;
  min-width: 0;
  align-items: baseline;
  gap: 5px;
  padding: 9px var(--erp-space-3);
  background: var(--erp-color-surface-subtle);
}

.overview-item strong {
  color: var(--erp-color-text);
  font-size: var(--erp-font-size-lg);
  font-weight: var(--erp-font-weight-semibold);
  line-height: 1;
}

.overview-item span {
  overflow: hidden;
  color: var(--erp-color-text-secondary);
  font-size: var(--erp-font-size-xs);
  text-overflow: ellipsis;
  white-space: nowrap;
}

.overview-item.is-total strong {
  color: var(--erp-color-primary);
}

.permission-workspace {
  display: grid;
  grid-template-columns: 286px minmax(0, 1fr);
  min-height: 0;
  flex: 1;
  overflow: hidden;
}

.nav-preview {
  min-width: 0;
  padding: var(--erp-space-3);
  overflow-y: auto;
  background: var(--erp-color-surface-subtle);
  color: var(--erp-color-text);
  border-right: var(--erp-border-width) solid var(--erp-color-border);
  scrollbar-width: thin;
  scrollbar-color: var(--erp-color-border) transparent;
}

.preview-heading {
  display: flex;
  align-items: center;
  justify-content: space-between;
  padding: 0 2px var(--erp-space-3);
  border-bottom: var(--erp-border-width) solid var(--erp-color-border-soft);
}

.preview-heading-copy {
  display: flex;
  min-width: 0;
  flex-direction: column;
  gap: 2px;
}

.preview-heading-copy strong {
  color: var(--erp-color-text);
  font-size: var(--erp-font-size-sm);
  font-weight: var(--erp-font-weight-semibold);
  line-height: var(--erp-line-height-compact);
}

.preview-heading-copy span {
  color: var(--erp-color-text-muted);
  font-size: 11px;
  line-height: 1.4;
}

.level-legend {
  display: flex;
  flex-wrap: wrap;
  gap: 4px 9px;
  margin: var(--erp-space-2) 0 3px;
  padding: 7px var(--erp-space-2);
  color: var(--erp-color-text-muted);
  font-size: 9px;
  line-height: 1.35;
  background: var(--erp-color-surface);
  border: var(--erp-border-width) solid var(--erp-color-border-soft);
  border-radius: var(--erp-radius-sm);
}

.level-legend span {
  white-space: nowrap;
}

.level-legend b {
  color: var(--erp-color-primary);
  font-weight: var(--erp-font-weight-semibold);
}

.tree-empty {
  display: flex;
  align-items: center;
  flex-direction: column;
  gap: var(--erp-space-2);
  padding: 54px var(--erp-space-4);
  color: var(--erp-color-text-muted);
  text-align: center;
}

.tree-empty .el-icon {
  font-size: 26px;
}

.tree-empty strong {
  color: var(--erp-color-text-secondary);
  font-size: var(--erp-font-size-sm);
}

.tree-empty span {
  font-size: var(--erp-font-size-xs);
  line-height: 1.55;
}

.preview-group {
  margin-top: var(--erp-space-1);
}

.preview-group-title {
  display: flex;
  align-items: center;
  gap: var(--erp-space-2);
  width: 100%;
  min-height: 34px;
  padding: 5px var(--erp-space-2);
  color: var(--erp-color-text);
  font: inherit;
  font-size: var(--erp-font-size-sm);
  font-weight: var(--erp-font-weight-semibold);
  line-height: var(--erp-line-height-compact);
  text-align: left;
  background: transparent;
  border: 0;
  border-radius: var(--erp-radius-sm);
  cursor: pointer;
  transition:
    color 0.16s ease,
    background 0.16s ease;
}

.preview-group-title:hover,
.preview-group-title.is-expanded {
  background: var(--erp-color-surface);
}

.preview-group-title.is-hidden {
  opacity: 0.62;
}

.preview-group-title small {
  color: var(--erp-color-text-muted);
  font-size: 11px;
  font-weight: var(--erp-font-weight-regular);
}

.group-icon {
  display: inline-grid;
  width: 20px;
  height: 20px;
  flex: 0 0 20px;
  color: var(--erp-color-text-secondary);
  place-items: center;
}

.group-label {
  min-width: 0;
  flex: 1;
  overflow: hidden;
  text-overflow: ellipsis;
  white-space: nowrap;
}

.preview-group-title .group-arrow {
  color: var(--erp-color-text-muted);
  font-size: 12px;
  transition: transform 0.16s ease;
}

.preview-group-title .group-arrow.is-expanded {
  transform: rotate(180deg);
}

.preview-submenu {
  position: relative;
  margin: 1px 0 var(--erp-space-1) 9px;
  padding: 2px 0 2px var(--erp-space-3);
}

.preview-submenu::before {
  position: absolute;
  top: 6px;
  bottom: 6px;
  left: 0;
  width: var(--erp-border-width);
  background: var(--erp-color-border);
  content: "";
}

.preview-menu-block {
  margin: 1px 0;
}

.preview-menu-block.is-hidden {
  opacity: 0.5;
}

.preview-menu-row {
  display: flex;
  align-items: center;
  width: 100%;
  min-height: 32px;
  color: var(--erp-color-text-secondary);
  border-radius: var(--erp-radius-sm);
  transition:
    color 0.16s ease,
    background 0.16s ease;
}

.preview-menu-row:hover {
  color: var(--erp-color-text);
  background: var(--erp-color-surface);
}

.preview-menu-row.is-current {
  color: var(--erp-color-text);
  background: var(--erp-color-surface);
}

.preview-menu-row.is-page.is-current {
  color: var(--erp-color-primary);
  background: var(--erp-color-primary-soft);
}

.preview-menu-row.is-category.is-current {
  box-shadow: inset 0 0 0 1px
    color-mix(
      in srgb,
      var(--erp-color-primary) 14%,
      transparent
    );
}

.preview-menu-row.is-selected {
  box-shadow: inset 0 0 0 1px
    color-mix(
      in srgb,
      var(--erp-color-primary) 24%,
      transparent
    );
}

.preview-menu-main {
  display: flex;
  min-width: 0;
  flex: 1;
  align-items: center;
  gap: 7px;
  min-height: 32px;
  padding: 4px var(--erp-space-2);
  color: inherit;
  font: inherit;
  font-size: var(--erp-font-size-sm);
  line-height: var(--erp-line-height-compact);
  text-align: left;
  background: transparent;
  border: 0;
  cursor: pointer;
}

.preview-menu-marker {
  width: 5px;
  height: 5px;
  flex: 0 0 5px;
  background: var(--erp-color-border);
  border-radius: 50%;
}

.preview-menu-row.is-category .preview-menu-marker {
  width: 7px;
  height: 7px;
  flex-basis: 7px;
  background: var(--erp-color-text-muted);
  border-radius: 2px;
}

.preview-menu-row.is-category.is-current .preview-menu-marker {
  background: var(--erp-color-primary);
}

.preview-menu-row.is-current .preview-menu-marker {
  background: var(--erp-color-primary);
}

.preview-menu-label {
  min-width: 0;
  flex: 1;
  overflow: hidden;
  text-overflow: ellipsis;
  white-space: nowrap;
}

.menu-kind {
  display: inline-flex;
  height: 16px;
  flex: none;
  align-items: center;
  padding: 0 5px;
  color: var(--erp-color-text-muted);
  font-size: 9px;
  line-height: 16px;
  background: var(--erp-color-surface-subtle);
  border-radius: 4px;
}

.preview-menu-toggle {
  display: inline-grid;
  width: 28px;
  height: 28px;
  flex: 0 0 28px;
  padding: 0;
  color: var(--erp-color-text-muted);
  background: transparent;
  border: 0;
  border-radius: var(--erp-radius-sm);
  cursor: pointer;
  place-items: center;
}

.preview-menu-toggle:hover {
  color: var(--erp-color-text);
  background: var(--erp-color-surface);
}

.preview-menu-toggle .el-icon {
  font-size: 12px;
  transition: transform 0.16s ease;
}

.preview-menu-toggle.is-expanded .el-icon {
  transform: rotate(180deg);
}

.permission-count {
  display: inline-flex;
  min-width: 18px;
  height: 18px;
  flex: none;
  align-items: center;
  justify-content: center;
  padding: 0 5px;
  color: var(--erp-color-text-secondary);
  font-size: 11px;
  line-height: 18px;
  background: var(--erp-color-surface);
  border-radius: 999px;
}

.preview-menu-row.is-current .permission-count {
  color: var(--erp-color-primary);
}

.menu-state {
  flex: none;
  color: var(--erp-color-text-muted);
  font-size: 11px;
}

.preview-children {
  margin: 2px 6px 3px 18px;
  padding: 2px 0 2px 10px;
  border-left: var(--erp-border-width) solid var(--erp-color-border);
}

.preview-child {
  display: flex;
  width: 100%;
  min-height: 29px;
  align-items: center;
  gap: 7px;
  padding: 4px var(--erp-space-2);
  color: var(--erp-color-text-secondary);
  font: inherit;
  font-size: 11px;
  line-height: var(--erp-line-height-compact);
  text-align: left;
  background: transparent;
  border: 0;
  border-radius: var(--erp-radius-sm);
  cursor: pointer;
}

.preview-child:hover {
  color: var(--erp-color-text);
  background: var(--erp-color-surface);
}

.preview-child.is-selected {
  color: var(--erp-color-primary);
  background: var(--erp-color-primary-soft);
  font-weight: var(--erp-font-weight-medium);
}

.preview-child-dot {
  width: 4px;
  height: 4px;
  flex: 0 0 4px;
  background: var(--erp-color-border);
  border-radius: 50%;
}

.preview-child.is-selected .preview-child-dot {
  background: var(--erp-color-primary);
}

.preview-child-label {
  min-width: 0;
  flex: 1;
  overflow: hidden;
  text-overflow: ellipsis;
  white-space: nowrap;
}

.preview-child-state {
  color: var(--erp-color-text-muted);
  font-size: 10px;
}

.preview-child.is-selected .preview-child-state {
  color: var(--erp-color-primary);
}

.base-page-note {
  display: flex;
  flex-direction: column;
  gap: 2px;
  margin-top: var(--erp-space-3);
  padding: var(--erp-space-3) 2px 2px;
  color: var(--erp-color-text-muted);
  font-size: 11px;
  line-height: 1.4;
  border-top: var(--erp-border-width) solid var(--erp-color-border-soft);
}

.base-page-note strong {
  color: var(--erp-color-text-secondary);
  font-size: 11px;
  font-weight: var(--erp-font-weight-medium);
}

.menu-permissions {
  min-width: 0;
  height: 100%;
  overflow-y: auto;
  background: var(--erp-color-surface);
  font-size: var(--erp-font-size-base);
  line-height: var(--erp-line-height-base);
  scrollbar-width: thin;
  scrollbar-color: var(--erp-color-border) transparent;
}

.permission-heading {
  display: flex;
  align-items: flex-start;
  justify-content: space-between;
  gap: var(--erp-space-4);
  padding: var(--erp-space-4);
  background: var(--erp-color-surface);
  border-bottom: var(--erp-border-width) solid var(--erp-color-border-soft);
}

.permission-heading-main {
  min-width: 0;
  flex: 1;
}

.permission-path {
  display: flex;
  flex-wrap: wrap;
  align-items: center;
  gap: 4px;
  color: var(--erp-color-text-muted);
  font-size: 11px;
  font-weight: var(--erp-font-weight-medium);
  line-height: 1.45;
}

.permission-path .el-icon {
  font-size: 10px;
}

.permission-path .is-current {
  color: var(--erp-color-primary);
}

.permission-title-row {
  display: flex;
  flex-wrap: wrap;
  align-items: center;
  gap: var(--erp-space-2);
  margin-top: 3px;
}

.permission-heading h4 {
  margin: 0;
  color: var(--erp-color-text);
  font-size: var(--erp-font-size-lg);
  font-weight: var(--erp-font-weight-semibold);
  line-height: var(--erp-line-height-compact);
}

.inheritance-badge {
  display: inline-flex;
  height: 20px;
  align-items: center;
  padding: 0 7px;
  color: var(--erp-color-primary);
  font-size: 10px;
  font-weight: var(--erp-font-weight-medium);
  line-height: 20px;
  background: var(--erp-color-primary-soft);
  border-radius: 999px;
}

.permission-description {
  margin: var(--erp-space-2) 0 0;
  color: var(--erp-color-text-secondary);
  font-size: 11px;
  line-height: 1.55;
}

.visibility-switch {
  display: flex;
  flex: 0 0 auto;
  flex-direction: column;
  align-items: flex-end;
  gap: 2px;
  padding-top: 2px;
}

.visibility-switch span {
  color: var(--erp-color-text-secondary);
  font-size: 11px;
}

.visibility-switch small {
  color: var(--erp-color-text-muted);
  font-size: 10px;
  line-height: 1.3;
}

.visibility-switch small.is-visible {
  color: var(--erp-color-success);
}

.page-selection-bar {
  display: flex;
  align-items: center;
  justify-content: space-between;
  gap: var(--erp-space-3);
  padding: 9px var(--erp-space-4);
  background: var(--erp-color-surface-subtle);
  border-bottom: var(--erp-border-width) solid var(--erp-color-border-soft);
}

.page-selection-bar span {
  color: var(--erp-color-text-muted);
  font-size: 11px;
}

.permission-section {
  padding: var(--erp-space-4);
  border-bottom: var(--erp-border-width) solid var(--erp-color-border-soft);
}

.permission-section:last-child {
  border-bottom: 0;
}

.section-title {
  display: flex;
  flex-wrap: wrap;
  align-items: center;
  gap: 7px;
  margin-bottom: var(--erp-space-2);
}

.section-mark {
  width: 3px;
  height: 14px;
  flex: 0 0 3px;
  background: var(--erp-color-primary);
  border-radius: 999px;
}

.section-title strong {
  color: var(--erp-color-text);
  font-size: var(--erp-font-size-sm);
  font-weight: var(--erp-font-weight-semibold);
}

.section-title span {
  color: var(--erp-color-text-muted);
  font-size: 11px;
}

.menu-permissions :deep(.el-checkbox__label) {
  line-height: 1.35;
}

.menu-permissions :deep(.el-checkbox) {
  min-height: 34px;
  margin-right: 0;
}

.action-grid {
  display: grid;
  grid-template-columns: repeat(2, minmax(0, 1fr));
  gap: 2px var(--erp-space-3);
}

.option-copy {
  display: inline-flex;
  min-width: 0;
  flex-direction: column;
  gap: 1px;
  vertical-align: middle;
}

.option-copy > span {
  color: var(--erp-color-text);
  font-size: var(--erp-font-size-sm);
}

.option-copy code {
  color: var(--erp-color-text-muted);
  font-family: Consolas, "Courier New", monospace;
  font-size: 10px;
  line-height: 1.3;
}

.section-empty {
  padding: 10px var(--erp-space-3);
  color: var(--erp-color-text-secondary);
  font-size: var(--erp-font-size-xs);
  line-height: 1.5;
  background: var(--erp-color-surface-subtle);
  border-radius: var(--erp-radius-sm);
}

.menu-permissions-empty {
  display: flex;
  align-items: center;
  justify-content: center;
  flex-direction: column;
  gap: var(--erp-space-2);
  padding: var(--erp-space-8);
  color: var(--erp-color-text-muted);
  text-align: center;
}

.menu-permissions-empty .el-icon {
  font-size: 28px;
}

.menu-permissions-empty strong {
  color: var(--erp-color-text-secondary);
}

.menu-permissions-empty span {
  font-size: var(--erp-font-size-xs);
}

@media (max-width: 1000px) {
  .permission-workspace {
    grid-template-columns: 246px minmax(0, 1fr);
  }

  .action-grid {
    grid-template-columns: 1fr;
  }
}

@media (max-width: 760px) {
  .permission-editor {
    min-height: 760px;
  }

  .permission-overview {
    grid-template-columns: repeat(2, minmax(0, 1fr));
  }

  .permission-workspace {
    grid-template-columns: 1fr;
    overflow-y: auto;
  }

  .nav-preview {
    max-height: 300px;
    border-right: 0;
    border-bottom: var(--erp-border-width) solid var(--erp-color-border);
  }

  .menu-permissions {
    overflow: visible;
  }

  .permission-heading {
    flex-direction: column;
  }

  .visibility-switch {
    width: 100%;
    flex-direction: row;
    align-items: center;
    justify-content: space-between;
  }

  .page-selection-bar {
    align-items: flex-start;
    flex-direction: column;
  }
}
</style>
