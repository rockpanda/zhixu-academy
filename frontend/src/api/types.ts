export interface ProfileInfo {
  phone?: string
  employeeNo?: string
  hasAvatar: boolean
  revision: number
}
export interface Account {
  id: string
  name: string
  dept: string
  role: string
  roles: string[]
  profile?: ProfileInfo
  wechatNotices?: boolean
}

export type AccountStatus = 'active' | 'disabled' | 'removed'
export type RoleScope = 'all' | 'department' | 'own'
export interface ManagedAccount extends Account {
  managedDepts: string[]
  status: AccountStatus
  revision: number
  jobTitle: string
}
export interface RolePolicy {
  role: string
  scope: RoleScope
  permissions: string[]
  revision: number
}
export interface AccountCommand {
  id: string
  revision?: number
  name?: string
  dept?: string
  jobTitle?: string
  roles?: string[]
  managedDepts?: string[]
  password?: string
  status?: AccountStatus
}
export interface CatalogReference { label: string; detail: string }
export interface CourseDepartment { id: string; dept: string }
export interface Chapter { id: string; kind: 'video' | 'slides'; title: string; duration?: number; slides?: string[][]; pptImages?: number[]; asset?: string; poster?: string; src?: string; filename?: string; captions?: string }
export interface Course extends CourseDepartment {
  title: string; author: string; category: string; tags?: string[]; intro: string; status: string; visible: string; owner: string; date: string; revision: number; version?: number; chapters: Chapter[]; threshold: number; dwell: number; cover?: string; art?: string; featured?: boolean; managementPinned?: boolean; recommendationPinned?: boolean; download?: boolean; reviewNote?: string
}
export interface ChapterRecord { done?: boolean; seconds?: number; position?: number; page?: number; ranges?: [number, number][]; duration?: number; times?: number[]; completedAt?: string; updated?: number }
export interface LessonNote { id: number | string; value: string; savedAt?: string }
export interface LearningTask {
  id: string
  course: string
  people: string[]
  due: string
  source: string
  state?: string
  required?: boolean
  late?: boolean
  completedPeople?: string[]
  quizRevision?: number
  title?: string
  courseTitle?: string
  myTaskProgress?: number
  revision?: number
  reminded?: string
  remindedAt?: string
  onboardingPack?: { id: string; title: string }
}
export interface TaskAssignmentCourseOption { id: string; title: string; dept: string; quiz: boolean }
export interface TaskAssignmentPersonOption { id: string; name: string; dept: string; jobTitle: string }
export interface TaskAssignmentOptions {
  courses: TaskAssignmentCourseOption[]
  people: TaskAssignmentPersonOption[]
  limits: { courses: number; people: number }
}
export interface TaskAssignmentPreviewCourse { id: string; title: string; assigned: number; duplicate: number; unavailable: number }
export interface TaskAssignmentPreview {
  selectedPeople: number
  people: number
  assignments: number
  courses: TaskAssignmentPreviewCourse[]
  token: string
}
export interface TaskAssignmentCommand {
  id?: string
  token?: string
  courses: string[]
  departments: string[]
  jobs: string[]
  people: string[]
  due: string
  title: string
  criterion: 'study' | 'quiz'
  required: boolean
  late: boolean
  pack?: string
  packRevision?: number
}
export interface TaskDetailPerson { id: string; name: string; dept: string; available: boolean; state: 'done' | 'started' | 'new'; percent: number }
export interface TaskDetail extends Omit<LearningTask, 'people'> {
  title: string
  courseTitle: string
  revision: number
  people: TaskDetailPerson[]
}
export interface OnboardingPackCourse { id: string; title: string; available: boolean }
export interface OnboardingPack {
  id: string
  title: string
  days: number
  courses: OnboardingPackCourse[]
  revision: number
  archived: boolean
  usable: boolean
}
export interface OnboardingPacksResponse { canManage: boolean; packs: OnboardingPack[] }
export interface LearningPath {
  id: string
  title: string
  intro?: string
  audience: string
  published: boolean
  courseIds: string[]
  updated?: string
  owner?: string
  revision: number
}
export interface Grant { permissions: string[]; scope: RoleScope }
export type CatalogKind = 'department' | 'category' | 'tag'
export interface Rendition { kind: string; pages?: number; quality?: boolean; direct?: boolean }
export interface DeletedCourse { id: string; title: string; dept: string; owner: string; status: string; deletedAt: string; revision: number }

