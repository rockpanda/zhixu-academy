<script setup>
import { computed } from "vue";
import { ui } from "../bridge.js";

const props = defineProps({
  view: { type: String, required: true },
});

const html = computed(() => {
  ui.tick;
  const id = ui.id;
  const section = ui.ch;
  if (props.view === "editor-list") return window.editorView();
  if (props.view === "editor-detail") return window.adminCourseDetails(id);
  if (props.view === "learn") return window.learningView(id, section);
  if (props.view === "resources") return window.resourcesView();
  if (props.view === "audit") return window.auditLogView();
  if (props.view === "site") return window.siteSettingsView();
  if (props.view === "dingtalk") return window.dingtalkSettingsView();
  return "";
});
</script>

<template>
  <div class="zx-hosted" :key="ui.tick" v-html="html" />
</template>
