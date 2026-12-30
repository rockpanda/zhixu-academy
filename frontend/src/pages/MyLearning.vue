<script setup lang="ts">
import { useRouteTab } from '../domain/routeTab'
import {computed,ref,watch} from 'vue'
import {useSessionStore} from '../stores/session'
import {canLearn,courseTask,hasActivity,progress} from '../domain/courses'
import PageHeader from '../components/PageHeader.vue'
import CourseCard from '../components/CourseCard.vue'
import UiPagination from '../components/UiPagination.vue'
import EmptyState from '../components/EmptyState.vue'
import UiCell from '../components/UiCell.vue'
const session=useSessionStore(),snapshot=computed(()=>session.snapshot)
const all=computed(()=>snapshot.value?.state.courses?.filter(course=>canLearn(course,snapshot.value!.user.dept))||[])
const groups=computed(()=>{const state=snapshot.value?.state;return {'进行中':state?all.value.filter(course=>hasActivity(state,course)&&progress(state,course)<100):[],'已完成':state?all.value.filter(course=>progress(state,course)===100):[],'必修任务':state?all.value.filter(course=>courseTask(state,course,true)):[]}})
const certificates=computed(()=>snapshot.value?.state.certificates||[]),tab=useRouteTab({ '': '进行中', done: '已完成', required: '必修任务', certificates: '结业证书' }),page=ref(1)
const tabs=computed(()=>[{name:'进行中' as const,count:groups.value['进行中'].length},{name:'已完成' as const,count:groups.value['已完成'].length},{name:'必修任务' as const,count:groups.value['必修任务'].length},{name:'结业证书' as const,count:certificates.value.length}])
const courses=computed(()=>tab.value==='结业证书'?[]:groups.value[tab.value]);watch(tab,()=>{page.value=1});watch(()=>certificates.value.length,total=>{page.value=Math.min(page.value,Math.max(1,Math.ceil(total/12)))})
const emptyMessage = computed(() => {
  if (tab.value === '必修任务') return '暂无指派给你的必修课程。'
  if (tab.value === '已完成') return '已完成的课程会显示在这里。'
  return '暂无进行中的课程。'
})
</script>
<template><PageHeader title="我的学习" description="查看学习进度、必修课程和结业证书。"/><div class="tabbar learning-tabs"><button v-for="item in tabs" :key="item.name" type="button" class="tab" :class="{sel:tab===item.name}" :aria-pressed="tab===item.name" @click="tab=item.name">{{item.name}} <span>({{item.count}})</span></button></div><template v-if="tab==='结业证书'"><section v-if="certificates.length" class="panel pad"><div class="sec-title"><h2>已获得证书</h2></div><div class="tablewrap"><table class="mobile-table mobile-records"><thead><tr><th>课程</th><th>姓名</th><th>发证日期</th><th>证书编号</th><th>状态</th></tr></thead><tbody><tr v-for="cert in certificates.slice((page-1)*12,page*12)" :key="cert.id"><UiCell>{{cert.title}}</UiCell><UiCell label="姓名">{{cert.name}}</UiCell><UiCell label="发证日期">{{cert.issued}}</UiCell><UiCell label="证书编号">{{cert.id}}</UiCell><UiCell label="状态"><span class="chip success">已获得</span></UiCell></tr></tbody></table></div><UiPagination :page="page" :total="certificates.length" :page-size="12" @change="page=$event"/></section><EmptyState v-else message="完成启用证书的课程并通过测验后，证书会显示在这里。"><RouterLink class="btn" :to="{name:'courses'}">浏览课程</RouterLink></EmptyState></template><div v-else-if="snapshot&&courses.length" class="coursegrid catalog-grid"><RouterLink v-for="course in courses" :key="course.id" class="course course-tile learning-course-tile" :to="{name:'course-detail',params:{id:course.id}}"><CourseCard :course="course" :state="snapshot.state" :context="courseTask(snapshot.state,course,true)?'必修':'选修'" featured/><div class="learning-card-progress" :data-complete="progress(snapshot.state,course)===100"><div><span>学习进度</span><strong>{{progress(snapshot.state,course)}}%</strong></div><progress max="100" :value="progress(snapshot.state,course)" aria-label="学习进度"/></div></RouterLink></div><EmptyState v-else :message="emptyMessage"><RouterLink class="btn" :to="{name:'courses'}">浏览课程</RouterLink></EmptyState></template>
