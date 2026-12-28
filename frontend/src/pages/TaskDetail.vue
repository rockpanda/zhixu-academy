<script setup lang="ts">
import { computed, onBeforeUnmount, ref, watch } from 'vue'
import { useRoute } from 'vue-router'
import { academyApi } from '../api/client'
import type { TaskDetail } from '../api/types'
import { todayShanghai } from '../domain/courses'
import {
  ROSTER_TABS,
  assignmentPhase,
  assignmentTitle,
  buildReminderText,
  daysUntilDue,
  formatReminderTime,
  phaseLabel,
  phaseTone,
  scopedTasks,
  taskOpen,
} from '../domain/tasks'
import { useSessionStore } from '../stores/session'
import EmptyState from '../components/EmptyState.vue'
import PageHeader from '../components/PageHeader.vue'
import UiBanner from '../components/UiBanner.vue'
import UiButton from '../components/UiButton.vue'
import UiCell from '../components/UiCell.vue'
import UiDatePicker from '../components/UiDatePicker.vue'
import UiDialog from '../components/UiDialog.vue'
import UiDialogFooter from '../components/UiDialogFooter.vue'
import UiField from '../components/UiField.vue'
import UiIcon from '../components/UiIcon.vue'
import UiPagination from '../components/UiPagination.vue'
import UiRowActions from '../components/UiRowActions.vue'

const route = useRoute()
const session = useSessionStore()
const snapshot = computed(() => session.snapshot)
const taskId = computed(() => String(route.params.id || ''))
const scopedTask = computed(() => (snapshot.value ? scopedTasks(snapshot.value).find(item => item.id === taskId.value) : undefined))

const detail = ref<TaskDetail | null>(null)
const loading = ref(true)
const loadError = ref('')
const feedback = ref('')
const actionError = ref('')
const busy = ref(false)
const rosterTab = ref<'done' | 'started' | 'new'>('done')
const rosterPage = ref(1)

const modalKind = ref<'reschedule' | 'end' | 'withdraw' | 'copy' | null>(null)
const rescheduleDue = ref('')
const reminderCopyText = ref('')

let controller: AbortController | undefined

const title = computed(() => {
  if (detail.value) return detail.value.title
  if (scopedTask.value) return assignmentTitle(scopedTask.value, snapshot.value?.state.courses)
  return '任务详情'
})

const courseSubtitle = computed(() => {
  const courseName = detail.value?.courseTitle || snapshot.value?.state.courses?.find(item => item.id === scopedTask.value?.course)?.title || scopedTask.value?.courseTitle || ''
  return courseName && courseName !== title.value ? courseName : ''
})

const doneCount = computed(() => detail.value?.people.filter(person => person.state === 'done').length || 0)
const totalCount = computed(() => detail.value?.people.length || 0)
const overallPercent = computed(() => (totalCount.value ? Math.round((100 * doneCount.value) / totalCount.value) : 0))
const phase = computed(() => (detail.value ? assignmentPhase(detail.value, totalCount.value, doneCount.value) : 'open'))
const openTask = computed(() => Boolean(detail.value && taskOpen(detail.value)))
const pendingAvailable = computed(() => detail.value?.people.filter(person => person.state !== 'done' && person.available) || [])
const mayRemind = computed(() =>
  Boolean(detail.value && openTask.value && pendingAvailable.value.length && (detail.value.late || daysUntilDue(detail.value.due) >= 0)),
)
const lastReminded = computed(() => (detail.value ? formatReminderTime(detail.value.remindedAt, detail.value.reminded) : ''))
const exportUrl = computed(() => (detail.value ? `/api/task-pending.xlsx?${new URLSearchParams({ task: detail.value.id })}` : ''))

const tabCounts = computed(() => ({
  done: detail.value?.people.filter(person => person.state === 'done').length || 0,
  started: detail.value?.people.filter(person => person.state === 'started').length || 0,
  new: detail.value?.people.filter(person => person.state === 'new').length || 0,
}))

const filteredRoster = computed(() => detail.value?.people.filter(person => person.state === rosterTab.value) || [])
const pagedRoster = computed(() => filteredRoster.value.slice((rosterPage.value - 1) * 12, rosterPage.value * 12))

watch(rosterTab, () => {
  rosterPage.value = 1
})

watch(() => filteredRoster.value.length, total => {
  rosterPage.value = Math.min(rosterPage.value, Math.max(1, Math.ceil(total / 12)))
})

