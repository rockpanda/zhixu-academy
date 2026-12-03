/** Bootstrap payload injected by service/server.py as window.academyServer. */

export type AcademyBootstrap = {
  user?: { id?: string; name?: string; dept?: string; roles?: string[] }
  state?: unknown
  supportsOperations?: boolean
  supportsConversion?: boolean
  courseUploadMaxBytes?: number
  [key: string]: unknown
}

declare global {
  interface Window {
    academyServer?: AcademyBootstrap
  }
}

export function readBootstrap(): AcademyBootstrap | null {
  return window.academyServer ?? null
}
