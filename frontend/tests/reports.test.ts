import assert from 'node:assert/strict'
import test from 'node:test'
import { learnerTasks, managedTaskRows } from '../src/domain/tasks.ts'
import { academyApi } from '../src/api/client.ts'
import type { Snapshot } from '../src/api/types.ts'
import { canAccessRoute, hasManagementWorkspace } from '../src/domain/navigation.ts'
import {
  completionTrend,
  buildReportRows,
  computeReportData,
  featuredCourses,
  homeStudyParts,
  recommendedCourses,
  reportDuration,
  shownRoles,
} from '../src/domain/reports.ts'

const snapshot: Snapshot = {
  user: { id: 'admin', name: '管理员', dept: '培训中心', role: '超级管理员', roles: ['超级管理员', '普通用户'] },
  state: {
    permissions: ['course.edit', 'task.assign', 'report.view'],
    grants: [{ permissions: ['course.edit', 'task.assign', 'report.view'], scope: 'all' }],
    accounts: [],
    rolePolicies: [],
    operationsManager: true,
    siteSettings: { revision: 1, threshold: 90, dwell: 2 },
    loginCopy: { revision: 1, siteTitle: '知序学堂' },
    notices: [],
    courses: [
      {
        id: 'c1',
        title: '云原生',
        author: '张老师',
        dept: '研发中心',
        category: '技术',
        intro: '云原生介绍',
        status: '已发布',
        visible: '全公司',
        owner: 'admin',
        date: '2026-12-10',
        revision: 1,
        featured: true,
        chapters: [{ id: 'ch1', kind: 'video', title: '一', duration: 100 }],
        threshold: 90,
        dwell: 2,
      },
      {
        id: 'c2',
        title: '新员工制度',
        author: '李老师',
        dept: '培训中心',
        category: '制度',
        intro: '制度介绍',
        status: '已发布',
        visible: '全公司',
        owner: 'admin',
        date: '2026-12-15',
        revision: 1,
        chapters: [{ id: 'ch2', kind: 'slides', title: '一', slides: [['内容']] }],
        threshold: 90,
        dwell: 2,
      },
    ],
    records: {
      'u1:c1:ch1': { done: true, seconds: 120, completedAt: '2026-12-12', updated: Date.parse('2026-12-12T04:00:00Z') / 1000 },
      'me:c2:ch2': { done: true, seconds: 90, completedAt: '2026-12-18', updated: Date.parse('2026-12-18T04:00:00Z') / 1000 },
    },
    tasks: [
      { id: 't1', course: 'c1', people: ['u1', 'u2'], due: '2026-12-18', source: '培训中心', required: true },
      { id: 't2', course: 'c2', people: ['u2'], due: '2026-12-22', source: '培训中心', required: false },
    ],
    reportPeople: ['u1', 'u2'],
    reportCourses: ['c1', 'c2'],
  },
  people: [
    ['u1', '张三', '研发中心'],
    ['u2', '李四', '市场中心'],
  ],
  depts: ['培训中心', '研发中心', '市场中心'],
  subjects: ['技术', '制度'],
  tags: [],
}

test('report calculations respect date window, optional tasks and table tabs', () => {
  const full = computeReportData(
    snapshot,
    { reportDept: '', reportCourse: '', reportTask: '', reportFrom: '', reportTo: '' },
    '2026-12-19',
  )
  assert.equal(full.metricPairs.length, 2)
  assert.equal(full.optionalTask, false)
  assert.deepEqual(reportDuration(full.items), [2, '分钟'])

  const deptSummary = buildReportRows(full, '部门汇总', '2026-12-19')
  assert.deepEqual(deptSummary.heads, ['部门', '指派人次', '完成人次', '必修完成率', '逾期未完成人次'])
  assert.deepEqual(deptSummary.rows, [
    ['研发中心', 1, 1, '100%', 0],
    ['市场中心', 1, 0, '0%', 1],
  ])

  const optional = computeReportData(
    snapshot,
    { reportDept: '', reportCourse: '', reportTask: 't2', reportFrom: '', reportTo: '' },
    '2026-12-19',
  )
  assert.equal(optional.optionalTask, true)
  assert.equal(optional.metricPairs.length, 1)

  const windowed = computeReportData(
    snapshot,
    { reportDept: '', reportCourse: '', reportTask: '', reportFrom: '2026-12-15', reportTo: '2026-12-19' },
    '2026-12-19',
  )
  assert.equal(windowed.items.filter(item => item.started).length, 0)
})

