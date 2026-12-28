<script setup lang="ts">
import { computed, ref, watch } from 'vue'
import {useRoute} from 'vue-router'
import QuizDialog from '../components/QuizDialog.vue'
import { useSessionStore } from '../stores/session'
import { managedCourse } from '../domain/courses'
import type { Course, DeletedCourse } from '../api/types'
import { academyApi } from '../api/client'
import PageHeader from '../components/PageHeader.vue'
import CourseCard from '../components/CourseCard.vue'
import CourseModuleTabs from '../components/CourseModuleTabs.vue'
import UiButton from '../components/UiButton.vue'
import UiRowActions from '../components/UiRowActions.vue'
import UiPagination from '../components/UiPagination.vue'
import UiDialog from '../components/UiDialog.vue'
import UiDialogFooter from '../components/UiDialogFooter.vue'
import UiBanner from '../components/UiBanner.vue'
import UiField from '../components/UiField.vue'
import UiSearch from '../components/UiSearch.vue'
import UiSelect from '../components/UiSelect.vue'
import EmptyState from '../components/EmptyState.vue'
const session=useSessionStore(), snapshot=computed(()=>session.snapshot)
const route=useRoute(),quizCourse=ref('')
const savedCourseId=computed(()=>typeof route.query.courseId==='string'?route.query.courseId:'')
const savedMessage=computed(()=>route.query.saved==='converting'?'草稿已保存，课件转换完成后可返回发布。':route.query.saved?`课程已保存 · ${route.query.saved}`:'')
const trash=ref(false),sort=ref('newest'),page=ref(1),success=ref(''),error=ref(''),busy=ref(false)
const showRetention=ref(false),retentionDays=ref(0),retentionError=ref(''),retentionRevision=ref(0)
function openRetention(){retentionDays.value=snapshot.value?.state.siteSettings?.courseTrashRetentionDays||0;retentionRevision.value=snapshot.value?.state.siteSettings?.revision||0;retentionError.value='';showRetention.value=true}
async function saveRetention(){if(busy.value)return;busy.value=true;retentionError.value='';try{await academyApi.saveTrashRetention(retentionRevision.value,retentionDays.value);showRetention.value=false;success.value='自动清理设置已保存。';await session.load()}catch(reason){retentionError.value=(reason as Error).message}finally{busy.value=false}}
const canPublish=computed(()=>Boolean(snapshot.value?.state.permissions.includes('course.publish')))
const canTrash=computed(()=>canPublish.value && Array.isArray(snapshot.value?.state.deletedCourses))
const superAdmin=computed(()=>Boolean(snapshot.value?.user.roles.includes('超级管理员')))
const catalog=computed(()=>{
  if(!snapshot.value)return []
  const compare=(a:Course,b:Course)=>sort.value==='oldest'?a.date.localeCompare(b.date):sort.value==='name'?a.title.localeCompare(b.title,'zh-CN',{numeric:true}):sort.value==='chapters'?b.chapters.length-a.chapters.length:b.date.localeCompare(a.date)
  return (snapshot.value.state.courses||[]).filter(course=>managedCourse(course,snapshot.value!)).sort((a,b)=>Number(!!b.managementPinned)-Number(!!a.managementPinned)||compare(a,b))
})
const keyword = ref('')
const status = ref('')
const options = computed(() => [
  { value: '', label: '全部状态' },
  ...Array.from(new Set(catalog.value.map(course => course.status)), value => ({ value, label: value })),
])
const courses = computed(() => {
  const term = keyword.value.trim().toLowerCase()
  return catalog.value.filter(course => (!status.value || course.status === status.value) &&
    [course.title, course.author, course.category].join(' ').toLowerCase().includes(term))
})
const deleted=computed(()=>snapshot.value?(snapshot.value.state.deletedCourses||[]).filter(course=>managedCourse(course,snapshot.value!)).sort((a,b)=>b.deletedAt.localeCompare(a.deletedAt)):[])
const total=computed(()=>trash.value?deleted.value.length:courses.value.length)
watch([sort,trash,keyword,status],()=>{page.value=1});watch(total,count=>{page.value=Math.min(page.value,Math.max(1,Math.ceil(count/12)))})
watch(options, choices => { if (!choices.some(item => item.value === status.value)) status.value = '' })
watch(canTrash,available=>{if(!available)trash.value=false})
type Operation='pin'|'unpin'|'delete'|'restore'|'purge'|'unpublish'|'republish'|'course-review-publish'|'featured'
const action=ref<Operation|null>(null),target=ref<Course|DeletedCourse|null>(null)
const labels:Record<Operation,string>={pin:'置顶课程',unpin:'取消置顶',delete:'删除课程',restore:'恢复课程',purge:'永久删除课程',unpublish:'下架课程',republish:'上架课程','course-review-publish':'发布课程',featured:'设置精选'}
const label=computed(()=>action.value==='featured'&&target.value&&'featured' in target.value&&target.value.featured?'取消精选':action.value?labels[action.value]:'')
const detail=computed(()=>action.value==='purge'?'永久删除会同时清除课程、学习记录、测验、证书和关联任务。':action.value==='delete'?'课程将移入回收站，恢复前学员无法访问，学习记录保留。':action.value==='unpublish'?'课程下架后学员暂时无法访问，学习记录保留。':'确认执行此课程操作。')
function open(operation:Operation,course:Course|DeletedCourse){action.value=operation;target.value=course;error.value=''}
async function submit(){
  if(!action.value||!target.value||busy.value||session.error)return
  busy.value=true;error.value='';success.value=''
  const course=target.value,op=action.value,item={id:course.id,revision:course.revision}
  try{
    if(op==='featured')await academyApi.featureCourse({...item,featured:!('featured' in course&&course.featured)})
    else if(op==='unpublish'||op==='republish'||op==='course-review-publish')await academyApi.changeCourse(op,item)
    else await academyApi.organizeCourse(op,item)
    success.value=label.value+'已完成。';action.value=null;await session.load()
  }catch(reason){error.value=(reason as Error).message}finally{busy.value=false}
}
</script>
<template><div v-if="snapshot" class="admin-course-page"><PageHeader :title="trash?'课程回收站':'课程管理'" :description="`共 ${total} 门课程`"><div class="actions course-header-actions"><UiButton v-if="canTrash" :icon="trash?'left':'trash'" @click="trash=!trash">{{trash?'返回课程列表':'回收站'}}</UiButton><UiButton v-if="trash&&superAdmin&&snapshot.supportsConversion" :disabled="!!session.error" @click="openRetention">自动清理</UiButton><RouterLink v-if="!trash" class="btn primary" :to="{name:'course-editor',params:{id:'new'}}">新建课程</RouterLink></div></PageHeader>
<CourseModuleTabs v-if="!trash" current="courses"/><UiBanner v-if="success||savedMessage" class="editor-saved-banner"><span>{{success||savedMessage}}</span><div v-if="!success&&savedCourseId&&canPublish" class="actions"><UiButton @click="quizCourse=savedCourseId">配置课程测验</UiButton><RouterLink class="btn" :to="{name:'admin-course-detail',params:{id:savedCourseId}}">查看详情</RouterLink></div></UiBanner>
<template v-if="trash"><section v-if="deleted.length" class="panel pad"><div class="tablewrap"><table><thead><tr><th>课程名称</th><th>发布部门</th><th>原状态</th><th>删除时间</th><th>操作</th></tr></thead><tbody><tr v-for="course in deleted.slice((page-1)*12,page*12)" :key="course.id"><td>{{course.title}}</td><td>{{course.dept}}</td><td><span class="chip neutral">{{course.status}}</span></td><td>{{new Date(course.deletedAt).toLocaleString('zh-CN',{timeZone:'Asia/Shanghai'})}}</td><td><UiRowActions :label="course.title"><UiButton :disabled="!!session.error" @click="open('restore',course)">恢复</UiButton><UiButton v-if="superAdmin" icon="trash" danger :disabled="!!session.error" @click="open('purge',course)">永久删除</UiButton></UiRowActions></td></tr></tbody></table></div></section><EmptyState v-else message="回收站暂无课程。"/></template>
<template v-else>
<form class="panel filterbar catalog-tools" aria-label="课程筛选" @submit.prevent>
  <UiSearch v-model="keyword" label="搜索课程、讲师或分类" />
  <UiSelect v-model="status" :options="options" aria-label="课程状态" />
  <div class="course-sort"><UiSelect v-model="sort" variant="sort" align="right" aria-label="课程排序" :options="[{value:'newest',label:'最近更新'},{value:'oldest',label:'最早更新'},{value:'name',label:'课程名称'},{value:'chapters',label:'章节最多'}]" /></div>
  <UiButton v-if="keyword || status" @click="keyword = ''; status = ''">清除筛选</UiButton>
