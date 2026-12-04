import AdminOverview from "./pages/AdminOverview.vue";
import Assignment from "./pages/Assignment.vue";
import CatalogSettings from "./pages/CatalogSettings.vue";
import CourseAdmin from "./pages/CourseAdmin.vue";
import CourseCenter from "./pages/CourseCenter.vue";
import CourseDetail from "./pages/CourseDetail.vue";
import Departments from "./pages/Departments.vue";
import LearningHome from "./pages/LearningHome.vue";
import LearningPaths from "./pages/LearningPaths.vue";
import LearningReports from "./pages/LearningReports.vue";
import LearningTasks from "./pages/LearningTasks.vue";
import MyLearning from "./pages/MyLearning.vue";
import Notifications from "./pages/Notifications.vue";
import Operations from "./pages/Operations.vue";
import Profile from "./pages/Profile.vue";
import Roles from "./pages/Roles.vue";
import UserTable from "./pages/UserTable.vue";
import {
  AuditLog,
  DingtalkSettings,
  LearningPlayer,
  ResourceLibrary,
  SiteSettings,
} from "./pages/hosted-pages.js";

/**
 * Every product hash route renders a Vue page inside AppShell.
 *
 * To add a page:
 * 1. Build it from components/ (PageHeader, Button, EmptyState, DataTable, …).
 * 2. Register it in pageComponents. Course detail is the courses route with an id.
 * 3. Add a permission-trimmed item in navModel() in dist/app.js.
 * 4. Run `cd frontend && npm test && npm run build`.
 *
 * Lesson playback, the resource library table, audit rows, site settings, and
 * DingTalk mapping stay on the existing interaction code, hosted by HostedView,
 * so upload, conversion, and progress tracking keep their current behavior.
 */
export const pageComponents = {
  home: LearningHome,
  "admin-home": AdminOverview,
  courses: CourseCenter,
  "my-learning": MyLearning,
  tasks: LearningTasks,
  reports: LearningReports,
  users: UserTable,
  editor: CourseAdmin,
  learn: LearningPlayer,
  assign: Assignment,
  resources: ResourceLibrary,
  paths: LearningPaths,
  "path-admin": LearningPaths,
  notifications: Notifications,
  profile: Profile,
  roles: Roles,
  departments: Departments,
  "catalog-settings": CatalogSettings,
  "site-settings": SiteSettings,
  "login-copy": SiteSettings,
  dingtalk: DingtalkSettings,
  operations: Operations,
  audit: AuditLog,
};

export const migratedRoutes = new Set(Object.keys(pageComponents));

export function ownsRoute(route) {
  return migratedRoutes.has(route);
}

export function resolvePage(route, id) {
  if (route === "courses" && id) return CourseDetail;
  return pageComponents[route] || null;
}
