import assert from 'node:assert/strict'
import test from 'node:test'
import { createPinia, setActivePinia } from 'pinia'
import { academyApi } from '../src/api/client.ts'
import type { Snapshot } from '../src/api/types.ts'
import { latestRefresh } from '../src/domain/refresh.ts'
import { useSessionStore } from '../src/stores/session.ts'

test('overlapping writes discard stale responses and share one follow-up read', async () => {
  const reads: Array<(n: number) => void> = []
  const results: number[] = []
  const run = latestRefresh(() => new Promise<number>(resolve => reads.push(resolve)), n => results.push(n), assert.fail)
  const initial = run(false)
  assert.equal(run(false), initial)
  const saved = run()
  run()
  reads[0](1)
  await Promise.resolve()
  assert.deepEqual(results, [])
  assert.equal(reads.length, 2)
  reads[1](2)
  await Promise.all([initial, saved])
  assert.deepEqual(results, [2])
})

test('an obsolete failed request cannot hide a successful save, and errors can be retried', async () => {
  let count = 0
  const seen: string[] = []
  const run = latestRefresh(async () => {
    if (++count % 2) throw new Error('offline')
    return String(count)
  }, data => seen.push(data), () => seen.push('failed'))
  void run()
  await run()
  assert.deepEqual(seen, ['2'])
  await run()
  await run()
  assert.deepEqual(seen, ['2', 'failed', '4'])
})

test('returning to another page waits for final learning write before fetching certificates and tasks', async t => {
  setActivePinia(createPinia())
  const store = useSessionStore()
  const read = t.mock.method(academyApi, 'snapshot', async () => ({
    state: { notices: [], certificates: [{ id: 'issued' }] },
  } as unknown as Snapshot))
  let finish!: (ok: boolean) => void
  store.finishStudy(new Promise(resolve => { finish = resolve }))
  const next = store.ensureFresh()
  assert.equal(read.mock.callCount(), 0)
  finish(true)
  await next
  assert.equal(store.snapshot?.state.certificates?.[0].id, 'issued')
  await store.ensureFresh()
  assert.equal(read.mock.callCount(), 1)
  await store.ensureFresh(0)
  assert.equal(read.mock.callCount(), 2)
})

test('a failed progress flush does not replace the local resume point with stale data', async t => {
  setActivePinia(createPinia())
  const store = useSessionStore()
  const read = t.mock.method(academyApi, 'snapshot', async () => ({}))
  store.finishStudy(Promise.resolve(false))
  await store.ensureFresh()
  assert.equal(read.mock.callCount(), 0)
  assert.match(store.error, /未同步/)
})