export interface Announcement {
  id: string
  title: string
  content: string
  audience: string
  pinned: boolean
  published: boolean
  updated: string
  revision: number
}
export interface DingtalkDeptMapItem { ding_dept_id: string; dept_name: string }
export interface DingtalkRemoteDept { id: string; name: string }
export interface DingtalkStatus {
  enabled?: boolean
  appKey?: string
  corpId?: string
  hasSecret?: boolean
  mock?: boolean
  redirectUri?: string
}
export interface SiteSettingsInfo {
  revision?: number
  courseTrashRetentionDays?: number
  threshold?: number
  dwell?: number
  videoDownload?: boolean
  reminderDays?: number[]
}
export interface LoginCopyInfo {
  revision?: number
  siteTitle?: string
  formTitle?: string
  message?: string
  hasLogo?: boolean
  hasPanel?: boolean
  hasBackdrop?: boolean
}
export interface WechatStatus {
  state: 'unbound' | 'needs-message' | 'ready' | 'expired'
  last?: { state: string }
}
export interface WechatBindResult { id: string; image: string }
export interface WechatPollResult { status: 'pending' | 'scanned' | 'pin' | 'confirmed' | 'expired' | 'already-bound' }

export interface Notice {
  id: string
  title: string
  body: string
  date: string
  read: boolean
}

export interface AcademyState {
  permissions: string[]
  accounts?: ManagedAccount[]
  accountPassword?: boolean
  rolePolicies?: RolePolicy[]
  courses?: Course[]
  edits?: Record<string, Course>
  records?: Record<string, ChapterRecord>
  touch?: Record<string, number>
  fav?: string[]
  tasks?: LearningTask[]
  managedTasks?: string[]
  reportPeople?: string[]
  reportCourses?: string[]
  courseStats?: Record<string, { started: number; finished: number }>
  grants?: Grant[]
  managedDepts?: string[]
  renditions?: Record<string, Rendition>
  deletedCourses?: DeletedCourse[]
  catalogKinds?: string[]
  paths?: LearningPath[]
  managedPaths?: LearningPath[]
  operationsManager?: boolean
  announcements?: Announcement[]
  dingtalkSso?: boolean
  dingtalkDeptMap?: DingtalkDeptMapItem[]
  dingtalkStatus?: DingtalkStatus
  siteVersion?: string
  siteSettings?: SiteSettingsInfo
  loginCopy?: LoginCopyInfo
  brandLogo?: number
  featuredConfigured?: boolean
  notices: Notice[]
  notes?: Record<string, LessonNote[] | string>
  noteSavedAt?: Record<string, string>
  certificates?: Certificate[]
}

export interface Snapshot {
  supportsConversion?: boolean
  courseUploadMaxBytes?: number
  user: Account
  state: AcademyState
  people: [string, string, string][]
  depts: string[]
  subjects: string[]
  tags: string[]
}

export interface AuditEvent {
  id: number
  created: string
  actor: string
  action: string
  object: string
}

export interface Page<T> {
  items: T[]
  page: number
  pageSize: number
  total: number
}

export interface ResourceItem { id:string; filename:string; mime:string; size:number; storage:string; stage?:string; direct:boolean; quickPreview:boolean; attachable:boolean; deletable:boolean; canRename:boolean; category?:string|null; categoryName:string; ownerName:string; created:string; updated:string; courses:{id:string;title:string}[] }
export interface ResourceCatalog { categories:{id:string;name:string}[]; canManage:boolean }
export interface ResourcePreview { kind:string; asset?:string; filename?:string; poster?:string; captions?:string; src?:string; slides?:string[][]; pptImages?:number[]; duration?:number }

export interface Certificate { id:string; course:string; name:string; title:string; issued:string }
export interface QuizQuestion { type:'single'|'multiple'|'boolean'; prompt:string; options:string[]; answers?:number[] }
export interface QuizAttempt { score:number; passed:boolean; created:string }
export interface QuizView { enabled:boolean; revision?:number; passing?:number; maxAttempts?:number; questions?:QuizQuestion[]; history?:QuizAttempt[]; eligible?:boolean; issueCertificate?:boolean; earnedCertificate?:Certificate }

export interface PersonnelSource {
  windows?: Record<string, string>
  content?: string
  ids?: string[]
  batch?: Record<string, string>
}
export interface PersonnelPreview {
  token: string
  rows: { line: number; id: string; name: string; action: '新增' | '更新' | '错误' | '跳过'; detail: string }[]
}

export interface WindowsRosterRow {
  line: number
  id: string
  name: string
  description: string
  dept: string
  reason: string
  enabled?: string
}

export interface DingNotices {
  enabled: boolean
  ready: boolean
  count: number
  rows: { created: number; person: string; title: string; state: string; kind: string }[]
}
