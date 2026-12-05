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
import AuditLog from "./pages/AuditLog.vue";
import DingtalkSettings from "./pages/DingtalkSettings.vue";
import LearningPlayer from "./pages/LearningPlayer.vue";
import ResourceLibrary from "./pages/ResourceLibrary.vue";
import Roles from "./pages/Roles.vue";
import SiteSettings from "./pages/SiteSettings.vue";
import UserTable from "./pages/UserTable.vue";

/**
 * Every product hash route renders a Vue page inside AppShell.
 *
 * To add a page:
 * 1. Build it from components/ (PageHeader, Button, EmptyState, DataTable, …).
 * 2. Register it in pageComponents. Course detail is the courses route with an id.
 * 3. Add a permission-trimmed item in navModel() in dist/app.js.
 * 4. Run `cd frontend && npm test && npm run build`.
 *
 * Playback still calls mountLearning after the Vue player is on screen, and
 * the resource library still calls the existing upload function, so progress
 * tracking and file limits stay on the current APIs.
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
