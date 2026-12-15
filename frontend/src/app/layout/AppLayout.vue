<script setup>
import {
  Avatar,
  Close,
  DataAnalysis,
  Document,
  Grid,
  Key,
  Menu,
  OfficeBuilding,
  Setting,
  Tickets,
  User,
} from "@element-plus/icons-vue";
import { computed, onMounted, reactive, ref, watch } from "vue";
import { useRoute, useRouter } from "vue-router";

import companyLogoUrl from "@/assets/company-logo-transparent.png";
import { useAuthStore } from "@/modules/auth/auth.store";
import { onlineTables } from "@/modules/online/online.config";
import {
  ONLINE_SECTIONS,
  onlineSectionForSheet,
} from "@/modules/online/online.sections";
import TableTextPopover from "@/shared/components/TableTextPopover.vue";
import AppTabBar from "./AppTabBar.vue";

const route = useRoute();
const router = useRouter();
const auth = useAuthStore();
const activeDrawer = ref("");
const lastOnlineRouteBySection = reactive({});

const activeMenuIndex = computed(() => {
  if (
    !route.path.startsWith("/online/") ||
    !route.meta.onlineTableKey ||
    !route.meta.onlineSheetKey
  ) {
    return route.path;
  }
  return `/online/${route.meta.onlineTableKey}/${route.meta.onlineSheetKey}`;
});
const routeRailKey = computed(() => {
  if (route.path.startsWith("/organization")) return "organization";
  if (route.path.startsWith("/online")) return "online";
  if (route.path.startsWith("/system")) return "system";
  if (route.path === "/dashboard") return "system";
  return "";
});
const activeRailKey = computed(
  () => activeDrawer.value || routeRailKey.value,
);
const hasOrganizationMenu = computed(() =>
  auth.canAccessOrganizationManagement &&
  [
    "organization.view",
    "department.view",
    "account.view",
    "user.view",
    "role.view",
  ].some((permission) => auth.hasPermission(permission)),
);
const organizationItems = computed(() =>
  [
    {
      path: "/organization/structure",
      label: "组织架构",
      icon: Grid,
      permission: "organization.view",
    },
    {
      path: "/organization/departments",
      label: "部门管理",
      icon: Menu,
      permission: "department.view",
    },
    {
      path: "/organization/accounts",
      label: "账号管理",
      icon: Key,
      permission: "account.view",
    },
    {
      path: "/organization/users",
      label: "用户管理",
      icon: User,
      permission: "user.view",
    },
    {
      path: "/organization/roles",
      label: "角色管理",
      icon: Avatar,
      permission: "role.view",
    },
  ].filter((item) => auth.hasPermission(item.permission)),
);
const visibleOnlineTables = computed(() =>
  onlineTables
    .map((table) => {
      const sheets = table.sheets.filter(
        (sheet) =>
          sheet.placement !== "dialog" &&
          (!sheet.permission ||
            auth.hasPermission(sheet.permission)),
      );
      const sections = ONLINE_SECTIONS.map((section) => ({
        ...section,
        sheets: section.sheets
          .map((sheetKey) =>
            sheets.find((sheet) => sheet.key === sheetKey),
          )
          .filter(Boolean),
      })).filter((section) => section.sheets.length > 0);
      return {
        ...table,
        sheets,
        sections,
      };
    })
    .filter((table) =>
      table.sections.length > 0,
    ),
);
const hasOnlineMenu = computed(
  () => visibleOnlineTables.value.length > 0,
);
const systemItems = computed(() =>
  [
    {
      path: "/dashboard",
      label: "环境概览",
      icon: DataAnalysis,
      permission: null,
    },
    {
      path: "/system/ai-prompt",
      label: "Prompt 配置",
      icon: Setting,
      permission: "prompt.manage",
    },
    {
      path: "/system/audit",
      label: "审计日志",
      icon: Setting,
      permission: "audit.view",
    },
  ].filter(
    (item) =>
      !item.permission || auth.hasPermission(item.permission),
  ),
);
const hasSystemMenu = computed(
  () => systemItems.value.length > 0,
);
const drawerTitle = computed(
  () =>
    ({
      organization: "组织管理",
      online: "在线表",
      system: "系统配置",
    })[activeDrawer.value] || "",
);

function toggleRailDrawer(key) {
  activeDrawer.value = activeDrawer.value === key ? "" : key;
}

function closeDrawer() {
  activeDrawer.value = "";
}

function navigateTo(path) {
  activeDrawer.value = "";
  router.push(path);
}

