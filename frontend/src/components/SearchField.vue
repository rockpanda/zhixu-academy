<script setup>
import { icon } from "../icons.js";
import Button from "./Button.vue";

defineProps({
  modelValue: { type: String, default: "" },
  kind: { type: String, default: "toolbar" },
  label: { type: String, default: "搜索" },
  placeholder: { type: String, default: "" },
});
const emit = defineEmits(["update:modelValue", "search"]);

function onInput(event) {
  emit("update:modelValue", event.target.value);
}
</script>

<template>
  <form v-if="kind === 'toolbar'" class="filter-query catalog-search" @submit.prevent="emit('search', modelValue)">
    <span v-html="icon('search')" />
    <input
      :value="modelValue"
      type="search"
      :aria-label="label"
      :placeholder="placeholder"
      autocomplete="off"
      @input="onInput"
    >
    <Button variant="primary" size="compact" type="submit" class="zx-search-btn">搜索</Button>
  </form>
  <div v-else class="list-search">
    <input
      :value="modelValue"
      type="search"
      :aria-label="label"
      :placeholder="placeholder"
      autocomplete="off"
      @input="onInput"
    >
  </div>
</template>
