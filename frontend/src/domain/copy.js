/** Copy and access rules shared by the Phase 1 pages. Pure functions, no DOM. */

export function homeGreeting(name, { management, completed }) {
  if (management) {
    return { title: `${name}，这是当前学习空间一览`, subtitle: "" };
  }
  return {
    title: `欢迎回来，${name}`,
    subtitle: completed > 0 ? `你已完成 ${completed} 门课程。` : "",
  };
}

export function emptyTitle(objectLabel) {
  return `还没有${objectLabel}`;
}

export const learningEmptyLabels = {
  进行中: "进行中的课程",
  已完成: "已完成的课程",
  必修任务: "必修任务",
};

export const taskEmptyLabels = {
  待完成: "待完成的任务",
  已逾期: "已逾期的任务",
  已完成: "已完成的任务",
};

/** 继续学习 is an in-module empty state. Only a student gets the browse button. */
export function continueLearningAction(readOnly) {
  if (readOnly) return null;
  return { label: "浏览课程", href: "#/courses" };
}

export function learningEmptyAction(tab) {
  if (tab === "必修任务") return null;
  return { label: "浏览课程", href: "#/courses" };
}

export function isReadOnlyAccount({ edit, assign, manageUsers, report, audit }) {
  return !edit && !assign && !manageUsers && Boolean(report || audit);
}
