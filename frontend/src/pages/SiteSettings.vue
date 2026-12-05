<script setup>
import { computed, onUpdated } from "vue";
import { ui } from "../bridge.js";
import PageHeader from "../components/PageHeader.vue";

const settings = computed(() => {
  ui.tick;
  return window.zhixu.state.siteSettings || {};
});
const copy = computed(() => {
  ui.tick;
  return window.zhixu.state.loginCopy;
});
const reminder = computed(() => (settings.value.reminderDays || [3, 1]).join(","));
const retention = computed(() => settings.value.courseTrashRetentionDays || 0);

function scene(name) {
  const item = copy.value;
  if (!item) return null;
  const revision = item.revision;
  if (name === "logo") {
    return {
      title: "登录页 Logo",
      note: "显示在登录卡片和登录后的左上角。",
      custom: item.hasLogo,
      src: item.hasLogo ? `/login-logo?v=${revision}` : "",
      reset: "resetLogo",
    };
  }
  if (name === "panel") {
    return {
      title: "左侧图片",
      note: "登录卡片左侧的大图。",
      custom: item.hasPanel,
      src: `/login-panel.jpg?v=${revision}`,
      reset: "resetPanel",
    };
  }
  return {
    title: "背景图片",
    note: "登录页整页背景。",
    custom: item.hasBackdrop,
    src: `/login-bg.jpg?v=${revision}`,
    reset: "resetBackdrop",
  };
}
const scenes = computed(() => (copy.value && Object.hasOwn(copy.value, "hasLogo") ? ["logo", "panel", "backdrop"].map(scene) : []));
onUpdated(() => {
  const root = document.getElementById("vue-page");
  if (root) window.mountDropdowns?.(root);
});
</script>

<template>
  <PageHeader title="全站设置" description="学习规则对全部课程生效。登录页文案和图片也在这里配置。" />
  <section class="panel pad platform-section">
    <div class="sec-title"><h2>学习规则</h2></div>
    <form class="platform-form" data-operation="site-settings" v-once>
      <input type="hidden" name="revision" :value="settings.revision || 1">
      <div class="formgrid">
        <label class="field">视频完成阈值（%）<input type="number" name="threshold" min="50" max="100" :value="settings.threshold ?? 90" required></label>
        <label class="field">课件每页停留（秒）<input type="number" name="dwell" min="1" max="120" :value="settings.dwell ?? 2" required></label>
      </div>
      <label class="field">任务催办提前天数（逗号分隔）<input name="reminderDays" :value="reminder" placeholder="3,1" required></label>
      <label class="field">课程回收站保留天数
        <select name="courseTrashRetentionDays">
          <option v-for="days in [0, 7, 30, 90]" :key="days" :value="days" :selected="days === retention">{{ days ? `${days} 天` : "关闭自动清理" }}</option>
        </select>
      </label>
      <p class="error" role="alert" hidden />
      <div class="actions account-form-actions">
        <button type="button" class="btn" data-act="close">取消</button>
        <button class="btn primary">保存全站设置</button>
      </div>
    </form>
  </section>
  <section v-if="copy" class="panel pad platform-section">
    <div class="sec-title"><h2>登录页</h2></div>
    <form id="login-copy-form" v-once>
      <input type="hidden" name="revision" :value="copy.revision">
      <label class="field">平台标题<input name="siteTitle" :value="copy.siteTitle" maxlength="32" required></label>
      <label class="field">登录标题<input name="formTitle" :value="copy.formTitle" maxlength="40"></label>
      <p class="footnote">可以留空。留空后登录页不显示这一行。</p>
      <label class="field">登录提示或寄语<input name="message" :value="copy.message" maxlength="160" required></label>
      <div v-if="scenes.length" class="login-asset-grid">
        <section v-for="item in scenes" :key="item.title" class="login-asset-card">
          <button type="button" class="login-scene-frame" data-act="login-scene-preview" :data-title="item.title" :data-src="item.src">
            <img v-if="item.src" :src="item.src" alt="">
            <span v-else class="login-scene-empty">默认标识</span>
          </button>
          <div>
            <h3>{{ item.title }}</h3>
            <p class="footnote">{{ item.note }}支持 PNG、JPG、WebP，最大 1 MB。点击图片可以看全图。</p>
            <label class="btn">选择图片<input type="file" :name="`${item.reset === 'resetLogo' ? 'logo' : item.reset === 'resetPanel' ? 'panel' : 'backdrop'}File`" accept="image/png,image/jpeg,image/webp,.png,.jpg,.jpeg,.webp" hidden></label>
            <label v-if="item.custom" class="check"><input :name="item.reset" type="checkbox">恢复默认</label>
          </div>
        </section>
      </div>
      <p class="error" role="alert" hidden />
      <div class="actions account-form-actions">
        <a class="btn" href="/login" target="_blank" rel="noopener">查看登录页</a>
        <button type="submit" class="btn primary">保存设置</button>
      </div>
    </form>
  </section>
</template>
