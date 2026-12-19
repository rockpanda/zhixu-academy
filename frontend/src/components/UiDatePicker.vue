<script setup lang="ts">
import { computed, onBeforeUnmount, onMounted, ref, useId } from 'vue'
import { todayShanghai } from '../domain/courses'
import UiIcon from './UiIcon.vue'

const props = withDefaults(
  defineProps<{
    modelValue: string
    min?: string
    max?: string
    required?: boolean
    disabled?: boolean
    placeholder?: string
    ariaLabel?: string
    id?: string
  }>(),
  {
    min: '',
    max: '',
    required: false,
    disabled: false,
    placeholder: '请选择日期',
    ariaLabel: '选择日期',
    id: undefined,
  },
)

const emit = defineEmits<{
  'update:modelValue': [value: string]
  change: [value: string]
}>()

const uid = useId()
const popupId = computed(() => (props.id ? `${props.id}-calendar` : `date-picker-${uid}`))
const triggerRef = ref<HTMLButtonElement | null>(null)
const popupRef = ref<HTMLDivElement | null>(null)
const open = ref(false)
const viewMonth = ref((props.modelValue || todayShanghai()).slice(0, 7))

function utcDate(value: string) {
  return new Date(`${value}T00:00:00Z`)
}

function addDays(iso: string, delta: number): string {
  const date = utcDate(iso)
  date.setUTCDate(date.getUTCDate() + delta)
  return date.toISOString().slice(0, 10)
}

function shiftMonth(ym: string, delta: number): string {
  const date = utcDate(`${ym}-01`)
  date.setUTCMonth(date.getUTCMonth() + delta)
  return date.toISOString().slice(0, 7)
}

function outOfRange(date: string): boolean {
  return Boolean((props.min && date < props.min) || (props.max && date > props.max))
}

const heading = computed(() => `${Number(viewMonth.value.slice(0, 4))} 年 ${Number(viewMonth.value.slice(5))} 月`)
const today = computed(() => todayShanghai())
const todayDisabled = computed(() => outOfRange(today.value))

const cells = computed(() => {
  const first = `${viewMonth.value}-01`
  const start = addDays(first, -((utcDate(first).getUTCDay() + 6) % 7))
  const todayStr = today.value
  return Array.from({ length: 42 }, (_, index) => {
    const date = addDays(start, index)
    return {
      date,
      dayNum: Number(date.slice(-2)),
      otherMonth: !date.startsWith(viewMonth.value),
      selected: date === props.modelValue,
      disabled: outOfRange(date),
      isToday: date === todayStr,
    }
  })
})

function positionMenu() {
  const menu = popupRef.value
  const trigger = triggerRef.value
  if (!menu || !trigger || !menu.matches(':popover-open')) return
  const rect = trigger.getBoundingClientRect()
  const vw = document.documentElement.clientWidth
  const vh = document.documentElement.clientHeight
  const gap = 6
  const edge = 8
  const below = vh - rect.bottom - gap - edge
  const above = rect.top - gap - edge
  menu.style.maxHeight = `${Math.max(240, Math.min(380, Math.max(below, above)))}px`
  const left = Math.max(edge, Math.min(rect.left, vw - menu.offsetWidth - edge))
  const top = menu.offsetHeight <= below || below >= above ? rect.bottom + gap : rect.top - gap - menu.offsetHeight
  menu.style.left = `${left}px`
  menu.style.top = `${Math.max(edge, top)}px`
  menu.dataset.positioned = ''
}

function openMenu() {
  const menu = popupRef.value
  if (props.disabled || !menu) return
  const fallback = props.min && props.min > today.value ? props.min : today.value
  viewMonth.value = (props.modelValue || fallback).slice(0, 7)
  if (typeof menu.showPopover === 'function') menu.showPopover()
  open.value = true
  positionMenu()
}

function closeMenu() {
  const menu = popupRef.value
  if (!menu) return
  if (typeof menu.hidePopover === 'function' && menu.matches(':popover-open')) menu.hidePopover()
  open.value = false
  delete menu.dataset.positioned
}