async function loadDetail(pickDefaultTab = false) {
  controller?.abort()
  controller = undefined
  if (!scopedTask.value) {
    detail.value = null
    loading.value = false
    return
  }
  const request = new AbortController()
  controller = request
  loading.value = true
  loadError.value = ''
  try {
    const data = await academyApi.taskDetail(scopedTask.value.id, request.signal)
    if (controller !== request || request.signal.aborted) return
    detail.value = data
    if (pickDefaultTab) {
      const firstNonEmpty = ROSTER_TABS.find(tab => data.people.some(person => person.state === tab.key))?.key || 'done'
      rosterTab.value = firstNonEmpty
      rosterPage.value = 1
    }
  } catch (reason) {
    if (!request.signal.aborted) {
      loadError.value = reason instanceof Error ? reason.message : '加载任务详情失败。'
    }
  } finally {
    if (controller === request) loading.value = false
  }
}

watch(taskId, () => {
  detail.value = null
  feedback.value = ''
  actionError.value = ''
  modalKind.value = null
  void loadDetail(true)
}, { immediate: true })

async function remind() {
  if (!detail.value || busy.value) return
  busy.value = true
  actionError.value = ''
  feedback.value = ''
  const id = detail.value.id
  try {
    const result = await academyApi.remindTask(id)
    if (taskId.value !== id) return await session.load()
    feedback.value = `已向 ${result.count} 名未完成人员发出站内催办`
    await Promise.all([loadDetail(false), session.load()])
  } catch (reason) {
    if (taskId.value === id) actionError.value = reason instanceof Error ? reason.message : '催办失败，请重试。'
  } finally {
    busy.value = false
  }
}

async function copyReminder() {
  if (!detail.value) return
  const text = buildReminderText(detail.value)
  if (!text) return
  try {
    await navigator.clipboard.writeText(text)
    feedback.value = '催办文案已复制'
  } catch {
    reminderCopyText.value = text
    modalKind.value = 'copy'
  }
}

function openAction(kind: 'reschedule' | 'end' | 'withdraw') {
  if (!detail.value) return
  actionError.value = ''
  const today = todayShanghai()
  rescheduleDue.value = detail.value.due >= today ? detail.value.due : today
  modalKind.value = kind
}

async function submitAction() {
  if (!detail.value || !modalKind.value || modalKind.value === 'copy' || busy.value) return
  const id = detail.value.id
  const op = modalKind.value
  busy.value = true
  actionError.value = ''
  try {
    await academyApi.changeTask({
      id: detail.value.id,
      revision: detail.value.revision,
      operation: op,
      due: op === 'reschedule' ? rescheduleDue.value : undefined,
      confirm: true,
    })
    if (taskId.value !== id) return await session.load()
    modalKind.value = null
    feedback.value = op === 'reschedule' ? '截止日期已更新' : op === 'end' ? '任务已结束' : '任务已撤回'
    await session.load()
    if (taskId.value === id) await loadDetail(false)
  } catch (reason) {
    if (taskId.value === id) actionError.value = reason instanceof Error ? reason.message : '操作失败，请重试。'
  } finally {
    busy.value = false
  }
}

const modalTitle = computed(() => {
  if (modalKind.value === 'reschedule') return '调整截止日期'
  if (modalKind.value === 'end') return '结束任务'
  if (modalKind.value === 'withdraw') return '撤回任务'
  return '复制催办文案'
})

const actionEffect = computed(() =>
  modalKind.value === 'end'
    ? '学员的任务进度将以结束时的结果为准，待发提醒会被取消。'
    : '任务会从学员的学习任务和任务报表中移除，之前的课程学习记录将保留。',
)

onBeforeUnmount(() => controller?.abort())
</script>

