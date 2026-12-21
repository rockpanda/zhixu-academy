import assert from 'node:assert/strict'
import test from 'node:test'
import { requestJson, academyApi, ApiError } from '../src/api/client.ts'

test('API sends authenticated same-origin requests and existing read payload', async t => {
  const fetch = t.mock.method(globalThis, 'fetch', async () => Response.json({ ok: true }))
  assert.deepEqual(await academyApi.readNotice(null), { ok: true })
  const [url, options] = fetch.mock.calls[0].arguments
  assert.equal(url, '/api/read')
  assert.equal(options.credentials, 'same-origin')
  assert.equal(options.method, 'POST')
  assert.equal(options.body, '{"id":null}')
})

test('API preserves server error status and text', async t => {
  t.mock.method(globalThis, 'fetch', async () => Response.json({ error: '权限不足。' }, { status: 403 }))
  await assert.rejects(requestJson('/api/audit'), (error: unknown) =>
    error instanceof ApiError && error.status === 403 && error.message === '权限不足。')
})

test('organization mutations use server-owned revision and catalog contract', async t => {
  const fetch = t.mock.method(globalThis, 'fetch', async () => Response.json({ ok: true }))
  await academyApi.saveAccount({ id: 'student', revision: 3, status: 'disabled' })
  await academyApi.saveRole({role:'部门管理员',scope:'department',permissions:['task.assign'],revision:2})
  await academyApi.saveCatalog('department', 'rename', '培训中心', '学习中心')
  assert.deepEqual(fetch.mock.calls.map(call => [call.arguments[0], JSON.parse(call.arguments[1].body)]), [
    ['/api/account', {id:'student',revision:3,status:'disabled'}],
    ['/api/role-policy', {role:'部门管理员',scope:'department',permissions:['task.assign'],revision:2}],
    ['/api/catalog', {kind:'department',action:'rename',old:'培训中心',name:'学习中心'}],
  ])
})
