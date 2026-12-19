<script setup lang="ts">
import { computed } from 'vue'
import UiIcon from './UiIcon.vue'
import { pageNumbers } from '../domain/pagination'
const props = defineProps<{ page: number; total: number; pageSize: number; disabled?: boolean }>()
const emit = defineEmits<{ change: [page: number] }>()
const pages = computed(() => Math.max(1, Math.ceil(props.total / props.pageSize)))
const numbers = computed(() => pageNumbers(props.page, props.total, props.pageSize))
</script>

<template>
  <nav v-if="pages > 1" class="list-pagination" aria-label="列表分页">
    <span class="list-page-summary" aria-live="polite">
      {{ (page - 1) * pageSize + 1 }}–{{ Math.min(page * pageSize, total) }} / 共 {{ total }} 条
    </span>
    <div class="list-page-buttons">
      <button type="button" class="list-page-button" aria-label="第一页" :disabled="disabled || page === 1" @click="emit('change', 1)">«</button>
      <button type="button" class="list-page-button" aria-label="上一页" :disabled="disabled || page === 1" @click="emit('change', page - 1)"><UiIcon name="left" /></button>
      <button v-for="number in numbers" :key="number" type="button" class="list-page-button" :aria-label="`第 ${number} 页`" :aria-current="number === page ? 'page' : undefined" :disabled="disabled" @click="emit('change', number)">{{ number }}</button>
      <button type="button" class="list-page-button" aria-label="下一页" :disabled="disabled || page === pages" @click="emit('change', page + 1)"><UiIcon name="chevr" /></button>
      <button type="button" class="list-page-button" aria-label="最后一页" :disabled="disabled || page === pages" @click="emit('change', pages)">»</button>
    </div>
  </nav>
</template>
