<script setup lang="ts">
import { computed, onBeforeUnmount, onMounted, reactive, ref, watch } from 'vue'
import { academyApi } from '../api/client'
import type { OnboardingPack, OnboardingPacksResponse, TaskAssignmentCourseOption } from '../api/types'
import { newId } from '../domain/editor'
import BatchAssignDialog from './BatchAssignDialog.vue'
import EmptyState from './EmptyState.vue'
import UiBanner from './UiBanner.vue'
import UiButton from './UiButton.vue'
import UiChoiceList from './UiChoiceList.vue'
import UiDialog from './UiDialog.vue'
import UiField from './UiField.vue'
import UiPagination from './UiPagination.vue'

const props = defineProps<{
  person?: { id: string; name: string } | null
}>()

const emit = defineEmits<{
  close: []
  assigned: [message: string]
}>()

const controller = new AbortController()
const loading = ref(true)
const loadError = ref('')
const data = ref<OnboardingPacksResponse | null>(null)
const view = ref<'list' | 'edit' | 'archive' | 'assign'>('list')
const showArchived = ref(false)
const page = ref(1)
const busy = ref(false)
const error = ref('')
const feedback = ref('')

const editingPack = ref<OnboardingPack | null>(null)
const archivingPack = ref<OnboardingPack | null>(null)
const assigningPack = ref<OnboardingPack | null>(null)
const availableCourses = ref<TaskAssignmentCourseOption[]>([])
const loadingCourses = ref(false)

const form = reactive({
  id: '',
  revision: 0,
  title: '',
  days: 7,
  courses: [] as string[],
})

const canEdit = computed(() => Boolean(data.value?.canManage && !props.person))
const visiblePacks = computed(() => {
  const list = data.value?.packs || []
  return list.filter(pack => (props.person ? pack.usable : pack.archived === showArchived.value))
})
const pagedPacks = computed(() => visiblePacks.value.slice((page.value - 1) * 6, page.value * 6))

watch([showArchived, () => visiblePacks.value.length], () => {
  page.value = Math.min(page.value, Math.max(1, Math.ceil(visiblePacks.value.length / 6)))
})

const dialogTitle = computed(() => {
  if (view.value === 'edit') return editingPack.value ? '编辑入职包' : '新建入职包'
  if (view.value === 'archive') return archivingPack.value?.archived ? '恢复入职包' : '归档入职包'
  return props.person ? '为员工指派入职包' : '新员工入职包'
})

const unavailableCourses = computed(() =>
  (editingPack.value?.courses || []).filter(
    item => !availableCourses.value.some(course => course.id === item.id),
  ),
)

const courseChoices = computed(() =>
  availableCourses.value.map(course => ({
    id: course.id,
    label: course.title,
    detail: course.dept + (course.quiz ? ' · 有测验' : ''),
  })),
)

async function loadPacks() {
  loading.value = true
  loadError.value = ''
  try {
    const response = await academyApi.onboardingPacks(controller.signal)
    if (controller.signal.aborted) return
    data.value = response
  } catch (reason) {
    if (!controller.signal.aborted) {
      loadError.value = reason instanceof Error ? reason.message : '无法加载入职包。'
    }
  } finally {
    loading.value = false
  }
}

async function openEdit(pack: OnboardingPack | null = null) {
  editingPack.value = pack
  error.value = ''
  view.value = 'edit'
  loadingCourses.value = true
  Object.assign(form, {
    id: pack?.id || newId(),
    revision: pack?.revision ?? 0,
    title: pack?.title || '',
    days: pack?.days ?? 7,
    courses: pack ? pack.courses.map(item => item.id) : [],
  })
  try {
    const options = await academyApi.taskAssignmentOptions(controller.signal)
    if (!controller.signal.aborted) availableCourses.value = options.courses
  } catch (reason) {
    if (!controller.signal.aborted) {
      error.value = reason instanceof Error ? reason.message : '无法加载课程列表。'
    }
  } finally {
    loadingCourses.value = false
  }
}

function openArchive(pack: OnboardingPack) {
  archivingPack.value = pack
  error.value = ''
  view.value = 'archive'
}

function startAssign(pack: OnboardingPack) {
  assigningPack.value = pack
  view.value = 'assign'
}

async function submitEdit() {
  if (busy.value) return
  error.value = ''
  busy.value = true
  try {
    await academyApi.saveOnboardingPack({
      id: form.id,
      revision: form.revision,
      title: form.title,
      days: Number(form.days),
      courses: form.courses,
    })
    feedback.value = '入职包已保存'
    view.value = 'list'
    await loadPacks()
  } catch (reason) {
    error.value = reason instanceof Error ? reason.message : '保存入职包失败。'
  } finally {
    busy.value = false
  }
}

async function submitArchive() {
  if (!archivingPack.value || busy.value) return
  const verb = archivingPack.value.archived ? '恢复' : '归档'
  error.value = ''
  busy.value = true
  try {
    await academyApi.archiveOnboardingPack({
      id: archivingPack.value.id,
      revision: archivingPack.value.revision,
      archived: !archivingPack.value.archived,
    })
    feedback.value = `入职包已${verb}`
    view.value = 'list'
    await loadPacks()
  } catch (reason) {
    error.value = reason instanceof Error ? reason.message : `${verb}失败。`
  } finally {
    busy.value = false
  }
}

