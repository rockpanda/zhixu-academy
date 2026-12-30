<script setup lang="ts">
import { computed, onBeforeUnmount, onMounted, ref, watch } from 'vue'
import { useRoute, useRouter } from 'vue-router'
import { useSessionStore } from './stores/session'
import { workspaceGroups, hasManagementWorkspace, canAccessRoute } from './domain/navigation'
import { shownRoles } from './domain/reports'
import { flushStudyBeforeLogout } from './domain/study'
import UiIcon from './components/UiIcon.vue'
import UiButton from './components/UiButton.vue'
import UiBanner from './components/UiBanner.vue'
import EmptyState from './components/EmptyState.vue'

const session = useSessionStore()
const route = useRoute()
const router = useRouter()
const groups = computed(() => session.snapshot ? workspaceGroups(session.snapshot, Boolean(route.meta.management)) : [])
const canSwitch = computed(() => session.snapshot && hasManagementWorkspace(session.snapshot))
const workspaceHome = computed(() => route.meta.management ? 'admin-home' : 'home')
const user = computed(() => session.snapshot?.user)
const brand = computed(() => session.snapshot?.state.loginCopy?.siteTitle || '知序学堂')
const brandLogo = computed(() => session.snapshot?.state.brandLogo || session.snapshot?.state.loginCopy?.hasLogo ? (session.snapshot?.state.loginCopy?.revision || session.snapshot?.state.brandLogo || 1) : 0)
const allowed = computed(() => session.snapshot && canAccessRoute(session.snapshot, String(route.name)))
const breadcrumbs = computed(() => {
  const mgmt = Boolean(route.meta.management)
  const rootLabel = mgmt ? '管理中心' : '学习空间'
  const rootRoute = mgmt && session.snapshot && canAccessRoute(session.snapshot, 'admin-home') ? 'admin-home' : 'home'
  const name = String(route.name || '')
  const currentTitle = String(route.meta.title || '')
  const list: { label: string; to?: string }[] = [{ label: rootLabel, to: rootRoute }]
  if (name === 'course-detail' || name === 'learn') {
    list.push({ label: '课程中心', to: 'courses' })
  } else if (name === 'admin-course-detail' || name === 'course-editor' || (name === 'catalog-settings' && session.snapshot && canAccessRoute(session.snapshot, 'editor'))) {
    list.push({ label: '课程管理', to: 'editor' })
  } else if (name === 'task-detail') {
    list.push({ label: '任务管理', to: 'assign' })
  }
  if (currentTitle && name !== 'home' && name !== 'admin-home' && name !== 'root' && currentTitle !== '课程管理') {
    list.push({ label: currentTitle })
  } else if (name === 'catalog-settings') {
    list.push({ label: route.params.kind === 'tag' ? '课程标签' : '课程分类' })
  }
  return list
})
const viewport = window.matchMedia('(max-width: 800px)')
const mobile = ref(viewport.matches)
const mobileOpen = ref(false)
const collapsed = ref(false)
const globalQuery = ref('')
const globalSearchRef = ref<HTMLInputElement | null>(null)
const logoutFormRef = ref<HTMLFormElement | null>(null)
const logoutError = ref('')
const appleShortcut = /^(Mac|iPhone|iPad|iPod)/i.test(navigator.platform || '')
const searchShortcutText = appleShortcut ? '⌘ K' : 'Ctrl + K'
try { collapsed.value = localStorage.getItem('zhixu.academy.sidebar-collapsed') === '1' } catch { /* storage may be unavailable */ }
function focusMain() { document.getElementById('main')?.focus() }
function submitGlobalSearch() {
  const q = globalQuery.value.trim()
  void router.push({ name: 'courses', query: q ? { q } : undefined })
}
function onGlobalKeyDown(event: KeyboardEvent) {
  if ((event.metaKey || event.ctrlKey) && event.key.toLowerCase() === 'k') {
    event.preventDefault()
    globalSearchRef.value?.focus()
  }
}
// Refresh read-only views on return, without reinitializing open forms or the player.
function refreshVisiblePage() {
  if (document.hidden || document.querySelector('dialog[open]')) return
  if (['home', 'my-learning', 'courses', 'course-detail', 'tasks', 'paths', 'notifications',
    'admin-home', 'reports', 'assign', 'operations'].includes(String(route.name))) {
    void session.ensureFresh(15000)
  }
}
onMounted(() => {
  window.addEventListener('keydown', onGlobalKeyDown)
  document.addEventListener('visibilitychange', refreshVisiblePage)
})
watch(() => route.query.q, value => {
  globalQuery.value = typeof value === 'string' ? value : ''
}, { immediate: true })
async function handleLogout() {
  logoutError.value = ''
  const synced = await flushStudyBeforeLogout()
  if (!synced) {
    logoutError.value = '进度尚未同步，请稍后重试退出'
    return
  }
  logoutFormRef.value?.submit()
}
function toggleNavigation() {
  if (mobile.value) mobileOpen.value = !mobileOpen.value
  else {
    collapsed.value = !collapsed.value
    try { localStorage.setItem('zhixu.academy.sidebar-collapsed', collapsed.value ? '1' : '0') } catch { /* keep the current state */ }
  }
}
function onResize(event: MediaQueryListEvent) {
  mobile.value = event.matches
  mobileOpen.value = false
}
viewport.addEventListener('change', onResize)
watch(mobileOpen, value => document.body.classList.toggle('menuopen', value))
watch(() => route.fullPath, () => { mobileOpen.value = false })
onBeforeUnmount(() => {
  window.removeEventListener('keydown', onGlobalKeyDown)
  document.removeEventListener('visibilitychange', refreshVisiblePage)
  viewport.removeEventListener('change', onResize)
  document.body.classList.remove('menuopen')
})
</script>

