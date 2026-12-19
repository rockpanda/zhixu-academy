import type { AcademyState, ManagedAccount, RolePolicy } from '../api/types.ts'

export const accountStates = { active: '启用', disabled: '停用', removed: '已删除' }
export const permissionOptions = [
  { value: 'course.edit', label: '编辑课程', detail: '新建、修改课程和上传视频、PPT 课件' },
  { value: 'course.publish', label: '发布与上下架', detail: '审核、发布、下架及重新上架课程' },
  { value: 'task.assign', label: '指派与催办', detail: '创建必修任务、查看任务进度及催办' },
  { value: 'report.view', label: '查看与导出报表', detail: '查看授权范围内的学习记录和完成率' },
]
export const passwordHint = '至少 8 位，包含大写字母、小写字母和特殊字符（如 !、@、#）。'
export const roleNotes: Record<string, string> = {
  超级管理员: '管理全校区的账号、部门、课程、任务和系统设置。',
  培训管理员: '面向全公司安排培训，可以维护课程、指派任务、查看报表和发布公告。',
  部门管理员: '管理所辖部门的课程、任务和报表。管辖部门可跨部门。',
  普通用户: '所有账号都有的学习身份。没有其他角色时，账号显示为普通用户。',
  审计只读: '查看和导出学习报表。默认不能修改课程、任务或账号。',
}
export function shownRoles(roles: string[]) {
  const duties = roles.filter(role => role !== '普通用户')
  return duties.length ? duties : ['普通用户']
}
export function departmentScoped(roles: string[], policies: RolePolicy[]) {
  return roles.some(role => (policies.find(policy => policy.role === role)?.scope ?? (role === '部门管理员' ? 'department' : 'own')) === 'department')
}
export function filterAccounts(accounts: ManagedAccount[], filter: { query: string; dept: string; role: string; status: string }) {
  const query = filter.query.trim().toLowerCase()
  return accounts.filter(account =>
    (!filter.dept || account.dept === filter.dept) &&
    (!filter.role || shownRoles(account.roles).includes(filter.role)) &&
    (!filter.status || (filter.status === 'current' ? account.status !== 'removed' : account.status === filter.status)) &&
    (!query || [account.name, account.id, account.jobTitle || ''].some(value => value.toLowerCase().includes(query))))
}
export function departmentRows(departments: string[], state: AcademyState) {
  const accounts = new Map<string, number>()
  const courses = new Map<string, number>()
  for (const account of state.accounts || []) {
    if (account.status !== 'removed') accounts.set(account.dept, (accounts.get(account.dept) || 0) + 1)
  }
  for (const course of state.courses || []) {
    for (const dept of new Set([course.dept, state.edits?.[course.id]?.dept].filter(Boolean))) {
      if (dept) courses.set(dept, (courses.get(dept) || 0) + 1)
    }
  }
  return departments.map(name => ({ name, accounts: accounts.get(name) || 0, courses: courses.get(name) || 0 }))
}
