import type { Snapshot } from '../api/types.ts'

export interface NavItem {
  route: string
  title: string
  icon: string
}
export interface NavGroup { title: string; items: NavItem[] }

export function navigation(snapshot: Snapshot): NavGroup[] {
  const { state, user } = snapshot
  const permission = (key: string) => state.permissions.includes(key)
  const superAdmin = user.roles.includes('超级管理员')
  const accounts = Array.isArray(state.accounts) && Array.isArray(state.rolePolicies)
  const canEdit = permission('course.edit')
  const canAssign = permission('task.assign')
  const canReport = permission('report.view')
  const operate = Boolean(state.operationsManager)
  const candidate = (allowed: boolean, route: string, title: string, icon: string): NavItem[] =>
    allowed ? [{ route, title, icon }] : []
  const groups: NavGroup[] = [
    { title: '学习空间', items: [
      { route: 'home', title: '学习首页', icon: 'home' },
      { route: 'courses', title: '课程中心', icon: 'grid' },
      { route: 'my-learning', title: '我的学习', icon: 'book' },
      { route: 'tasks', title: '学习任务', icon: 'task' },
      ...candidate(Array.isArray(state.paths), 'paths', '学习路径', 'layers'),
    ] },
    { title: '管理中心', items: [
      ...candidate(canEdit || canAssign || canReport || accounts || operate || superAdmin || Array.isArray(state.managedPaths) || Boolean(state.catalogKinds?.length), 'admin-home', '工作台', 'home'),
    ] },
    { title: '培训管理', items: [
      ...candidate(canEdit, 'editor', '课程管理', 'ppt'),
      ...candidate(canAssign, 'assign', '任务管理', 'assign'),
      ...candidate(canEdit, 'resources', '资源库', 'folder'),
      ...candidate(Array.isArray(state.managedPaths), 'path-admin', '学习路径', 'layers'),
      ...candidate(!canEdit && Boolean(state.catalogKinds?.some(kind => kind === 'category' || kind === 'tag')), 'catalog-settings', '课程分类与标签', 'grid'),
    ] },
    { title: '运营与数据', items: [
      ...candidate(canReport, 'reports', '学习报表', 'chart'),
      ...candidate(operate, 'operations', '运营管理', 'notice'),
    ] },
    { title: '组织管理', items: [
      ...candidate(Boolean(state.catalogKinds?.includes('department')), 'departments', '部门管理', 'people'),
      ...candidate(accounts, 'users', '用户管理', 'user'),
      ...candidate(accounts, 'roles', '角色权限', 'shield'),
    ] },
    { title: '系统管理', items: [
      ...candidate(superAdmin && accounts && Boolean(state.siteSettings || state.loginCopy), 'site-settings', '全站设置', 'settings'),
      ...candidate(superAdmin, 'dingtalk', '钉钉设置', 'people'),
      ...candidate(superAdmin, 'audit', '操作日志', 'clock'),
    ] },
  ]
  return groups.filter(group => group.items.length > 0)
}

export function canAccessRoute(snapshot: Snapshot, route: string): boolean {
  if (route === 'notifications' || route === 'course-detail' || route === 'learn' || route === 'profile') return true
  if (route === 'login-copy') {
    return navigation(snapshot).some(group => group.items.some(item => item.route === 'site-settings'))
  }
  if (route === 'task-detail') return snapshot.state.permissions.includes('task.assign')
  if (route === 'course-editor' || route === 'admin-course-detail') return snapshot.state.permissions.includes('course.edit')
  if (route === 'catalog-settings') return Boolean(snapshot.state.catalogKinds?.some(kind => kind === 'category' || kind === 'tag'))
  return navigation(snapshot).some(group => group.items.some(item => item.route === route))
}

export function hasManagementWorkspace(snapshot: Snapshot): boolean {
  return canAccessRoute(snapshot, 'admin-home')
}

export function workspaceGroups(snapshot: Snapshot, management: boolean) {
  return navigation(snapshot).filter(group => (group.title !== '学习空间') === management)
}

export function preferredWorkspace(snapshot: Snapshot): 'admin-home' | 'home' {
  if (!hasManagementWorkspace(snapshot)) return 'home'
  try {
    if (localStorage.getItem('zhixu.workspace.' + snapshot.user.id) === 'home') return 'home'
  } catch { /* 浏览器可能禁用存储 */ }
  return 'admin-home'
}
