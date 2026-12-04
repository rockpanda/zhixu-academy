import AdminOverview from "./pages/AdminOverview.vue";
import CourseCenter from "./pages/CourseCenter.vue";
import LearningHome from "./pages/LearningHome.vue";
import LearningReports from "./pages/LearningReports.vue";
import LearningTasks from "./pages/LearningTasks.vue";
import MyLearning from "./pages/MyLearning.vue";
import UserTable from "./pages/UserTable.vue";

/**
 * Phase 1 routes render these Vue pages. Every other hash route is drawn by
 * the legacy scripts into #legacy-root, still inside AppShell.
 *
 * To add a page:
 * 1. Build it from components/ (PageHeader, Button, EmptyState, …).
 * 2. Register the component here and add its hash id to migratedRoutes.
 * 3. Add a permission-trimmed item in navModel() in dist/app.js.
 * 4. Keep the hash as #/<id>. Course detail stays legacy: #/courses/<id>.
 * Do not add a second sidebar. Deferred product (editor, exams, uploads,
 * path stepper, org tree) should keep using the legacy view until its own pass.
 */
export const pageComponents = {
  home: LearningHome,
  "admin-home": AdminOverview,
  courses: CourseCenter,
  "my-learning": MyLearning,
  tasks: LearningTasks,
  reports: LearningReports,
  users: UserTable,
};

export const migratedRoutes = new Set(Object.keys(pageComponents));

export function ownsRoute(route, id) {
  if (route === "courses" && id) return false;
  return migratedRoutes.has(route);
}
