<script setup>
import {
  ArrowRight,
  Avatar,
  Connection,
  DataAnalysis,
  Document,
  Grid,
  Key,
  MagicStick,
  Menu,
  Promotion,
  Refresh,
  Setting,
  Tickets,
  TrendCharts,
  UploadFilled,
  User,
  VideoCamera,
} from '@element-plus/icons-vue'
import { computed } from 'vue'
import { useRouter } from 'vue-router'

import { useAuthStore } from '@/modules/auth/auth.store'
import { onlineTables } from '@/modules/online/online.config'
import {
  SYSTEM_AI_LISTING_GENERATE_PATH,
  SYSTEM_AI_LISTING_REVIEW_PATH,
  SYSTEM_PROXY_CONFIG_ENABLED,
  SYSTEM_PROXY_CONFIG_PATH,
} from '@/modules/system/system.navigation'
import { currentDateTime } from '@/shared/utils/date'

const router = useRouter()
const auth = useAuthStore()

const onlineShortcutIcons = {
  'product-data': UploadFilled,
  'rpa-charts': TrendCharts,
  'rpa-summary': Grid,
  'temp-sheet': MagicStick,
  'upload-store': UploadFilled,
  'restock-test': Refresh,
  'ad-open': Promotion,
  'upload-video': VideoCamera,
}

const organizationShortcuts = [
  { title: '组织架构', description: '维护集团、公司等组织层级', path: '/organization/structure', icon: Grid, permission: 'organization.view' },
  { title: '部门管理', description: '按组织维护部门与负责人', path: '/organization/departments', icon: Menu, permission: 'department.view' },
  { title: '账号管理', description: '登录账号与角色分配', path: '/organization/accounts', icon: Key, permission: 'account.view' },
  { title: '用户管理', description: '员工档案与所属部门', path: '/organization/users', icon: User, permission: 'user.view' },
  { title: '角色管理', description: '角色与权限配置', path: '/organization/roles', icon: Avatar, permission: 'role.view' },
]
const onlineShortcuts = onlineTables.flatMap((table) =>
  table.sheets
    .filter((sheet) => sheet.placement !== 'dialog')
    .map((sheet) => ({
      title: sheet.name,
      description: `${table.title} · ${sheet.description || table.description}`,
      path: `/online/${table.key}/${sheet.key}`,
      icon: onlineShortcutIcons[sheet.key] || Document,
      permission: sheet.permission,
    })),
)
const systemShortcuts = [
  {
    title: '环境概览',
    description: '查看前后端运行状态和基础配置',
    path: '/dashboard',
    icon: DataAnalysis,
    permission: null,
  },
  {
    title: '生成 Listing',
    description: '维护生成模型、Prompt、违禁词与品牌',
    path: SYSTEM_AI_LISTING_GENERATE_PATH,
    icon: MagicStick,
    permission: 'prompt.manage',
  },
  {
    title: '审核 Listing',
    description: '配置 AI Listing 审核规则',
    path: SYSTEM_AI_LISTING_REVIEW_PATH,
    icon: Setting,
    permission: 'prompt.manage',
  },
  ...(SYSTEM_PROXY_CONFIG_ENABLED
    ? [
        {
          title: '代理配置',
          description: '管理 Mihomo 订阅、代理组与节点',
          path: SYSTEM_PROXY_CONFIG_PATH,
          icon: Connection,
          permission: 'proxy.manage',
        },
      ]
    : []),
  {
    title: '审计日志',
    description: '查看登录、权限与关键业务操作记录',
    path: '/system/audit',
    icon: Tickets,
    permission: 'audit.view',
  },
]
const shortcuts = [
  ...organizationShortcuts,
  ...onlineShortcuts,
  ...systemShortcuts,
]
const visibleShortcuts = computed(() =>
  shortcuts.filter(
    (item) =>
      !item.permission || auth.hasPermission(item.permission),
  ),
)

const today = currentDateTime('YYYY年M月D日')

const displayRole = computed(() => auth.accountRole || '-')
</script>

