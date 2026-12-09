export function permissionNodeKey(menuKey, childKey = "") {
  return childKey ? `${menuKey}::${childKey}` : menuKey
}

export function permissionNodesForMenu(menu) {
  return menu.children?.length ? menu.children : [menu]
}

export function permissionCodesForNode(node) {
  return [
    node.visibility,
    ...(node.actions || []).map((action) => action.code),
    ...(node.fields || []).map((field) => field.code),
  ].filter(Boolean);
}

export const permissionCodesForMenu = permissionCodesForNode

export function allPermissionCodes(groups = []) {
  return [
    ...new Set(
      groups.flatMap((group) =>
        (group.menus || []).flatMap((menu) =>
          permissionNodesForMenu(menu).flatMap(
            permissionCodesForNode,
          ),
        ),
      ),
    ),
  ];
}

export function summarizePermissionSelection(
  groups = [],
  selectedCodes = [],
) {
  const selected = new Set(selectedCodes);
  const summary = {
    selectedTotal: selected.size,
    availableTotal: 0,
    selectedPages: 0,
    availablePages: 0,
    selectedActions: 0,
    availableActions: 0,
    selectedFields: 0,
    availableFields: 0,
    groups: [],
  };

  for (const group of groups) {
    const groupSummary = {
      key: group.key,
      label: group.label,
      selectedCount: 0,
      availableCount: 0,
    };

    for (const menu of group.menus || []) {
      for (const permission of permissionNodesForMenu(menu)) {
        summary.availablePages += 1;
        groupSummary.availableCount += 1;
        if (
          permission.visibility &&
          selected.has(permission.visibility)
        ) {
          summary.selectedPages += 1;
          groupSummary.selectedCount += 1;
        }

        for (const action of permission.actions || []) {
          summary.availableActions += 1;
          groupSummary.availableCount += 1;
          if (selected.has(action.code)) {
            summary.selectedActions += 1;
            groupSummary.selectedCount += 1;
          }
        }

        for (const field of permission.fields || []) {
          summary.availableFields += 1;
          groupSummary.availableCount += 1;
          if (selected.has(field.code)) {
            summary.selectedFields += 1;
            groupSummary.selectedCount += 1;
          }
        }
      }
    }

    summary.availableTotal += groupSummary.availableCount;
    summary.groups.push(groupSummary);
  }

  return summary;
}

export function flattenPermissionNodes(groups = []) {
  return groups.flatMap((group) =>
    (group.menus || []).flatMap((menu) => {
      const permissionNodes = permissionNodesForMenu(menu)
      const hasChildPermissions = Boolean(menu.children?.length)

      return permissionNodes.map((permission) => ({
        key: permissionNodeKey(
          menu.key,
          hasChildPermissions ? permission.key : "",
        ),
        groupKey: group.key,
        groupLabel: group.label,
        menuKey: menu.key,
        menuLabel: menu.label,
        childKey: hasChildPermissions ? permission.key : "",
        childLabel: hasChildPermissions ? permission.label : "",
        label: permission.label,
        menu,
        permission,
      }))
    }),
  )
}
