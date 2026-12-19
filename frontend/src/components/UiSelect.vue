<script setup lang="ts" generic="T extends string | number = string | number">
import { computed, onBeforeUnmount, onMounted, ref, useId } from 'vue'
import UiIcon from './UiIcon.vue'

export interface SelectOption<V extends string | number = string | number> {
  value: V
  label: string
  disabled?: boolean
}

const props = withDefaults(
  defineProps<{
    modelValue: T | undefined
    options: SelectOption<T>[]
    placeholder?: string
    disabled?: boolean
    active?: boolean
    required?: boolean
    variant?: 'default' | 'sort' | 'video'
    ariaLabel?: string
    id?: string
    align?: 'left' | 'right'
  }>(),
  {
    placeholder: '请选择',
    disabled: false,
    active: false,
    required: false,
    variant: 'default',
    ariaLabel: undefined,
    id: undefined,
    align: 'left',
  },
)

const emit = defineEmits<{
  'update:modelValue': [value: T]
  change: [value: T]
}>()

const uid = useId()
const menuId = computed(() => (props.id ? `${props.id}-menu` : `select-menu-${uid}`))
const triggerRef = ref<HTMLButtonElement | null>(null)
const menuRef = ref<HTMLDivElement | null>(null)
const open = ref(false)
const highlighted = ref(-1)

const selectedIndex = computed(() => props.options.findIndex(option => option.value === props.modelValue))
const selectedLabel = computed(() => props.options[selectedIndex.value]?.label || props.placeholder)
const enabledIndices = computed(() =>
  props.options.map((_, index) => index).filter(index => !props.options[index]?.disabled),
)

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
  menu.style.minWidth = `${Math.max(props.variant === 'video' ? 116 : 148, Math.round(rect.width))}px`
  menu.style.maxHeight = `${Math.max(96, Math.min(280, Math.max(below, above)))}px`
  const preferred = props.align === 'right' ? rect.right - menu.offsetWidth : rect.left
  const left = Math.max(edge, Math.min(preferred, vw - menu.offsetWidth - edge))
  const top = menu.offsetHeight <= below || below >= above ? rect.bottom + gap : rect.top - gap - menu.offsetHeight
  menu.style.left = `${left}px`
  menu.style.top = `${Math.max(edge, top)}px`
  menu.dataset.positioned = ''
}

function openMenu() {
  const menu = menuRef.value
  const trigger = triggerRef.value
  if (props.disabled || !enabledIndices.value.length || !menu || !trigger) return
  if (typeof menu.showPopover === 'function') menu.showPopover()
  open.value = true
  positionMenu()
  const start = enabledIndices.value.includes(selectedIndex.value) ? selectedIndex.value : enabledIndices.value[0]
  highlightIndex(start)
}

function closeMenu() {
  const menu = menuRef.value
  if (!menu) return
  if (typeof menu.hidePopover === 'function' && menu.matches(':popover-open')) menu.hidePopover()
  open.value = false
  highlighted.value = -1
  delete menu.dataset.positioned
}

function highlightIndex(index: number) {
  highlighted.value = index
  const menu = menuRef.value
  if (!menu || index < 0) return
  const optionEl = menu.children[index] as HTMLElement | undefined
  if (!optionEl) return
  const top = optionEl.offsetTop
  const bottom = top + optionEl.offsetHeight
  if (top < menu.scrollTop) menu.scrollTop = top
  else if (bottom > menu.scrollTop + menu.clientHeight) menu.scrollTop = bottom - menu.clientHeight
}

function choose(index: number) {
  const option = props.options[index]
  if (!option || option.disabled) return
  closeMenu()
  triggerRef.value?.focus({ preventScroll: true })
  if (option.value !== props.modelValue) {
    emit('update:modelValue', option.value)
    emit('change', option.value)
  }
}

let wasOpenOnPointerDown = false
function onTriggerPointerDown() {
  wasOpenOnPointerDown = Boolean(menuRef.value?.matches(':popover-open'))
}

function onTriggerClick() {
  if (wasOpenOnPointerDown) {
    wasOpenOnPointerDown = false
    closeMenu()
    return
  }
  if (open.value) closeMenu()
  else openMenu()
}

function onTriggerKeyDown(event: KeyboardEvent) {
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
    const enabled = enabledIndices.value
    if (!enabled.length) return
    const pos = Math.max(0, enabled.indexOf(highlighted.value))
    if (key === 'Home') highlightIndex(enabled[0])
    else if (key === 'End') highlightIndex(enabled[enabled.length - 1])
    else highlightIndex(enabled[Math.min(enabled.length - 1, Math.max(0, pos + (key === 'ArrowDown' ? 1 : -1)))])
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
  <span class="site-select" :class="[variant === 'sort' && 'is-sort', variant === 'video' && 'is-video']" :data-active="active ? 'true' : 'false'">
    <input
      v-if="required"
      class="ui-hidden-validator"
      type="text"
      tabindex="-1"
      aria-hidden="true"
      required
      :value="modelValue === '' || modelValue == null ? '' : String(modelValue)"
      @focus="triggerRef?.focus()"
    />
    <button
      :id="id"
      ref="triggerRef"
      type="button"
      class="site-select-trigger"
      role="combobox"
      aria-haspopup="listbox"
      :aria-controls="menuId"
      :aria-expanded="open"
      :aria-disabled="disabled ? 'true' : undefined"
      :aria-label="ariaLabel"
      :aria-activedescendant="open && highlighted >= 0 ? `${menuId}-${highlighted}` : undefined"
      :disabled="disabled"
      @pointerdown="onTriggerPointerDown"
      @click.prevent.stop="onTriggerClick"
      @keydown="onTriggerKeyDown"
    >
      <span class="site-select-value" :class="{ 'is-placeholder': selectedIndex < 0 }">{{ selectedLabel }}</span>
      <UiIcon name="down" />
    </button>
    <div
      :id="menuId"
      ref="menuRef"
      class="dropdown-popup site-select-menu"
      :class="{ 'is-video-menu': variant === 'video' }"
      role="listbox"
      popover="auto"
      :aria-label="ariaLabel"
      @mousedown.prevent
      @toggle="onToggle"
    >
      <button
        v-for="(option, index) in options"
        :id="`${menuId}-${index}`"
        :key="String(option.value)"
        type="button"
        class="site-select-option"
        role="option"
        :aria-selected="index === selectedIndex"
        :aria-disabled="option.disabled ? 'true' : undefined"
        :data-highlighted="highlighted === index ? '' : undefined"
        :disabled="option.disabled"
        @mouseenter="highlighted = index"
        @click.stop="choose(index)"
      >
        <span>{{ option.label }}</span>
        <UiIcon name="check" />
      </button>
    </div>
  </span>
</template>
