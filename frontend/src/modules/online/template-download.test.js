import { beforeEach, describe, expect, it, vi } from 'vitest'

import {
  getTemplateFileHandle,
  writeTemplateFile,
} from './template-download'

describe('template download', () => {
  beforeEach(() => {
    vi.restoreAllMocks()
    delete globalThis.indexedDB
    delete globalThis.showSaveFilePicker
  })

  it('opens the picker with the original file name when no handle is stored', async () => {
    const handle = { name: 'template.xlsm' }
    globalThis.showSaveFilePicker = vi.fn().mockResolvedValue(handle)
    const options = {
      suggestedName: 'template.xlsm',
      startIn: 'downloads',
    }

    await expect(
      getTemplateFileHandle('template.xlsm', options),
    ).resolves.toBe(handle)
    expect(globalThis.showSaveFilePicker).toHaveBeenCalledWith(options)
  })

  it('writes and closes the selected file handle', async () => {
    const writable = {
      write: vi.fn().mockResolvedValue(undefined),
      close: vi.fn().mockResolvedValue(undefined),
    }
    const handle = {
      createWritable: vi.fn().mockResolvedValue(writable),
    }
    const blob = new Blob(['template'])

    await writeTemplateFile(handle, blob)

    expect(writable.write).toHaveBeenCalledWith(blob)
    expect(writable.close).toHaveBeenCalledOnce()
  })
})
