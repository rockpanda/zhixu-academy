// In landscape there may be less than one calendar row above or below the trigger.
// Allow the calendar to cover the trigger in that case and scroll inside the popup.
export function placeCalendar(menu: HTMLElement, rect: DOMRect, gap: number, limit: number) {
  const { clientWidth, clientHeight } = document.documentElement
  const edge = 8
  const below = clientHeight - rect.bottom - gap - edge
  const above = rect.top - gap - edge
  const available = Math.max(above, below)
  const height = Math.min(limit, clientHeight - edge * 2, available < 260 ? limit : available)
  menu.style.maxHeight = `${Math.max(0, height)}px`
  const preferred = menu.offsetHeight <= below || below >= above
    ? rect.bottom + gap
    : rect.top - gap - menu.offsetHeight
  return {
    left: Math.max(edge, Math.min(rect.left, clientWidth - menu.offsetWidth - edge)),
    top: Math.max(edge, Math.min(preferred, clientHeight - menu.offsetHeight - edge)),
  }
}
