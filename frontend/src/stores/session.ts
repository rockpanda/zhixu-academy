import { defineStore } from 'pinia'
import { computed, ref } from 'vue'
import { academyApi } from '../api/client'
import type { Snapshot } from '../api/types'

export const useSessionStore = defineStore('session', () => {
  const snapshot = ref<Snapshot | null>(null)
  const loading = ref(false)
  const error = ref('')
  const unread = computed(() => snapshot.value?.state.notices.filter(notice => !notice.read).length ?? 0)
  let pending: Promise<void> | undefined

  function load(): Promise<void> {
    if (pending) return pending
    loading.value = true
    error.value = ''
    pending = academyApi.snapshot().then(value => {
      snapshot.value = value
    }).catch(reason => {
      error.value = reason instanceof Error ? reason.message : '无法加载账户信息。'
    }).finally(() => {
      loading.value = false
      pending = undefined
    })
    return pending
  }

  async function readNotice(id: string | null) {
    await academyApi.readNotice(id)
    if (snapshot.value) {
      snapshot.value.state.notices.forEach(notice => {
        if (id === null || notice.id === id) notice.read = true
      })
    }
  }

  return { snapshot, loading, error, unread, load, readNotice }
})
