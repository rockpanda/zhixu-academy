import assert from "node:assert/strict";
import test from "node:test";
import {
  continueLearningAction,
  emptyTitle,
  homeGreeting,
  isReadOnlyAccount,
  learningEmptyAction,
  learningEmptyLabels,
  taskEmptyLabels,
} from "./copy.js";

test("learners keep the welcome line and completion subtitle", () => {
  assert.deepEqual(homeGreeting("赵一凡", { management: false, completed: 2 }), {
    title: "欢迎回来，赵一凡",
    subtitle: "你已完成 2 门课程。",
  });
  assert.equal(homeGreeting("赵一凡", { management: false, completed: 0 }).subtitle, "");
});

test("management accounts get the neutral learning-space line", () => {
  assert.deepEqual(homeGreeting("沈远", { management: true, completed: 3 }), {
    title: "沈远，这是当前学习空间一览",
    subtitle: "",
  });
});

test("empty titles follow the active tab", () => {
  assert.equal(emptyTitle(learningEmptyLabels.进行中), "还没有进行中的课程");
  assert.equal(emptyTitle(learningEmptyLabels.已完成), "还没有已完成的课程");
  assert.equal(emptyTitle(learningEmptyLabels.必修任务), "还没有必修任务");
  assert.equal(emptyTitle(taskEmptyLabels.待完成), "还没有待完成的任务");
  assert.equal(learningEmptyAction("必修任务"), null);
  assert.equal(learningEmptyAction("进行中").label, "浏览课程");
  assert.equal(continueLearningAction(true), null);
  assert.equal(continueLearningAction(false).href, "#/courses");
});

test("read-only is report or audit without edit, assign, or user admin", () => {
  assert.equal(isReadOnlyAccount({ edit: false, assign: false, manageUsers: false, report: true, audit: true }), true);
  assert.equal(isReadOnlyAccount({ edit: true, assign: false, manageUsers: false, report: true, audit: false }), false);
  assert.equal(isReadOnlyAccount({ edit: false, assign: false, manageUsers: false, report: false, audit: false }), false);
});
