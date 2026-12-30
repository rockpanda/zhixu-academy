<script setup lang="ts">
import { computed, onBeforeUnmount, onMounted, reactive, ref, watch } from 'vue'
import { academyApi, ApiError } from '../api/client'
import type {
  OnboardingPack,
  TaskAssignmentCommand,
  TaskAssignmentOptions,
  TaskAssignmentPreview,
} from '../api/types'
import { todayShanghai } from '../domain/courses'
import { newId } from '../domain/editor'
import { addDaysShanghai } from '../domain/tasks'
import UiBanner from './UiBanner.vue'
import UiButton from './UiButton.vue'
import UiCheck from './UiCheck.vue'
import UiChoiceList from './UiChoiceList.vue'
import UiDatePicker from './UiDatePicker.vue'
import UiDialog from './UiDialog.vue'
import UiField from './UiField.vue'
import UiIcon from './UiIcon.vue'
import UiSelect from './UiSelect.vue'

const props = defineProps<{
  pack?: OnboardingPack | null
  personId?: string
}>()

const emit = defineEmits<{
  close: []
  back: []
  assigned: [message: string]
}>()

const controller = new AbortController()
const loading = ref(true)
const loadError = ref('')
const options = ref<TaskAssignmentOptions | null>(null)
const busy = ref(false)
const previewing = ref(false)
const error = ref('')
const preview = ref<TaskAssignmentPreview | null>(null)
const previewHeading = ref<HTMLElement>()
watch(preview, summary => {
  if (summary) previewHeading.value?.scrollIntoView({ block: 'start', inline: 'nearest' })
}, { flush: 'post' })
const confirmation = ref<(TaskAssignmentCommand & { id: string; token: string }) | null>(null)

const form = reactive({
  courses: props.pack ? props.pack.courses.map(item => item.id) : [] as string[],
  people: props.personId ? [props.personId] : [] as string[],
  departments: [] as string[],
  jobs: [] as string[],
  title: props.pack?.title || '',
  due: addDaysShanghai(props.pack?.days ?? 7),
  criterion: 'study' as 'study' | 'quiz',
  required: true,
  late: true,
})

const heading = computed(() => (props.pack ? '指派入职包' : '指派学习任务'))
const recipient = computed(() => (props.personId ? options.value?.people.find(item => item.id === props.personId) : undefined))
const scopeInvalid = computed(() => {
  if (!options.value) return false
  if (props.personId && !recipient.value) return true
  if (props.pack && !props.pack.courses.every(item => options.value!.courses.some(course => course.id === item.id))) return true
  return false
})
const noOptionsMessage = computed(() => {
  if (!options.value) return ''
  if (!options.value.courses.length) return '请先发布一门可指派的课程。'
  if (!options.value.people.length) return '当前范围没有启用的账号。'
  return ''
})

const courseChoices = computed(() =>
  (options.value?.courses || []).map(course => ({
    id: course.id,
    label: course.title,
    detail: course.dept + (course.quiz ? ' · 有测验' : ''),
  })),
)

const peopleChoices = computed(() =>
  (options.value?.people || []).map(person => ({
    id: person.id,
    label: person.name,
    detail: [person.dept, person.jobTitle].filter(Boolean).join(' · '),
    keywords: person.id,
  })),
)

const deptChoices = computed(() =>
  [...new Set((options.value?.people || []).map(person => person.dept).filter(Boolean))]
    .sort()
    .map(value => ({ id: value, label: value })),
)

const jobChoices = computed(() =>
  [...new Set((options.value?.people || []).map(person => person.jobTitle).filter(Boolean))]
    .sort()
    .map(value => ({ id: value, label: value })),
)

const audienceCount = computed(() => form.people.length + form.departments.length + form.jobs.length)
const selectionSummary = computed(() => {
  const parts = [
    form.people.length ? `单独选择 ${form.people.length} 人` : '',
    form.departments.length ? `${form.departments.length} 个部门` : '',
    form.jobs.length ? `${form.jobs.length} 个岗位` : '',
  ].filter(Boolean)
  return `已选 ${form.courses.length} 门课程 · ${parts.join('、') || '未选人员'}`
})

