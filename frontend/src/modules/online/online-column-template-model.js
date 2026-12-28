export function resolveColumnConfig(columns = [], config = {}) {
  const allKeys = columns.map((column) => column.key);
  const hidden = new Set(config.hiddenKeys || []);
  const pinned = new Set(config.pinnedKeys || []);
  const rightPinned = new Set(config.rightPinnedKeys || []);
  const hiddenKeys = allKeys.filter((key) => hidden.has(key));
  const pinnedKeys = allKeys.filter(
    (key) => pinned.has(key) && !hidden.has(key),
  );
  const rightPinnedKeys = allKeys.filter(
    (key) =>
      rightPinned.has(key) &&
      !hidden.has(key) &&
      !pinnedKeys.includes(key),
  );
  const order = Array.isArray(config.columnOrder)
    ? config.columnOrder
    : [];
  const columnOrder = [
    ...order.filter((key) => allKeys.includes(key)),
    ...allKeys.filter((key) => !order.includes(key)),
  ];
  return { hiddenKeys, pinnedKeys, rightPinnedKeys, columnOrder };
}

export function columnConfigSignature(columns = [], config = {}) {
  const resolved = resolveColumnConfig(columns, config);
  return JSON.stringify([
    resolved.hiddenKeys,
    resolved.pinnedKeys,
    resolved.rightPinnedKeys,
    resolved.columnOrder,
  ]);
}

export function createDefaultTemplateConfig(
  columns = [],
  {
    mode = "columns",
    defaultPinnedKeys = [],
    defaultRightPinnedKeys = [],
    defaultColumnOrder = [],
  } = {},
) {
  if (mode === "export") {
    return {
      hiddenKeys: [],
      pinnedKeys: [],
      rightPinnedKeys: [],
      columnOrder: [],
    };
  }
  const allKeys = columns.map((column) => column.key);
  return {
    hiddenKeys: [],
    pinnedKeys: defaultPinnedKeys,
    rightPinnedKeys: defaultRightPinnedKeys,
    columnOrder: [
      ...defaultColumnOrder,
      ...allKeys.filter((key) => !defaultColumnOrder.includes(key)),
    ],
  };
}

export function normalizeColumnTemplate(
  template,
  {
    columns = [],
    mode = "columns",
    source = "local",
  } = {},
) {
  const rawConfig =
    source === "remote" ? template?.config || {} : template || {};
  const config = resolveColumnConfig(columns, rawConfig);
  return {
    id: String(template?.id || ""),
    name: String(template?.name || ""),
    ...(mode === "export"
      ? {
          hiddenKeys: config.hiddenKeys,
          pinnedKeys: [],
          rightPinnedKeys: [],
          columnOrder: [],
        }
      : config),
    updatedAt: String(
      (source === "remote" ? template?.updated_at : template?.updatedAt) ||
        "",
    ),
  };
}

export function currentTemplateConfig(
  draft = {},
  { mode = "columns" } = {},
) {
  if (mode === "export") {
    return {
      hiddenKeys: [...(draft.hiddenKeys || [])],
      pinnedKeys: [],
      rightPinnedKeys: [],
      columnOrder: [],
    };
  }
  return {
    hiddenKeys: [...(draft.hiddenKeys || [])],
    pinnedKeys: [...(draft.pinnedKeys || [])],
    rightPinnedKeys: [...(draft.rightPinnedKeys || [])],
    columnOrder: [...(draft.columnOrder || [])],
  };
}

export function columnTemplateConfig(
  template,
  { columns = [], mode = "columns" } = {},
) {
  if (mode === "export") {
    return {
      hiddenKeys: [...(template?.hiddenKeys || [])],
      pinnedKeys: [],
      rightPinnedKeys: [],
      columnOrder: [],
    };
  }
  return resolveColumnConfig(columns, template || {});
}

export function matchingUserTemplate(
  templates = [],
  columns = [],
  config = {},
) {
  const signature = columnConfigSignature(columns, config);
  return templates.find(
    (template) =>
      columnConfigSignature(columns, template) === signature,
  );
}
