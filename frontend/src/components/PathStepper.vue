<script setup>
defineProps({
  steps: { type: Array, default: () => [] },
  current: { type: Number, default: 0 },
  interactive: { type: Boolean, default: false },
  label: { type: String, default: "步骤" },
});
</script>

<template>
  <nav class="steps" :aria-label="label">
    <button
      v-for="(step, index) in steps"
      :key="step"
      type="button"
      class="step"
      :class="{ sel: index === current }"
      :aria-current="index === current ? 'step' : undefined"
      :data-act="interactive ? 'ed-jump' : undefined"
      :data-val="interactive ? index : undefined"
      :disabled="!interactive"
    >
      {{ index + 1 }}. {{ step }}
    </button>
  </nav>
</template>