<template>
  <section class="page home">
    <el-card shadow="never" class="workspace-card home-hero">
      <div class="home-hero__text">
        <p class="home-hero__date">
          {{ today }}
        </p>
        <h2>你好，{{ auth.displayName }}</h2>
        <p class="home-hero__desc">
          欢迎回到指数 ERP，左侧菜单可进入各业务模块，下面是最常用的入口。
        </p>
      </div>
      <div class="home-hero__meta">
        <div>
          <span>登录账号</span>
          <strong>{{ auth.account?.username || '-' }}</strong>
        </div>
        <div>
          <span>当前角色</span>
          <strong>{{ displayRole }}</strong>
        </div>
      </div>
    </el-card>

    <div class="home-section-title">
      常用入口
    </div>
    <div class="home-shortcuts">
      <el-card
        v-for="item in visibleShortcuts"
        :key="item.path"
        shadow="never"
        class="workspace-card shortcut-card"
        @click="router.push(item.path)"
      >
        <div class="shortcut-card__icon">
          <el-icon><component :is="item.icon" /></el-icon>
        </div>
        <div class="shortcut-card__body">
          <strong>{{ item.title }}</strong>
          <span>{{ item.description }}</span>
        </div>
        <el-icon class="shortcut-card__arrow">
          <ArrowRight />
        </el-icon>
      </el-card>
    </div>
  </section>
</template>

<style scoped>
.home {
  gap: var(--erp-space-4);
  overflow: auto;
}

.home-hero {
  flex: 0 0 auto;
  border-color: var(--erp-color-border);
  background:
    radial-gradient(
      circle at 88% 18%,
      color-mix(
        in srgb,
        var(--erp-color-primary) 12%,
        transparent
      ),
      transparent 42%
    ),
    var(--erp-color-surface);
}

.home-hero :deep(.el-card__body) {
  display: flex;
  flex-wrap: wrap;
  gap: 20px;
  align-items: center;
  justify-content: space-between;
}

.home-hero__date {
  margin: 0 0 6px;
  color: #2563eb;
  font-size: 12px;
  font-weight: 600;
  letter-spacing: 0.04em;
}

.home-hero h2 {
  margin: 0;
  color: #0f172a;
  font-size: 20px;
  font-weight: 700;
}

.home-hero__desc {
  margin: 8px 0 0;
  color: #6b7280;
  font-size: 13px;
}

.home-hero__meta {
  display: flex;
  gap: 28px;
}

.home-hero__meta div {
  display: flex;
  flex-direction: column;
  gap: 4px;
}

.home-hero__meta span {
  color: #94a3b8;
  font-size: 12px;
}

.home-hero__meta strong {
  color: #0f172a;
  font-size: 14px;
  font-weight: 600;
}

.home-section-title {
  color: #64748b;
  font-size: 13px;
  font-weight: 600;
}

.home-shortcuts {
  display: grid;
  gap: 14px;
  grid-template-columns: repeat(auto-fill, minmax(240px, 1fr));
}

.shortcut-card {
  border-color: var(--erp-color-border);
  cursor: pointer;
  transition:
    border-color 0.18s ease,
    box-shadow 0.18s ease,
    transform 0.18s ease;
}

.shortcut-card:hover {
  border-color: #bfdbfe;
  box-shadow: 0 8px 20px rgba(37, 99, 235, 0.08);
  transform: translateY(-1px);
}

.shortcut-card :deep(.el-card__body) {
  display: flex;
  align-items: center;
  gap: 12px;
  padding: 16px;
}

.shortcut-card__icon {
  display: grid;
  flex: 0 0 40px;
  width: 40px;
  height: 40px;
  place-items: center;
  border-radius: 10px;
  color: #2563eb;
  background: #eff6ff;
  font-size: 18px;
}

.shortcut-card__body {
  display: flex;
  flex: 1;
  flex-direction: column;
  gap: 4px;
  min-width: 0;
}

.shortcut-card__body strong {
  color: #0f172a;
  font-size: 14px;
  font-weight: 600;
}

.shortcut-card__body span {
  overflow: hidden;
  color: #94a3b8;
  font-size: 12px;
  text-overflow: ellipsis;
  white-space: nowrap;
}

.shortcut-card__arrow {
  color: #cbd5e1;
  font-size: 14px;
}
</style>
