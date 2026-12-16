import 'element-plus/dist/index.css'
import '@/shared/styles/index.css'
import '@/modules/auth/auth.http'

import { createPinia } from 'pinia'
import piniaPluginPersistedstate from 'pinia-plugin-persistedstate'
import { createApp } from 'vue'

import App from './App.vue'
import { installAuthGuard } from '@/modules/auth/auth.guard'
import dashboardRoutes from '@/modules/dashboard/dashboard.routes'
import homeRoutes from '@/modules/home/home.routes'
import onlineRoutes from '@/modules/online/online.routes'
import { onlineRowSelection } from '@/modules/online/row-selection'
import organizationRoutes from '@/modules/organization/organization.routes'
import { onlineColumnResize } from '@/shared/ui/columnResize'
import systemRoutes from '@/modules/system/system.routes'
import router from './router'

;[...homeRoutes, ...dashboardRoutes, ...organizationRoutes, ...onlineRoutes, ...systemRoutes].forEach((route) => router.addRoute(route))
installAuthGuard(router)

const CHUNK_RECOVERY_KEY = 'erp:chunk-reload-at'
const CHUNK_ERROR_PATTERN =
  /Failed to fetch dynamically imported module|Importing a module script failed|Loading chunk .* failed|error loading dynamically imported module/i
router.onError((error, to) => {
  if (!CHUNK_ERROR_PATTERN.test(String(error?.message || error))) return
  const now = Date.now()
  try {
    const lastReload = Number(sessionStorage.getItem(CHUNK_RECOVERY_KEY) || 0)
    if (now - lastReload < 10000) return
    sessionStorage.setItem(CHUNK_RECOVERY_KEY, String(now))
  } catch {
    // Reload once even when sessionStorage is unavailable.
  }
  const target = to?.fullPath || router.currentRoute.value.fullPath || '/'
  window.location.hash = target.startsWith('/') ? target : `/${target}`
  window.location.reload()
})

const app = createApp(App)
const pinia = createPinia()
pinia.use(piniaPluginPersistedstate)

app.directive('online-row-selection', onlineRowSelection)
app.directive('online-column-resize', onlineColumnResize)
app.use(pinia)
app.use(router)
app.mount('#app')
