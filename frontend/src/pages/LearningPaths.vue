<script setup lang="ts">
import { computed, reactive, ref, watch } from 'vue'
import { useRoute } from 'vue-router'
import { academyApi } from '../api/client'
import type { Course, LearningPath } from '../api/types'
import { progress } from '../domain/courses'
import { newId } from '../domain/editor'
import { useSessionStore } from '../stores/session'
import EmptyState from '../components/EmptyState.vue'
import PageHeader from '../components/PageHeader.vue'
import UiBanner from '../components/UiBanner.vue'
import UiButton from '../components/UiButton.vue'
import UiCell from '../components/UiCell.vue'
import UiChoiceList from '../components/UiChoiceList.vue'
import UiDialog from '../components/UiDialog.vue'
import UiDialogFooter from '../components/UiDialogFooter.vue'
import UiField from '../components/UiField.vue'
import UiIcon from '../components/UiIcon.vue'
import UiPagination from '../components/UiPagination.vue'
import UiRowActions from '../components/UiRowActions.vue'
import UiSelect from '../components/UiSelect.vue'

const route = useRoute()
const session = useSessionStore()
const snapshot = computed(() => session.snapshot)
const manage = computed(() => Boolean(route.meta.manage))
const selectedId = computed(() => (route.params.id ? String(route.params.id) : ''))
const listRouteName = computed(() => (manage.value ? 'path-admin' : 'paths'))

const items = computed(() => {
  if (!snapshot.value) return []
  return manage.value ? snapshot.value.state.managedPaths || [] : snapshot.value.state.paths || []
})

const selectedPath = computed(() => (selectedId.value ? items.value.find(item => item.id === selectedId.value) : undefined))

const pathCourses = computed(() => {
  if (!selectedPath.value || !snapshot.value) return []
  const byId = new Map((snapshot.value.state.courses || []).map(course => [course.id, course]))
  return selectedPath.value.courseIds.map(id => byId.get(id)).filter((item): item is Course => Boolean(item))
})

const pathCompletedCount = computed(() => {
  const state = snapshot.value?.state
  if (!state) return 0
  return pathCourses.value.filter(course => progress(state, course) === 100).length
})

const page = ref(1)
const pagedItems = computed(() => items.value.slice((page.value - 1) * 10, page.value * 10))
watch(
  () => items.value.length,
  total => {
    page.value = Math.min(page.value, Math.max(1, Math.ceil(total / 10)))
  },
)

const dialog = ref<'edit' | 'remove' | null>(null)
const target = ref<LearningPath | null>(null)
const busy = ref(false)
const error = ref('')
const feedback = ref('')

const form = reactive({
  id: '',
  revision: 0,
  title: '',
  intro: '',
  audience: '全公司',
  published: false,
  courseIds: [] as string[],
})

const publishedCourseChoices = computed(() =>
  (snapshot.value?.state.courses || [])
    .filter(course => course.status === '已发布')
    .map(course => ({ id: course.id, label: course.title, detail: course.dept })),
)

function completedCoursesCount(path: LearningPath): number {
  if (!snapshot.value) return 0
  const byId = new Map((snapshot.value.state.courses || []).map(course => [course.id, course]))
  return path.courseIds
    .map(id => byId.get(id))
    .filter((course): course is Course => Boolean(course))
    .filter(course => progress(snapshot.value!.state, course) === 100).length
}

function totalCoursesCount(path: LearningPath): number {
  if (!snapshot.value) return 0
  const byId = new Map((snapshot.value.state.courses || []).map(course => [course.id, course]))
  return path.courseIds.filter(id => byId.has(id)).length
}

function openEdit(item: LearningPath | null = null) {
  target.value = item
  error.value = ''
  Object.assign(form, {
    id: item?.id || newId(),
    revision: item?.revision ?? 0,
    title: item?.title || '',
    intro: item?.intro || '',
    audience: item?.audience || '全公司',
    published: item?.published ?? false,
    courseIds: [...(item?.courseIds || [])],
  })
  dialog.value = 'edit'
}

