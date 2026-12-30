// Measure again after constraining the width. A wrapped option can change the opening direction.
export function positionMenuPopup(
  menu: HTMLElement, trigger: HTMLElement, align: 'left' | 'right', minWidth?: number,
) {
  const rect = trigger.getBoundingClientRect()
  const { clientWidth: width, clientHeight: height } = menu.ownerDocument.documentElement
  const gap = 6
  const edge = 8
  const below = height - rect.bottom - gap - edge
  const above = rect.top - gap - edge
  if (minWidth !== undefined) {
    menu.style.minWidth = Math.min(width - 2 * edge, Math.max(minWidth, Math.round(rect.width))) + 'px'
  }
  menu.style.maxHeight = Math.min(height - 2 * edge, 280, Math.max(96, below, above)) + 'px'
  const left = align === 'right' ? rect.right - menu.offsetWidth : rect.left
  const top = menu.offsetHeight <= below || below >= above ? rect.bottom + gap : rect.top - gap - menu.offsetHeight
  menu.style.left = Math.max(edge, Math.min(left, width - menu.offsetWidth - edge)) + 'px'
  menu.style.top = Math.max(edge, Math.min(top, height - menu.offsetHeight - edge)) + 'px'
  menu.dataset.positioned = ''
}
