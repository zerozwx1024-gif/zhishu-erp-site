const EDITABLE_FIELDS = [
  "name",
  "code",
  "description",
  "status",
  "sort",
  "permission_codes",
];

export function emptyRoleForm() {
  return {
    id: null,
    name: "",
    code: "",
    description: "",
    status: "active",
    sort: 0,
    permission_codes: [],
    account_count: 0,
    status_display: "启用",
    created_at: "",
    updated_at: "",
  };
}

export function roleFormFromRow(role) {
  if (!role) return emptyRoleForm();
  return {
    ...emptyRoleForm(),
    id: role.id ?? null,
    name: role.name || "",
    code: role.code || "",
    description: role.description || "",
    status: role.status || "active",
    sort: Number(role.sort || 0),
    permission_codes: [
      ...new Set(role.selected_permission_codes || []),
    ].sort(),
    account_count: Number(role.account_count || 0),
    status_display: role.status_display || "",
    created_at: role.created_at || "",
    updated_at: role.updated_at || "",
  };
}

export function normalizeRoleCode(value = "") {
  return String(value)
    .toUpperCase()
    .replace(/[^A-Z0-9_-]/g, "");
}

export function rolePayload(form) {
  return {
    name: String(form.name || "").trim(),
    code: normalizeRoleCode(form.code),
    description: String(form.description || "").trim(),
    status: form.status === "disabled" ? "disabled" : "active",
    sort: Number(form.sort || 0),
    permission_codes: [
      ...new Set(form.permission_codes || []),
    ].sort(),
  };
}

export function roleSnapshot(form) {
  const payload = rolePayload(form);
  return JSON.stringify(
    Object.fromEntries(
      EDITABLE_FIELDS.map((field) => [field, payload[field]]),
    ),
  );
}

export function isRoleDirty(form, originalSnapshot) {
  return roleSnapshot(form) !== originalSnapshot;
}
