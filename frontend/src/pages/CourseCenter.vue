<script setup lang="ts">
import { computed, reactive, watch } from 'vue'
import { useRoute } from 'vue-router'
import { useSessionStore } from '../stores/session'
import { courseTask, filterCourses, canLearn } from '../domain/courses'
import type { CourseFilters } from '../domain/courses'
import PageHeader from '../components/PageHeader.vue'
import UiSearch from '../components/UiSearch.vue'
import UiDisclosure from '../components/UiDisclosure.vue'
import UiField from '../components/UiField.vue'
import EmptyState from '../components/EmptyState.vue'
import CourseCard from '../components/CourseCard.vue'
const session = useSessionStore()
const route = useRoute()
const initial: CourseFilters = { query:'',category:'',tag:'',dept:'',required:'',status:'',sort:'最新发布' }
const filters = reactive({...initial})
watch(() => route.query.q, value => {
  if (typeof value === 'string') filters.query = value
}, { immediate: true })
const snapshot = computed(() => session.snapshot)
const courses = computed(() => snapshot.value ? filterCourses(snapshot.value,filters) : [])
const hasCourses = computed(() => snapshot.value?.state.courses?.some(course => canLearn(course,snapshot.value!.user.dept)))
const activeKeys = ['query','tag','dept','required','status'] as const
const active = computed(() => activeKeys.filter(key => filters[key]))
const advancedCount = computed(() => active.value.filter(key => key !== 'query').length)
function reset(){Object.assign(filters,initial)}
</script>
<template>
  <PageHeader title="课程中心" description="浏览公司课程，按岗位需要选择视频和课件。" />
  <template v-if="snapshot">
    <div class="sec-title catalog-list-head"><h2>全部课程 <span class="count">{{ courses.length }}</span></h2><div class="filterbar catalog-toolbar">
      <div class="catalog-categories" role="group" aria-label="课程分类快捷筛选"><button v-for="category in ['',...snapshot.subjects]" :key="category" type="button" class="pill" :class="{sel:filters.category===category}" :aria-pressed="filters.category===category" @click="filters.category=category">{{category || '全部'}}</button></div>
      <div class="catalog-toolbar-controls">
        <UiDisclosure class="catalog-filter-menu" title="筛选" :count="advancedCount"><div class="catalog-filter-fields">
          <UiField label="学习性质"><select v-model="filters.required"><option value="">全部</option><option>必修</option><option>选修</option></select></UiField>
          <UiField label="学习状态"><select v-model="filters.status"><option value="">全部</option><option>未开始</option><option>进行中</option><option>已完成</option></select></UiField>
          <UiField label="发布部门"><select v-model="filters.dept"><option value="">全部</option><option v-for="dept in snapshot.depts" :key="dept">{{dept}}</option></select></UiField>
          <UiField v-if="snapshot.tags.length" label="课程标签"><select v-model="filters.tag"><option value="">全部</option><option v-for="tag in snapshot.tags" :key="tag">{{tag}}</option></select></UiField>
        </div></UiDisclosure>
        <div class="course-sort"><select v-model="filters.sort" aria-label="课程排序"><option>最新发布</option><option>最热学习</option><option>完成率</option></select></div>
        <button v-if="active.length || filters.category || filters.sort!==initial.sort" class="linkbtn" type="button" @click="reset">重置</button><UiSearch v-model="filters.query" label="搜索课程名称或讲师" placeholder="搜索课程或讲师" catalog />
      </div>
    </div></div>
    <div v-if="active.length" class="filter-tags" role="group" aria-label="已选筛选条件"><button v-for="key in active" :key="key" class="filter-tag" type="button" :aria-label="`移除 ${filters[key]}`" @click="filters[key]=''"><span>{{filters[key]}}</span><i aria-hidden="true">×</i></button></div>
    <div v-if="courses.length" class="coursegrid catalog-grid"><RouterLink v-for="course in courses" :key="course.id" class="course course-tile" :to="{name:'course-detail',params:{id:course.id}}"><CourseCard :course="course" :state="snapshot.state" :context="courseTask(snapshot.state,course,true)?'必修':'选修'" featured /></RouterLink></div>
    <EmptyState v-else :message="hasCourses?'没有找到符合条件的课程，请调整筛选。':'暂无可学习的课程。'" />
  </template>
</template>
