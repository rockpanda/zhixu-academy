<script setup lang="ts">
import {computed,ref} from 'vue'
import {useSessionStore} from '../stores/session'
import {canLearn,progress,taskDone,todayShanghai} from '../domain/courses'
import type {Course,LearningTask} from '../api/types'
import PageHeader from '../components/PageHeader.vue'
import UiIcon from '../components/UiIcon.vue'
import UiButton from '../components/UiButton.vue'
import EmptyState from '../components/EmptyState.vue'
import QuizDialog from '../components/QuizDialog.vue'
const session=useSessionStore(),snapshot=computed(()=>session.snapshot),quizCourse=ref('')
const tabs=['待完成','已逾期','已完成','已结束'] as const,tab=ref<typeof tabs[number]>('待完成')
interface TaskRow{task:LearningTask;course:Course;closed:boolean;done:boolean;days:number;pct:number;missed:boolean;quizPending:boolean;label:string;tone:string}
const groups=computed(()=>{const result:Record<typeof tabs[number],TaskRow[]>={'待完成':[],'已逾期':[],'已完成':[],'已结束':[]};if(!snapshot.value)return result;const state=snapshot.value.state;for(const task of [...(state.tasks||[])].sort((a,b)=>a.due.localeCompare(b.due))){if(task.state==='withdrawn'||!task.people.includes('me'))continue;const course=state.courses?.find(course=>course.id===task.course);if(!course||!canLearn(course,snapshot.value.user.dept))continue;const closed=Boolean(task.state&&task.state!=='active'),done=taskDone(state,course,task),days=Math.round((Date.parse(task.due+'T00:00:00Z')-Date.parse(todayShanghai()+'T00:00:00Z'))/86400000),pct=closed?task.myTaskProgress||0:progress(state,course),missed=!closed&&days<0&&!task.late&&!done;const group=closed?'已结束':done?'已完成':days<0?'已逾期':'待完成';result[group].push({task,course,closed,done,days,pct,missed,quizPending:Boolean(task.quizRevision&&!closed&&!done&&!missed&&pct===100),label:closed?'已结束':done?'已完成':days<0?`逾期 ${-days} 天`:days===0?'今日截止':`剩余 ${days} 天`,tone:closed?'neutral':done?'success':days<=2?'amber':''})}return result})
</script>
<template><PageHeader title="学习任务" description="按截止时间安排已指派的课程。"/><div class="tabbar"><button v-for="item in tabs" :key="item" type="button" class="tab" :class="{sel:tab===item}" :aria-pressed="tab===item" @click="tab=item">{{item}} ({{groups[item].length}})</button></div><section class="panel pad"><div v-for="row in groups[tab]" :key="row.task.id" class="row"><span class="badgeicon"><UiIcon name="task"/></span><div class="grow"><h3>{{row.task.title||row.course.title}} <span class="chip" :class="row.tone">{{row.label}}</span></h3><p>{{row.task.title&&row.task.title!==row.course.title?`${row.course.title} · `:''}}{{row.task.required===false?'选修':'必修'}} · {{row.task.source}} 指派 · {{row.task.due}} 截止 · {{row.closed?'结束时进度':'进度'}} {{row.pct}}%</p><p v-if="row.task.quizRevision">完成全部章节并通过课程测验</p><p v-if="row.missed" class="urgenttxt">仍可学习，本任务已停止计入完成。</p></div><UiButton v-if="row.quizPending" @click="quizCourse=row.course.id">去测验</UiButton><RouterLink v-else class="btn" :to="{name:'course-detail',params:{id:row.course.id}}">{{row.closed?'查看课程':row.done?'复习课程':'去学习'}}</RouterLink></div><EmptyState v-if="!groups[tab].length" message="当前没有此状态的学习任务。"/></section><QuizDialog v-if="quizCourse" :course="quizCourse" @close="quizCourse=''"/></template>
