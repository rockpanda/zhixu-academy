<script setup lang="ts">
import { computed, nextTick, onBeforeUnmount, onMounted, ref, watch } from 'vue'
import { onBeforeRouteLeave, onBeforeRouteUpdate, useRoute, useRouter } from 'vue-router'
import { academyApi } from '../api/client'
import type { Chapter, Course } from '../api/types'
import { uploadResource, videoDuration } from '../api/upload'
import { managedCourse } from '../domain/courses'
import { chapterFromResource, createDraft, editingDepartments, validateDraft } from '../domain/editor'
import { captureFrame } from '../domain/videoFrame'
import { useSessionStore } from '../stores/session'
import ChapterPreview from '../components/ChapterPreview.vue'
import CourseCard from '../components/CourseCard.vue'
import CourseCover from '../components/CourseCover.vue'
import CoverEditor from '../components/CoverEditor.vue'
import EmptyState from '../components/EmptyState.vue'
import PageHeader from '../components/PageHeader.vue'
import ResourcePicker from '../components/ResourcePicker.vue'
import UiBanner from '../components/UiBanner.vue'
import UiButton from '../components/UiButton.vue'
import UiCheck from '../components/UiCheck.vue'
import UiField from '../components/UiField.vue'
import UiIcon from '../components/UiIcon.vue'
import UiSelect from '../components/UiSelect.vue'

const session = useSessionStore()
const route = useRoute()
const router = useRouter()

const snapshot = computed(() => session.snapshot)
const existing = computed(() => snapshot.value?.state.courses?.find(course => course.id === route.params.id))
const fresh = computed(() => route.params.id === 'new')
const allowed = computed(() =>
  Boolean(snapshot.value && (fresh.value || (existing.value && managedCourse(existing.value, snapshot.value)))),
)

const draft = ref<Course | null>(null)
const step = ref(0)
const original = ref('')
const error = ref('')
const notice = ref('')
const saving = ref(false)
const uploading = ref(false)
const uploadPercent = ref(0)

const steps = ['基本信息与范围', '章节与封面', '预览与发布']
const departments = computed(() => (snapshot.value ? editingDepartments(snapshot.value, existing.value) : []))
const canPublish = computed(() => Boolean(snapshot.value?.state.permissions.includes('course.publish')))

const mediaInput = ref<HTMLInputElement>()
const captionInput = ref<HTMLInputElement>()
const captionIndex = ref(-1)
const picker = ref(false)
const replaceIndex = ref(-1)
const preview = ref<Chapter | null>(null)
const coverOpen = ref(false)
let controller: AbortController | undefined

function initialize() {
  if (snapshot.value && allowed.value) {
    draft.value = createDraft(snapshot.value, existing.value)
    original.value = JSON.stringify(draft.value)
    step.value = route.params.section === 'chapters' ? 1 : 0
    error.value = ''
    notice.value = ''
    if (step.value === 1 && route.params.chapter) {
      void nextTick(() => document.getElementById(`chapter-title-${route.params.chapter}`)?.focus())
    }
  } else {
    draft.value = null
  }
}

watch(() => route.params.id, initialize, { immediate: true })

const dirty = computed(() => Boolean(draft.value && JSON.stringify(draft.value) !== original.value))
function canLeave() {
  return !saving.value && !uploading.value && (!dirty.value || window.confirm('课程有未保存的修改，是否离开？'))
}
onBeforeRouteLeave(canLeave)
onBeforeRouteUpdate((to, from) => to.params.id === from.params.id || canLeave())

function protect(event: BeforeUnloadEvent) {
  if (dirty.value || uploading.value || saving.value) {
    event.preventDefault()
    event.returnValue = ''
  }
}
onMounted(() => window.addEventListener('beforeunload', protect))
onBeforeUnmount(() => {
  controller?.abort()
  window.removeEventListener('beforeunload', protect)
})

function toggleTag(tag: string, on: boolean) {
  if (!draft.value) return
  const tags = draft.value.tags || []
  if (on && tags.length >= 10) {
    error.value = '请最多选择 10 个课程标签。'
    return
  }
  draft.value.tags = on ? [...new Set([...tags, tag])] : tags.filter(item => item !== tag)
}