<template>
  <template v-if="scopedTask">
    <PageHeader :title="title" :description="courseSubtitle">
      <RouterLink class="btn" :to="{ name: 'assign' }">
        <UiIcon name="back" />任务管理
      </RouterLink>
    </PageHeader>

    <UiBanner v-if="feedback">{{ feedback }}</UiBanner>
    <UiBanner v-if="actionError && !modalKind" tone="danger">{{ actionError }}</UiBanner>

    <p v-if="loading && !detail" class="footnote" role="status">正在读取任务详情…</p>
    <EmptyState v-else-if="loadError && !detail" :message="loadError">
      <UiButton @click="loadDetail(true)">重试</UiButton>
    </EmptyState>

    <template v-else-if="detail">
      <section class="panel pad task-summary">
        <div class="task-summary-head">
          <div>
            <div class="actions">
              <h2>任务概况</h2>
              <span class="chip" :class="phaseTone(phase)">{{ phaseLabel(phase) }}</span>
            </div>
            <p class="footnote">
              {{ detail.required === false ? '选修' : '必修' }} · {{ detail.quizRevision ? '需通过测验 · ' : '' }}{{ detail.source }} 指派 · {{ detail.due }} 截止 · {{ detail.late ? '允许逾期完成' : '逾期完成不计入任务' }}
            </p>
            <p v-if="detail.onboardingPack" class="footnote">来自入职包 · {{ detail.onboardingPack.title }}</p>
            <p v-if="lastReminded" class="footnote">上次催办 {{ lastReminded }}</p>
            <p v-if="!openTask" class="footnote">以下为任务关闭时保留的进度。</p>
          </div>
          <div class="actions task-detail-actions">
            <UiButton v-if="mayRemind" primary icon="bell" :disabled="busy" @click="remind">催办未完成人员</UiButton>
            <UiButton v-if="mayRemind" icon="copy" @click="copyReminder">复制催办文案</UiButton>
            <a v-if="doneCount < totalCount" class="btn" :href="exportUrl">
              <UiIcon name="download" />导出未完成名单
            </a>
            <UiRowActions v-if="openTask" :label="detail.title">
              <UiButton icon="edit" @click="openAction('reschedule')">调整截止日期</UiButton>
              <UiButton icon="check" @click="openAction('end')">结束任务</UiButton>
              <UiButton icon="x" danger @click="openAction('withdraw')">撤回任务</UiButton>
            </UiRowActions>
          </div>
        </div>
        <div class="task-overall-progress">
          <strong>{{ doneCount }} / {{ totalCount }} 人已完成</strong>
          <div class="tinyrow">
            <div class="track grow"><i :style="{ width: `${overallPercent}%` }" /></div>
            <small>{{ overallPercent }}%</small>
          </div>
        </div>
      </section>

      <section class="panel pad task-roster">
        <div class="tabbar task-roster-tabs" aria-label="学习状态">
          <button
            v-for="tab in ROSTER_TABS"
            :key="tab.key"
            type="button"
            class="tab"
            :class="{ sel: rosterTab === tab.key }"
            :aria-pressed="rosterTab === tab.key"
            @click="rosterTab = tab.key"
          >
            {{ tab.label }} ({{ tabCounts[tab.key] }})
          </button>
        </div>

        <template v-if="pagedRoster.length">
          <div class="tablewrap">
            <table class="mobile-table mobile-task-roster" role="table">
              <thead>
                <tr>
                  <th>姓名</th>
                  <th>部门</th>
                  <th>学习进度</th>
                  <th>课程可用性</th>
                </tr>
              </thead>
              <tbody>
                <tr v-for="person in pagedRoster" :key="person.id" role="row">
                  <UiCell><strong>{{ person.name }}</strong></UiCell>
                  <UiCell label="部门">{{ person.dept || '—' }}</UiCell>
                  <UiCell label="学习进度">
                    <div class="tinyrow">
                      <div class="track grow"><i :style="{ width: `${person.percent}%` }" /></div>
                      <small>{{ person.percent }}%</small>
                    </div>
                    <small v-if="person.state === 'started' && person.percent === 100">
                      {{ detail.quizRevision ? '未达到测验或截止日期要求' : '未达到任务期限要求' }}
                    </small>
                  </UiCell>
                  <UiCell>
                    <span class="chip" :class="person.available ? 'success' : 'neutral'">
                      {{ person.available ? '可学习' : '当前不可学习' }}
                    </span>
                  </UiCell>
                </tr>
              </tbody>
            </table>
          </div>
          <UiPagination :page="rosterPage" :total="filteredRoster.length" :page-size="12" @change="rosterPage = $event" />
        </template>
        <EmptyState v-else message="当前分组暂无学员。" />
      </section>
    </template>

    <UiDialog v-if="modalKind" :title="modalTitle" :busy="busy" @close="modalKind = null">
      <div v-if="modalKind === 'copy'">
        <UiField label="选中以下文案，复制后粘贴到群聊">
          <textarea :value="reminderCopyText" rows="5" readonly />
        </UiField>
      </div>
      <form v-else id="task-action-form" @submit.prevent="submitAction">
        <UiField v-if="modalKind === 'reschedule'" label="新的截止日期">
          <UiDatePicker v-model="rescheduleDue" :min="todayShanghai()" required aria-label="新的截止日期" />
        </UiField>
        <div v-else class="confirmation-impact">
          <strong>{{ detail?.title }}</strong>
          <p>{{ actionEffect }}</p>
        </div>
        <UiBanner v-if="actionError" tone="danger">{{ actionError }}</UiBanner>
        <UiDialogFooter
          :label="`确认${modalTitle}`"
          :busy="busy"
          :danger="modalKind === 'withdraw'"
          @cancel="modalKind = null"
        />
      </form>
    </UiDialog>
  </template>

  <EmptyState v-else message="任务不存在或不在你的管理范围内。">
    <RouterLink class="btn" :to="{ name: 'assign' }">返回任务管理</RouterLink>
  </EmptyState>
</template>
