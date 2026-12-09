export function permissionNodeKey(menuKey, childKey = "") {
  return childKey ? `${menuKey}::${childKey}` : menuKey
}

export function permissionCodesForMenu(menu) {
  return [
    menu.visibility,
    ...(menu.actions || []).map((action) => action.code),
    ...(menu.fields || []).map((field) => field.code),
  ].filter(Boolean);
}

export function allPermissionCodes(groups = []) {
  return [
    ...new Set(
      groups.flatMap((group) =>
        (group.menus || []).flatMap((menu) =>
          permissionCodesForMenu(menu),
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
      summary.availablePages += 1;
      groupSummary.availableCount += 1;
      if (selected.has(menu.visibility)) {
        summary.selectedPages += 1;
        groupSummary.selectedCount += 1;
      }

      for (const action of menu.actions || []) {
        summary.availableActions += 1;
        groupSummary.availableCount += 1;
        if (selected.has(action.code)) {
          summary.selectedActions += 1;
          groupSummary.selectedCount += 1;
        }
      }

      for (const field of menu.fields || []) {
        summary.availableFields += 1;
        groupSummary.availableCount += 1;
        if (selected.has(field.code)) {
          summary.selectedFields += 1;
          groupSummary.selectedCount += 1;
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
      const children = menu.children?.length
        ? menu.children
        : [{ key: "", label: menu.label }]

      return children.map((child) => ({
        key: permissionNodeKey(menu.key, child.key),
        groupKey: group.key,
        groupLabel: group.label,
        menuKey: menu.key,
        menuLabel: menu.label,
        childKey: child.key || "",
        childLabel: child.key ? child.label : "",
        label: child.key ? child.label : menu.label,
        menu,
      }))
    }),
  )
}
