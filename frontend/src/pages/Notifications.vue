<script setup lang="ts">
import { computed, ref } from 'vue'
import { useSessionStore } from '../stores/session'
import PageHeader from '../components/PageHeader.vue'
import UiButton from '../components/UiButton.vue'
import UiIcon from '../components/UiIcon.vue'
import UiBanner from '../components/UiBanner.vue'
import EmptyState from '../components/EmptyState.vue'

const session = useSessionStore()
const notices = computed(() => session.snapshot?.state.notices ?? [])
const saving = ref(false)
const error = ref('')
async function mark(id: string | null) {
  if (saving.value) return
  saving.value = true
  error.value = ''
  try {
    await session.readNotice(id)
  } catch (reason) {
    error.value = reason instanceof Error ? reason.message : '保存失败。'
  } finally {
    saving.value = false
  }
}
</script>

<template>
  <PageHeader title="通知中心" description="查看任务指派、课程更新和学习提醒。">
    <UiButton v-if="session.unread" icon="check" :disabled="saving" @click="mark(null)">全部标为已读</UiButton>
  </PageHeader>
  <div class="panel pad" :aria-busy="saving">
    <UiBanner v-if="error" tone="danger">{{ error }}</UiBanner>
    <div v-for="notice in notices" :key="notice.id" class="row">
      <span class="tileicon"><UiIcon name="notice" /></span>
      <div class="grow">
        <h3>{{ notice.title }} <span v-if="!notice.read" class="chip">未读</span></h3>
        <p>{{ notice.body }}</p><small>{{ notice.date }}</small>
      </div>
      <button v-if="!notice.read" type="button" class="linkbtn" :disabled="saving" @click="mark(notice.id)">标为已读</button>
    </div>
    <EmptyState v-if="!notices.length" message="暂无通知。" />
  </div>
</template>