function handleAssigned(message: string) {
  emit('assigned', message)
  emit('close')
}

onMounted(loadPacks)
onBeforeUnmount(() => controller.abort())
</script>

<template>
  <BatchAssignDialog
    v-if="view === 'assign' && assigningPack"
    :pack="assigningPack"
    :person-id="person?.id"
    @back="view = 'list'; assigningPack = null"
    @close="emit('close')"
    @assigned="handleAssigned"
  />

  <UiDialog v-else :title="dialogTitle" :busy="busy" @close="emit('close')">
    <template v-if="view === 'list'">
      <p v-if="loading" class="footnote onboarding-loading" role="status">正在加载入职包…</p>
      <UiBanner v-else-if="loadError" tone="danger">{{ loadError }}</UiBanner>
      <div v-else id="onboarding-packs">
        <UiBanner v-if="feedback">{{ feedback }}</UiBanner>
        <p v-if="person" class="footnote">指派对象 · {{ person.name }}（{{ person.id }}）</p>
        <div v-if="canEdit" class="actions onboarding-actions">
          <UiButton @click="page = 1; showArchived = !showArchived">
            {{ showArchived ? '查看使用中' : '查看已归档' }}
          </UiButton>
          <UiButton v-if="!showArchived" primary @click="openEdit(null)">新建入职包</UiButton>
        </div>

        <template v-if="pagedPacks.length">
          <ul class="onboarding-list">
            <li v-for="pack in pagedPacks" :key="pack.id" class="onboarding-row">
              <div>
                <h3>
                  {{ pack.title }}
                  <span v-if="pack.archived" class="chip neutral">已归档</span>
                  <span v-else-if="!pack.usable" class="chip amber">课程不可用</span>
                </h3>
                <p class="footnote">{{ pack.courses.length }} 门课 · 默认 {{ pack.days }} 天</p>
                <p class="footnote onboarding-course-names">
                  {{ pack.courses.map(item => item.title + (item.available ? '' : '（不可用）')).join('、') }}
                </p>
              </div>
              <div class="actions">
                <UiButton v-if="pack.usable" primary @click="startAssign(pack)">使用入职包</UiButton>
                <UiButton v-if="canEdit && !pack.archived" @click="openEdit(pack)">编辑</UiButton>
                <button v-if="canEdit" type="button" class="linkbtn" @click="openArchive(pack)">
                  {{ pack.archived ? '恢复' : '归档' }}
                </button>
              </div>
            </li>
          </ul>
          <UiPagination :page="page" :total="visiblePacks.length" :page-size="6" @change="page = $event" />
        </template>

        <EmptyState
          v-else
          :message="showArchived ? '暂无已归档的入职包。' : canEdit ? '创建入职包后，可重复指派同一组课程。' : '当前没有可用的入职包。'"
        />
      </div>
    </template>

    <form v-else-if="view === 'edit'" id="onboarding-pack-form" @submit.prevent="submitEdit">
      <p v-if="loadingCourses" class="footnote onboarding-loading" role="status">正在加载课程…</p>
      <template v-else>
        <div class="formgrid onboarding-fields">
          <UiField label="入职包名称">
            <input v-model="form.title" maxlength="80" required />
          </UiField>
          <UiField label="默认学习期限（天）">
            <input v-model.number="form.days" type="number" min="1" max="365" required />
          </UiField>
        </div>
        <UiChoiceList v-model="form.courses" legend="入职课程" :items="courseChoices" searchable />
        <template v-if="unavailableCourses.length">
          <p class="footnote onboarding-warning">以下课程目前不可用，重新保存时会从入职包中移除。已指派的任务会保留。</p>
          <p class="footnote">{{ unavailableCourses.map(item => item.title).join('、') }}</p>
        </template>
      </template>
      <UiBanner v-if="error" tone="danger">{{ error }}</UiBanner>
      <div class="actions ui-dialog-footer onboarding-actions">
        <UiButton :disabled="busy" @click="view = 'list'">返回</UiButton>
        <UiButton primary type="submit" :disabled="busy || loadingCourses">
          {{ busy ? '正在提交…' : '保存入职包' }}
        </UiButton>
      </div>
    </form>

    <form v-else-if="view === 'archive' && archivingPack" id="onboarding-status-form" @submit.prevent="submitArchive">
      <div class="confirmation-impact">
        <strong>{{ archivingPack.title }}</strong>
        <p>{{ archivingPack.archived ? '恢复后可以继续使用此入职包。' : '归档后将从可指派的入职包中移除，已指派任务会保留。' }}</p>
      </div>
      <UiBanner v-if="error" tone="danger">{{ error }}</UiBanner>
      <div class="actions ui-dialog-footer onboarding-actions">
        <UiButton :disabled="busy" @click="view = 'list'">返回</UiButton>
        <UiButton primary type="submit" :disabled="busy">
          {{ busy ? '正在提交…' : `确认${archivingPack.archived ? '恢复' : '归档'}` }}
        </UiButton>
      </div>
    </form>
  </UiDialog>
</template>
