<script setup lang="ts">
import {computed,ref} from 'vue'
import {useSessionStore} from '../stores/session'
import { useRouteTab } from '../domain/routeTab'
import { learnerTasks } from '../domain/tasks'
import PageHeader from '../components/PageHeader.vue'
import UiIcon from '../components/UiIcon.vue'
import UiButton from '../components/UiButton.vue'
import EmptyState from '../components/EmptyState.vue'
import QuizDialog from '../components/QuizDialog.vue'
const session=useSessionStore(),snapshot=computed(()=>session.snapshot),quizCourse=ref('')
const tabs=['待完成','已逾期','已完成','已结束'] as const,tab=useRouteTab({ '': '待完成', late: '已逾期', done: '已完成', ended: '已结束' })
const groups = computed(() => learnerTasks(snapshot.value))
const emptyMessages = {
  待完成: '暂无待完成的任务。',
  已逾期: '暂无逾期任务。',
  已完成: '完成任务后，可在这里查看记录。',
  已结束: '暂无已结束的任务。',
}
</script>

<template>
  <PageHeader title="学习任务" description="按截止时间安排已指派的课程。" />
  <div class="tabbar learning-tabs">
    <button v-for="item in tabs" :key="item" type="button" class="tab"
      :class="{ sel: tab === item }" :aria-pressed="tab === item" @click="tab = item">
      {{ item }} <span>({{ groups[item].length }})</span>
    </button>
  </div>
  <section class="panel pad learner-tasks">
    <div v-for="row in groups[tab]" :key="row.task.id" class="row learner-task">
      <span class="badgeicon"><UiIcon name="task" /></span>
      <div class="grow">
        <h3>{{ row.task.title || row.course.title }}</h3>
        <p>{{ row.task.title && row.task.title !== row.course.title ? `${row.course.title} · ` : '' }}{{ row.task.required === false ? '选修' : '必修' }} · {{ row.task.source }} 指派</p>
        <p v-if="row.task.quizRevision">完成全部章节并通过课程测验</p>
        <p v-if="row.missed" class="urgenttxt">仍可学习，本任务已停止计入完成。</p>
      </div>
      <div class="learner-deadline">
        <span class="chip" :class="row.tone">{{ row.label }}</span>
        <p>{{ row.task.due }} 截止</p>
      </div>
      <div class="learner-progress">
        <div class="tinyrow">{{ row.closed ? '结束时进度' : '进度' }} {{ row.pct }}%</div>
        <div class="track"><i :style="{ width: row.pct + '%' }" /></div>
      </div>
      <UiButton v-if="row.quizPending" @click="quizCourse = row.course.id">去测验</UiButton>
      <RouterLink v-else class="btn" :to="{ name: 'course-detail', params: { id: row.course.id } }">
        {{ row.closed ? '查看课程' : row.done ? '复习课程' : '去学习' }}
      </RouterLink>
    </div>
    <EmptyState v-if="!groups[tab].length" :message="emptyMessages[tab]" />
  </section>
  <QuizDialog v-if="quizCourse" :course="quizCourse" @close="quizCourse = ''" />
</template>