</form>
<div v-if="courses.length" class="coursegrid catalog-grid"><article v-for="course in courses.slice((page-1)*12,page*12)" :key="course.id" class="course course-tile admin-course-card"><RouterLink class="admin-course-link" :to="{name:'admin-course-detail',params:{id:course.id}}" :aria-label="`查看${course.title}详情`"><CourseCard :course="course" :state="snapshot.state" :context="course.dept"/></RouterLink><div class="admin-course-controls"><div class="admin-course-controls-row"><span v-if="course.featured&&course.status==='已发布'" class="chip amber">精选</span><span class="chip" :class="course.status==='已发布'?'success':course.status==='待审核'?'amber':'neutral'">{{course.status}}</span><UiRowActions :label="course.title"><RouterLink class="btn" :to="{name:'course-editor',params:{id:course.id}}">编辑</RouterLink><UiButton v-if="canPublish" @click="quizCourse=course.id">配置测验</UiButton><template v-if="canPublish"><UiButton v-if="(snapshot.state.edits?.[course.id]||course).status==='待审核'" :disabled="!!session.error" @click="open('course-review-publish',course)">{{snapshot.state.edits?.[course.id]?'发布修订':'发布'}}</UiButton><UiButton v-if="course.status==='已发布'" :disabled="!!session.error" @click="open('unpublish',course)">下架</UiButton><UiButton v-if="course.status==='已下架'&&(course.version||0)>0" :disabled="!!session.error" @click="open('republish',course)">上架</UiButton><UiButton v-if="course.status==='已发布'" :disabled="!!session.error" @click="open('featured',course)">{{course.featured?'取消精选':'设置精选'}}</UiButton><UiButton v-if="canTrash" :disabled="!!session.error" @click="open(course.managementPinned?'unpin':'pin',course)">{{course.managementPinned?'取消置顶':'置顶'}}</UiButton><UiButton v-if="canTrash" icon="trash" danger :disabled="!!session.error" @click="open('delete',course)">删除课程</UiButton></template></UiRowActions></div><div class="admin-course-extra-status"><span v-if="snapshot.state.edits?.[course.id]" class="chip amber">{{snapshot.state.edits[course.id].status==='待审核'?'修订待审核':'有修订'}}</span><span v-if="course.managementPinned" class="chip amber">置顶</span></div></div></article></div><EmptyState v-else :message="keyword || status ? '没有符合条件的课程。' : '暂无可管理课程。'"/></template>
<UiPagination :page="page" :total="total" :page-size="12" @change="page=$event"/><QuizDialog v-if="quizCourse" :course="quizCourse" edit @close="quizCourse=''"/><UiDialog v-if="showRetention" title="自动清理" :busy="busy" @close="showRetention=false"><form @submit.prevent="saveRetention"><UiField label="课程在回收站的保留时间"><UiSelect v-model="retentionDays" aria-label="课程在回收站的保留时间" :options="[{value:0,label:'关闭'},{value:7,label:'保留 7 天'},{value:30,label:'保留 30 天'},{value:90,label:'保留 90 天'}]" /></UiField><p class="footnote">从移入回收站当天起计算。开启后，之前已超过保留期限的课程及其学习记录、关联任务也会永久删除。</p><UiBanner v-if="retentionError" tone="danger">{{retentionError}}</UiBanner><UiDialogFooter label="保存设置" :busy="busy" @cancel="showRetention=false"/></form></UiDialog><UiDialog v-if="action&&target" :title="label" :busy="busy" @close="action=null"><form @submit.prevent="submit"><div class="confirmation-impact"><strong>{{target.title}}</strong><p>{{detail}}</p></div><UiBanner v-if="error" tone="danger">{{error}}</UiBanner><UiDialogFooter :label="label" :busy="busy" :danger="action==='delete'||action==='purge'" @cancel="action=null"/></form></UiDialog></div></template>
