// @vitest-environment jsdom
import { describe, expect, it } from 'vitest'

import {
  applyCachedColumnWidths,
  cachedColumnWidthsOf,
  clearColumnWidthCache,
  onlineColumnResize,
} from './columnResize'

function createTable() {
  const root = document.createElement('div')
  root.className = 'el-table'
  root.innerHTML = `
    <table>
      <colgroup>
        <col style="width: 140px" />
        <col style="width: 80px" />
      </colgroup>
      <thead>
        <tr><th class="el-table__cell"><div>First</div></th></tr>
      </thead>
      <tbody>
        <tr><td></td><td></td></tr>
      </tbody>
    </table>
  `
  const header = root.querySelector('th')
  header.getBoundingClientRect = () => ({
    right: 140,
    left: 0,
    top: 0,
    bottom: 32,
    width: 140,
    height: 32,
  })
  document.body.appendChild(root)
  return { root, header }
}

describe('online column resize', () => {
  it('stores manually dragged widths and reapplies them', async () => {
    clearColumnWidthCache()
    const { root, header } = createTable()
    onlineColumnResize.mounted(root)

    header.dispatchEvent(
      new MouseEvent('pointerdown', {
        bubbles: true,
        clientX: 140,
      }),
    )
    window.dispatchEvent(
      new MouseEvent('pointermove', {
        bubbles: true,
        clientX: 180,
      }),
    )
    window.dispatchEvent(
      new MouseEvent('pointerup', {
        bubbles: true,
        clientX: 180,
      }),
    )
    await new Promise((resolve) => window.requestAnimationFrame(resolve))

    expect(cachedColumnWidthsOf(root)).toEqual([180, 80])
    root.querySelector('col').style.width = '200px'
    expect(applyCachedColumnWidths(root)).toBe(true)
    expect(root.querySelector('col').style.width).toBe('180px')

    onlineColumnResize.unmounted(root)
    root.remove()
    clearColumnWidthCache()
  })
})