function openRemove(item: LearningPath) {
  target.value = item
  error.value = ''
  dialog.value = 'remove'
}

async function togglePublish(item: LearningPath) {
  if (busy.value) return
  busy.value = true
  feedback.value = ''
  error.value = ''
  try {
    await academyApi.savePath({
      id: item.id,
      revision: item.revision,
      title: item.title,
      intro: item.intro || '',
      audience: item.audience,
      courseIds: item.courseIds || [],
      published: !item.published,
    })
    await session.load()
    feedback.value = item.published ? '已取消发布' : '路径已发布'
  } catch (reason) {
    error.value = reason instanceof Error ? reason.message : '操作失败，请重试。'
  } finally {
    busy.value = false
  }
}

async function submitDialog() {
  if (busy.value || !dialog.value) return
  error.value = ''
  busy.value = true
  try {
    if (dialog.value === 'remove' && target.value) {
      await academyApi.savePath({
        id: target.value.id,
        revision: target.value.revision,
        remove: true,
      })
      feedback.value = '学习路径已删除'
    } else {
      await academyApi.savePath({
        id: form.id,
        revision: form.revision,
        title: form.title,
        intro: form.intro,
        audience: form.audience,
        published: form.published,
        courseIds: [...form.courseIds],
      })
      feedback.value = '学习路径已保存'
    }
    dialog.value = null
    await session.load()
  } catch (reason) {
    error.value = reason instanceof Error ? reason.message : '保存失败，请重试。'
  } finally {
    busy.value = false
  }
}
</script>

