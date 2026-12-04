<script setup>
import Button from "./Button.vue";
import { icon } from "../icons.js";

defineProps({
  items: { type: Array, default: () => [] },
});
</script>

<template>
  <section class="panel home-board">
    <div class="sec-title">
      <h2>通知公告</h2>
      <Button variant="text" href="#/notifications">通知中心<span v-html="icon('chevr')" /></Button>
    </div>
    <div class="home-board-list">
      <p v-if="!items.length" class="home-board-empty">
        <span class="home-board-mark" v-html="icon('notice')" />暂无公告。
      </p>
      <component
        :is="item.href ? 'a' : 'button'"
        v-for="item in items"
        :key="item.id"
        class="home-news-item"
        :href="item.href || undefined"
        :type="item.href ? undefined : 'button'"
        :data-act="item.action ? 'bulletin-view' : undefined"
        :data-id="item.action ? item.id : undefined"
      >
        <span class="home-news-copy">
          <b>{{ item.title }}</b>
          <span v-if="item.excerpt && item.excerpt !== item.title" class="home-news-excerpt">{{ item.excerpt }}</span>
        </span>
        <small>{{ item.date }}</small>
      </component>
    </div>
  </section>
</template>
