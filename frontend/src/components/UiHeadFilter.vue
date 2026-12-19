<script setup lang="ts">
import { computed, onBeforeUnmount, onMounted, ref, useId } from 'vue'
import UiIcon from './UiIcon.vue'

const props = defineProps<{
  label: string
  choices: { value: string; label: string }[]
  active?: boolean
  library?: boolean
}>()

const model = defineModel<string>({ required: true })

const uid = useId()
const menuId = computed(() => `head-filter-menu-${uid}`)
const triggerRef = ref<HTMLButtonElement | null>(null)
const menuRef = ref<HTMLDivElement | null>(null)
const open = ref(false)
const highlighted = ref(-1)

const selectedIndex = computed(() => props.choices.findIndex(choice => choice.value === model.value))
const currentLabel = computed(() => props.choices[selectedIndex.value]?.label || props.label)

function positionMenu() {
  const menu = menuRef.value
  const trigger = triggerRef.value
  if (!menu || !trigger || !menu.matches(':popover-open')) return
  const rect = trigger.getBoundingClientRect()
  const vw = document.documentElement.clientWidth
  const vh = document.documentElement.clientHeight
  const gap = 6
  const edge = 8
  const below = vh - rect.bottom - gap - edge
  const above = rect.top - gap - edge
  menu.style.minWidth = `${Math.max(144, Math.round(rect.width))}px`
  menu.style.maxHeight = `${Math.max(96, Math.min(280, Math.max(below, above)))}px`
  const left = Math.max(edge, Math.min(rect.left, vw - menu.offsetWidth - edge))
  const top = menu.offsetHeight <= below || below >= above ? rect.bottom + gap : rect.top - gap - menu.offsetHeight
  menu.style.left = `${left}px`
  menu.style.top = `${Math.max(edge, top)}px`
  menu.dataset.positioned = ''
}

function openMenu() {
  const menu = menuRef.value
  if (!menu || !props.choices.length) return
  if (typeof menu.showPopover === 'function') menu.showPopover()
  open.value = true
  positionMenu()
  highlighted.value = Math.max(0, selectedIndex.value)
}

function closeMenu() {
  const menu = menuRef.value
  if (!menu) return
  if (typeof menu.hidePopover === 'function' && menu.matches(':popover-open')) menu.hidePopover()
  open.value = false
  highlighted.value = -1
  delete menu.dataset.positioned
}

function choose(index: number) {
  const choice = props.choices[index]
  if (!choice) return
  model.value = choice.value
  closeMenu()
  triggerRef.value?.focus({ preventScroll: true })
}

let wasOpenOnPointerDown = false
function onPointerDown() {
  wasOpenOnPointerDown = Boolean(menuRef.value?.matches(':popover-open'))
}

function onClick() {
  if (wasOpenOnPointerDown) {
    wasOpenOnPointerDown = false
    closeMenu()
    return
  }
  if (open.value) closeMenu()
  else openMenu()
}

function onKeyDown(event: KeyboardEvent) {
  const key = event.key
  if (key === 'Tab' && open.value) {
    closeMenu()
    return
  }
  if (key === 'Escape' && open.value) {
    event.preventDefault()
    event.stopPropagation()
    closeMenu()
    return
  }
  if (['ArrowDown', 'ArrowUp', 'Home', 'End', 'Enter', ' '].includes(key)) {
    event.preventDefault()
    if (!open.value) {
      openMenu()
      return
    }
    if (key === 'Enter' || key === ' ') {
      choose(highlighted.value)
      return
    }
    const max = props.choices.length - 1
    if (key === 'Home') highlighted.value = 0
    else if (key === 'End') highlighted.value = max
    else highlighted.value = Math.min(max, Math.max(0, highlighted.value + (key === 'ArrowDown' ? 1 : -1)))
  }
}

function onToggle(event: ToggleEvent) {
  if (event.newState === 'closed') {
    open.value = false
    highlighted.value = -1
    if (menuRef.value) delete menuRef.value.dataset.positioned
  }
}

function onDocumentPointerDown(event: PointerEvent) {
  if (!open.value) return
  const target = event.target as Node | null
  if (triggerRef.value?.contains(target) || menuRef.value?.contains(target)) return
  closeMenu()
}

function onDocumentScroll(event: Event) {
  if (!open.value) return
  if (event.target instanceof Node && menuRef.value?.contains(event.target)) return
  closeMenu()
}

onMounted(() => {
  document.addEventListener('pointerdown', onDocumentPointerDown)
  document.addEventListener('scroll', onDocumentScroll, true)
  window.addEventListener('resize', closeMenu)
})

onBeforeUnmount(() => {
  document.removeEventListener('pointerdown', onDocumentPointerDown)
  document.removeEventListener('scroll', onDocumentScroll, true)
  window.removeEventListener('resize', closeMenu)
})
</script>

<template>
  <button
    ref="triggerRef"
    type="button"
    class="head-filter"
    :class="{ 'is-active': active }"
    role="combobox"
    aria-haspopup="listbox"
    :aria-controls="menuId"
    :aria-expanded="open"
    :aria-label="label"
    :aria-activedescendant="open && highlighted >= 0 ? `${menuId}-${highlighted}` : undefined"
    @pointerdown="onPointerDown"
    @click.prevent.stop="onClick"
    @keydown="onKeyDown"
  >
    <span class="head-filter-text">{{ currentLabel }}</span>
    <UiIcon name="down" />
  </button>
  <div
    :id="menuId"
    ref="menuRef"
    class="dropdown-popup site-select-menu head-filter-menu"
    role="listbox"
    popover="auto"
    :aria-label="label"
    @mousedown.prevent
    @toggle="onToggle"
  >
    <button
      v-for="(choice, index) in choices"
      :id="`${menuId}-${index}`"
      :key="choice.value"
      type="button"
      class="site-select-option"
      role="option"
      :aria-selected="index === selectedIndex"
      :data-highlighted="highlighted === index ? '' : undefined"
      @mouseenter="highlighted = index"
      @click.stop="choose(index)"
    >
      <span>{{ choice.label }}</span>
      <UiIcon name="check" />
    </button>
  </div>
</template>
