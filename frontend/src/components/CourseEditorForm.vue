<script setup>
import { computed } from "vue";
import RichText from "./RichText.vue";
import { icon } from "../icons.js";

const props = defineProps({
  draft: { type: Object, required: true },
  step: { type: Number, default: 0 },
});

const subjects = computed(() => window.zhixu.subjects);
const tags = computed(() => window.zhixu.tags);
const deptOptions = computed(() => (window.zhixu.allAdmin() ? window.zhixu.depts : window.zhixu.leadDepts()));
const deptLocked = computed(() => !(window.zhixu.allAdmin() || window.zhixu.leadDepts().length > 1));
const audiences = computed(() => ["全公司", ...window.zhixu.depts]);
const chapterHtml = computed(() => window.chapterResourcesView(props.draft));
const art = computed(() => window.zhixu.courseArt(props.draft));
const settings = computed(() => window.zhixu.state.siteSettings || {});
const canFeature = computed(() => window.zhixu.connected && window.zhixu.canPublish());

function toggleTag(tag, checked) {
  const next = new Set(props.draft.tags || []);
  if (checked) next.add(tag);
  else next.delete(tag);
  props.draft.tags = [...next];
}
</script>

<template>
  <div v-if="step === 0">
    <div class="formgrid">
      <label class="field">课程名称
        <input id="ed-title" :value="draft.title" maxlength="60" required placeholder="输入课程名称" @input="draft.title = $event.target.value">
      </label>
      <label class="field">主讲人
        <input id="ed-author" :value="draft.author" required maxlength="30" @input="draft.author = $event.target.value">
      </label>
      <label class="field">课程分类
        <select id="ed-category" :value="draft.category" @change="draft.category = $event.target.value">
          <option v-for="item in subjects" :key="item">{{ item }}</option>
        </select>
      </label>
      <label class="field">发布部门
        <select id="ed-dept" :value="draft.dept" :disabled="deptLocked" @change="draft.dept = $event.target.value">
          <option v-for="item in deptOptions" :key="item">{{ item }}</option>
        </select>
      </label>
    </div>
    <RichText id="ed-intro" label="课程简介" :model-value="draft.intro" :maxlength="600" required placeholder="说明适用对象，以及学完后能做什么。" @update:model-value="draft.intro = $event" />
    <fieldset v-if="tags.length" class="permission-options">
      <legend>课程标签</legend>
      <div class="formgrid">
        <label v-for="tag in tags" :key="tag" class="check">
          <input type="checkbox" name="course-tags" :value="tag" :checked="draft.tags?.includes(tag)" @change="toggleTag(tag, $event.target.checked)">
          {{ tag }}
        </label>
      </div>
    </fieldset>
  </div>
  <div v-else-if="step === 1" v-html="chapterHtml" />
  <div v-else-if="step === 2" class="editor-rule-grid">
    <fieldset class="editor-rule-group">
      <legend>可见范围与权限</legend>
      <label class="field">课程可见范围
        <select id="ed-visible" :value="draft.visible" @change="draft.visible = $event.target.value">
          <option v-for="item in audiences" :key="item">{{ item }}</option>
        </select>
      </label>
      <div class="editor-rule-toggles">
        <label class="check"><input id="ed-download" type="checkbox" :checked="draft.download" @change="draft.download = $event.target.checked">允许学员下载视频</label>
        <label v-if="canFeature" class="check"><input id="ed-featured" type="checkbox" :checked="draft.featured" @change="draft.featured = $event.target.checked">设为首页精选</label>
      </div>
    </fieldset>
  </div>
  <div v-else>
    <div class="detailhead">
      <div class="detailart" v-html="art" />
      <div>
        <span class="chip">{{ draft.category }}</span>
        <h2>{{ draft.title }}</h2>
        <p>{{ draft.intro }}</p>
        <small>{{ draft.author }} · {{ draft.dept }} · {{ draft.visible }}可见</small>
      </div>
    </div>
    <hr class="rule">
    <h3>章节预览</h3>
    <div v-for="(chapter, index) in draft.chapters" :key="chapter.id" class="row">
      <span class="tileicon" v-html="icon(chapter.kind === 'video' ? 'video' : 'ppt')" />
      <span class="grow">{{ index + 1 }}. {{ chapter.title }}</span>
      <button type="button" class="linkbtn" data-act="preview-resource" :data-index="index">预览</button>
    </div>
    <p class="prompt">全站规则：视频有效观看比例 {{ settings.threshold ?? draft.threshold }}% · 课件每页停留 {{ settings.dwell ?? draft.dwell }} 秒 · {{ draft.download ? "视频允许下载" : "视频在线播放" }} · PPT 仅在线预览</p>
  </div>
</template>
