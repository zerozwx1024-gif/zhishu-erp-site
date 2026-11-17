const SELECTED_ROW_CLASS = 'online-row-selected'
const LOCKED_TABLE_CLASS = 'online-table-row-locked'
const INTERACTIVE_SELECTOR = [
  'button',
  'a',
  'input',
  'textarea',
  'select',
  'label',
  '.el-button',
  '.el-switch',
  '.el-checkbox',
  '.el-radio',
  '.el-select',
  '.el-popover',
].join(',')

function clearSelection(root) {
  root
    .querySelectorAll(`.${SELECTED_ROW_CLASS}`)
    .forEach((row) => row.classList.remove(SELECTED_ROW_CLASS))
  root.classList.remove(LOCKED_TABLE_CLASS)
  if (root.__onlineRowOutsideHandler) {
    document.removeEventListener(
      'pointerdown',
      root.__onlineRowOutsideHandler,
      true,
    )
    delete root.__onlineRowOutsideHandler
  }
}

function handleOutsideClick(root, event) {
  if (!root.contains(event.target)) clearSelection(root)
}

function handleRowClick(root, event) {
  const target = event.target
  if (!(target instanceof Element)) return
  const row = target.closest('tr.el-table__row')
  if (!row || !root.contains(row)) return
  if (target.closest(INTERACTIVE_SELECTOR)) return

  root
    .querySelectorAll(`.${SELECTED_ROW_CLASS}`)
    .forEach((item) => item.classList.remove(SELECTED_ROW_CLASS))
  row.classList.add(SELECTED_ROW_CLASS)
  root.classList.add(LOCKED_TABLE_CLASS)
  if (!root.__onlineRowOutsideHandler) {
    root.__onlineRowOutsideHandler = (outsideEvent) =>
      handleOutsideClick(root, outsideEvent)
    document.addEventListener(
      'pointerdown',
      root.__onlineRowOutsideHandler,
      true,
    )
  }
}

export const onlineRowSelection = {
  mounted(root) {
    root.__onlineRowClickHandler = (event) =>
      handleRowClick(root, event)
    root.addEventListener('click', root.__onlineRowClickHandler)
  },
  unmounted(root) {
    if (root.__onlineRowClickHandler) {
      root.removeEventListener('click', root.__onlineRowClickHandler)
      delete root.__onlineRowClickHandler
    }
    clearSelection(root)
  },
}
