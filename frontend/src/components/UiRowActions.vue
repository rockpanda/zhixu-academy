<script setup lang="ts">
import { onBeforeUnmount, onMounted, ref, useId } from 'vue'
import UiIcon from './UiIcon.vue'

defineProps<{ label: string }>()

const id = useId()
const trigger = ref<HTMLButtonElement>()
const popup = ref<HTMLElement>()

function position() {
  const menu = popup.value
  const button = trigger.value
  if (!menu || !button) return
  if (!menu.matches(':popover-open')) {
    delete menu.dataset.positioned
    return
  }
  const rect = button.getBoundingClientRect()
  const gap = 6
  const edge = 8
  const below = document.documentElement.clientHeight - rect.bottom - gap - edge
  const above = rect.top - gap - edge
  menu.style.maxHeight = `${Math.max(0, Math.min(280, Math.max(below, above)))}px`
  menu.style.left = `${Math.max(edge, Math.min(rect.right - menu.offsetWidth, document.documentElement.clientWidth - menu.offsetWidth - edge))}px`
  menu.style.top = `${Math.max(edge, menu.offsetHeight <= below || below >= above ? rect.bottom + gap : rect.top - gap - menu.offsetHeight)}px`
  menu.dataset.positioned = ''
}

function hide() {
  if (popup.value?.matches(':popover-open')) popup.value.hidePopover()
}

function scrolled(event: Event) {
  if (event.target instanceof Node && popup.value?.contains(event.target)) return
  hide()
}

function select(event: MouseEvent) {
  if (!(event.target instanceof Element) || !event.target.closest('a,button:not(:disabled)')) return
  hide()
  trigger.value?.focus({ preventScroll: true })
}

onMounted(() => {
  document.addEventListener('scroll', scrolled, true)
  window.addEventListener('resize', hide)
})

onBeforeUnmount(() => {
  document.removeEventListener('scroll', scrolled, true)
  window.removeEventListener('resize', hide)
})
</script>

<template>
  <button
    ref="trigger"
    class="btn row-action-trigger"
    type="button"
    :popovertarget="id"
    :aria-label="`${label}的更多操作`"
  >
    更多<UiIcon name="down" />
  </button>
  <div
    :id="id"
    ref="popup"
    class="dropdown-popup row-action-menu"
    popover="auto"
    @toggle="position"
    @click="select"
  >
    <slot />
  </div>
</template>