test('home metrics, featured/recommended courses and workspace permissions work as designed', () => {
  const visible = snapshot.state.courses!
  assert.deepEqual(homeStudyParts(snapshot.state, visible), ['2', '分钟'])
  const feat = featuredCourses(visible)
  assert.deepEqual(feat.map(c => c.id), ['c1'])
  assert.deepEqual(featuredCourses([visible[1]], true), [])
  assert.deepEqual(recommendedCourses(snapshot.state, visible, new Set(['c1']), '全部').map(c => c.id), ['c1'])
  assert.equal(hasManagementWorkspace(snapshot), true)
  assert.deepEqual(shownRoles(['普通用户']), ['普通用户'])
  assert.deepEqual(shownRoles(['超级管理员', '普通用户']), ['超级管理员'])

  const learner: Snapshot = {
    user: { id: 'u1', name: '张三', dept: '研发中心', role: '普通用户', roles: ['普通用户'] },
    state: { permissions: [], notices: [] },
    people: [],
    depts: [],
    subjects: [],
    tags: [],
  }
  assert.equal(hasManagementWorkspace(learner), false)
  assert.equal(canAccessRoute(learner, 'home'), true)
  assert.equal(canAccessRoute(learner, 'profile'), true)
  assert.equal(canAccessRoute(learner, 'admin-home'), false)
  assert.equal(canAccessRoute(snapshot, 'reports'), true)
  assert.equal(canAccessRoute(snapshot, 'operations'), true)
  assert.equal(canAccessRoute(snapshot, 'site-settings'), true)
  assert.equal(canAccessRoute(snapshot, 'login-copy'), true)
  assert.equal(canAccessRoute(snapshot, 'dingtalk'), true)
})

test('profile, wechat, operations and settings API endpoints match contract', async t => {
  const fetch = t.mock.method(globalThis, 'fetch', async () => Response.json({ ok: true, state: 'unbound', departments: [] }))
  await academyApi.saveProfile({ phone: '13800138000', employeeNo: 'E001', revision: 1 })
  await academyApi.wechatStatus()
  await academyApi.wechatBind()
  await academyApi.wechatPoll({ id: 'bind1', pin: '1234' })
  await academyApi.wechatTest()
  await academyApi.wechatDisconnect()
  await academyApi.saveAnnouncement({ id: 'a1', revision: 0, title: '公告', content: '正文', audience: '全公司', pinned: true, published: true })
  await academyApi.saveSiteSettings({ revision: 1, threshold: 90, dwell: 2, reminderDays: [3, 1], courseTrashRetentionDays: 30 })
  await academyApi.saveLoginCopy({ revision: 1, siteTitle: '知序学堂', formTitle: '', message: '欢迎' })
  await academyApi.saveDingtalkConfig({ enabled: true, appKey: 'k', appSecret: '', corpId: '' })
  await academyApi.testDingtalk()
  await academyApi.dingtalkDepartments()
  await academyApi.saveDingtalkDeptMap([{ ding_dept_id: '10', dept_name: '研发中心' }])

  assert.deepEqual(
    fetch.mock.calls.map(call => call.arguments[0]),
    [
      '/api/profile',
      '/api/wechat/status',
      '/api/wechat/bind',
      '/api/wechat/poll',
      '/api/wechat/test',
      '/api/wechat/disconnect',
      '/api/announcement',
      '/api/site-settings',
      '/api/login-copy',
      '/api/dingtalk-config',
      '/api/dingtalk-test',
      '/api/dingtalk-departments',
      '/api/dingtalk-dept-map',
    ],
  )
})

test('chapter completions use the report scope and include both ends of the date window', () => {
  const report = computeReportData(snapshot, {reportDept:'', reportCourse:'', reportTask:'', reportFrom:'', reportTo:''})
  const trend = completionTrend(snapshot.state, report.items, 7, '2026-12-18')
  assert.equal(trend.length, 7)
  assert.deepEqual(trend[0], {date:'2026-12-12', count:1})
  assert.deepEqual(trend.at(-1), {date:'2026-12-18', count:0})
  assert.equal(trend.reduce((sum, day) => sum + day.count, 0), 1)
})

test('learner and manager queues respect task deadlines, completion and visibility', () => {
  const sample = structuredClone(snapshot)
  const tasks = sample.state.tasks!
  tasks[0].people.push('me')
  tasks[1].people.push('me')
  tasks.push({...tasks[0], id:'hidden', state:'withdrawn'})
  const groups = learnerTasks(sample, '2026-12-19')
  assert.equal(groups.已逾期[0].missed, true)
  assert.equal(groups.已完成.length, 1)
  assert.equal(groups.已逾期.length, 1)
  assert.deepEqual(managedTaskRows(sample.state, tasks, '2026-12-19').map(row => row.phase), ['late','due','withdrawn'])
})
