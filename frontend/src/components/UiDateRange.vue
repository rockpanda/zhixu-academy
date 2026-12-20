<script setup lang="ts">
import { computed, nextTick, onBeforeUnmount, onMounted, ref } from 'vue'
import { todayShanghai } from '../domain/courses'
import { addDaysShanghai } from '../domain/tasks'
import UiIcon from './UiIcon.vue'

const props = withDefaults(
  defineProps<{
    id?: string
    from: string
    to: string
    placeholder?: string
  }>(),
  {
    id: 'date-range',
    placeholder: '选择日期范围',
  },
)

const emit = defineEmits<{
  change: [payload: { from: string; to: string }]
}>()

const presets = ['今天', '近 7 天', '近 30 天', '本月', '上月']
const triggerRef = ref<HTMLButtonElement | null>(null)
const popupRef = ref<HTMLElement | null>(null)
const open = ref(false)
const draftFrom = ref('')
const draftTo = ref('')
const month = ref(todayShanghai().slice(0, 7))
const activePreset = ref(-1)

const label = computed(() => (props.from && props.to ? `${props.from} 至 ${props.to}` : ''))

function utcDate(value: string) {
  return new Date(`${value}T00:00:00Z`)
}

function shiftMonth(ym: string, delta: number): string {
  const date = utcDate(`${ym}-01`)
  date.setUTCMonth(date.getUTCMonth() + delta)
  return date.toISOString().slice(0, 7)
}

function addDays(iso: string, delta: number): string {
  const date = utcDate(iso)
  date.setUTCDate(date.getUTCDate() + delta)
  return date.toISOString().slice(0, 10)
}

const heading = computed(() => `${Number(month.value.slice(0, 4))} 年 ${Number(month.value.slice(5))} 月`)

const cells = computed(() => {
  const first = `${month.value}-01`
  const start = addDays(first, -((utcDate(first).getUTCDay() + 6) % 7))
  const today = todayShanghai()
  return Array.from({ length: 42 }, (_, index) => {
    const date = addDays(start, index)
    const edge = date === draftFrom.value || date === draftTo.value
    const middle = Boolean(draftFrom.value && draftTo.value && date > draftFrom.value && date < draftTo.value)
    return {
      date,
      dayNum: Number(date.slice(-2)),
      otherMonth: !date.startsWith(month.value),
      isToday: date === today,
      edge,
      middle,
      start: date === draftFrom.value,
      end: date === draftTo.value,
    }
  })
})

const countText = computed(() => {
  if (draftFrom.value && draftTo.value) {
    const days = Math.round((utcDate(draftTo.value).getTime() - utcDate(draftFrom.value).getTime()) / 86400000) + 1
    return `共 ${days} 天`
  }
  return draftFrom.value ? '请选择结束日期' : '请选择起始日期'
})

function positionMenu() {
  const menu = popupRef.value
  const trigger = triggerRef.value
  if (!menu || !trigger || !menu.matches(':popover-open')) return
  const rect = trigger.getBoundingClientRect()
  const vw = document.documentElement.clientWidth
  const vh = document.documentElement.clientHeight
  const gap = 8
  const edge = 8
  const below = vh - rect.bottom - gap - edge
  const above = rect.top - gap - edge
  menu.style.maxHeight = `${Math.max(260, Math.min(440, Math.max(below, above)))}px`
  const left = Math.max(edge, Math.min(rect.left, vw - menu.offsetWidth - edge))
  const top = menu.offsetHeight <= below || below >= above ? rect.bottom + gap : rect.top - gap - menu.offsetHeight
  menu.style.left = `${left}px`
  menu.style.top = `${Math.max(edge, top)}px`
  menu.dataset.positioned = ''
}

async function openMenu() {
  const menu = popupRef.value
  if (!menu) return
  draftFrom.value = props.from
  draftTo.value = props.to
  activePreset.value = -1
  month.value = (props.to || props.from || todayShanghai()).slice(0, 7)
  if (typeof menu.showPopover === 'function') menu.showPopover()
  open.value = true
  await nextTick()
  positionMenu()
}

function closeMenu() {
  const menu = popupRef.value
  if (!menu) return
  if (typeof menu.hidePopover === 'function' && menu.matches(':popover-open')) menu.hidePopover()
  open.value = false
  delete menu.dataset.positioned
}