<template>
  <a class="skip" href="#main" @click.prevent="focusMain">跳至主要内容</a>
  <div id="shell" :class="{ 'nav-collapsed': collapsed, 'management-space': route.meta.management }">
    <div v-if="user" class="shell">
      <button type="button" class="mobileveil" aria-hidden="true" tabindex="-1" @click="mobileOpen = false" />
      <aside id="primary-sidebar" class="sidebar">
        <RouterLink v-if="brandLogo" class="brand brand-logo" :to="{ name: workspaceHome }" :aria-label="`${brand}首页`"><img class="sidebar-logo" :src="`/login-logo?v=${brandLogo}`" alt="" /></RouterLink>
        <RouterLink v-else class="brand oen-lockup" :to="{ name: workspaceHome }" :aria-label="`${brand}首页`"><span class="oen-wordmark"><strong>{{ brand }}</strong><small>ORANGE<br>ENGLISH</small></span></RouterLink>
        <button class="iconbtn mobile-close" type="button" aria-label="收起导航" @click="mobileOpen = false"><UiIcon name="x" /></button>
        <nav class="workspace-nav" aria-label="主导航">
          <div v-if="canSwitch" class="workspace-switch" aria-label="切换空间" role="group">
            <RouterLink v-for="space in [{ name: 'home', label: '学习空间', icon: 'book' }, { name: 'admin-home', label: '管理中心', icon: 'grid' }]"
              :key="space.name" :to="{ name: space.name }" :aria-current="workspaceHome === space.name ? 'true' : undefined"
              :aria-label="space.label" :title="space.label">
              <UiIcon :name="space.icon" /><span>{{ space.label }}</span>
            </RouterLink>
          </div>
          <div class="side-scroll" :key="workspaceHome">
            <template v-for="group in groups" :key="group.title">
              <div v-if="group.title !== '管理中心' && (!canSwitch || group.title !== '学习空间')" class="navgroup" :class="{ admin: group.title !== '学习空间' }"><span>{{ group.title }}</span></div>
              <RouterLink
                v-for="item in group.items"
                :key="item.route"
                class="navlink"
                :to="{ name: item.route }"
                :aria-current="(route.meta.active || route.name) === item.route ? 'page' : undefined"
                :title="item.title"
              >
                <span class="navicon"><UiIcon :name="item.icon" /></span>
                <span class="nav-label">{{ item.title }}</span>
              </RouterLink>
            </template>
          </div>
        </nav>
        <div class="sidefoot"><RouterLink class="user-box" :to="{ name: 'profile' }" aria-label="个人设置"><span class="avatar"><img v-if="user.profile?.hasAvatar" :src="`/api/profile-avatar?v=${user.profile.revision}`" alt="" /><template v-else>{{ user.name.slice(-1) }}</template></span><span class="user-info"><b>{{ user.name }}</b><small>{{ user.dept }} · {{ shownRoles(user.roles).join('、') }}</small></span></RouterLink></div>
      </aside>
      <div class="area" :inert="mobile && mobileOpen">
        <header class="topbar">
          <div class="crumb"><button type="button" class="iconbtn nav-toggle" aria-controls="primary-sidebar" :aria-expanded="mobile ? mobileOpen : !collapsed" :aria-label="(mobile ? mobileOpen : !collapsed) ? '收起导航' : '打开导航'" @click="toggleNavigation"><span class="desktop-nav-icon"><UiIcon name="sidebar" /></span><span class="mobile-nav-icon"><UiIcon name="menu" /></span></button><nav class="topbar-breadcrumb" aria-label="页面位置"><template v-for="(crumb, index) in breadcrumbs" :key="crumb.label"><span v-if="index > 0" class="crumb-sep" aria-hidden="true">/</span><RouterLink v-if="crumb.to && index < breadcrumbs.length - 1" class="crumb-link" :to="{ name: crumb.to }">{{ crumb.label }}</RouterLink><span v-else class="workspace-label">{{ crumb.label }}</span></template></nav></div>
          <div class="topactions"><form class="globalsearch filter-query" id="global-form" @submit.prevent="submitGlobalSearch"><UiIcon name="search" /><input ref="globalSearchRef" v-model="globalQuery" type="search" aria-label="全局搜索课程" placeholder="搜索课程、讲师…" autocomplete="off" /><kbd aria-hidden="true">{{ searchShortcutText }}</kbd></form><RouterLink class="iconbtn" :to="{ name: 'notifications' }" :aria-label="`通知中心，${session.unread}条未读`"><UiIcon name="bell" /><i v-if="session.unread" class="notice-dot" /></RouterLink><span class="topdivider" /><form ref="logoutFormRef" method="post" action="/logout" @submit.prevent="handleLogout"><button class="iconbtn" aria-label="退出登录" type="submit"><UiIcon name="logout" /></button></form></div>
        </header>
        <main id="main" class="content" tabindex="-1">
          <UiBanner v-if="logoutError" tone="danger">{{ logoutError }}</UiBanner>
          <UiBanner v-if="session.error" tone="danger">{{ session.error }} <UiButton @click="session.load()">刷新数据</UiButton></UiBanner>
          <RouterView v-if="allowed" />
          <EmptyState v-else message="当前角色没有此页面的访问权限。"><RouterLink class="btn" :to="{ name: 'home' }">返回学习首页</RouterLink></EmptyState>
        </main>
      </div>
    </div>
    <main v-else class="content" id="main" tabindex="-1">
      <UiBanner v-if="session.error" tone="danger">{{ session.error }} <UiButton @click="session.load()">重试</UiButton></UiBanner>
      <p v-else role="status">正在加载…</p>
    </main>
  </div>
</template>
