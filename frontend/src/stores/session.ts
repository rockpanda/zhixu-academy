import { defineStore } from 'pinia'
import { computed, ref } from 'vue'
import { academyApi } from '../api/client.ts'
import { latestRefresh } from '../domain/refresh.ts'
import type { Snapshot } from '../api/types'

export const useSessionStore = defineStore('session', () => {
  const snapshot = ref<Snapshot | null>(null)
  const loading = ref(false)
  const error = ref('')
  const unread = computed(() => snapshot.value?.state.notices.filter(notice => !notice.read).length ?? 0)
  let fetchedAt = 0
  const refresh = latestRefresh(() => academyApi.snapshot(), value => {
    snapshot.value = value
    fetchedAt = Date.now()
    error.value = ''
    loading.value = false
  }, reason => {
    error.value = reason instanceof Error ? reason.message : '无法加载账户信息。'
    loading.value = false
  })

  function load(afterWrite = true) {
    loading.value = true
    error.value = ''
    return refresh(afterWrite)
  }

  let finishing: Promise<void> | undefined
  function finishStudy(saved: Promise<boolean>) {
    finishing = saved.then(async ok => {
      if (ok) await load()
      else error.value = '学习进度尚未同步，请检查网络后重新打开章节。'
    }).finally(() => { finishing = undefined })
  }

  async function ensureFresh(maxAge = 30000) {
    if (finishing) return finishing
    if (!snapshot.value || loading.value || error.value || Date.now() - fetchedAt >= maxAge) await load(false)
  }

  async function readNotice(id: string | null) {
    await academyApi.readNotice(id)
    if (finishing) await finishing
    if (loading.value) return load()
    if (snapshot.value) {
      snapshot.value.state.notices.forEach(notice => {
        if (id === null || notice.id === id) notice.read = true
      })
    }
  }

  return { snapshot, loading, error, unread, load, ensureFresh, finishStudy, readNotice }
})
