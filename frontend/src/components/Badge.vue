<script setup>
defineProps({
  text: { type: String, required: true },
  tone: { type: String, default: "" },
});
</script>

<template>
  <span class="chip" :class="tone">{{ text }}</span>
</template>
