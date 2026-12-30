import type {
  WindowsRosterRow, PersonnelPreview, PersonnelSource, AuditEvent, Page, Snapshot, AccountCommand, RolePolicy, CatalogReference, CatalogKind,
  ResourceItem, ResourceCatalog, ResourcePreview, Course, QuizView, ChapterRecord,
  TaskAssignmentOptions, TaskAssignmentCommand, TaskAssignmentPreviewCourse, TaskDetail, OnboardingPacksResponse,
  DingNotices, ProfileInfo, WechatStatus, WechatBindResult, WechatPollResult, DingtalkRemoteDept, DingtalkDeptMapItem,
} from './types.ts'

export class ApiError extends Error {
  readonly status: number
  constructor(message: string, status: number) {
    super(message)
    this.status = status
  }
}

export async function requestJson<T>(url: string, options: RequestInit = {}): Promise<T> {
  const response = await fetch(url, { ...options, credentials: 'same-origin', cache: 'no-store' })
  if (response.status === 401) {
    window.location.assign('/login')
    throw new ApiError('登录已过期。', 401)
  }
  let payload: unknown
  try {
    payload = await response.json()
  } catch {
    throw new ApiError('未收到服务响应，请检查网络后重试。', response.status)
  }
  if (!response.ok) {
    const message = (payload as { error?: string } | null)?.error || '请求失败，请重试。'
    if (response.status === 403 && message.includes('请先修改临时密码')) {
      window.location.assign('/change-password')
    }
    throw new ApiError(message, response.status)
  }
  return payload as T
}

function command<T>(operation: string, payload: object) {
  return requestJson<T>(`/api/${operation}`, {
    method: 'POST', headers: { 'Content-Type': 'application/json' }, body: JSON.stringify(payload),
  })
}

interface UpdatePackage {
  size: number
  url: string
  sha256: string
  checksum: { url: string }
}

export interface UpdateInfo {
  current: string
  latest: string
  available: boolean
  recommended: 'incremental' | 'offline'
  url: string
  packages: { offline: UpdatePackage; incremental?: UpdatePackage }
}

