import type { Snapshot } from '../api/types.ts'

export interface NavItem {
  route: string
  title: string
  icon: string
  migrated?: boolean
}
export interface NavGroup { title: string; items: NavItem[] }

export function legacyLink(route: string): string {
  return `/#/${route}`
}

export function navigation(snapshot: Snapshot): NavGroup[] {
  const { state, user } = snapshot
  const permission = (key: string) => state.permissions.includes(key)
  const superAdmin = user.roles.includes('超级管理员')
  const accounts = Array.isArray(state.accounts) && Array.isArray(state.rolePolicies)
  const canEdit = permission('course.edit')
  const canAssign = permission('task.assign')
  const canReport = permission('report.view')
  const operate = Boolean(state.operationsManager)
  const candidate = (allowed: boolean, route: string, title: string, icon: string, migrated = false): NavItem[] =>
    allowed ? [{ route, title, icon, migrated }] : []
  const groups: NavGroup[] = [
    { title: '学习空间', items: [
      { route: 'home', title: '学习首页', icon: 'home', migrated: true },
      { route: 'courses', title: '课程中心', icon: 'grid', migrated: true },
      { route: 'my-learning', title: '我的学习', icon: 'book', migrated: true },
      { route: 'tasks', title: '学习任务', icon: 'task', migrated: true },
      ...candidate(Array.isArray(state.paths), 'paths', '学习路径', 'layers', true),
    ] },
    { title: '管理后台', items: [
      ...candidate(canEdit || canAssign || canReport || accounts || operate || Boolean(state.catalogKinds?.some(kind => kind !== 'department')), 'admin-home', '管理概览', 'home', true),
      ...candidate(canEdit, 'editor', '课程管理', 'ppt', true),
      ...candidate(canAssign, 'assign', '任务管理', 'assign', true),
      ...candidate(canReport, 'reports', '学习报表', 'chart', true),
      ...candidate(canEdit, 'resources', '资源库', 'folder', true),
      ...candidate(Array.isArray(state.managedPaths), 'path-admin', '学习路径', 'layers', true),
      ...candidate(operate, 'operations', '运营管理', 'notice', true),
    ] },
    { title: '组织权限', items: [
      ...candidate(Boolean(state.catalogKinds?.includes('department')), 'departments', '部门管理', 'people', true),
      ...candidate(accounts, 'users', '用户管理', 'user', true),
      ...candidate(accounts, 'roles', '角色权限', 'shield', true),
    ] },
    { title: '系统设置', items: [
      ...candidate(superAdmin && accounts && Boolean(state.siteSettings || state.loginCopy), 'site-settings', '全站设置', 'settings', true),
      ...candidate(superAdmin, 'dingtalk', '钉钉设置', 'people', true),
      ...candidate(superAdmin, 'audit', '操作日志', 'clock', true),
    ] },
  ]
  return groups.filter(group => group.items.length > 0)
}

export function canAccessRoute(snapshot: Snapshot, route: string): boolean {
  if (route === 'notifications' || route === 'course-detail' || route === 'learn' || route === 'profile') return true
  if (route === 'login-copy') {
    return navigation(snapshot).some(group => group.items.some(item => item.route === 'site-settings' && item.migrated))
  }
  if (route === 'task-detail') return snapshot.state.permissions.includes('task.assign')
  if (route === 'course-editor' || route === 'admin-course-detail') return snapshot.state.permissions.includes('course.edit')
  if (route === 'catalog-settings') return Boolean(snapshot.state.catalogKinds?.some(kind => kind === 'category' || kind === 'tag'))
  return navigation(snapshot).some(group => group.items.some(item => item.route === route && item.migrated))
}
