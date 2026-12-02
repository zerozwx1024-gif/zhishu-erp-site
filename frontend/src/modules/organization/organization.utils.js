import {
  formatDateTime as formatEnterpriseDateTime,
  toZonedTime,
} from '@/shared/utils/date'

export function buildTree(items) {
  const map = new Map()
  const roots = []

  items.forEach((item) => map.set(item.id, { ...item, children: [] }))
  map.forEach((node) => {
    const parent = node.parent ? map.get(node.parent) : null
    if (parent) {
      parent.children.push(node)
    } else {
      roots.push(node)
    }
  })

  for (const node of map.values()) {
    if (!node.children.length) {
      delete node.children
    }
  }

  return roots
}

export function withoutSubtree(nodes, targetId) {
  if (!targetId) return nodes
  return nodes
    .filter((node) => node.id !== targetId)
    .map((node) => (node.children ? { ...node, children: withoutSubtree(node.children, targetId) } : node))
}

export function flattenTree(nodes) {
  const rows = []
  for (const node of nodes) {
    const { children, ...rest } = node
    rows.push(rest)
    if (children) rows.push(...flattenTree(children))
  }
  return rows
}

export function formatDateTime(value) {
  if (!value) return '-'
  if (!toZonedTime(value)) return value
  return formatEnterpriseDateTime(value)
}

export function statusTagType(status) {
  if (status === 'active') return 'success'
  if (status === 'locked') return 'warning'
  return 'info'
}
