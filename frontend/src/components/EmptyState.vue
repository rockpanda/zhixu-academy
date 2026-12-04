<script setup>
import { computed } from "vue";
import Button from "./Button.vue";
import { icon } from "../icons.js";

const props = defineProps({
  level: { type: String, default: "page" },
  title: { type: String, required: true },
  description: { type: String, default: "" },
  iconName: { type: String, default: "book" },
  action: { type: Object, default: null },
});

const iconHtml = computed(() => icon(props.iconName));
</script>

<template>
  <div v-if="level === 'page'" class="empty">
    <span v-html="iconHtml" />
    <p>{{ title }}</p>
    <p v-if="description" class="footnote">{{ description }}</p>
    <Button v-if="action" variant="secondary" :href="action.href || undefined" @click="action.onClick?.($event)">
      {{ action.label }}
    </Button>
  </div>
  <p v-else class="empty-inline" :class="{ 'is-action': action }">
    <span v-if="iconName" class="home-board-mark" v-html="iconHtml" />
    <span>{{ title }}</span>
    <Button v-if="action" variant="secondary" :href="action.href || undefined" @click="action.onClick?.($event)">
      {{ action.label }}
    </Button>
  </p>
</template>