const audienceTitle = computed(() => {
  const extra = [
    form.departments.length ? `${form.departments.length} 个部门` : '',
    form.jobs.length ? `${form.jobs.length} 个岗位` : '',
  ].filter(Boolean)
  return extra.length ? `按部门和岗位选人 · 已选 ${extra.join('、')}` : '按部门和岗位选人'
})

const maxCourses = computed(() => options.value?.limits.courses || 20)
const overCourseLimit = computed(() => form.courses.length > maxCourses.value)
const previewDisabled = computed(
  () => busy.value || previewing.value || !form.courses.length || !audienceCount.value || overCourseLimit.value,
)

function clearPreview() {
  preview.value = null
  confirmation.value = null
  error.value = overCourseLimit.value ? `一次最多选择 ${maxCourses.value} 门课程。` : ''
}

watch(
  () => [
    [...form.courses],
    [...form.people],
    [...form.departments],
    [...form.jobs],
    form.title,
    form.due,
    form.criterion,
    form.required,
    form.late,
  ],
  clearPreview,
)

function buildCommand(): TaskAssignmentCommand {
  const payload: TaskAssignmentCommand = {
    courses: [...form.courses],
    departments: [...form.departments],
    jobs: [...form.jobs],
    people: [...form.people],
    title: form.title.trim(),
    due: form.due,
    criterion: form.criterion,
    required: form.required,
    late: form.late,
  }
  if (props.pack) {
    payload.pack = props.pack.id
    payload.packRevision = props.pack.revision
  }
  return payload
}

async function runPreview() {
  if (previewDisabled.value) return
  if (!form.due) {
    error.value = '请选择有效截止日期。'
    return
  }
  clearPreview()
  previewing.value = true
  try {
    const command = buildCommand()
    const summary = await academyApi.previewTaskAssignment(command)
    preview.value = summary
    if (summary.assignments > 0) {
      confirmation.value = { ...command, token: summary.token, id: newId() }
    }
  } catch (reason) {
    error.value = reason instanceof Error ? reason.message : '预览失败，请重试。'
  } finally {
    previewing.value = false
  }
}

async function submit() {
  if (!confirmation.value || busy.value) return
  error.value = ''
  busy.value = true
  try {
    const result = await academyApi.createTaskAssignment(confirmation.value)
    confirmation.value = null
    emit('assigned', `${props.pack ? '入职包已指派 · ' : '已指派 '}${result.tasks.length} 项任务 · ${result.people} 人`)
  } catch (reason) {
    if (reason instanceof ApiError && reason.status === 409) clearPreview()
    error.value = reason instanceof Error ? reason.message : '指派失败，请重试。'
  } finally {
    busy.value = false
  }
}

onMounted(async () => {
  try {
    const data = await academyApi.taskAssignmentOptions(controller.signal)
    if (controller.signal.aborted) return
    options.value = data
    loading.value = false
    if (!noOptionsMessage.value && !scopeInvalid.value && recipient.value) {
      await runPreview()
    }
  } catch (reason) {
    if (!controller.signal.aborted) {
      loadError.value = reason instanceof Error ? reason.message : '加载失败，请重试。'
      loading.value = false
    }
  }
})

onBeforeUnmount(() => controller.abort())
</script>

