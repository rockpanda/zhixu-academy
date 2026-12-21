import assert from 'node:assert/strict'
import test from 'node:test'
import { placeCalendar } from '../src/components/calendarPosition.ts'

test('calendar stays inside short windows and aligns above or below when space permits', () => {
  const previous = Object.getOwnPropertyDescriptor(globalThis, 'document')
  const viewport = { clientWidth: 390, clientHeight: 844 }
  Object.defineProperty(globalThis, 'document', { configurable: true, value: { documentElement: viewport } })
  try {
    const menu = {
      style: { maxHeight: '' },
      offsetWidth: 304,
      get offsetHeight() { return Math.min(358, parseFloat(this.style.maxHeight)) },
    } as unknown as HTMLElement
    const position = (top: number) => placeCalendar(menu, { top, bottom: top + 38, left: 220 } as DOMRect, 6, 380)
    assert.deepEqual(position(100), { left: 78, top: 144 })
    assert.deepEqual(position(690), { left: 78, top: 326 })
    viewport.clientHeight = 320
    assert.deepEqual(position(140), { left: 78, top: 8 })
    assert.equal(menu.style.maxHeight, '304px')
    viewport.clientHeight = 844
    assert.equal(position(100).top, 144)
    assert.equal(menu.style.maxHeight, '380px')
  } finally {
    if (previous) Object.defineProperty(globalThis, 'document', previous)
    else Reflect.deleteProperty(globalThis, 'document')
  }
})
