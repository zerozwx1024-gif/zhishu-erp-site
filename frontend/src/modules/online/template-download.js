const DB_NAME = 'zhishu-erp-file-handles'
const STORE_NAME = 'template-files'
const DB_VERSION = 1

function openHandleDatabase() {
  return new Promise((resolve, reject) => {
    const request = indexedDB.open(DB_NAME, DB_VERSION)
    request.onupgradeneeded = () => {
      const database = request.result
      if (!database.objectStoreNames.contains(STORE_NAME)) {
        database.createObjectStore(STORE_NAME)
      }
    }
    request.onsuccess = () => resolve(request.result)
    request.onerror = () => reject(request.error)
  })
}

async function readHandle(key) {
  if (!globalThis.indexedDB) return null
  const database = await openHandleDatabase()
  return new Promise((resolve, reject) => {
    const transaction = database.transaction(STORE_NAME, 'readonly')
    const request = transaction.objectStore(STORE_NAME).get(key)
    request.onsuccess = () => resolve(request.result || null)
    request.onerror = () => reject(request.error)
    transaction.oncomplete = () => database.close()
  })
}

async function writeHandle(key, handle) {
  if (!globalThis.indexedDB) return
  const database = await openHandleDatabase()
  await new Promise((resolve, reject) => {
    const transaction = database.transaction(STORE_NAME, 'readwrite')
    transaction.objectStore(STORE_NAME).put(handle, key)
    transaction.oncomplete = resolve
    transaction.onerror = () => reject(transaction.error)
  })
  database.close()
}

async function removeHandle(key) {
  if (!globalThis.indexedDB) return
  const database = await openHandleDatabase()
  await new Promise((resolve, reject) => {
    const transaction = database.transaction(STORE_NAME, 'readwrite')
    transaction.objectStore(STORE_NAME).delete(key)
    transaction.oncomplete = resolve
    transaction.onerror = () => reject(transaction.error)
  })
  database.close()
}

async function ensureWritePermission(handle) {
  if (!handle?.createWritable) return false
  const options = { mode: 'readwrite' }
  if ((await handle.queryPermission?.(options)) === 'granted') return true
  return (await handle.requestPermission?.(options)) === 'granted'
}

export async function getTemplateFileHandle(fileName, pickerOptions) {
  const stored = await readHandle(fileName)
  if (stored) {
    try {
      await stored.getFile()
      if (await ensureWritePermission(stored)) return stored
    } catch {
      await removeHandle(fileName)
    }
  }
  const handle = await globalThis.showSaveFilePicker(pickerOptions)
  await writeHandle(fileName, handle)
  return handle
}

export async function writeTemplateFile(handle, blob) {
  const writable = await handle.createWritable()
  try {
    await writable.write(blob)
    await writable.close()
  } catch (error) {
    await writable.abort?.()
    throw error
  }
}
