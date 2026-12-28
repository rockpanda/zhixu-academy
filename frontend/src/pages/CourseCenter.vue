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
import UiSelect from '../components/UiSelect.vue'
import EmptyState from '../components/EmptyState.vue'
import CourseCard from '../components/CourseCard.vue'
const session = useSessionStore()
const route = useRoute()
const initial: CourseFilters = { query:'',category:'',tag:'',dept:'',required:'',status:'',sort:'最新发布' }
const filters = reactive({...initial})
watch(() => route.query.q, value => {
  filters.query = typeof value === 'string' ? value : ''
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
    <section class="catalog-bar">
      <div class="catalog-bar-top">
        <div class="sec-title"><h2>全部课程 <span class="count">{{ courses.length }}</span></h2></div>
        <div class="catalog-categories" role="group" aria-label="课程分类快捷筛选"><button v-for="category in ['',...snapshot.subjects]" :key="category" type="button" class="pill" :class="{sel:filters.category===category}" :aria-pressed="filters.category===category" @click="filters.category=category">{{category || '全部'}}</button></div>
      </div>
      <div class="filterbar catalog-toolbar">
        <UiSearch v-model="filters.query" label="搜索课程名称或讲师" placeholder="搜索课程或讲师" catalog />
        <div class="catalog-toolbar-controls">
          <UiDisclosure class="catalog-filter-menu" title="筛选" :count="advancedCount"><div class="catalog-filter-fields">
            <UiField label="学习性质"><UiSelect v-model="filters.required" aria-label="学习性质" :options="[{value:'',label:'全部'},{value:'必修',label:'必修'},{value:'选修',label:'选修'}]" /></UiField>
            <UiField label="学习状态"><UiSelect v-model="filters.status" aria-label="学习状态" :options="[{value:'',label:'全部'},{value:'未开始',label:'未开始'},{value:'进行中',label:'进行中'},{value:'已完成',label:'已完成'}]" /></UiField>
            <UiField label="发布部门"><UiSelect v-model="filters.dept" aria-label="发布部门" :options="[{value:'',label:'全部'},...snapshot.depts.map(dept=>({value:dept,label:dept}))]" /></UiField>
            <UiField v-if="snapshot.tags.length" label="课程标签"><UiSelect v-model="filters.tag" aria-label="课程标签" :options="[{value:'',label:'全部'},...snapshot.tags.map(tag=>({value:tag,label:tag}))]" /></UiField>
          </div></UiDisclosure>
          <div class="course-sort"><UiSelect v-model="filters.sort" variant="sort" align="right" aria-label="课程排序" :options="[{value:'最新发布',label:'最新发布'},{value:'最热学习',label:'最热学习'},{value:'完成率',label:'完成率'}]" /></div>
          <button v-if="active.length || filters.category || filters.sort!==initial.sort" class="linkbtn" type="button" @click="reset">重置</button>
        </div>
      </div>
    </section>
    <div v-if="active.length" class="filter-tags" role="group" aria-label="已选筛选条件"><button v-for="key in active" :key="key" class="filter-tag" type="button" :aria-label="`移除 ${filters[key]}`" @click="filters[key]=''"><span>{{filters[key]}}</span><i aria-hidden="true">×</i></button></div>
    <div v-if="courses.length" class="coursegrid catalog-grid"><RouterLink v-for="course in courses" :key="course.id" class="course course-tile" :to="{name:'course-detail',params:{id:course.id}}"><CourseCard :course="course" :state="snapshot.state" :context="courseTask(snapshot.state,course,true)?'必修':'选修'" featured /></RouterLink></div>
    <EmptyState v-else :message="hasCourses?'没有找到符合条件的课程，请调整筛选。':'暂无可学习的课程。'" />
  </template>
</template>
