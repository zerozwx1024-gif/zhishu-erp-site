<script setup>
import {
  Avatar,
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
import { computed, nextTick, onMounted, watch } from "vue";
import { useRoute } from "vue-router";

import companyLogoUrl from "@/assets/company-logo-transparent.png";
import { useAuthStore } from "@/modules/auth/auth.store";
import { onlineTables } from "@/modules/online/online.config";
import TableTextPopover from "@/shared/components/TableTextPopover.vue";
import { refreshTableColumnLayouts } from "@/shared/ui/tableLayout";
import AppTabBar from "./AppTabBar.vue";

const route = useRoute();
const auth = useAuthStore();

const pageSubtitle = computed(
  () => route.meta.description || "指数 ERP 管理后台",
);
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
const environmentLabel = computed(
  () =>
    import.meta.env.VITE_APP_ENV ||
    (import.meta.env.PROD ? "生产环境" : "开发环境"),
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
const hasSystemMenu = computed(() =>
  ["prompt.manage", "audit.view"].some((permission) =>
    auth.hasPermission(permission),
  ),
);
const openedMenuGroups = computed(() => {
  if (route.path.startsWith("/organization")) return ["organization"];
  if (route.path.startsWith("/online")) {
    return [
      "online",
      `online-${route.meta.onlineTableKey || ""}`,
    ];
  }
  if (route.path.startsWith("/system")) return ["system"];
  return [];
});

onMounted(() => {
  if (auth.isAuthenticated) auth.fetchMe();
  refreshTableColumnLayouts();
});

watch(
  () => route.fullPath,
  async () => {
    await nextTick();
    refreshTableColumnLayouts();
  },
  { flush: "post" },
);
</script>

<template>
  <el-container class="app-shell">
    <el-aside class="app-sidebar" width="160px">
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

      <el-menu
        :default-active="activeMenuIndex"
        :default-openeds="openedMenuGroups"
        :unique-opened="true"
        class="main-menu"
        router
      >
        <!-- <el-menu-item index="/home">
          <el-icon><House /></el-icon>
          <span>首页</span>
        </el-menu-item> -->

        <el-sub-menu v-if="hasOrganizationMenu" index="organization">
          <template #title>
            <el-icon><OfficeBuilding /></el-icon>
            <span>组织管理</span>
          </template>
          <el-menu-item v-if="auth.hasPermission('organization.view')" index="/organization/structure">
            <el-icon><Grid /></el-icon>
            <span>组织架构</span>
          </el-menu-item>
          <el-menu-item v-if="auth.hasPermission('department.view')" index="/organization/departments">
            <el-icon><Menu /></el-icon>
            <span>部门管理</span>
          </el-menu-item>
          <el-menu-item v-if="auth.hasPermission('account.view')" index="/organization/accounts">
            <el-icon><Key /></el-icon>
            <span>账号管理</span>
          </el-menu-item>
          <el-menu-item v-if="auth.hasPermission('user.view')" index="/organization/users">
            <el-icon><User /></el-icon>
            <span>用户管理</span>
          </el-menu-item>
          <el-menu-item v-if="auth.hasPermission('role.view')" index="/organization/roles">
            <el-icon><Avatar /></el-icon>
            <span>角色管理</span>
          </el-menu-item>
        </el-sub-menu>

        <el-sub-menu v-if="auth.hasPermission('online.view')" index="online">
          <template #title>
            <el-icon><Document /></el-icon>
            <span>在线表</span>
          </template>
          <el-sub-menu
            v-for="table in onlineTables"
            :key="table.key"
            :index="`online-${table.key}`"
          >
            <template #title>
              <el-icon><Tickets /></el-icon>
              <span :title="table.title">{{ table.title }}</span>
            </template>
            <el-menu-item
              v-for="sheet in table.sheets.filter(
                (item) => item.placement !== 'dialog',
              )"
              :key="sheet.key"
              :index="`/online/${table.key}/${sheet.key}`"
            >
              <span :title="sheet.name">{{ sheet.name }}</span>
            </el-menu-item>
          </el-sub-menu>
        </el-sub-menu>

        <el-sub-menu v-if="hasSystemMenu" index="system">
          <template #title>
            <el-icon><Setting /></el-icon>
            <span>系统配置</span>
          </template>
          <el-menu-item v-if="auth.hasPermission('prompt.manage')" index="/system/ai-prompt">
            <el-icon><Setting /></el-icon>
            <span title="Prompt 配置">Prompt 配置</span>
          </el-menu-item>
          <el-menu-item v-if="auth.hasPermission('audit.view')" index="/system/audit">
            <el-icon><Tickets /></el-icon>
            <span>审计日志</span>
          </el-menu-item>
        </el-sub-menu>

        <el-menu-item index="/dashboard">
          <el-icon><DataAnalysis /></el-icon>
          <span>环境概览</span>
        </el-menu-item>
      </el-menu>

      <!-- <div class="sidebar-footer">
        <span>指数 ERP</span>
        <span>v0.0.0</span>
      </div> -->
    </el-aside>

    <el-container class="workspace">
      <AppTabBar />

      <el-header class="app-header">
        <div class="app-header-copy">
          <p>{{ pageSubtitle }}</p>
        </div>
        <el-tag type="success" effect="plain">
          {{ environmentLabel }}
        </el-tag>
      </el-header>

      <el-main class="app-main">
        <router-view v-slot="{ Component, route: viewRoute }">
          <KeepAlive :max="20">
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
