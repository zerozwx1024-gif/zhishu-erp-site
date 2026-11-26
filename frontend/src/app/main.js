import 'element-plus/dist/index.css'
import '@/shared/styles/index.css'
import '@/modules/auth/auth.http'

import { createPinia } from 'pinia'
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

const app = createApp(App)

app.directive('online-row-selection', onlineRowSelection)
app.directive('online-column-resize', onlineColumnResize)
app.use(createPinia())
app.use(router)
app.mount('#app')
