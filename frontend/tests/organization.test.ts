import assert from 'node:assert/strict'
import test from 'node:test'
import { departmentScoped, departmentRows, filterAccounts } from '../src/domain/organization.ts'
import type { ManagedAccount, AcademyState } from '../src/api/types.ts'
const student: ManagedAccount = { id: 'student', name: '李明', dept: '培训中心', role: '普通用户', roles: ['普通用户'], status: 'active', revision: 1, jobTitle: '工程师', managedDepts: [] }
const leader: ManagedAccount = { ...student, id: 'leader', roles: ['普通用户', '部门管理员'], status: 'disabled' }
const removed: ManagedAccount = { ...student, id: 'removed', status: 'removed' }
const state: AcademyState = { permissions: [], notices: [], accounts: [student, leader, removed], courses: [{ id: 'one', dept: '培训中心' }, { id: 'two', dept: '培训中心' }], edits: { one: { id: 'one', dept: '研发中心' }, two: { id: 'two', dept: '培训中心' } } }
test('department totals deduplicate courses and include drafts, excluding removed users', () => {
  assert.deepEqual(departmentRows(['培训中心', '研发中心'], state), [{name:'培训中心',accounts:2,courses:2},{name:'研发中心',accounts:0,courses:1}])
})
test('account search and status filtering preserve legacy semantics', () => {
  const base = { query: ' 工程师 ', role: '', dept: '', status: 'current' }
  assert.deepEqual(filterAccounts(state.accounts!, base).map(item => item.id), ['student','leader'])
  assert.deepEqual(filterAccounts(state.accounts!, {...base, role:'普通用户'}).map(item => item.id), ['student'])
  assert.deepEqual(filterAccounts(state.accounts!, {...base, status:'removed'}).map(item => item.id), ['removed'])
  assert.equal(departmentScoped(leader.roles, []), true)
  assert.equal(departmentScoped(leader.roles, [{role:'部门管理员',scope:'own',permissions:[],revision:1}]), false)
})
