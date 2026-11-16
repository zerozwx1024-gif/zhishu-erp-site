// @vitest-environment jsdom
/* eslint-disable vue/one-component-per-file */

import { mount } from '@vue/test-utils'
import { defineComponent, h } from 'vue'
import { describe, expect, it } from 'vitest'

import ListPagination from './ListPagination.vue'

const ElPaginationStub = defineComponent({
  name: 'ElPagination',
  emits: ['current-change', 'size-change'],
  setup() {
    return () => h('div')
  },
})
const ElConfigProviderStub = defineComponent({
  name: 'ElConfigProvider',
  setup(_, { slots }) {
    return () => h('div', slots.default?.())
  },
})

describe('ListPagination', () => {
  it('emits the page size event expected by parent v-model bindings', async () => {
    const wrapper = mount(ListPagination, {
      props: {
        page: 1,
        pageSize: 20,
        total: 37,
      },
      global: {
        stubs: {
          ElPagination: ElPaginationStub,
          ElConfigProvider: ElConfigProviderStub,
        },
      },
    })

    const pagination = wrapper.findComponent({ name: 'ElPagination' })
    await pagination.vm.$emit('size-change', 50)

    expect(wrapper.emitted('update:pageSize')).toEqual([[50]])
  })

  it('returns to the first page when the page size changes', async () => {
    const wrapper = mount(ListPagination, {
      props: {
        page: 2,
        pageSize: 20,
        total: 37,
      },
      global: {
        stubs: {
          ElPagination: ElPaginationStub,
          ElConfigProvider: ElConfigProviderStub,
        },
      },
    })

    const pagination = wrapper.findComponent({ name: 'ElPagination' })
    await pagination.vm.$emit('size-change', 50)

    expect(wrapper.emitted('update:page')).toEqual([[1]])
    expect(wrapper.emitted('update:pageSize')).toEqual([[50]])
  })

  it('emits page changes to the parent', async () => {
    const wrapper = mount(ListPagination, {
      props: {
        page: 1,
        pageSize: 20,
        total: 37,
      },
      global: {
        stubs: {
          ElPagination: ElPaginationStub,
          ElConfigProvider: ElConfigProviderStub,
        },
      },
    })

    const pagination = wrapper.findComponent({ name: 'ElPagination' })
    await pagination.vm.$emit('current-change', 2)

    expect(wrapper.emitted('update:page')).toEqual([[2]])
  })
})