function isOnlineSectionActive(table, section) {
  return (
    route.meta.onlineTableKey === table.key &&
    section.sheets.some(
      (sheet) => sheet.key === route.meta.onlineSheetKey,
    )
  );
}

function navigateOnlineSection(table, section) {
  const cacheKey = `${table.key}:${section.key}`;
  const lastRoute = lastOnlineRouteBySection[cacheKey];
  const rememberedSheet = section.sheets.find(
    (sheet) =>
      `/online/${table.key}/${sheet.key}` === lastRoute,
  );
  const targetSheet =
    rememberedSheet ||
    section.sheets.find(
      (sheet) => sheet.key === section.defaultSheet,
    ) ||
    section.sheets[0];
  if (targetSheet) {
    navigateTo(`/online/${table.key}/${targetSheet.key}`);
  }
}

watch(
  () => [
    route.meta.onlineTableKey,
    route.meta.onlineSheetKey,
  ],
  ([tableKey, sheetKey]) => {
    if (!tableKey || !sheetKey) return;
    const section = onlineSectionForSheet(sheetKey);
    if (!section) return;
    lastOnlineRouteBySection[
      `${tableKey}:${section.key}`
    ] = `/online/${tableKey}/${sheetKey}`;
  },
  { immediate: true },
);

onMounted(() => {
  if (auth.isAuthenticated) auth.fetchMe();
});
</script>

<template>
  <el-container class="app-shell">
    <el-aside class="app-sidebar" width="56px">
      <div class="brand">
        <img
          class="brand-mark"
          :src="companyLogoUrl"
          alt="指数 ERP Logo"
        />
        <div class="brand-copy">
          <strong>指数 ERP</strong>
          <span>企业管理后台</span>
        </div>
      </div>

      <nav class="sidebar-rail" aria-label="主导航">
        <button
          v-if="hasOrganizationMenu"
          type="button"
          class="sidebar-rail__button"
          :class="{
            'is-active': activeRailKey === 'organization',
          }"
          title="组织管理"
          aria-label="组织管理"
          @click="toggleRailDrawer('organization')"
        >
          <el-icon><OfficeBuilding /></el-icon>
        </button>
        <button
          v-if="hasOnlineMenu"
          type="button"
          class="sidebar-rail__button"
          :class="{
            'is-active': activeRailKey === 'online',
          }"
          title="在线表"
          aria-label="在线表"
          @click="toggleRailDrawer('online')"
        >
          <el-icon><Document /></el-icon>
        </button>
        <button
          v-if="hasSystemMenu"
          type="button"
          class="sidebar-rail__button"
          :class="{
            'is-active': activeRailKey === 'system',
          }"
          title="系统配置"
          aria-label="系统配置"
          @click="toggleRailDrawer('system')"
        >
          <el-icon><Setting /></el-icon>
        </button>
      </nav>

      <!-- <div class="sidebar-footer">
        <span>指数 ERP</span>
        <span>v0.0.0</span>
      </div> -->
    </el-aside>

    <Transition name="nav-drawer">
      <aside
        v-if="activeDrawer"
        class="nav-drawer"
        aria-label="导航抽屉"
      >
        <header class="nav-drawer__header">
          <div>
            <span>INDEX ERP</span>
            <strong>{{ drawerTitle }}</strong>
          </div>
          <button
            type="button"
            class="nav-drawer__close"
            title="关闭"
            aria-label="关闭导航抽屉"
            @click="closeDrawer"
          >
            <el-icon><Close /></el-icon>
          </button>
        </header>

        <div class="nav-drawer__content">
          <div
            v-if="activeDrawer === 'organization'"
            class="nav-drawer__list"
          >
            <button
              v-for="item in organizationItems"
              :key="item.path"
              type="button"
              class="nav-drawer__item"
              :class="{ 'is-active': activeMenuIndex === item.path }"
              @click="navigateTo(item.path)"
            >
              <el-icon><component :is="item.icon" /></el-icon>
              <span>{{ item.label }}</span>
            </button>
          </div>

          <div
            v-else-if="activeDrawer === 'online'"
            class="nav-drawer__online"
          >
            <section
              v-for="table in visibleOnlineTables"
              :key="table.key"
              class="nav-drawer__group"
            >
              <div class="nav-drawer__group-label">
                <el-icon><Tickets /></el-icon>
                <span :title="table.title">{{ table.title }}</span>
              </div>
              <button
                v-for="section in table.sections"
                :key="section.key"
                type="button"
                class="nav-drawer__sheet nav-drawer__section"
                :class="{
                  'is-active': isOnlineSectionActive(
                    table,
                    section,
                  ),
                }"
                @click="navigateOnlineSection(table, section)"
              >
                <span
                  class="nav-drawer__sheet-dot"
                  aria-hidden="true"
                ></span>
                <span class="nav-drawer__section-copy">
                  <strong>{{ section.label }}</strong>
                  <small>{{ section.description }}</small>
                </span>
              </button>
            </section>
          </div>

          <div
            v-else-if="activeDrawer === 'system'"
            class="nav-drawer__list"
          >
            <button
              v-for="item in systemItems"
              :key="item.path"
              type="button"
              class="nav-drawer__item"
              :class="{ 'is-active': activeMenuIndex === item.path }"
              @click="navigateTo(item.path)"
            >
              <el-icon><component :is="item.icon" /></el-icon>
              <span>{{ item.label }}</span>
            </button>
          </div>
        </div>
      </aside>
    </Transition>

    <el-container class="workspace">
      <button
        v-if="activeDrawer"
        type="button"
        class="nav-drawer-scrim"
        aria-label="关闭导航抽屉"
        @click="closeDrawer"
      ></button>
      <AppTabBar
        :class="{ 'is-obscured': Boolean(activeDrawer) }"
      />

      <el-main class="app-main">
        <router-view v-slot="{ Component, route: viewRoute }">
          <KeepAlive :max="6">
            <component
              :is="Component"
              :key="viewRoute.fullPath"
            />
          </KeepAlive>
        </router-view>
      </el-main>
      <TableTextPopover />
    </el-container>
  </el-container>
