<script setup>
import { icon } from "../icons.js";

defineProps({
  label: { type: String, required: true },
  value: { type: [String, Number], required: true },
  detail: { type: String, default: "" },
  iconName: { type: String, default: "" },
  href: { type: String, default: "" },
  lead: { type: Boolean, default: false },
  kind: { type: String, default: "report" },
});
</script>

<template>
  <a v-if="kind === 'overview'" class="panel overview-stat" :class="{ 'is-lead': lead }" :href="href">
    <span><span v-if="iconName" v-html="icon(iconName)" />{{ label }}</span>
    <strong>{{ value }}</strong>
    <small v-if="detail">{{ detail }}</small>
  </a>
  <div v-else class="stat">
    <small>{{ label }}</small>
    <strong>{{ value }}</strong>
  </div>
</template>
