<script setup>
import { computed } from "vue";
import { ui } from "../bridge.js";
import Badge from "../components/Badge.vue";
import Button from "../components/Button.vue";
import EmptyState from "../components/EmptyState.vue";
import PageHeader from "../components/PageHeader.vue";
import { icon } from "../icons.js";

const notices = computed(() => {
  ui.tick;
  return window.zhixu.state.notices || [];
});
</script>

<template>
  <PageHeader title="通知中心" description="查看任务指派、课程更新和学习提醒。">
    <Button data-act="read-all"><span v-html="icon('check')" />全部标为已读</Button>
  </PageHeader>
  <div class="panel pad">
    <div v-for="item in notices" :key="item.id" class="row">
      <span class="tileicon" v-html="icon('notice')" />
      <div class="grow">
        <h3>{{ item.title }} <Badge v-if="!item.read" text="未读" /></h3>
        <p>{{ item.body }}</p>
        <small>{{ item.date }}</small>
      </div>
      <Button v-if="!item.read" variant="text" data-act="read" :data-id="item.id">标为已读</Button>
    </div>
    <EmptyState v-if="!notices.length" level="page" icon-name="notice" title="还没有通知" />
  </div>
</template>
