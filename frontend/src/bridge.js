import { nextTick, reactive } from "vue";
import { ownsRoute } from "./routes.js";

export const ui = reactive({
  tick: 0,
  route: "",
  id: "",
  ch: "",
  admin: false,
  allowed: true,
  migrated: false,
  title: "",
});

function sync(info) {
  ui.tick += 1;
  ui.route = info.r;
  ui.id = info.id;
  ui.ch = info.ch;
  ui.admin = info.admin;
  ui.allowed = info.allowed;
  ui.migrated = info.migrated;
  ui.title = info.title;
}

function touch() {
  ui.tick += 1;
}

export function installBridge() {
  window.__zhixu = {
    ready: false,
    owns: ownsRoute,
    sync,
    touch,
    afterPaint() {
      nextTick(() => {
        window.zhixu?.refreshArt?.();
        window.zhixu?.refreshCourseCovers?.();
      });
    },
  };
}

export function useTick() {
  return ui;
}
