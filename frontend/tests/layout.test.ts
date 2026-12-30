import test from 'node:test'
import assert from 'node:assert/strict'
import { positionMenuPopup } from '../src/components/menuPosition.ts'

function place(width: number, height: number, left: number, top: number, align: 'left' | 'right', minWidth?: number) {
  const style = {} as CSSStyleDeclaration
  const menu = {
    style, dataset: {},
    ownerDocument: { documentElement: { clientWidth: width, clientHeight: height } },
    get offsetWidth() { return Math.max(160, parseFloat(style.minWidth) || 0) },
    get offsetHeight() { return Math.min(180, parseFloat(style.maxHeight)) },
  } as unknown as HTMLElement
  const trigger = {
    getBoundingClientRect: () => ({ left, right: left + 90, top, bottom: top + 36, width: 90 }),
  } as HTMLElement
  positionMenuPopup(menu, trigger, align, minWidth)
  return style
}

test('table filters and right-aligned row actions stay inside both edges', () => {
  assert.equal(place(390, 844, 288, 120, 'left', 144).left, '222px')
  assert.equal(place(390, 844, 12, 120, 'right').left, '8px')
  assert.equal(place(1280, 800, 1020, 720, 'right').top, '534px')
  assert.equal(place(1280, 800, 1020, 120, 'right').top, '162px')
})

test('select menus fit the viewport even in a shallow window', () => {
  const menu = place(320, 148, 12, 53, 'left', 360)
  assert.equal(menu.minWidth, '304px')
  assert.equal(menu.left, '8px')
  assert.equal(menu.maxHeight, '96px')
  assert.equal(menu.top, '44px')
})
