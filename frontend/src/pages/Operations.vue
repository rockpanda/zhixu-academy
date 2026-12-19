<script setup lang="ts">
import { computed, reactive, ref, watch } from 'vue'
import { academyApi } from '../api/client'
import type { Announcement } from '../api/types'
import { newId } from '../domain/editor'
import { useSessionStore } from '../stores/session'
import EmptyState from '../components/EmptyState.vue'
import PageHeader from '../components/PageHeader.vue'
import UiBanner from '../components/UiBanner.vue'
import UiButton from '../components/UiButton.vue'
import UiCell from '../components/UiCell.vue'
import UiCheck from '../components/UiCheck.vue'
import UiDialog from '../components/UiDialog.vue'
import UiDialogFooter from '../components/UiDialogFooter.vue'
import UiField from '../components/UiField.vue'
import UiPagination from '../components/UiPagination.vue'
import UiRowActions from '../components/UiRowActions.vue'
import UiSelect from '../components/UiSelect.vue'

const session = useSessionStore()
const snapshot = computed(() => session.snapshot)
const announcements = computed(() => snapshot.value?.state.announcements || [])

const page = ref(1)
const paged = computed(() => announcements.value.slice((page.value - 1) * 12, page.value * 12))
watch(
  () => announcements.value.length,
  total => {
    page.value = Math.min(page.value, Math.max(1, Math.ceil(total / 12)))
  },
)

const dialog = ref<'edit' | 'remove' | null>(null)
const target = ref<Announcement | null>(null)
const busy = ref(false)
const error = ref('')
const feedback = ref('')

const form = reactive({
  id: '',
  revision: 0,
  title: '',
  content: '',
  audience: '全公司',
  pinned: false,
  published: false,
})

function openEdit(item: Announcement | null = null) {
  target.value = item
  error.value = ''
  Object.assign(form, {
    id: item?.id || newId(),
    revision: item?.revision ?? 0,
    title: item?.title || '',
    content: item?.content || '',
    audience: item?.audience || '全公司',
    pinned: item?.pinned ?? false,
    published: item?.published ?? false,
  })
  dialog.value = 'edit'
}

function openRemove(item: Announcement) {
  target.value = item
  error.value = ''
  dialog.value = 'remove'
}

async function submit() {
  if (busy.value || !dialog.value) return
  error.value = ''
  feedback.value = ''
  busy.value = true
  try {
    if (dialog.value === 'remove' && target.value) {
      await academyApi.saveAnnouncement({
        id: target.value.id,
        revision: target.value.revision,
        remove: true,
      })
      feedback.value = '公告已删除'
    } else {
      await academyApi.saveAnnouncement({
        id: form.id,
        revision: form.revision,
        title: form.title,
        content: form.content,
        audience: form.audience,
        pinned: form.pinned,
        published: form.published,
      })
      feedback.value = '公告已保存'
    }
    dialog.value = null
    await session.load()
  } catch (reason) {
    error.value = reason instanceof Error ? reason.message : '操作失败，请重试。'
  } finally {
    busy.value = false
  }
}
</script>

<template>
  <template v-if="snapshot">
    <PageHeader title="运营管理" description="向学员发布公告。">
      <UiButton primary icon="plus" :disabled="!!session.error" @click="openEdit(null)">新建公告</UiButton>
    </PageHeader>

    <UiBanner v-if="feedback">{{ feedback }}</UiBanner>

    <section class="panel pad platform-section">
      <div class="sec-title"><h2>公告 <span class="count">{{ announcements.length }}</span></h2></div>

      <template v-if="paged.length">
        <div class="tablewrap">
          <table class="mobile-table mobile-records" role="table">
            <thead>
              <tr>
                <th>标题</th>
                <th>受众</th>
                <th>状态</th>
                <th>更新时间</th>
                <th>操作</th>
              </tr>
            </thead>
            <tbody>
              <tr v-for="item in paged" :key="item.id" role="row">
                <UiCell><strong>{{ item.title }}</strong></UiCell>
                <UiCell label="受众">{{ item.audience }}</UiCell>
                <UiCell label="状态">
                  <span class="chip" :class="item.published ? 'success' : 'neutral'">
                    {{ item.published ? '已发布' : '草稿' }}
                  </span>
                  <span v-if="item.pinned" class="chip">置顶</span>
                </UiCell>
                <UiCell label="更新时间">{{ item.updated }}</UiCell>
                <UiCell>
                  <UiRowActions :label="item.title">
                    <UiButton icon="edit" @click="openEdit(item)">编辑</UiButton>
                    <UiButton icon="trash" danger @click="openRemove(item)">删除</UiButton>
                  </UiRowActions>
                </UiCell>
              </tr>
            </tbody>
          </table>
        </div>
        <UiPagination :page="page" :total="announcements.length" :page-size="12" @change="page = $event" />
      </template>
      <EmptyState v-else message="暂无公告。" />
    </section>

    <UiDialog
      v-if="dialog"
      :title="dialog === 'remove' ? '删除公告' : target ? '编辑公告' : '新建公告'"
      :busy="busy"
      @close="dialog = null"
    >
      <form class="platform-form" @submit.prevent="submit">
        <div v-if="dialog === 'remove' && target" class="confirmation-impact">
          <strong>{{ target.title }}</strong>
          <p>删除后公告会从公告列表移除，受众不会再收到此公告。此前已送达的通知保留。</p>
        </div>
        <template v-else>
          <UiField label="标题">
            <input v-model="form.title" maxlength="80" required />
          </UiField>
          <UiField label="正文">
            <textarea v-model="form.content" maxlength="3000" rows="5" required />
          </UiField>
          <UiField label="可见范围">
            <UiSelect
              v-model="form.audience"
              aria-label="可见范围"
              :options="[
                { value: '全公司', label: '全公司' },
                ...snapshot.depts.map(dept => ({ value: dept, label: dept })),
              ]"
            />
          </UiField>
          <UiCheck v-model="form.pinned" label="首页置顶" />
          <UiCheck v-model="form.published" label="发布公告并通知受众" />
        </template>
        <UiBanner v-if="error" tone="danger">{{ error }}</UiBanner>
        <UiDialogFooter
          :label="dialog === 'remove' ? '确认删除' : '保存公告'"
          :busy="busy"
          :danger="dialog === 'remove'"
          @cancel="dialog = null"
        />
      </form>
    </UiDialog>
  </template>
</template>
