<script setup lang="ts">
import { computed, reactive, ref, watch } from 'vue'
import { useSessionStore } from '../stores/session'
import {
  TASK_PHASES,
  assignmentPhase,
  assignmentTitle,
  filterManagedTasks,
  phaseLabel,
  phaseTone,
  scopedTasks,
  taskDoneForPerson,
  taskOpen,
  type ManagedTaskRow,
} from '../domain/tasks'
import BatchAssignDialog from '../components/BatchAssignDialog.vue'
import EmptyState from '../components/EmptyState.vue'
import OnboardingPacksDialog from '../components/OnboardingPacksDialog.vue'
import PageHeader from '../components/PageHeader.vue'
import UiBanner from '../components/UiBanner.vue'
import UiButton from '../components/UiButton.vue'
import UiCell from '../components/UiCell.vue'
import UiDateRange from '../components/UiDateRange.vue'
import UiIcon from '../components/UiIcon.vue'
import UiPagination from '../components/UiPagination.vue'
import UiSearch from '../components/UiSearch.vue'

const session = useSessionStore()
const snapshot = computed(() => session.snapshot)

const filters = reactive({
  query: '',
  phase: '',
  course: '',
  from: '',
  to: '',
})
const showAdvanced = ref(false)
const page = ref(1)
const showAssign = ref(false)
const showOnboarding = ref(false)
const feedback = ref('')

const sourceTasks = computed(() => (snapshot.value ? scopedTasks(snapshot.value) : []))

const courseOptions = computed(() => {
  if (!snapshot.value) return []
  const courses = snapshot.value.state.courses || []
  const map = new Map<string, string>()
  for (const task of sourceTasks.value) {
    if (!map.has(task.course)) {
      map.set(task.course, courses.find(item => item.id === task.course)?.title || task.courseTitle || '课程已不可用')
    }
  }
  return [...map.entries()]
})

const allRows = computed<ManagedTaskRow[]>(() => {
  if (!snapshot.value) return []
  const state = snapshot.value.state
  const courses = state.courses || []
  return sourceTasks.value
    .map(task => {
      const finished = task.people.filter(person => taskDoneForPerson(state, task, person)).length
      const courseTitle = courses.find(item => item.id === task.course)?.title || task.courseTitle || ''
      return {
        task,
        courseTitle,
        finished,
        phase: assignmentPhase(task, task.people.length, finished),
      }
    })
    .sort((a, b) => Number(taskOpen(b.task)) - Number(taskOpen(a.task)) || a.task.due.localeCompare(b.task.due))
})

const filtered = computed(() => filterManagedTasks(allRows.value, filters))
const paged = computed(() => filtered.value.slice((page.value - 1) * 12, page.value * 12))

watch(filters, () => {
  page.value = 1
})
watch(
  () => filtered.value.length,
  total => {
    page.value = Math.min(page.value, Math.max(1, Math.ceil(total / 12)))
  },
)

const hasFilters = computed(() => Boolean(filters.query || filters.phase || filters.course || filters.from || filters.to))
const advancedCount = computed(() => Number(Boolean(filters.course)) + Number(Boolean(filters.from && filters.to)))
const activeTags = computed(() => {
  const tags: { key: 'course' | 'date'; label: string }[] = []
  if (filters.course) {
    const title = courseOptions.value.find(([id]) => id === filters.course)?.[1]
    if (title) tags.push({ key: 'course', label: title })
  }
  if (filters.from && filters.to) {
    tags.push({ key: 'date', label: `截止 ${filters.from} 至 ${filters.to}` })
  }
  return tags
})

const deptByPerson = computed(() => {
  const map = new Map<string, string>()
  for (const [id, , dept] of snapshot.value?.people || []) {
    if (dept) map.set(id, dept)
  }
  return map
})

function rowDepartments(peopleIds: string[]): string[] {
  const set = new Set<string>()
  for (const id of peopleIds) {
    const dept = deptByPerson.value.get(id)
    if (dept) set.add(dept)
  }
  return [...set]
}

function resetFilters() {
  Object.assign(filters, { query: '', phase: '', course: '', from: '', to: '' })
  showAdvanced.value = false
}

function removeTag(key: 'course' | 'date') {
  if (key === 'course') filters.course = ''
  else {
    filters.from = ''
    filters.to = ''
  }
}

async function handleAssigned(message: string) {
  showAssign.value = false
  showOnboarding.value = false
  feedback.value = message
  await session.load()
}
</script>

