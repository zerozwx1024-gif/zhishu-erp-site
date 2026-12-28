import { ref } from "vue"

import {
  createOnlinePreferenceTemplate,
  deleteOnlinePreferenceTemplate,
  fetchOnlinePreferenceTemplates,
  updateOnlinePreferenceTemplate,
} from "./online.api"

const SYNC_MARKER_PREFIX = "erp:online-template-synced:v1:"

export function accountTemplateErrorMessage(error, fallback) {
  const detail = error?.response?.data?.detail
  if (typeof detail === "string" && detail) return detail
  const firstFieldError = Object.values(error?.response?.data || {})
    .flat()
    .find(Boolean)
  if (typeof firstFieldError === "string") return firstFieldError
  return error?.message || fallback
}

function markerKey(templateType, userKey, tableKey) {
  return `${SYNC_MARKER_PREFIX}${templateType}:${userKey}:${tableKey}`
}

function hasSyncMarker(templateType, userKey, tableKey) {
  if (typeof window === "undefined") return false
  try {
    return (
      window.localStorage.getItem(
        markerKey(templateType, userKey, tableKey),
      ) === "1"
    )
  } catch {
    return false
  }
}

function setSyncMarker(templateType, userKey, tableKey) {
  if (typeof window === "undefined") return
  try {
    window.localStorage.setItem(
      markerKey(templateType, userKey, tableKey),
      "1",
    )
  } catch {
    // The server remains authoritative; cache markers are optional.
  }
}

export function useAccountPreferenceTemplates({
  templateType,
  getTemplateType,
  getTableKey,
  getUserKey,
  normalizeRemote,
  normalizeLocal,
  toConfig,
  readCache,
  writeCache,
}) {
  const templates = ref([])
  const loading = ref(false)

  function resolvedTemplateType() {
    return getTemplateType ? getTemplateType() : templateType
  }

  function scope() {
    return {
      template_type: resolvedTemplateType(),
      table_key: getTableKey(),
      user_key: getUserKey(),
    }
  }

  function writeCacheQuietly(nextTemplates) {
    try {
      writeCache(
        getUserKey(),
        getTableKey(),
        nextTemplates.map(normalizeLocal),
      )
    } catch {
      // Server persistence succeeded; local cache failure is non-fatal.
    }
  }

  async function load() {
    const current = scope()
    if (!current.table_key) {
      templates.value = []
      return templates.value
    }
    const cached = readCache(
      current.user_key,
      current.table_key,
    ).map(normalizeLocal)
    templates.value = cached
    loading.value = true
    try {
      const response = await fetchOnlinePreferenceTemplates(
        current.template_type,
        current.table_key,
      )
      let remote = (Array.isArray(response.data) ? response.data : []).map(
        normalizeRemote,
      )
      if (
        !hasSyncMarker(
          current.template_type,
          current.user_key,
          current.table_key,
        )
      ) {
        for (const legacy of cached) {
          const duplicate = remote.some(
            (template) =>
              template.name.toLowerCase() === legacy.name.toLowerCase(),
          )
          if (!duplicate) {
            const created = await createOnlinePreferenceTemplate({
              template_type: current.template_type,
              table_key: current.table_key,
              name: legacy.name,
              config: toConfig(legacy),
            })
            remote.push(normalizeRemote(created.data))
          }
        }
        setSyncMarker(
          current.template_type,
          current.user_key,
          current.table_key,
        )
      }
      templates.value = remote
      writeCacheQuietly(remote)
      return remote
    } finally {
      loading.value = false
    }
  }

  async function create(template) {
    const current = scope()
    const response = await createOnlinePreferenceTemplate({
      template_type: resolvedTemplateType(),
      table_key: current.table_key,
      name: template.name,
      config: toConfig(template),
    })
    const created = normalizeRemote(response.data)
    templates.value = [...templates.value, created]
    writeCacheQuietly(templates.value)
    return created
  }

  async function update(template) {
    const response = await updateOnlinePreferenceTemplate(template.id, {
      name: template.name,
      config: toConfig(template),
    })
    const updated = normalizeRemote(response.data)
    templates.value = templates.value.map((item) =>
      item.id === updated.id ? updated : item,
    )
    writeCacheQuietly(templates.value)
    return updated
  }

  async function remove(template) {
    await deleteOnlinePreferenceTemplate(template.id)
    templates.value = templates.value.filter(
      (item) => item.id !== template.id,
    )
    writeCacheQuietly(templates.value)
  }

  return {
    templates,
    loading,
    load,
    create,
    update,
    remove,
  }
}
