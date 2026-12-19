<script setup lang="ts">
import { computed, ref, watch } from 'vue'
import type { AcademyState, Chapter, Course, LessonNote } from '../api/types'
import { academyApi } from '../api/client'
import { newId } from '../domain/editor'
import { formatNoteTime, notesForChapter } from '../domain/study'
import UiBanner from './UiBanner.vue'
import UiButton from './UiButton.vue'
import UiField from './UiField.vue'

const props = defineProps<{
  course: Course
  chapter: Chapter
  state: AcademyState
}>()

const emit = defineEmits<{
  noteSaved: [payload: { key: string; note: LessonNote }]
}>()

const activeTab = ref<'笔记' | '资料'>('笔记')
const noteDraft = ref('')
const saving = ref(false)
const savedIndicator = ref(false)
const noteError = ref('')
const pendingRequest = ref<{ key: string; value: string; requestId: string } | null>(null)
const downloading = ref(false)
const downloadError = ref('')

const noteKey = computed(() => `${props.course.id}:${props.chapter.id}`)
const notes = computed(() => notesForChapter(props.state, props.course.id, props.chapter.id))
const allowVideoDownload = computed(() => Boolean(props.course.download && props.state.siteSettings?.videoDownload !== false))

watch(noteKey, () => {
  activeTab.value = '笔记'
  noteDraft.value = ''
  noteError.value = ''
  savedIndicator.value = false
  pendingRequest.value = null
  downloadError.value = ''
})

watch(noteDraft, () => {
  noteError.value = ''
  if (noteDraft.value.trim()) savedIndicator.value = false
})

const statusState = computed(() => {
  if (noteError.value) return 'error'
  if (savedIndicator.value && !noteDraft.value.trim()) return 'saved'
  return ''
})

const statusText = computed(() => {
  if (noteError.value) return noteError.value
  if (saving.value) return '正在保存…'
  if (noteDraft.value.trim()) return '有未保存的笔记'
  if (savedIndicator.value) return '已保存'
  return ''
})

async function saveNote() {
  const value = noteDraft.value.trim()
  if (saving.value || !value) return
  const key = noteKey.value
  const requestId =
    pendingRequest.value?.key === key && pendingRequest.value.value === value
      ? pendingRequest.value.requestId
      : newId()
  pendingRequest.value = { key, value, requestId }
  saving.value = true
  noteError.value = ''
  try {
    const result = await academyApi.saveNote({
      course: props.course.id,
      chapter: props.chapter.id,
      value,
      requestId,
    })
    emit('noteSaved', {
      key,
      note: { id: result.id, value: result.value, savedAt: result.savedAt },
    })
    if (pendingRequest.value?.key === key && pendingRequest.value.requestId === requestId) {
      pendingRequest.value = null
    }
    if (noteKey.value === key && noteDraft.value.trim() === value) {
      noteDraft.value = ''
      savedIndicator.value = true
    }
  } catch (error) {
    noteError.value = error instanceof Error && error.message ? error.message : '笔记保存失败，请重试。'
  } finally {
    saving.value = false
  }
}

async function downloadVideo() {
  if (props.chapter.kind !== 'video' || !allowVideoDownload.value || downloading.value) return
  downloading.value = true
  downloadError.value = ''
  try {
    const url = props.chapter.asset
      ? `/api/media/${encodeURIComponent(props.chapter.asset)}?download=1`
      : props.chapter.src
        ? `/${props.chapter.src.replace(/^\/+/, '')}?download=1`
        : ''
    if (!url) throw new Error('无法读取本节视频')
    const response = await fetch(url, { credentials: 'same-origin' })
    if (!response.ok) throw new Error('无法读取本节视频')
    const blob = await response.blob()
    const objectUrl = URL.createObjectURL(blob)
    const link = document.createElement('a')
    link.href = objectUrl
    link.download = props.chapter.filename || `${props.chapter.title}.webm`
    document.body.append(link)
    link.click()
    link.remove()
    window.setTimeout(() => URL.revokeObjectURL(objectUrl), 2500)
  } catch {
    downloadError.value = '无法读取本节视频'
  } finally {
    downloading.value = false
  }
}
</script>

<template>
  <section class="panel pad learn-bottom">
    <div class="tabbar" role="group" aria-label="课程笔记与资料">
      <button
        v-for="label in (['笔记', '资料'] as const)"
        :key="label"
        type="button"
        class="tab"
        :class="{ sel: activeTab === label }"
        :aria-pressed="activeTab === label"
        :aria-controls="label === '笔记' ? 'learning-notes' : 'learning-materials'"
        @click="activeTab = label"
      >
        {{ label }}
      </button>
    </div>

    <div id="learning-notes" :hidden="activeTab !== '笔记'">
      <UiField label="新增笔记">
        <textarea
          id="note"
          v-model="noteDraft"
          placeholder="记下本节学习要点…"
          maxlength="8000"
        />
      </UiField>
      <div class="actions note-actions">
        <UiButton icon="save" :disabled="saving || !noteDraft.trim()" @click="saveNote">保存笔记</UiButton>
        <span class="footnote note-save-status" role="status" :data-state="statusState">{{ statusText }}</span>
      </div>
      <section class="note-history" aria-labelledby="note-history-title">
        <h3 id="note-history-title">本节笔记记录</h3>
        <ol v-if="notes.length" id="note-history" class="note-list">
          <li v-for="note in notes" :key="note.id">
            <span class="note-time">
              <time v-if="note.savedAt" :datetime="note.savedAt">{{ formatNoteTime(note.savedAt) }}</time>
              <template v-else>历史笔记</template>
            </span>
            <p>{{ note.value }}</p>
          </li>
        </ol>
        <p v-else id="note-history" class="footnote">暂无笔记</p>
      </section>
    </div>

    <div id="learning-materials" :hidden="activeTab !== '资料'">
      <p v-if="chapter.kind === 'slides'" class="footnote">PPT 课件仅支持在线预览。</p>
      <template v-else-if="allowVideoDownload">
        <p class="footnote">本课程允许下载视频。</p>
        <div class="actions">
          <UiButton icon="download" :disabled="downloading" @click="downloadVideo">
            {{ downloading ? '正在准备下载…' : '下载视频' }}
          </UiButton>
        </div>
        <UiBanner v-if="downloadError" tone="danger">{{ downloadError }}</UiBanner>
      </template>
      <p v-else class="footnote">讲师已设置为仅在线播放。</p>
    </div>
  </section>
</template>
