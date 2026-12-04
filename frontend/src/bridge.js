import { nextTick, reactive } from "vue";
import { ownsRoute } from "./routes.js";

export const ui = reactive({
  tick: 0,
  route: "",
  id: "",
  ch: "",
  fragment: "",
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
  ui.fragment = info.fragment || "";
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
    afterPaint(info) {
      nextTick(() => {
        window.zhixu?.refreshArt?.();
        window.zhixu?.refreshCourseCovers?.();
        const root = document.getElementById("vue-page");
        if (!info?.migrated || !root) return;
        window.mountDropdowns?.(root);
        const { r, id, ch, allowed } = info;
        if (r === "profile") {
          const form = root.querySelector("#profile-form");
          if (form && form.dataset.mounted !== "1") {
            form.dataset.mounted = "1";
            window.mountProfile?.(root);
          }
        }
        if (allowed && ["operations", "audit", "resources", "editor"].includes(r)) window.loadPlatformView?.();
        const item = window.zhixu?.course?.(id);
        if (allowed && r === "learn" && window.zhixu.visible(item) && item.chapters.some((chapter) => chapter.id === ch)) {
          window.mountLearning(item, ch);
        }
      });
    },
  };
}

export function useTick() {
  return ui;
}