<template>
  <template v-if="selectedId">
    <template v-if="selectedPath && snapshot">
      <PageHeader :title="selectedPath.title" :description="selectedPath.intro || '按顺序完成路径中的课程。'">
        <RouterLink class="btn" :to="{ name: listRouteName }">
          <UiIcon name="back" />返回
        </RouterLink>
      </PageHeader>
      <section class="panel pad">
        <p class="meta">
          <template v-if="manage">{{ selectedPath.audience }} · </template>
          {{ pathCompletedCount }} / {{ pathCourses.length }} 门已完成
        </p>
        <template v-if="pathCourses.length">
          <RouterLink
            v-for="(course, index) in pathCourses"
            :key="course.id"
            class="row"
            :to="{ name: 'course-detail', params: { id: course.id } }"
          >
            <span class="tileicon"><UiIcon name="book" /></span>
            <div class="grow">
              <b>{{ index + 1 }}. {{ course.title }}</b>
              <p>{{ progress(snapshot.state, course) }}%</p>
            </div>
            <span class="chip" :class="progress(snapshot.state, course) === 100 ? 'success' : 'neutral'">
              {{ progress(snapshot.state, course) === 100 ? '已完成' : '未完成' }}
            </span>
          </RouterLink>
        </template>
        <EmptyState v-else message="路径中还没有可用课程。" />
      </section>
    </template>
    <EmptyState v-else message="学习路径不存在。">
      <RouterLink class="btn" :to="{ name: listRouteName }">返回路径列表</RouterLink>
    </EmptyState>
  </template>

  <template v-else-if="snapshot">
    <PageHeader title="学习路径" description="按岗位或主题串联多门课程。">
      <UiButton v-if="manage" primary icon="plus" :disabled="!!session.error" @click="openEdit(null)">
        新建路径
      </UiButton>
    </PageHeader>

    <UiBanner v-if="feedback">{{ feedback }}</UiBanner>
    <UiBanner v-if="error && !dialog" tone="danger">{{ error }}</UiBanner>

    <section v-if="!manage" class="panel pad">
      <template v-if="items.length">
        <RouterLink
          v-for="item in items"
          :key="item.id"
          class="row"
          :to="{ name: 'paths', params: { id: item.id } }"
        >
          <span class="tileicon"><UiIcon name="layers" /></span>
          <div class="grow">
            <b>{{ item.title }}</b>
            <p>{{ completedCoursesCount(item) }} / {{ totalCoursesCount(item) }} 门已完成</p>
          </div>
          <span
            class="chip"
            :class="totalCoursesCount(item) > 0 && completedCoursesCount(item) === totalCoursesCount(item) ? 'success' : 'neutral'"
          >
            {{ totalCoursesCount(item) > 0 && completedCoursesCount(item) === totalCoursesCount(item) ? '已完成' : '去学习' }}
          </span>
        </RouterLink>
      </template>
      <EmptyState v-else message="暂无学习路径。" />
    </section>

    <section v-else class="panel pad">
      <div class="sec-title"><h2>路径列表 <span class="count">{{ items.length }}</span></h2></div>
      <template v-if="pagedItems.length">
        <div class="tablewrap">
          <table class="mobile-table mobile-records" role="table">
            <thead>
              <tr>
                <th>名称</th>
                <th>可见范围</th>
                <th>课程数</th>
                <th>状态</th>
                <th>操作</th>
              </tr>
            </thead>
            <tbody>
              <tr v-for="item in pagedItems" :key="item.id" role="row">
                <UiCell>
                  <RouterLink :to="{ name: 'path-admin', params: { id: item.id } }">
                    <strong>{{ item.title }}</strong>
                  </RouterLink>
                </UiCell>
                <UiCell label="可见范围">{{ item.audience }}</UiCell>
                <UiCell label="课程数">{{ item.courseIds?.length || 0 }} 门</UiCell>
                <UiCell label="状态">
                  <span class="chip" :class="item.published ? 'success' : 'neutral'">
                    {{ item.published ? '已发布' : '草稿' }}
                  </span>
                </UiCell>
                <UiCell>
                  <UiRowActions :label="item.title">
                    <UiButton icon="edit" :disabled="busy" @click="openEdit(item)">编辑</UiButton>
                    <UiButton :icon="item.published ? 'x' : 'check'" :disabled="busy" @click="togglePublish(item)">
                      {{ item.published ? '取消发布' : '发布' }}
                    </UiButton>
                    <UiButton icon="trash" danger :disabled="busy" @click="openRemove(item)">删除</UiButton>
                  </UiRowActions>
                </UiCell>
              </tr>
            </tbody>
          </table>
        </div>
        <UiPagination :page="page" :total="items.length" :page-size="10" @change="page = $event" />
      </template>
      <EmptyState v-else icon="layers" message="暂无学习路径。新建路径后，可按学习顺序添加课程。" />
    </section>

    <UiDialog
      v-if="dialog"
      :title="dialog === 'remove' ? '删除学习路径' : target ? '编辑学习路径' : '新建学习路径'"
      :busy="busy"
      @close="dialog = null"
    >
      <form @submit.prevent="submitDialog">
        <div v-if="dialog === 'remove' && target" class="confirmation-impact">
          <strong>{{ target.title }}</strong>
          <p>删除后学员将无法再看到该路径。</p>
        </div>
        <template v-else>
          <UiField label="路径名称">
            <input v-model="form.title" maxlength="80" required />
          </UiField>
          <UiField label="简介">
            <textarea v-model="form.intro" maxlength="500" rows="3" />
          </UiField>
          <UiField label="可见范围">
            <UiSelect
              v-model="form.audience"
              aria-label="可见范围"
              :options="[
                { value: '全公司', label: '全公司' },
                ...snapshot.depts.map(dept => ({ value: dept, label: dept })),
              ]"
            />
          </UiField>
          <UiChoiceList
            v-model="form.courseIds"
            legend="包含课程（按勾选顺序）"
            :items="publishedCourseChoices"
            searchable
            ordered
            empty-text="暂无已发布课程。"
          />
        </template>
        <UiBanner v-if="error" tone="danger">{{ error }}</UiBanner>
        <UiDialogFooter
          :label="dialog === 'remove' ? '确认删除' : '保存路径'"
          :busy="busy"
          :danger="dialog === 'remove'"
          @cancel="dialog = null"
        />
      </form>
    </UiDialog>
  </template>
</template>
