import assert from 'node:assert/strict'
import test from 'node:test'
import { academyApi } from '../src/api/client.ts'
import type { Snapshot } from '../src/api/types.ts'
import { canAccessRoute } from '../src/domain/navigation.ts'
import {
  addDaysShanghai,
  assignmentPhase,
  buildReminderText,
  filterManagedTasks,
  scopedTasks,
  taskDoneForPerson,
} from '../src/domain/tasks.ts'

const baseSnapshot: Snapshot = {
  user: { id: 'lead', name: '部门主管', dept: '研发中心', role: '部门管理员', roles: ['部门管理员'], managedDepts: ['研发中心'] },
  state: {
    permissions: ['task.assign'],
    managedDepts: ['研发中心'],
    grants: [{ permissions: ['task.assign'], scope: 'department' }],
    notices: [],
    courses: [
      {
        id: 'c1',
        title: '安全规范',
        author: '讲师',
        dept: '研发中心',
        category: '安全',
        intro: '介绍',
        status: '已发布',
        visible: '全公司',
        owner: 'lead',
        date: '2026-12-01',
        revision: 1,
        chapters: [{ id: 'ch1', kind: 'slides', title: '章节', slides: [['内容']] }],
        threshold: 90,
        dwell: 2,
      },
    ],
    records: { 'u1:c1:ch1': { done: true, completedAt: '2026-12-10' } },
    tasks: [
      { id: 't1', course: 'c1', people: ['u1', 'u2'], due: '2026-12-20', source: '研发中心', title: '研发安全必修', late: true },
      { id: 't2', course: 'c1', people: ['u3'], due: '2026-12-10', source: '市场中心', state: 'ended' },
    ],
    managedTasks: ['t1'],
    paths: [{ id: 'p1', title: '新人路径', audience: '全公司', published: true, courseIds: ['c1'], revision: 1 }],
    managedPaths: [{ id: 'p1', title: '新人路径', audience: '全公司', published: true, courseIds: ['c1'], revision: 1 }],
  },
  people: [
    ['u1', '张三', '研发中心'],
    ['u2', '李四', '研发中心'],
    ['u3', '王五', '市场中心'],
  ],
  depts: ['研发中心', '市场中心'],
  subjects: ['安全'],
  tags: [],
}

test('task phase, scoping, filtering and reminder text match legacy semantics', () => {
  assert.deepEqual(scopedTasks(baseSnapshot).map(item => item.id), ['t1'])
  assert.equal(taskDoneForPerson(baseSnapshot.state, baseSnapshot.state.tasks![0], 'u1', '2026-12-19'), true)
  assert.equal(taskDoneForPerson(baseSnapshot.state, baseSnapshot.state.tasks![0], 'u2', '2026-12-19'), false)

  assert.equal(assignmentPhase({ due: '2026-12-20' }, 2, 1, '2026-12-19'), 'due')
  assert.equal(assignmentPhase({ due: '2026-12-18' }, 2, 1, '2026-12-19'), 'late')
  assert.equal(assignmentPhase({ due: '2026-12-20' }, 2, 2, '2026-12-19'), 'done')
  assert.equal(assignmentPhase({ due: '2026-12-18', state: 'withdrawn' }, 2, 1, '2026-12-19'), 'withdrawn')

  assert.equal(addDaysShanghai(7, '2026-12-19'), '2026-12-26')

  const rows = [
    { task: baseSnapshot.state.tasks![0], courseTitle: '安全规范', finished: 1, phase: 'due' as const },
    { task: baseSnapshot.state.tasks![1], courseTitle: '安全规范', finished: 0, phase: 'ended' as const },
  ]
  assert.deepEqual(
    filterManagedTasks(rows, { query: '安全 研发', phase: 'due', course: 'c1', from: '2026-12-19', to: '2026-12-25' }).map(
      row => row.task.id,
    ),
    ['t1'],
  )

  const reminder = buildReminderText(
    {
      title: '研发安全必修',
      due: '2026-12-18',
      people: [
        { id: 'u1', name: '张三', dept: '研发中心', available: true, state: 'done', percent: 100 },
        { id: 'u2', name: '李四', dept: '研发中心', available: true, state: 'started', percent: 40 },
        { id: 'u3', name: '王五', dept: '市场中心', available: false, state: 'new', percent: 0 },
      ],
    },
    '2026-12-19',
  )
  assert.equal(reminder, '【学习任务提醒】请李四尽快完成已逾期的「研发安全必修」。请登录知序学堂，在「学习任务」中查看。')
})

test('task assignment, onboarding and learning path routes and API endpoints match contract', async t => {
  assert.equal(canAccessRoute(baseSnapshot, 'assign'), true)
  assert.equal(canAccessRoute(baseSnapshot, 'task-detail'), true)
  assert.equal(canAccessRoute(baseSnapshot, 'paths'), true)
  assert.equal(canAccessRoute(baseSnapshot, 'path-admin'), true)

  const unauthorized = structuredClone(baseSnapshot)
  unauthorized.state.permissions = []
  delete unauthorized.state.managedPaths
  assert.equal(canAccessRoute(unauthorized, 'assign'), false)
  assert.equal(canAccessRoute(unauthorized, 'task-detail'), false)
  assert.equal(canAccessRoute(unauthorized, 'path-admin'), false)

  const fetch = t.mock.method(globalThis, 'fetch', async () => Response.json({ ok: true, count: 1, revision: 2 }))
  await academyApi.taskAssignmentOptions()
  await academyApi.previewTaskAssignment({
    courses: ['c1'],
    departments: ['研发中心'],
    jobs: [],
    people: [],
    due: '2026-12-26',
    title: '',
    criterion: 'study',
    required: true,
    late: true,
  })
  await academyApi.taskDetail('t1')
  await academyApi.remindTask('t1')
  await academyApi.changeTask({ id: 't1', revision: 1, operation: 'end', confirm: true })
  await academyApi.onboardingPacks()
  await academyApi.saveOnboardingPack({ id: 'pack1', revision: 0, title: '新人包', days: 7, courses: ['c1'] })
  await academyApi.archiveOnboardingPack({ id: 'pack1', revision: 1, archived: true })
  await academyApi.savePath({ id: 'p1', revision: 1, title: '路径', intro: '', audience: '全公司', published: true, courseIds: ['c1'] })

  assert.deepEqual(
    fetch.mock.calls.map(call => call.arguments[0]),
    [
      '/api/task-assignment-options',
      '/api/task-assignment-preview',
      '/api/task-detail?task=t1',
      '/api/remind',
      '/api/task-change',
      '/api/onboarding-packs',
      '/api/onboarding-pack',
      '/api/onboarding-pack-archive',
      '/api/path',
    ],
  )
})