<template>
  <PageHeader title="任务管理" description="查看指派进度、管理截止日期和催办未完成人员。">
    <div class="actions">
      <UiButton icon="book" :disabled="!!session.error" @click="showOnboarding = true">入职包</UiButton>
      <UiButton v-if="sourceTasks.length" primary icon="plus" :disabled="!!session.error" @click="showAssign = true">
        指派任务
      </UiButton>
    </div>
  </PageHeader>

  <UiBanner v-if="feedback">{{ feedback }}</UiBanner>

  <template v-if="sourceTasks.length">
    <form class="panel filterbar task-filterbar" aria-label="任务筛选" @submit.prevent>
      <UiSearch
        v-model="filters.query"
        class="task-search"
        placeholder="搜索任务或课程"
        label="搜索任务或课程"
      />
      <select
        v-model="filters.phase"
        aria-label="任务状态"
        :data-active="Boolean(filters.phase)"
      >
        <option v-for="option in TASK_PHASES" :key="option.value" :value="option.value">
          {{ option.label }}
        </option>
      </select>
      <button
        class="btn task-filter-toggle"
        type="button"
        :data-active="advancedCount > 0"
        :aria-expanded="showAdvanced"
        aria-controls="task-advanced-filters"
        @click="showAdvanced = !showAdvanced"
      >
        <UiIcon name="filter" />
        更多筛选{{ advancedCount ? ` (${advancedCount})` : '' }}
      </button>
      <button v-if="hasFilters" type="button" class="linkbtn" @click="resetFilters">清除筛选</button>

      <div id="task-advanced-filters" class="task-advanced-filters" :hidden="!showAdvanced">
        <select
          v-model="filters.course"
          aria-label="任务课程"
          :data-active="Boolean(filters.course)"
        >
          <option value="">全部课程</option>
          <option v-for="[id, title] in courseOptions" :key="id" :value="id">{{ title }}</option>
        </select>
        <UiDateRange
          id="task-due-range"
          :from="filters.from"
          :to="filters.to"
          placeholder="截止日期范围"
          @change="filters.from = $event.from; filters.to = $event.to"
        />
      </div>
    </form>

    <div v-if="activeTags.length" class="filter-tags" role="group" aria-label="已选筛选条件">
      <button
        v-for="tag in activeTags"
        :key="tag.key"
        type="button"
        class="filter-tag"
        :aria-label="`移除 ${tag.label}`"
        @click="removeTag(tag.key)"
      >
        <span>{{ tag.label }}</span>
        <i aria-hidden="true"><UiIcon name="x" /></i>
      </button>
    </div>
  </template>

  <section v-if="snapshot" class="panel pad assignment-list">
    <div class="sec-title">
      <h2>已指派任务 <span class="count">{{ filtered.length }}</span></h2>
    </div>

    <template v-if="paged.length">
      <div class="tablewrap">
        <table class="mobile-table mobile-assignments" role="table">
          <thead>
            <tr>
              <th>任务 / 课程</th>
              <th>指派对象</th>
              <th>截止日期</th>
              <th>完成进度</th>
              <th>状态</th>
              <th>操作</th>
            </tr>
          </thead>
          <tbody>
            <tr v-for="row in paged" :key="row.task.id" role="row">
              <UiCell>
                <RouterLink class="assignment-name" :to="{ name: 'task-detail', params: { id: row.task.id } }">
                  {{ assignmentTitle(row.task, snapshot.state.courses) }}
                </RouterLink>
                <small v-if="row.courseTitle && assignmentTitle(row.task, snapshot.state.courses) !== row.courseTitle">
                  {{ row.courseTitle }}
                </small>
                <small>
                  {{ [row.task.required === false ? '选修' : '必修', row.task.quizRevision ? '需通过测验' : ''].filter(Boolean).join(' · ') }}
                </small>
              </UiCell>
              <UiCell label="指派对象">
                <strong>{{ row.task.people.length }} 人</strong>
                <small v-if="rowDepartments(row.task.people).length" :title="rowDepartments(row.task.people).join('、')">
                  {{
                    rowDepartments(row.task.people).length > 2
                      ? `${rowDepartments(row.task.people).slice(0, 2).join('、')} 等`
                      : rowDepartments(row.task.people).join('、')
                  }}
                </small>
              </UiCell>
              <UiCell label="截止日期">
                <span class="deadline" :class="row.phase">{{ row.task.due }}</span>
              </UiCell>
              <UiCell label="完成进度">
                <div class="tinyrow">
                  <div class="track grow">
                    <i :style="{ width: `${row.task.people.length ? Math.round((100 * row.finished) / row.task.people.length) : 0}%` }" />
                  </div>
                  <small>{{ row.task.people.length ? Math.round((100 * row.finished) / row.task.people.length) : 0 }}%</small>
                </div>
                <small>{{ row.finished }} / {{ row.task.people.length }} 人完成</small>
              </UiCell>
              <UiCell>
                <span class="chip" :class="phaseTone(row.phase)">{{ phaseLabel(row.phase) }}</span>
              </UiCell>
              <UiCell>
                <RouterLink class="btn" :to="{ name: 'task-detail', params: { id: row.task.id } }">
                  查看详情
                </RouterLink>
              </UiCell>
            </tr>
          </tbody>
        </table>
      </div>
      <UiPagination :page="page" :total="filtered.length" :page-size="12" @change="page = $event" />
    </template>

    <EmptyState v-else-if="sourceTasks.length" message="没有符合当前筛选条件的任务。" />
    <EmptyState v-else message="创建学习任务后，这里会显示指派人员、截止日期和完成情况。">
      <UiButton primary icon="plus" :disabled="!!session.error" @click="showAssign = true">指派学习任务</UiButton>
    </EmptyState>
  </section>

  <BatchAssignDialog v-if="showAssign" @close="showAssign = false" @assigned="handleAssigned" />
  <OnboardingPacksDialog v-if="showOnboarding" @close="showOnboarding = false" @assigned="handleAssigned" />
</template>
