<script setup lang="ts">
import { onBeforeUnmount, onMounted, ref } from 'vue'
import { useSessionStore } from '../stores/session'

const session = useSessionStore()
const timeFormat = new Intl.DateTimeFormat('zh-CN', {
  timeZone: 'Asia/Shanghai',
  hour: '2-digit',
  minute: '2-digit',
  hourCycle: 'h23',
})

function buildLabel(): string {
  const user = session.snapshot?.user
  const name = user?.name || '学员'
  const id = user?.id || '在线学习'
  return `${name} · ${id} · ${timeFormat.format(new Date())}`
}

const label = ref(buildLabel())
let timer: number | undefined

onMounted(() => {
  timer = window.setInterval(() => {
    label.value = buildLabel()
  }, 15000)
})

onBeforeUnmount(() => {
  if (timer !== undefined) window.clearInterval(timer)
})
</script>

<template>
  <div class="learning-watermark" aria-hidden="true">
    <span v-for="n in 5" :key="n" class="watermark-mark">{{ label }}</span>
  </div>
</template>