</template>

<style scoped>
.app-sidebar {
  z-index: 110;
}

.app-sidebar .brand {
  height: 52px;
  padding: 8px;
}

.app-sidebar .brand-mark {
  width: 100%;
  max-width: 40px;
  height: 100%;
  max-height: 40px;
  flex: 0 1 40px;
}

.sidebar-rail {
  display: flex;
  flex: 1;
  flex-direction: column;
  align-items: center;
  gap: 6px;
  padding: 8px 0;
  overflow-y: auto;
}

.sidebar-rail__button {
  display: inline-flex;
  width: 40px;
  height: 34px;
  flex: 0 0 34px;
  align-items: center;
  justify-content: center;
  padding: 0;
  border: 0;
  border-radius: 8px;
  background: transparent;
  color: #cbd5e1;
  cursor: pointer;
  transition:
    color 0.16s ease,
    background-color 0.16s ease;
}

.sidebar-rail__button:hover {
  background: rgba(255, 255, 255, 0.08);
  color: #ffffff;
}

.sidebar-rail__button.is-active {
  background: var(--erp-color-primary);
  color: #ffffff;
}

.sidebar-rail__button .el-icon {
  font-size: 17px;
}

.nav-drawer-scrim {
  position: absolute;
  z-index: 80;
  inset: 0;
  padding: 0;
  border: 0;
  background: rgba(15, 23, 42, 0.58);
  backdrop-filter: blur(1px);
  cursor: default;
}

.workspace {
  position: relative;
}

.workspace :deep(.tab-bar.is-obscured) {
  opacity: 0;
  pointer-events: none;
}

.nav-drawer {
  position: fixed;
  z-index: 90;
  top: 0;
  bottom: 0;
  left: var(--erp-sidebar-width);
  display: flex;
  width: 236px;
  flex-direction: column;
  overflow: hidden;
  border-right: 1px solid var(--erp-color-border);
  background: var(--erp-color-surface);
  box-shadow: 10px 0 26px rgba(15, 23, 42, 0.14);
}

.nav-drawer__header {
  display: flex;
  height: 64px;
  flex: 0 0 64px;
  align-items: center;
  justify-content: space-between;
  gap: 12px;
  padding: 0 14px 0 16px;
  border-bottom: 1px solid var(--erp-color-border-soft);
}

.nav-drawer__header > div {
  display: flex;
  min-width: 0;
  flex-direction: column;
  gap: 2px;
}

.nav-drawer__header span {
  color: var(--erp-color-text-muted);
  font-size: 9px;
  font-weight: 700;
  letter-spacing: 0.12em;
}

.nav-drawer__header strong {
  color: var(--erp-color-text);
  font-size: 16px;
  font-weight: 600;
}

.nav-drawer__close {
  display: inline-flex;
  width: 28px;
  height: 28px;
  align-items: center;
  justify-content: center;
  padding: 0;
  border: 0;
  border-radius: 6px;
  background: transparent;
  color: var(--erp-color-text-muted);
  cursor: pointer;
}

.nav-drawer__close:hover {
  background: var(--erp-color-surface-subtle);
  color: var(--erp-color-text);
}

