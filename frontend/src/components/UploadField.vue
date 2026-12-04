<script setup>
defineProps({
  id: { type: String, required: true },
  accept: { type: String, default: "" },
  multiple: { type: Boolean, default: false },
  label: { type: String, default: "选择文件" },
  bare: { type: Boolean, default: false },
});
</script>

<template>
  <input v-if="bare" :id="id" type="file" hidden :accept="accept" :multiple="multiple">
  <label v-else class="btn">
    <slot>{{ label }}</slot>
    <input :id="id" type="file" hidden :accept="accept" :multiple="multiple">
  </label>
</template>
