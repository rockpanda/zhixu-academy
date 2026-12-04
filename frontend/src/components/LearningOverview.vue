<script setup>
import { icon } from "../icons.js";

defineProps({
  items: { type: Array, default: () => [] },
});
</script>

<template>
  <section class="panel home-glance" aria-label="学习概览">
    <div class="sec-title"><h2>学习概览</h2></div>
    <div class="home-glance-stats">
      <component
        :is="item.href ? 'a' : 'span'"
        v-for="item in items"
        :key="item.name"
        class="home-glance-stat"
        :href="item.href || undefined"
      >
        <span class="home-glance-label"><span v-html="icon(item.icon)" /><small>{{ item.name }}</small></span>
        <span class="home-glance-value"><b>{{ item.value }}</b><em>{{ item.unit }}</em></span>
      </component>
    </div>
  </section>
</template>
