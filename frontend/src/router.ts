import { createRouter, createWebHashHistory } from 'vue-router'
import AdminCourseDetail from './pages/AdminCourseDetail.vue'
import AdminHome from './pages/AdminHome.vue'
import AuditLog from './pages/AuditLog.vue'
import CourseCatalogSettings from './pages/CourseCatalogSettings.vue'
import CourseCenter from './pages/CourseCenter.vue'
import CourseDetail from './pages/CourseDetail.vue'
import CourseEditor from './pages/CourseEditor.vue'
import CourseManagement from './pages/CourseManagement.vue'
import Departments from './pages/Departments.vue'
import DingtalkSettings from './pages/DingtalkSettings.vue'
import Home from './pages/Home.vue'
import LearningPaths from './pages/LearningPaths.vue'
import LearningPlayer from './pages/LearningPlayer.vue'
import LearningTasks from './pages/LearningTasks.vue'
import MyLearning from './pages/MyLearning.vue'
import Notifications from './pages/Notifications.vue'
import Operations from './pages/Operations.vue'
import Profile from './pages/Profile.vue'
import Reports from './pages/Reports.vue'
import Resources from './pages/Resources.vue'
import Roles from './pages/Roles.vue'
import SiteSettings from './pages/SiteSettings.vue'
import TaskDetail from './pages/TaskDetail.vue'
import TaskManagement from './pages/TaskManagement.vue'
import Users from './pages/Users.vue'
import { canAccessRoute, preferredWorkspace } from './domain/navigation'
import { useSessionStore } from './stores/session'

export const router = createRouter({
  history: createWebHashHistory(),
  scrollBehavior(to, from, savedPosition) {
    if (savedPosition) return savedPosition
    if (to.name !== from.name || to.params.id !== from.params.id) return { top: 0, left: 0 }
    return false
  },
  routes: [
    { path: '/', name: 'root', component: Home, meta: { title: '知序学堂' } },
    { path: '/home', name: 'home', component: Home, meta: { title: '学习首页' } },
    { path: '/admin-home', name: 'admin-home', component: AdminHome, meta: { title: '工作台', management: true } },
    { path: '/reports', name: 'reports', component: Reports, meta: { title: '学习报表', management: true } },
    { path: '/operations', name: 'operations', component: Operations, meta: { title: '运营管理', management: true } },
    { path: '/operations/audit', redirect: '/audit' },
    { path: '/profile', name: 'profile', component: Profile, meta: { title: '个人设置' } },
    { path: '/site-settings/:section?', name: 'site-settings', component: SiteSettings, meta: { title: '全站设置', management: true } },
    { path: '/login-copy', name: 'login-copy', component: SiteSettings, meta: { title: '全站设置', management: true, active: 'site-settings' } },
    { path: '/dingtalk', name: 'dingtalk', component: DingtalkSettings, meta: { title: '钉钉设置', management: true } },
    { path: '/audit', name: 'audit', component: AuditLog, meta: { title: '操作日志', management: true } },
    { path: '/departments', name: 'departments', component: Departments, meta: { title: '部门管理', management: true } },
    { path: '/users', name: 'users', component: Users, meta: { title: '用户管理', management: true } },
    { path: '/roles/:role?', name: 'roles', component: Roles, meta: { title: '角色权限', management: true } },
    { path: '/courses', name: 'courses', component: CourseCenter, meta: { title: '课程中心' } },
    { path: '/courses/:id', name: 'course-detail', component: CourseDetail, meta: { title: '课程详情', active: 'courses' } },
    { path: '/learn/:id/:chapter?', name: 'learn', component: LearningPlayer, meta: { title: '课程学习', active: 'courses' } },
    { path: '/my-learning', name: 'my-learning', component: MyLearning, meta: { title: '我的学习' } },
    { path: '/tasks', name: 'tasks', component: LearningTasks, meta: { title: '学习任务' } },
    { path: '/paths/:id?', name: 'paths', component: LearningPaths, meta: { title: '学习路径', manage: false } },
    { path: '/assign', name: 'assign', component: TaskManagement, meta: { title: '任务管理', management: true } },
    { path: '/assign/:id', name: 'task-detail', component: TaskDetail, meta: { title: '任务详情', management: true, active: 'assign' } },
    { path: '/path-admin/:id?', name: 'path-admin', component: LearningPaths, meta: { title: '学习路径', management: true, manage: true } },
    { path: '/editor', name: 'editor', component: CourseManagement, meta: { title: '课程管理', management: true } },
    { path: '/editor/:id/detail', name: 'admin-course-detail', component: AdminCourseDetail, meta: { title: '课程详情', management: true, active: 'editor' } },
    { path: '/editor/:id/:section?/:chapter?', name: 'course-editor', component: CourseEditor, meta: { title: '课程编辑', management: true, active: 'editor' } },
    { path: '/catalog-settings/department', redirect: '/departments' },
    { path: '/catalog-settings/:kind?', name: 'catalog-settings', component: CourseCatalogSettings, meta: { title: '课程管理', management: true, active: 'editor' } },
    { path: '/resources', name: 'resources', component: Resources, meta: { title: '资源库', management: true } },
    { path: '/notifications', name: 'notifications', component: Notifications, meta: { title: '通知中心' } },
    { path: '/:pathMatch(.*)*', redirect: '/home' },
  ],
})

router.beforeEach(async (to, from) => {
  const session = useSessionStore()
  // Avoid replacing a playing lesson or an editor on a query-only change.
  if (!session.snapshot) await session.ensureFresh()
  else if (from.name && from.name !== 'learn' && from.name !== to.name) {
    const live = ['home', 'courses', 'course-detail', 'my-learning', 'paths', 'notifications', 'reports', 'admin-home', 'task-detail', 'assign', 'tasks']
    await session.ensureFresh(live.includes(String(to.name)) ? 0 : 30000)
  }
  if (to.name === 'root') {
    return { name: session.snapshot ? preferredWorkspace(session.snapshot) : 'home' }
  }
  if (session.snapshot && (to.name === 'notifications' || to.name === 'profile')) {
    to.meta.management = from.name ? Boolean(from.meta.management) : preferredWorkspace(session.snapshot) === 'admin-home'
  }
  if (session.snapshot && !canAccessRoute(session.snapshot, String(to.name))) {
    return { name: 'home' }
  }
})

router.afterEach((to, _from, failure) => {
  if (failure) return
  const account = useSessionStore().snapshot?.user
  if (account && to.name !== 'notifications' && to.name !== 'profile') {
    try {
      localStorage.setItem('zhixu.workspace.' + account.id, to.meta.management ? 'admin-home' : 'home')
    } catch { /* 禁用存储时仍可正常切换 */ }
  }
  document.title = `${String(to.meta.title || '知序学堂')} · 知序学堂`
})