export interface BackupSettings {
  enabled: boolean
  interval: number
  retention: 'count' | 'week'
  keep: number
  alert: boolean
}
export interface BackupPoint {
  id: string
  encrypted?: boolean
  keyRequired?: boolean
  completed?: number
  size?: number
  version?: string
  files?: number
  invalid: boolean
}
export interface BackupStatus {
  settings: BackupSettings
  workerOnline: boolean
  hold: boolean
  overdue: boolean
  lastBackup?: number
  history: BackupPoint[]
  job?: { action: 'backup' | 'verify'; started?: number }
  error?: { message: string; at: number }
  verified?: { point: string; at: number }
  offsite?: { point: string; at: number; by: string }
}
export const academyApi = {
  backups: () => requestJson<BackupStatus>('/api/backups'),
  backupAction: (action:'backup' | 'verify' | 'confirm' | 'settings', payload:object = {}) =>
    command<{ok:boolean}>('backups', { ...payload, action }),
  checkUpdate: () => requestJson<UpdateInfo>('/api/system-update', { signal: AbortSignal.timeout(20000) }),
  windowsList: (content: string) => command<{ rows: WindowsRosterRow[] }>('personnel', { action: 'windows-list', content }),
  personnelFile: (ids?: string[]) => command<{content: string}>('personnel', { action: ids ? 'export' : 'template', ids }),
  personnelPreview: (source: PersonnelSource) => command<PersonnelPreview>('personnel', { ...source, action: 'preview' }),
  personnelApply: (source: PersonnelSource, token: string) => command<PersonnelPreview>('personnel', { ...source, token, action: 'apply' }),
  rejectCourse: (id:string,revision:number,reason:string) => command<{ok:boolean}>('reject-course',{id,revision,reason}),
  saveCourse: (course:Course,publish:boolean) => command<{ok:boolean;status:string;conversion?:string|null}>('course',{course,publish,saveIfConverting:publish}),
  quiz: (course:string,edit=false,signal?:AbortSignal) => requestJson<QuizView>(`/api/quiz?course=${encodeURIComponent(course)}${edit?'&edit=1':''}`,{signal}),
  takeQuiz: (payload:{course:string;revision:number;attempt:string;answers:number[][]}) => command<{score:number;passed:boolean}>('take-quiz',payload),
  saveQuiz: (course:string,quiz:QuizView) => command<{ok:boolean}>('quiz',{course,...quiz}),
  library: (signal?:AbortSignal) => requestJson<ResourceItem[]>('/api/library',{signal}),
  saveLibraryCategory: (payload:{action:'create'|'rename'|'delete';id?:string;name?:string}) => command<{ok:boolean}>('library-category',payload),
  saveTrashRetention: (revision:number,days:number) => command<{ok:boolean}>('course-trash-settings',{revision,days}),
  libraryCategories: (signal?:AbortSignal) => requestJson<ResourceCatalog>('/api/library-categories',{signal}),
  resource: (id:string,signal?:AbortSignal) => requestJson<ResourcePreview>(`/api/resource?id=${encodeURIComponent(id)}`,{signal}),
  renameResource: (id:string,filename:string) => command<{ok:boolean}>('library-rename',{id,filename}),
  categorizeResource: (id:string,category:string) => command<{ok:boolean}>('library-categorize',{id,category}),
  queueResource: (id:string) => command<{ok:boolean;deferred:boolean}>('queue-asset',{id}),
  deleteResource: (id:string) => command<{ok:boolean}>('delete-asset',{id}),
  saveAccount: (payload: AccountCommand) => command<{ ok: boolean }>('account', payload),
  resetPassword: (payload: { id: string; revision: number; password: string }) => command<{ ok: boolean }>('account-password', payload),
  saveRole: (payload: RolePolicy) => command<{ ok: boolean }>('role-policy', payload),
  saveCatalog: (kind: CatalogKind, action: 'create' | 'rename' | 'delete', old: string, name: string) =>
    command<{ ok: boolean }>('catalog', { kind, action, old, name }),
  catalogReferences: (kind: CatalogKind, name: string, signal?: AbortSignal) =>
    requestJson<CatalogReference[]>(`/api/catalog-references?kind=${kind}&name=${encodeURIComponent(name)}`, { signal }),
  changeCourse: (operation: 'unpublish' | 'republish' | 'course-review-publish', item: { id: string; revision: number }) => command<{ ok: boolean }>(operation, item),
  featureCourse: (item: { id: string; revision: number; featured: boolean }) => command<{ ok: boolean }>('feature-course', item),
  organizeCourse: (operation: 'pin' | 'unpin' | 'delete' | 'restore' | 'purge', item: { id: string; revision: number }) =>
    command<{ ok: boolean }>('course-organize', { operation, items: [item], ...(operation === 'purge' ? { confirm: true } : {}) }),
  snapshot: () => requestJson<Snapshot>('/api/state'),
  audit: (page: number, signal?: AbortSignal) =>
    requestJson<Page<AuditEvent>>(`/api/audit?page=${page}`, { signal }),
  readNotice: (id: string | null) => requestJson<{ ok: boolean }>('/api/read', {
    method: 'POST',
    headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify({ id }),
  }),
  startStudy: (payload: { course: string; chapter: string; version: number }) =>
    command<{ ok: boolean }>('study-start', payload),
  saveProgress: (payload: { course: string; chapter: string; version: number; record: ChapterRecord }) => {
    const body = JSON.stringify(payload)
    return requestJson<{ record: ChapterRecord }>('/api/progress', {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body,
      keepalive: body.length < 16000,
    })
  },
  saveNote: (payload: { course: string; chapter: string; value: string; requestId: string }) =>
    command<{ ok: boolean; id: number | string; value: string; savedAt: string }>('note', payload),
  taskAssignmentOptions: (signal?: AbortSignal) =>
    requestJson<TaskAssignmentOptions>('/api/task-assignment-options', { signal }),
  previewTaskAssignment: (payload: TaskAssignmentCommand) =>
    command<{ selectedPeople: number; people: number; assignments: number; courses: TaskAssignmentPreviewCourse[]; token: string }>('task-assignment-preview', payload),
  createTaskAssignment: (payload: TaskAssignmentCommand & { id: string; token: string }) =>
    command<{ ok: boolean; tasks: string[]; people: number; assignments: number }>('task-assignment', payload),
  taskDetail: (taskId: string, signal?: AbortSignal) =>
    requestJson<TaskDetail>(`/api/task-detail?task=${encodeURIComponent(taskId)}`, { signal }),
  remindTask: (id: string) =>
    command<{ count: number }>('remind', { id }),
  changeTask: (payload: { id: string; revision: number; operation: 'reschedule' | 'end' | 'withdraw'; due?: string; confirm?: boolean }) =>
    command<{ revision: number }>('task-change', payload),
  onboardingPacks: (signal?: AbortSignal) =>
    requestJson<OnboardingPacksResponse>('/api/onboarding-packs', { signal }),
  saveOnboardingPack: (payload: { id: string; revision: number; title: string; days: number; courses: string[] }) =>
    command<{ ok: boolean }>('onboarding-pack', payload),
  archiveOnboardingPack: (payload: { id: string; revision: number; archived: boolean }) =>
    command<{ ok: boolean }>('onboarding-pack-archive', payload),
  savePath: (payload: { id: string; revision: number; title?: string; intro?: string; audience?: string; published?: boolean; courseIds?: string[]; remove?: boolean }) =>
    command<{ ok: boolean }>('path', payload),
  saveProfile: (payload: { phone: string; employeeNo: string; avatar?: string | null; revision: number }) =>
    command<ProfileInfo>('profile', payload),
  wechatStatus: (signal?: AbortSignal) =>
    requestJson<WechatStatus>('/api/wechat/status', { signal }),
  wechatBind: () =>
    command<WechatBindResult>('wechat/bind', {}),
  wechatPoll: (payload: { id: string; pin: string }) =>
    command<WechatPollResult>('wechat/poll', payload),
  wechatTest: () =>
    command<WechatStatus>('wechat/test', {}),
  wechatDisconnect: () =>
    command<{ ok?: boolean }>('wechat/disconnect', {}),
  saveAnnouncement: (payload: { id: string; revision?: number; title?: string; content?: string; audience?: string; pinned?: boolean; published?: boolean; remove?: boolean }) =>
    command<{ ok: boolean }>('announcement', payload),
  saveSiteSettings: (payload: { revision: number; threshold: number; dwell: number; reminderDays: number[]; courseTrashRetentionDays: number }) =>
    command<{ ok: boolean }>('site-settings', payload),
  saveLoginCopy: (payload: Record<string, unknown>) =>
    command<{ ok: boolean }>('login-copy', payload),
  saveDingtalkConfig: (payload: { enabled: boolean; appKey: string; appSecret: string; corpId: string }) =>
    command<{ ok: boolean }>('dingtalk-config', payload),
  dingNotices: () => requestJson<DingNotices>('/api/ding-notices'),
  testDingtalk: () =>
    command<{ ok?: boolean; message?: string }>('dingtalk-test', {}),
  dingtalkDepartments: () =>
    command<{ departments: DingtalkRemoteDept[] }>('dingtalk-departments', {}),
  saveDingtalkDeptMap: (items: DingtalkDeptMapItem[]) =>
    command<{ ok: boolean }>('dingtalk-dept-map', { items }),
}