function applyDate(date: string) {
  if (date && outOfRange(date)) return
  closeMenu()
  triggerRef.value?.focus({ preventScroll: true })
  if (date !== props.modelValue) {
    emit('update:modelValue', date)
    emit('change', date)
  }
}

let wasOpenOnPointerDown = false
function onTriggerPointerDown() {
  wasOpenOnPointerDown = Boolean(popupRef.value?.matches(':popover-open'))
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
  if (event.key === 'Escape' && open.value) {
    event.preventDefault()
    event.stopPropagation()
    closeMenu()
  } else if ((event.key === 'Enter' || event.key === ' ' || event.key === 'ArrowDown') && !open.value) {
    event.preventDefault()
    openMenu()
  }
}

function onToggle(event: ToggleEvent) {
  if (event.newState === 'closed') {
    open.value = false
    if (popupRef.value) delete popupRef.value.dataset.positioned
  }
}

function onDocumentPointerDown(event: PointerEvent) {
  if (!open.value) return
  const target = event.target as Node | null
  if (triggerRef.value?.contains(target) || popupRef.value?.contains(target)) return
  closeMenu()
}

function onDocumentScroll(event: Event) {
  if (!open.value) return
  if (event.target instanceof Node && popupRef.value?.contains(event.target)) return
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
  <span class="site-date">
    <input
      v-if="required"
      class="ui-hidden-validator"
      type="text"
      tabindex="-1"
      aria-hidden="true"
      required
      :value="modelValue"
      @focus="triggerRef?.focus()"
    />
    <button
      :id="id"
      ref="triggerRef"
      type="button"
      class="site-date-trigger"
      aria-haspopup="dialog"
      :aria-controls="popupId"
      :aria-expanded="open"
      :aria-label="ariaLabel"
      :aria-disabled="disabled ? 'true' : undefined"
      :disabled="disabled"
      @pointerdown="onTriggerPointerDown"
      @click.prevent.stop="onTriggerClick"
      @keydown="onTriggerKeyDown"
    >
      <span class="site-date-value" :class="{ 'is-placeholder': !modelValue }">{{ modelValue || placeholder }}</span>
      <UiIcon name="cal" />
    </button>
    <div
      :id="popupId"
      ref="popupRef"
      class="dropdown-popup site-date-menu"
      role="dialog"
      popover="auto"
      :aria-label="ariaLabel"
      @mousedown.prevent
      @toggle="onToggle"
    >
      <div class="calendar-content">
        <div class="calendar-heading">
          <button type="button" class="iconbtn" aria-label="上个月" @click="viewMonth = shiftMonth(viewMonth, -1); positionMenu()">
            <UiIcon name="left" />
          </button>
          <b>{{ heading }}</b>
          <button type="button" class="iconbtn" aria-label="下个月" @click="viewMonth = shiftMonth(viewMonth, 1); positionMenu()">
            <UiIcon name="chevr" />
          </button>
        </div>
        <div class="calendar-grid">
          <span v-for="weekday in '一二三四五六日'" :key="weekday" class="calendar-weekday" aria-hidden="true">{{ weekday }}</span>
          <div
            v-for="cell in cells"
            :key="cell.date"
            class="calendar-cell"
            :class="{ 'calendar-edge': cell.selected }"
          >
            <button
              type="button"
              :aria-label="cell.date"
              :aria-pressed="cell.selected"
              :aria-current="cell.isToday ? 'date' : undefined"
              :disabled="cell.disabled"
              :class="{ 'calendar-other-month': cell.otherMonth }"
              @click.stop="applyDate(cell.date)"
            >
              {{ cell.dayNum }}
            </button>
          </div>
        </div>
        <div class="calendar-footer">
          <button type="button" class="linkbtn" :disabled="todayDisabled" @click.stop="applyDate(today)">今天</button>
          <button v-if="!required && modelValue" type="button" class="linkbtn" @click.stop="applyDate('')">清除</button>
        </div>
      </div>
    </div>
  </span>
</template>
