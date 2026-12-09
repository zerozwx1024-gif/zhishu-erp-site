import { onlineTables } from './online.config'
import { useAuthStore } from '@/modules/auth/auth.store'

function visibleSheets(table) {
  return table.sheets.filter((sheet) => sheet.placement !== 'dialog')
}

function accessibleSheets(table) {
  const auth = useAuthStore()
  return visibleSheets(table).filter(
    (sheet) =>
      !sheet.permission || auth.hasPermission(sheet.permission),
  )
}

function firstAccessibleRoute() {
  for (const table of onlineTables) {
    const sheet = accessibleSheets(table)[0]
    if (sheet) return `/online/${table.key}/${sheet.key}`
  }
  return '/dashboard'
}

export default [
  {
    path: '/online',
    redirect: () => firstAccessibleRoute(),
  },
  ...onlineTables.flatMap((table) => {
    const sheets = visibleSheets(table)
    return [
      {
        path: `/online/${table.key}`,
        redirect: (to) => {
          const requestedSheet = String(to.query.sheet || '')
          const sheet =
            accessibleSheets(table).find(
              (item) => item.key === requestedSheet,
            ) || accessibleSheets(table)[0]
          return sheet
            ? {
                path: `/online/${table.key}/${sheet.key}`,
                query: {},
              }
            : '/dashboard'
        },
      },
      ...sheets.map((sheet) => ({
        path: `/online/${table.key}/${sheet.key}`,
        name: `online-${table.key}-${sheet.key}`,
        component: () => import('./OnlineTableView.vue'),
        props: {
          tableKey: table.key,
          sheetKey: sheet.key,
        },
        meta: {
          title: `${table.title} · ${sheet.name}`,
          description: sheet.description || table.description,
          onlineTableKey: table.key,
          onlineSheetKey: sheet.key,
          permission: sheet.permission,
        },
      })),
    ]
  }),
]
