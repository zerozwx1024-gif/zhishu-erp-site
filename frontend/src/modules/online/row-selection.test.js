// @vitest-environment jsdom
import { describe, expect, it } from 'vitest'

import { onlineRowSelection } from './row-selection'

function createTable() {
  const root = document.createElement('div')
  root.innerHTML = `
    <table>
      <tbody>
        <tr class="el-table__row"><td><span>Row one</span></td></tr>
        <tr class="el-table__row"><td><span>Row two</span></td></tr>
      </tbody>
    </table>
  `
  document.body.appendChild(root)
  return root
}

describe('online row selection', () => {
  it('keeps one clicked row selected until clicking outside the table', () => {
    const root = createTable()
    onlineRowSelection.mounted(root)
    const [firstRow, secondRow] = root.querySelectorAll('tr')

    firstRow.querySelector('span').click()
    expect(firstRow.classList.contains('online-row-selected')).toBe(true)
    expect(root.classList.contains('online-table-row-locked')).toBe(true)

    secondRow.querySelector('span').click()
    expect(firstRow.classList.contains('online-row-selected')).toBe(false)
    expect(secondRow.classList.contains('online-row-selected')).toBe(true)

    document.body.dispatchEvent(
      new MouseEvent('pointerdown', { bubbles: true }),
    )
    expect(secondRow.classList.contains('online-row-selected')).toBe(false)
    expect(root.classList.contains('online-table-row-locked')).toBe(false)
    onlineRowSelection.unmounted(root)
    root.remove()
  })

  it('ignores clicks on interactive controls', () => {
    const root = createTable()
    const button = document.createElement('button')
    root.querySelector('td').appendChild(button)
    onlineRowSelection.mounted(root)

    button.click()

    expect(root.querySelector('.online-row-selected')).toBeNull()
    onlineRowSelection.unmounted(root)
    root.remove()
  })
})
