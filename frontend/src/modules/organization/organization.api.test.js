import { beforeEach, describe, expect, it, vi } from 'vitest'

const { get } = vi.hoisted(() => ({ get: vi.fn() }))

vi.mock('@/shared/api/http', () => ({
  default: {
    get,
    post: vi.fn(),
    put: vi.fn(),
    delete: vi.fn(),
  },
}))

import { accountApi, roleApi } from './organization.api'

describe('organization API bindings', () => {
  beforeEach(() => {
    get.mockReset()
  })

  it('exposes role permission options on the role API', async () => {
    get.mockResolvedValue({ data: [{ code: 'role.view' }] })

    const response = await roleApi.permissionOptions()

    expect(get).toHaveBeenCalledWith('/roles/permission-options/')
    expect(response.data).toEqual([{ code: 'role.view' }])
    expect(accountApi.permissionOptions).toBeUndefined()
  })
})