<template>
  <UiDialog :title="heading" :busy="busy || previewing" @close="emit('close')">
    <p v-if="loading" class="footnote batch-loading" role="status">正在加载课程和人员…</p>
    <p v-else-if="loadError" class="footnote">{{ loadError }}</p>
    <p v-else-if="noOptionsMessage" class="footnote">{{ noOptionsMessage }}</p>
    <p v-else-if="scopeInvalid" class="footnote">课程或人员的可指派范围已变化，请返回入职包重新选择。</p>

    <form v-else id="batch-assign-form" @submit.prevent="submit">
      <fieldset class="batch-fields" :disabled="busy || previewing">
        <div class="batch-columns">
          <div v-if="pack" class="ui-surface onboard-pack-courses">
            <strong>{{ pack.title }}</strong>
            <ul>
              <li v-for="item in pack.courses" :key="item.id">{{ item.title }}</li>
            </ul>
          </div>
          <UiChoiceList
            v-else
            v-model="form.courses"
            legend="课程"
            :items="courseChoices"
            searchable
          />

          <div v-if="recipient" class="ui-surface onboard-pack-recipient">
            <strong>{{ recipient.name }}</strong>
            <p class="footnote">{{ recipient.dept }} · {{ recipient.id }}</p>
          </div>
          <UiChoiceList
            v-else
            v-model="form.people"
            legend="单独选择人员"
            placeholder="搜索姓名、账号或部门"
            :items="peopleChoices"
            searchable
          />
        </div>

        <details v-if="!recipient" class="ui-disclosure batch-audience">
          <summary><span>{{ audienceTitle }}</span><UiIcon name="down" /></summary>
          <p class="footnote">同时选择部门和岗位时，学员需满足这两个条件。单独勾选的学员也会加入名单。</p>
          <div class="batch-columns">
            <UiChoiceList v-model="form.departments" legend="部门" :items="deptChoices" searchable />
            <UiChoiceList v-model="form.jobs" legend="岗位" :items="jobChoices" searchable />
          </div>
        </details>

        <div class="formgrid batch-rules">
          <UiField label="任务名称">
            <input v-model="form.title" maxlength="100" placeholder="默认使用课程名称" />
          </UiField>
          <UiField label="截止日期">
            <UiDatePicker v-model="form.due" :min="todayShanghai()" required aria-label="截止日期" />
          </UiField>
          <UiField label="完成标准">
            <UiSelect
              :model-value="form.criterion"
              aria-label="完成标准"
              :options="[
                { value: 'study', label: '完成全部章节' },
                { value: 'quiz', label: '完成全部章节并通过测验' },
              ]"
              @update:model-value="form.criterion = $event as 'study' | 'quiz'"
            />
          </UiField>
          <div class="batch-checks">
            <UiCheck v-model="form.required" label="必修任务" />
            <UiCheck v-model="form.late" label="逾期完成仍计入任务" />
          </div>
        </div>
      </fieldset>

      <UiBanner v-if="preview" class="batch-preview" aria-live="polite">
        <strong ref="previewHeading">{{ preview.assignments ? `将指派给 ${preview.people} 人` : '没有可新增的指派，请调整课程或人员。' }}</strong>
        <p v-if="preview.assignments">{{ preview.assignments }} 人次 · {{ preview.courses.filter(item => item.assigned).length }} 门课程</p>
        <ul>
          <li v-for="item in preview.courses" :key="item.id">
            <span>{{ item.title }}</span>
            <small>
              新增 {{ item.assigned }} 人
              <template v-if="item.duplicate"> · 重复 {{ item.duplicate }} 人</template>
              <template v-if="item.unavailable"> · 不可学习 {{ item.unavailable }} 人</template>
            </small>
          </li>
        </ul>
        <p v-if="preview.courses.some(item => item.duplicate || item.unavailable)" class="footnote">
          学员已有该课程的进行中任务，或没有课程学习权限时，系统会跳过该学员。
        </p>
      </UiBanner>

      <UiBanner v-if="error" tone="danger">{{ error }}</UiBanner>

      <div class="actions ui-dialog-footer batch-actions">
        <p class="footnote ui-dialog-summary batch-selection" aria-live="polite">{{ selectionSummary }}</p>
        <UiButton v-if="pack" :disabled="busy || previewing" @click="emit('back')">返回</UiButton>
        <UiButton v-else :disabled="busy || previewing" @click="emit('close')">取消</UiButton>
        <UiButton :primary="!confirmation" :disabled="previewDisabled" @click="runPreview">
          {{ previewing ? '正在预览…' : preview ? '重新预览' : '预览指派人数' }}
        </UiButton>
        <UiButton v-if="confirmation" primary type="submit" :disabled="busy">
          {{ busy ? '正在指派…' : '确认指派' }}
        </UiButton>
      </div>
    </form>
  </UiDialog>
</template>
