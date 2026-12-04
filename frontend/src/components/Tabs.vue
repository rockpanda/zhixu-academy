<script setup>
defineProps({
  kind: { type: String, default: "page" },
  modelValue: { type: String, default: "" },
  options: { type: Array, required: true },
  label: { type: String, default: "分页" },
});
defineEmits(["update:modelValue"]);
</script>

<template>
  <div v-if="kind === 'pill'" class="sectabs" role="group" :aria-label="label">
    <button
      v-for="item in options"
      :key="item.value"
      type="button"
      class="pill"
      :class="{ sel: item.value === modelValue }"
      :aria-pressed="item.value === modelValue"
      @click="$emit('update:modelValue', item.value)"
    >
      {{ item.label }}
    </button>
  </div>
  <div v-else class="tabbar" role="tablist" :aria-label="label">
    <button
      v-for="item in options"
      :key="item.value"
      type="button"
      class="tab"
      :class="{ sel: item.value === modelValue }"
      role="tab"
      :aria-selected="item.value === modelValue"
      @click="$emit('update:modelValue', item.value)"
    >
      {{ item.label }}
    </button>
  </div>
</template>
