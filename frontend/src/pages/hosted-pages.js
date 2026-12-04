import { defineComponent, h } from "vue";
import HostedView from "./HostedView.vue";

function hosted(view) {
  return defineComponent({
    name: `Hosted${view}`,
    setup() {
      return () => h(HostedView, { view });
    },
  });
}

export const ResourceLibrary = hosted("resources");
export const LearningPlayer = hosted("learn");
export const AuditLog = hosted("audit");
export const SiteSettings = hosted("site");
export const DingtalkSettings = hosted("dingtalk");
