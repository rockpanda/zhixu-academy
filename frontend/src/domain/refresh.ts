// A save during a read requires a new read. Never publish the earlier response,
// and let all callers wait for the same final result.
export function latestRefresh<T>(read: () => Promise<T>, apply: (value: T) => void, fail: (reason: unknown) => void) {
  let pending: Promise<void> | undefined
  let repeat = false
  async function run() {
    try {
      do {
        repeat = false
        try {
          const value = await read()
          if (!repeat) apply(value)
        } catch (reason) {
          if (!repeat) fail(reason)
        }
      } while (repeat)
    } finally {
      pending = undefined
    }
  }
  return function refresh(afterWrite = true) {
    if (!pending) pending = run()
    else if (afterWrite) repeat = true
    return pending
  }
}
