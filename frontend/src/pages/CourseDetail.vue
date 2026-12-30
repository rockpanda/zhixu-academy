<script setup lang="ts">
import { computed, ref, watch } from 'vue'
import { useRoute } from 'vue-router'
import { useSessionStore } from '../stores/session'
import { resumeChapter, canLearn, courseTask, hasActivity, progress, record, taskDone, todayShanghai } from '../domain/courses'
import PageHeader from '../components/PageHeader.vue'
import CourseCover from '../components/CourseCover.vue'
import UiIcon from '../components/UiIcon.vue'
import EmptyState from '../components/EmptyState.vue'
import QuizDialog from '../components/QuizDialog.vue'
import UiButton from '../components/UiButton.vue'
const showQuiz=ref(false)
const session=useSessionStore(), route=useRoute()
const snapshot=computed(()=>session.snapshot)
const course=computed(()=>snapshot.value?.state.courses?.find(course=>course.id===route.params.id))
const visible=computed(()=>course.value && snapshot.value && canLearn(course.value,snapshot.value.user.dept))
const tab=ref('课程介绍');watch(()=>route.params.id,()=>{tab.value='课程介绍';showQuiz.value=false})
const pct=computed(()=>course.value&&snapshot.value?progress(snapshot.value.state,course.value):0)
const task=computed(()=>course.value&&snapshot.value?courseTask(snapshot.value.state,course.value):undefined)
const required=computed(()=>course.value&&snapshot.value?Boolean(courseTask(snapshot.value.state,course.value,true)):false)
const nextChapter=computed(()=>course.value&&snapshot.value?(resumeChapter(snapshot.value.state,course.value)):undefined)
const taskMessage=computed(()=>{if(!course.value||!snapshot.value||!task.value)return '';const days=Math.round((Date.parse(task.value.due+'T00:00:00Z')-Date.parse(todayShanghai()+'T00:00:00Z'))/86400000);return taskDone(snapshot.value.state,course.value,task.value)?'任务已完成':days<0?`逾期 ${-days} 天`:days===0?'今日截止':`剩余 ${days} 天`})
function duration(seconds=0){return `${Math.floor(seconds/60)}:${String(Math.floor(seconds%60)).padStart(2,'0')}`}
</script>
<template>
  <template v-if="course && snapshot && visible">
    <PageHeader :title="course.title" :description="`${course.category} · ${course.dept} 发布`"><RouterLink class="btn" :to="{name:'courses'}">课程中心</RouterLink></PageHeader>
    <div class="split course-detail-layout"><div class="panel pad"><div class="detailhead learner-overview"><div class="detailart"><CourseCover :course="course" :state="snapshot.state" /></div><div class="grow"><span class="chip">{{required?'必修课程':'选修课程'}}</span><h2>课程概览</h2><p v-if="course.intro">{{course.intro}}</p><p class="footnote">{{course.author}} 主讲 · {{course.chapters.length}} 个章节 · {{snapshot.state.courseStats?.[course.id]?.started || 0}} 人已开始</p><div v-if="course.tags?.length" class="chips"><span v-for="tag in course.tags" :key="tag" class="chip neutral">{{tag}}</span></div></div></div>
      <div class="tabbar tabsection"><button v-for="item in ['课程介绍','章节目录']" :key="item" class="tab" :class="{sel:tab===item}" :aria-pressed="tab === item" type="button" @click="tab=item">{{item}}</button></div>
      <template v-if="tab==='课程介绍'"><h3>你将学到</h3><ul class="listplain"><li v-for="chapter in course.chapters" :key="chapter.id">{{chapter.title}}</li></ul><p class="prompt">视频需观看 {{course.threshold}}% 的有效片段。课件需逐页阅读，每页至少停留 {{course.dwell}} 秒。全部章节达标后，课程自动完成。</p></template>
      <template v-else><RouterLink v-for="(chapter,index) in course.chapters" :key="chapter.id" class="row" :to="{name:'learn',params:{id:course.id,chapter:chapter.id}}"><span class="tileicon"><UiIcon :name="chapter.kind==='video'?'video':'ppt'"/></span><div class="grow"><b>{{index+1}}. {{chapter.title}}</b><p>{{chapter.kind==='video'?'视频 · '+duration(chapter.duration):'课件 · '+(chapter.slides?.length||0)+' 页'}}</p></div><span class="chip" :class="record(snapshot.state,course,chapter).done?'success':'neutral'">{{record(snapshot.state,course,chapter).done?'已完成':'去学习'}}</span></RouterLink></template>
    </div><aside class="panel pad sticky course-detail-progress"><div class="course-progress-heading"><h2>学习进度</h2><strong>{{pct}}%</strong></div><div class="track" role="progressbar" aria-label="课程学习进度" :aria-valuenow="pct" aria-valuemin="0" aria-valuemax="100"><i :style="{width:pct+'%'}" /></div><div class="course-progress-task"><template v-if="task"><p class="footnote">{{task.source}} 指派 · {{task.due}} 截止</p><p class="footnote">{{taskMessage}}{{task.quizRevision?' · 需通过测验':''}}</p></template><p v-else class="footnote">自主选修 · 无截止日期</p></div><RouterLink v-if="nextChapter" class="btn primary" :to="{name:'learn',params:{id:course.id,chapter:nextChapter.id}}">{{pct===100?'复习课程':hasActivity(snapshot.state,course)?'继续学习':'开始学习'}}</RouterLink><div class="actions course-social-actions"><UiButton @click="showQuiz=true">课程测验</UiButton></div></aside></div><QuizDialog v-if="showQuiz" :course="course.id" @close="showQuiz=false"/>
  </template><EmptyState v-else message="该课程暂不可访问。"><RouterLink class="btn" :to="{name:'courses'}">返回课程中心</RouterLink></EmptyState>
</template>