function move(index: number, delta: -1 | 1) {
  if (!draft.value) return
  const target = index + delta
  const chapters = draft.value.chapters
  if (target < 0 || target >= chapters.length) return
  ;[chapters[index], chapters[target]] = [chapters[target], chapters[index]]
}

function openPicker(index = -1) {
  replaceIndex.value = index
  picker.value = true
}

function prefillTitleIfEmpty(chapters: Chapter[]) {
  if (!draft.value || draft.value.title.trim() || !chapters[0]?.title) return
  draft.value.title = chapters[0].title.slice(0, 60)
}

function selected(chapters: Chapter[]) {
  if (!draft.value) return
  if (replaceIndex.value >= 0 && chapters[0]) {
    const previous = draft.value.chapters[replaceIndex.value]
    if (previous) draft.value.chapters.splice(replaceIndex.value, 1, { ...chapters[0], title: previous.title })
  } else if (draft.value.chapters.length + chapters.length <= 200) {
    draft.value.chapters.push(...chapters)
    prefillTitleIfEmpty(chapters)
  } else {
    error.value = '最多可以添加 200 个章节。'
  }
  picker.value = false
}

async function uploadFiles(event: Event, caption = false) {
  const input = event.target as HTMLInputElement
  const files = Array.from(input.files || [])
  input.value = ''
  if (!draft.value || !files.length || uploading.value) return
  const current = draft.value
  const request = new AbortController()
  controller = request
  uploading.value = true
  error.value = ''
  notice.value = ''
  const errors: string[] = []
  try {
    for (const [index, file] of files.entries()) {
      if (request.signal.aborted) break
      uploadPercent.value = 0
      notice.value = `正在上传 (${index + 1}/${files.length})：${file.name}`
      try {
        if (caption) {
          if (!/\.vtt$/i.test(file.name) || file.size > 1024 ** 2) throw new Error('请选择 1 MB 以内的 VTT 字幕。')
          const item = await uploadResource(file, request.signal, p => (uploadPercent.value = p))
          if (current.chapters[captionIndex.value]) current.chapters[captionIndex.value].captions = item.id
          continue
        }
        if (current.chapters.length >= 200) throw new Error('最多可以添加 200 个章节。')
        const ext = file.name.split('.').pop()?.toLowerCase() || ''
        const video = ['mp4', 'webm'].includes(ext)
        const slides = ext === 'pptx' || (ext === 'pdf' && snapshot.value?.supportsConversion)
        if (!video && !slides) throw new Error('请选择支持的课件格式。')
        if (file.size > (snapshot.value?.courseUploadMaxBytes || 1024 ** 3)) throw new Error('超过上传上限。')
        const duration = video && !snapshot.value?.supportsConversion ? await videoDuration(file) : undefined
        const uploaded = await uploadResource(file, request.signal, p => (uploadPercent.value = p), duration)
        const chapter = chapterFromResource(
          {
            kind: video ? 'video' : 'slides',
            duration: uploaded.duration ?? duration,
            slides: uploaded.slides,
            pptImages: uploaded.pptImages,
          },
          uploaded.id,
          file.name,
        )
        if (video && uploaded.status !== 'queued') {
          const source = URL.createObjectURL(file)
          try {
            const blob = await captureFrame(source)
            chapter.poster = (
              await uploadResource(new File([blob], 'course-frame.jpg', { type: 'image/jpeg' }), request.signal, () => {})
            ).id
          } catch {
            // Optional frame extraction failure should not block upload.
          } finally {
            URL.revokeObjectURL(source)
          }
        }
        if (!request.signal.aborted) {
          current.chapters.push(chapter)
          prefillTitleIfEmpty([chapter])
        }
      } catch (reason) {
        if (!request.signal.aborted) errors.push(`${file.name}：${(reason as Error).message}`)
      }
    }
    if (!request.signal.aborted) {
      notice.value = '资源处理完成。'
      error.value = errors.join('；')
    }
  } finally {
    uploading.value = false
  }
}