function pickPreset(index: number) {
  const today = todayShanghai()
  const ym = today.slice(0, 7)
  const first = `${ym}-01`
  let from = today
  let to = today
  if (index === 1) from = addDaysShanghai(-6, today)
  else if (index === 2) from = addDaysShanghai(-29, today)
  else if (index === 3) {
    from = first
    to = addDays(`${shiftMonth(ym, 1)}-01`, -1)
  } else if (index === 4) {
    from = `${shiftMonth(ym, -1)}-01`
    to = addDays(first, -1)
  }
  draftFrom.value = from
  draftTo.value = to
  activePreset.value = index
  month.value = to.slice(0, 7)
}

function pickDay(date: string) {
  activePreset.value = -1
  if (!draftFrom.value || (draftFrom.value && draftTo.value)) {
    draftFrom.value = date
    draftTo.value = ''
    return
  }
  if (date < draftFrom.value) {
    draftTo.value = draftFrom.value
    draftFrom.value = date
  } else {
    draftTo.value = date
  }
}

function clear() {
  draftFrom.value = ''
  draftTo.value = ''
  activePreset.value = -1
  closeMenu()
  triggerRef.value?.focus({ preventScroll: true })
  emit('change', { from: '', to: '' })
}

function apply() {
  if (!draftFrom.value || !draftTo.value) return
  closeMenu()
  triggerRef.value?.focus({ preventScroll: true })
  emit('change', { from: draftFrom.value, to: draftTo.value })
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
  else void openMenu()
}

function onTriggerKeyDown(event: KeyboardEvent) {
  if (event.key === 'Escape' && open.value) {
    event.preventDefault()
    event.stopPropagation()
    closeMenu()
  } else if ((event.key === 'Enter' || event.key === ' ' || event.key === 'ArrowDown') && !open.value) {
    event.preventDefault()
    void openMenu()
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
  <div :id="id" class="report-range">
    <button
      ref="triggerRef"
      type="button"
      class="report-range-button"
      :data-active="Boolean(label)"
      aria-haspopup="dialog"
      :aria-expanded="open"
      :aria-controls="`${id}-calendar`"
      :aria-label="label ? `${placeholder} ${label}` : placeholder"
      @pointerdown="onTriggerPointerDown"
      @click.prevent.stop="onTriggerClick"
      @keydown="onTriggerKeyDown"
    >
      <UiIcon name="cal" />
      <span>{{ label || placeholder }}</span>
    </button>

    <div
      ref="popupRef"
      :id="`${id}-calendar`"
      class="dropdown-popup report-calendar"
      popover="auto"
      role="dialog"
      :aria-label="placeholder"
      @toggle="onToggle"
      @keydown.escape.stop.prevent="closeMenu(); triggerRef?.focus({ preventScroll: true })"
    >
      <div class="calendar-presets" aria-label="快捷日期">
        <button
          v-for="(presetLabel, index) in presets"
          :key="presetLabel"
          type="button"
          :aria-pressed="activePreset === index"
          @click="pickPreset(index)"
        >
          {{ presetLabel }}
        </button>
      </div>
      <div class="calendar-content">
        <div class="calendar-heading">
          <button type="button" class="iconbtn" aria-label="上个月" @click="month = shiftMonth(month, -1)">
            <UiIcon name="left" />
          </button>
          <b aria-live="polite">{{ heading }}</b>
          <button type="button" class="iconbtn" aria-label="下个月" @click="month = shiftMonth(month, 1)">
            <UiIcon name="chevr" />
          </button>
        </div>
        <div class="calendar-grid">
          <span v-for="weekday in '一二三四五六日'" :key="weekday" class="calendar-weekday" aria-hidden="true">
            {{ weekday }}
          </span>
          <div
            v-for="cell in cells"
            :key="cell.date"
            class="calendar-cell"
            :class="{
              'calendar-between': cell.middle,
              'calendar-edge': cell.edge,
              'calendar-start': cell.start,
              'calendar-end': cell.end,
            }"
          >
            <button
              type="button"
              :aria-label="cell.date"
              :aria-pressed="cell.edge || cell.middle"
              :aria-current="cell.isToday ? 'date' : undefined"
              :class="{ 'calendar-other-month': cell.otherMonth }"
              @click="pickDay(cell.date)"
            >
              {{ cell.dayNum }}
            </button>
          </div>
        </div>
        <div class="calendar-footer">
          <span class="calendar-count" aria-live="polite">{{ countText }}</span>
          <button type="button" class="linkbtn" @click="clear">清除</button>
          <button type="button" class="btn calendar-confirm" :disabled="!draftTo" @click="apply">确定</button>
        </div>
      </div>
    </div>
  </div>
</template>
