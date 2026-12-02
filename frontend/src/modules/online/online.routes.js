import { onlineTables } from './online.config'

function visibleSheets(table) {
  return table.sheets.filter((sheet) => sheet.placement !== 'dialog')
}

const firstTable = onlineTables[0]
const firstSheet = firstTable ? visibleSheets(firstTable)[0] : null

export default [
  {
    path: '/online',
    redirect:
      firstTable && firstSheet
        ? `/online/${firstTable.key}/${firstSheet.key}`
        : '/',
  },
  ...onlineTables.flatMap((table) => {
    const sheets = visibleSheets(table)
    return [
      {
        path: `/online/${table.key}`,
        redirect: (to) => {
          const requestedSheet = String(to.query.sheet || '')
          const sheet =
            sheets.find((item) => item.key === requestedSheet) || sheets[0]
          return sheet
            ? {
                path: `/online/${table.key}/${sheet.key}`,
                query: {},
              }
            : '/'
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
          permission: 'online.view',
        },
      })),
    ]
  }),
]