function pickCaption(index: number) {
  captionIndex.value = index
  captionInput.value?.click()
}

function goStep(index: number) {
  error.value = ''
  step.value = index
}

function next() {
  error.value = ''
  step.value = Math.min(2, step.value + 1)
}

async function save(publish: boolean) {
  if (!draft.value || saving.value || uploading.value) return
  error.value = validateDraft(draft.value, publish)
  if (error.value) {
    if (!draft.value.title.trim() || !draft.value.author.trim()) step.value = 0
    else if (draft.value.chapters.length === 0 || draft.value.chapters.some(ch => !ch.title.trim())) step.value = 1
    return
  }
  saving.value = true
  try {
    const courseId = draft.value.id
    const result = await academyApi.saveCourse(JSON.parse(JSON.stringify(draft.value)), publish)
    original.value = JSON.stringify(draft.value)
    await session.load()
    saving.value = false
    await router.push({
      name: 'editor',
      query: { saved: result.conversion ? 'converting' : result.status || '草稿', courseId },
    })
  } catch (reason) {
    error.value = (reason as Error).message
  } finally {
    saving.value = false
  }
}

function updateCover(id: string | undefined) {
  if (draft.value) {
    draft.value.cover = id
    notice.value = '封面已更新，保存课程后生效。'
  }
}
</script>

