import { computed } from 'vue'
import { useRoute, useRouter } from 'vue-router'

// The first entry is also the default for old links without a tab.
export function useRouteTab<T extends string>(tabs: Record<string, T>) {
  const route = useRoute()
  const router = useRouter()
  const entries = Object.entries(tabs)
  return computed<T>({
    get: () => (entries.find(([key]) => key === route.query.tab) || entries[0])[1],
    set: value => {
      const key = entries.find(([, label]) => label === value)?.[0]
      if (key !== undefined) void router.push({ query: { ...route.query, tab: key || undefined } })
    },
  })
}
