<script setup>
import { computed } from "vue";

const props = defineProps({
  value: { type: Number, default: 0 },
  labeled: { type: Boolean, default: false },
  label: { type: String, default: "进度" },
});

const width = computed(() => `${Math.max(0, Math.min(100, Number(props.value) || 0))}%`);
</script>

<template>
  <div v-if="labeled" class="progressline">
    <span class="track" role="progressbar" :aria-label="label" aria-valuemin="0" aria-valuemax="100" :aria-valuenow="value">
      <i :style="{ width }" />
    </span>
    <small>{{ value }}%</small>
  </div>
  <div v-else class="track" role="progressbar" :aria-label="label" aria-valuemin="0" aria-valuemax="100" :aria-valuenow="value">
    <i :style="{ width }" />
  </div>
</template>
