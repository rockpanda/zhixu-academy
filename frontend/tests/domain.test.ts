import assert from 'node:assert/strict'
import test from 'node:test'
import { navigation, canAccessRoute, workspaceGroups, preferredWorkspace } from '../src/domain/navigation.ts'
import { pageNumbers } from '../src/domain/pagination.ts'
import type { Snapshot } from '../src/api/types.ts'

const snapshot: Snapshot = {
  user: { id: 'student', name: '学员', dept: '培训中心', role: '普通用户', roles: ['普通用户'] },
  state: { permissions: [], notices: [] }, people: [], subjects: [], depts: [], tags: [],
}

test('navigation exposes only routes allowed for each role', () => {
  const learner = navigation(snapshot).flatMap(group => group.items)
  assert.deepEqual(learner.map(item => item.route), ['home', 'courses', 'my-learning', 'tasks'])
  const trainer = structuredClone(snapshot)
  trainer.state.permissions = ['task.assign']
  assert.deepEqual(navigation(trainer).flatMap(group => group.items).map(item => item.route),
    ['home', 'courses', 'my-learning', 'tasks', 'admin-home', 'assign'])
  const admin = structuredClone(snapshot)
  admin.user.roles = ['超级管理员', '普通用户']
  admin.state.accounts = []
  admin.state.rolePolicies = []
  const items = navigation(admin).flatMap(group => group.items)
  assert.ok(items.some(item => item.route === 'audit'))
  assert.ok(items.some(item => item.route === 'users'))
  assert.equal(canAccessRoute(admin, 'roles'), true)
  assert.equal(canAccessRoute(trainer, 'users'), false)
  assert.equal(canAccessRoute(snapshot, 'audit'), false)
})

test('pagination uses the same five-page window as the existing UI', () => {
  assert.deepEqual(pageNumbers(1, 0, 20), [1])
  assert.deepEqual(pageNumbers(1, 200, 20), [1, 2, 3, 4, 5])
  assert.deepEqual(pageNumbers(6, 200, 20), [4, 5, 6, 7, 8])
  assert.deepEqual(pageNumbers(10, 200, 20), [6, 7, 8, 9, 10])
})

test('workspace groups are disjoint and department-only managers can reach their tools', () => {
  assert.equal(preferredWorkspace(snapshot), 'home')
  assert.deepEqual(workspaceGroups(snapshot, true), [])
  const manager = structuredClone(snapshot)
  manager.state.catalogKinds = ['department']
  assert.equal(preferredWorkspace(manager), 'admin-home')
  assert.deepEqual(workspaceGroups(manager, true).flatMap(group => group.items.map(item => item.route)), ['admin-home', 'departments'])
  assert.deepEqual(workspaceGroups(manager, false), navigation(snapshot))
  assert.equal(canAccessRoute(manager, 'editor'), false)
})