<template>
  <template v-if="draft && snapshot && allowed">
    <PageHeader
      :title="fresh ? '新建课程' : '编辑课程'"
      :description="fresh ? '可自由切换步骤，先填信息或先上传课件均可。' : `${existing?.title} · ${existing?.status}`"
    >
      <RouterLink class="btn" :to="{ name: 'editor' }">课程列表</RouterLink>
    </PageHeader>

    <section class="panel pad">
      <nav class="steps" aria-label="课程编辑步骤">
        <button
          v-for="(label, index) in steps"
          :key="label"
          class="step"
          :class="{ sel: step === index }"
          :aria-current="step === index ? 'step' : undefined"
          :disabled="uploading || saving"
          type="button"
          @click="goStep(index)"
        >
          <span class="step-index">{{ index + 1 }}</span>
          <span>{{ label }}</span>
        </button>
      </nav>

      <h2 class="editor-step-title">{{ steps[step] }}</h2>
      <p v-if="draft.reviewNote" class="prompt">审核退回　{{ draft.reviewNote }}</p>

      <form @submit.prevent="step < 2 ? next() : save(true)">
        <template v-if="step === 0">
          <div class="editor-overview-grid">
            <div class="editor-overview-fields">
              <div class="formgrid">
                <UiField label="课程名称">
                  <input v-model="draft.title" maxlength="60" placeholder="输入课程名称（也可下一步传课件后自动带出）" />
                </UiField>
                <UiField label="主讲人">
                  <input v-model="draft.author" maxlength="30" />
                </UiField>
                <UiField label="课程分类">
                  <UiSelect
                    v-model="draft.category"
                    aria-label="课程分类"
                    :options="snapshot.subjects.map(name => ({ value: name, label: name }))"
                  />
                </UiField>
                <UiField label="发布部门">
                  <UiSelect
                    v-model="draft.dept"
                    aria-label="发布部门"
                    :disabled="departments.length <= 1"
                    :options="departments.map(name => ({ value: name, label: name }))"
                  />
                </UiField>
                <UiField label="课程可见范围">
                  <UiSelect
                    v-model="draft.visible"
                    aria-label="课程可见范围"
                    :options="[
                      { value: '全公司', label: '全公司' },
                      ...snapshot.depts.map(dept => ({ value: dept, label: dept })),
                    ]"
                  />
                </UiField>
              </div>

              <UiField label="课程简介">
                <textarea v-model="draft.intro" maxlength="600" placeholder="选填：说明适用对象、学习目标等" />
              </UiField>

              <fieldset v-if="snapshot.tags.length" class="permission-options choice-grid">
                <legend>课程标签</legend>
                <div class="choice-grid-options">
                  <UiCheck
                    v-for="tag in snapshot.tags"
                    :key="tag"
                    :label="tag"
                    :model-value="!!draft.tags?.includes(tag)"
                    permission
                    @update:model-value="toggleTag(tag, $event)"
                  />
                </div>
              </fieldset>

              <fieldset class="editor-rule-group">
                <legend>学习与展示设置</legend>
                <div class="editor-rule-toggles">
                  <UiCheck
                    label="允许学员下载视频"
                    :model-value="!!draft.download"
                    @update:model-value="draft.download = $event"
                  />
                  <UiCheck
                    v-if="canPublish"
                    label="设为首页精选"
                    :model-value="!!draft.featured"
                    @update:model-value="draft.featured = $event"
                  />
                </div>
              </fieldset>
            </div>

            <aside class="editor-live-aside" aria-label="课程卡片实时预览">
              <p class="editor-live-label">学员端卡片预览</p>
              <div class="course course-tile editor-live-card">
                <CourseCard
                  :course="{ ...draft, title: draft.title.trim() || '未命名课程' }"
                  :state="snapshot.state"
                  :context="draft.dept"
                  featured
                />
              </div>
              <p class="footnote">填写名称、分类与勾选首页精选后，可在此直接确认学员端卡片效果。</p>
            </aside>
          </div>
        </template>

        <template v-else-if="step === 1">
          <div class="chapter-toolbar">
            <p class="footnote">
              可从资源库引用已有课件，或直接上传 MP4、WebM、PPTX{{ snapshot.supportsConversion ? '、PDF' : '' }}（支持多选）。
            </p>
            <div class="actions">
              <UiButton icon="folder" :disabled="uploading || saving" @click="openPicker()">从资源库添加</UiButton>
              <UiButton primary icon="plus" :disabled="uploading || saving" @click="mediaInput?.click()">上传课件</UiButton>
              <input
                ref="mediaInput"
                type="file"
                hidden
                multiple
                :accept="snapshot.supportsConversion ? '.mp4,.webm,.pptx,.pdf' : '.mp4,.webm,.pptx'"
                @change="uploadFiles($event)"
              />
              <input ref="captionInput" hidden type="file" accept=".vtt" @change="uploadFiles($event, true)" />
            </div>
          </div>

          <div v-if="uploading" class="library-upload-result" role="status">
            <div class="library-upload-head">
              <b>{{ notice || '正在上传…' }}</b>
              <span class="meta">{{ uploadPercent }}%</span>
            </div>
            <div
              class="library-upload-track"
              role="progressbar"
              :aria-valuenow="uploadPercent"
              aria-valuemin="0"
              aria-valuemax="100"
            >
              <i :style="{ width: `${uploadPercent}%` }" />
            </div>
          </div>

          <div class="chapter-resource-list">
            <div v-for="(chapter, index) in draft.chapters" :key="chapter.id" class="row chapter-resource">
              <span class="tileicon"><UiIcon :name="chapter.kind === 'video' ? 'video' : 'ppt'" /></span>
              <div class="grow">
                <UiField :label="`第 ${index + 1} 章名称`">
                  <input :id="`chapter-title-${chapter.id}`" v-model="chapter.title" maxlength="100" required />
                </UiField>
                <p>
                  {{
                    chapter.kind === 'video'
                      ? `视频 · ${Math.round(chapter.duration || 0)} 秒`
                      : `课件 · ${chapter.slides?.length || 0} 页`
                  }}
                </p>
              </div>
              <div class="actions">
                <button v-if="index > 0" class="linkbtn" type="button" :disabled="uploading" @click="move(index, -1)">
                  上移
                </button>
                <button
                  v-if="index < draft.chapters.length - 1"
                  class="linkbtn"
                  type="button"
                  :disabled="uploading"
                  @click="move(index, 1)"
                >
                  下移
                </button>
                <button class="linkbtn" type="button" :disabled="uploading" @click="openPicker(index)">替换资源</button>
                <button v-if="chapter.kind === 'video'" class="linkbtn" type="button" :disabled="uploading" @click="pickCaption(index)">
                  {{ chapter.captions ? '更换字幕' : '添加字幕' }}
                </button>
                <button v-if="chapter.captions" type="button" class="linkbtn" :disabled="uploading" @click="delete chapter.captions">
                  移除字幕
                </button>
                <button class="linkbtn" type="button" :disabled="uploading" @click="draft.chapters.splice(index, 1)">
                  移除
                </button>
              </div>
            </div>
            <EmptyState v-if="!draft.chapters.length" message="还没有章节，请上传课件或从资源库添加。" />
          </div>

          <div class="cover-summary">
            <div class="cover-summary-preview"><CourseCover :course="draft" :state="snapshot.state" /></div>
            <div class="grow">
              <h3>课程封面</h3>
              <p class="footnote">{{ draft.cover ? '已设置课程封面' : '可上传自定义封面或从已上传视频抽帧' }}</p>
            </div>
            <UiButton :disabled="uploading" @click="coverOpen = true">设置封面</UiButton>
          </div>
        </template>

        <template v-else>
          <div class="detailhead">
            <div class="detailart"><CourseCover :course="draft" :state="snapshot.state" /></div>
            <div class="grow">
              <div class="chips">
                <span class="chip">{{ draft.category }}</span>
                <span class="chip neutral">{{ draft.visible }}可见</span>
              </div>
              <h2>{{ draft.title || '未命名课程' }}</h2>
              <p v-if="draft.intro">{{ draft.intro }}</p>
              <small>{{ draft.author || '未填主讲人' }} · {{ draft.dept }}</small>
            </div>
          </div>

          <hr class="rule" />
          <h3>章节预览（共 {{ draft.chapters.length }} 章）</h3>
          <template v-if="draft.chapters.length">
            <div v-for="(ch, index) in draft.chapters" :key="ch.id" class="row">
              <span class="tileicon"><UiIcon :name="ch.kind === 'video' ? 'video' : 'ppt'" /></span>
              <span class="grow">{{ index + 1 }}. {{ ch.title }}</span>
              <button class="linkbtn" type="button" @click="preview = ch">预览</button>
            </div>
          </template>
          <EmptyState v-else message="尚未添加章节，无法发布课程。">
            <UiButton @click="goStep(1)">去添加章节</UiButton>
          </EmptyState>
          <p class="prompt">
            全站规则：视频有效观看比例 {{ draft.threshold }}% · 课件每页停留 {{ draft.dwell }} 秒 ·
            {{ draft.download ? '视频允许下载' : '视频在线播放' }} · PPT 仅在线预览
          </p>
        </template>

        <UiBanner v-if="error" tone="danger">{{ error }}</UiBanner>
        <p v-if="notice && !uploading" class="footnote" role="status">{{ notice }}</p>
        <hr class="rule" />

        <div class="editor-actions">
          <UiButton :disabled="saving || uploading" icon="save" @click="save(false)">保存草稿</UiButton>
          <div class="editor-step-actions">
            <UiButton v-if="step > 0" :disabled="saving || uploading" icon="left" @click="step--">上一步</UiButton>
            <UiButton primary type="submit" :disabled="saving || uploading">
              {{ saving ? '正在保存…' : step < 2 ? '下一步' : canPublish ? '发布课程' : '提交审核' }}
            </UiButton>
          </div>
        </div>
      </form>
    </section>

    <ResourcePicker v-if="picker" :single="replaceIndex >= 0" @close="picker = false" @selected="selected" />
    <ChapterPreview v-if="preview" :chapter="preview" :state="snapshot.state" @close="preview = null" />
    <CoverEditor v-if="coverOpen" :course="draft" :state="snapshot.state" @close="coverOpen = false" @change="updateCover" />
  </template>

  <EmptyState v-else message="课程不存在或无权编辑。">
    <RouterLink class="btn" :to="{ name: 'editor' }">返回课程列表</RouterLink>
  </EmptyState>
</template>