.nav-drawer__content {
  min-height: 0;
  flex: 1;
  overflow-y: auto;
  padding: 10px;
  scrollbar-gutter: stable;
}

.nav-drawer__list,
.nav-drawer__online {
  display: flex;
  flex-direction: column;
  gap: 4px;
}

.nav-drawer__item,
.nav-drawer__group-button,
.nav-drawer__sheet {
  display: flex;
  width: 100%;
  align-items: center;
  border: 0;
  border-radius: 6px;
  background: transparent;
  color: var(--erp-color-text-secondary);
  font: inherit;
  text-align: left;
  cursor: pointer;
}

.nav-drawer__item {
  height: 38px;
  gap: 9px;
  padding: 0 10px;
  font-size: 13px;
}

.nav-drawer__item:hover,
.nav-drawer__item.is-active {
  background: var(--erp-color-primary-soft);
  color: var(--erp-color-primary);
}

.nav-drawer__group {
  display: flex;
  flex-direction: column;
  gap: 4px;
}

.nav-drawer__group + .nav-drawer__group {
  margin-top: 5px;
  padding-top: 5px;
  border-top: 1px solid var(--erp-color-border-soft);
}

.nav-drawer__group-button {
  height: 38px;
  gap: 8px;
  padding: 0 9px;
  font-size: 13px;
  font-weight: 500;
}

.nav-drawer__group-label {
  display: flex;
  height: 32px;
  align-items: center;
  gap: 8px;
  padding: 0 9px;
  color: var(--erp-color-text);
  font-size: 12px;
  font-weight: 700;
}

.nav-drawer__group-label .el-icon {
  color: var(--erp-color-primary);
  font-size: 15px;
}

.nav-drawer__group-button:hover,
.nav-drawer__group-button.is-current {
  background: var(--erp-color-surface-subtle);
  color: var(--erp-color-text);
}

.nav-drawer__group-button > span {
  min-width: 0;
  flex: 1;
  overflow: hidden;
  text-overflow: ellipsis;
  white-space: nowrap;
}

.nav-drawer__chevron {
  flex: 0 0 auto;
  color: var(--erp-color-text-muted);
  font-size: 12px;
  transition: transform 0.16s ease;
}

.nav-drawer__chevron.is-open {
  transform: rotate(90deg);
}

.nav-drawer__submenu {
  display: flex;
  flex-direction: column;
  gap: 1px;
  padding: 2px 0 5px 18px;
}

.nav-drawer__sheet {
  min-height: 34px;
  gap: 8px;
  padding: 6px 9px;
  font-size: 12px;
}

.nav-drawer__sheet:hover {
  background: var(--erp-color-surface-subtle);
  color: var(--erp-color-text);
}

.nav-drawer__sheet.is-active {
  background: var(--erp-color-primary-soft);
  color: var(--erp-color-primary);
  font-weight: 600;
}

.nav-drawer__sheet-dot {
  width: 5px;
  height: 5px;
  flex: 0 0 5px;
  border-radius: 50%;
  background: #cbd5e1;
}

.nav-drawer__sheet.is-active .nav-drawer__sheet-dot {
  background: var(--erp-color-primary);
}

.nav-drawer__sheet > span:last-child {
  min-width: 0;
  overflow: hidden;
  text-overflow: ellipsis;
  white-space: nowrap;
}

.nav-drawer__section {
  min-height: 58px;
  align-items: flex-start;
  gap: 10px;
  padding: 9px 10px;
  border: 1px solid transparent;
}

.nav-drawer__section .nav-drawer__sheet-dot {
  margin-top: 6px;
}

.nav-drawer__section-copy {
  display: flex;
  min-width: 0;
  flex: 1;
  flex-direction: column;
  gap: 3px;
  overflow: visible !important;
  white-space: normal !important;
}

.nav-drawer__section-copy strong {
  color: inherit;
  font-size: 13px;
  font-weight: 600;
  line-height: 1.35;
}

.nav-drawer__section-copy small {
  color: var(--erp-color-text-muted);
  font-size: 10px;
  line-height: 1.45;
  white-space: normal;
}

.nav-drawer__section.is-active {
  border-color: #bfdbfe;
  background: var(--erp-color-primary-soft);
}

.nav-drawer__section.is-active .nav-drawer__section-copy small {
  color: #5b7ca6;
}

.nav-drawer-enter-active,
.nav-drawer-leave-active {
  transition:
    transform 0.18s ease,
    opacity 0.18s ease;
}

.nav-drawer-enter-from,
.nav-drawer-leave-to {
  opacity: 0;
  transform: translateX(-12px);
}
</style>
