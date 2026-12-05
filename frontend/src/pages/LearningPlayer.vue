<script setup>
import { computed, onUpdated } from "vue";
import { ui } from "../bridge.js";
import Button from "../components/Button.vue";
import EmptyState from "../components/EmptyState.vue";
import PageHeader from "../components/PageHeader.vue";
import { icon } from "../icons.js";

const model = computed(() => {
  const z = window.zhixu;
  const course = z.course(ui.id);
  const chapter = course?.chapters.find((item) => item.id === ui.ch);
  if (!z.visible(course) || !chapter) return { missing: true };
  const index = course.chapters.indexOf(chapter);
  const record = z.mark(course.id, chapter.id);
  const fraction = window.fraction(course, chapter, record);
  const rendition = z.state.renditions?.[chapter.asset];
  return {
    course,
    chapter,
    index,
    record,
    progress: z.progress(course),
    chapterProgress: Math.floor(fraction * 100),
    done: !!record.done,
    video: chapter.kind === "video",
    download: course.download && z.state.siteSettings?.videoDownload !== false,
    quality: !!rendition?.quality,
    direct: !!rendition?.direct,
    quiz: z.platformEnabled() && z.progress(course) === 100,
    tab: z.transient.learnTab === "资料" ? "资料" : "笔记",
    noteKey: `${course.id}:${chapter.id}`,
    next: index < course.chapters.length - 1 ? course.chapters[index + 1] : null,
    watermark: window.watermarkLabel(),
  };
});

const notes = computed(() => {
  if (model.value.missing) return [];
  const key = model.value.noteKey;
  const stored = window.zhixu.state.notes[key];
  if (Array.isArray(stored)) return stored;
  return typeof stored === "string" && stored.trim() ? [{ id: "legacy", value: stored }] : [];
});

function chapterIcon(chapter) {
  const done = window.zhixu.mark(model.value.course.id, chapter.id).done;
  return icon(done ? "check" : chapter.kind === "video" ? "video" : "ppt");
}
function chapterHref(chapter) {
  return window.zhixu.href("learn", model.value.course.id, chapter.id);
}
function detailHref() {
  return window.zhixu.courseLink(model.value.course);
}
function noteTime(value) {
  if (!value) return "历史笔记";
  return new Intl.DateTimeFormat("zh-CN", {
    year: "numeric", month: "numeric", day: "numeric", hour: "2-digit", minute: "2-digit", hour12: false, timeZone: "Asia/Shanghai",
  }).format(new Date(value));
}

onUpdated(() => window.zhixu.refreshArt());
</script>

<template>
  <EmptyState v-if="model.missing" level="page" title="当前章节不可访问。" :action="{ label: '返回课程中心', href: '#/courses' }" />
  <template v-else>
    <PageHeader :title="model.course.title" :description="`第 ${model.index + 1} 节 / 共 ${model.course.chapters.length} 节 · ${model.chapter.title}`">
      <Button variant="text" :href="detailHref()"><span v-html="icon('back')" />课程详情</Button>
    </PageHeader>
    <div class="learnlayout" v-once>
      <aside id="learnlist" class="panel pad learnlist">
        <h2>章节目录</h2>
        <span class="footnote learn-course-progress-label">课程总进度</span>
        <div id="learn-progress"><div class="progressline"><span class="track"><i :style="{ width: `${model.progress}%` }" /></span><small>{{ model.progress }}%</small></div></div>
        <hr class="rule">
        <a
          v-for="(chapter, index) in model.course.chapters"
          :key="chapter.id"
          class="row"
          :class="{ active: chapter.id === model.chapter.id }"
          :href="chapterHref(chapter)"
        >
          <span v-html="chapterIcon(chapter)" /><span>{{ index + 1 }}. {{ chapter.title }}</span>
        </a>
      </aside>
      <div class="panel pad media">
        <div class="labelrow subheading">
          <h2>{{ model.chapter.title }}</h2>
          <span id="learn-status"><span class="chip" :class="{ success: model.done }">{{ model.done ? "已完成" : "学习中" }}</span></span>
        </div>
        <div v-if="model.video" class="video-stage" data-media-stage>
          <div class="watermarked-media">
            <video id="video" controls playsinline preload="metadata" :controlslist="model.download ? 'nofullscreen noremoteplayback' : 'nodownload nofullscreen noremoteplayback'" disablepictureinpicture disableremoteplayback />
            <div class="learning-watermark" aria-hidden="true">
              <span v-for="n in 5" :key="n" class="watermark-mark">{{ model.watermark }}</span>
            </div>
          </div>
          <div class="video-toolbar" role="group" aria-label="视频播放控制" hidden>
            <input class="video-seek" data-video-control="seek" type="range" min="0" max="0" value="0" step="any" aria-label="播放进度" disabled>
            <div class="video-toolbar-row">
              <div class="video-transport">
                <button class="video-icon-button" type="button" data-video-control="play" aria-label="播放" aria-keyshortcuts="Space" title="播放（空格）"><span v-html="icon('play')" /></button>
                <span class="video-time" data-video-control="time">0:00 / —</span>
                <span class="video-learning-progress">本节学习进度 <strong id="lesson-video-progress">{{ model.chapterProgress }}%</strong></span>
              </div>
              <div class="video-controls">
                <div class="video-audio">
                  <button class="video-icon-button" type="button" data-video-control="mute" aria-label="静音" title="静音"><span v-html="icon('volume')" /></button>
                  <input class="video-volume" data-video-control="volume" type="range" min="0" max="100" value="100" aria-label="音量">
                </div>
                <label class="video-setting">倍速
                  <select id="speed">
                    <option v-for="rate in [0.75, 1, 1.25, 1.5, 2]" :key="rate" :value="rate" :selected="rate === 1">{{ rate }}×</option>
                  </select>
                </label>
                <label v-if="model.quality" class="video-setting">清晰度
                  <select id="video-quality">
                    <option v-if="model.direct" value="original">原画</option>
                    <option value="auto">自动</option>
                    <option value="standard">标清</option>
                    <option value="high">高清</option>
                  </select>
                </label>
                <button class="video-caption" type="button" data-video-control="captions" aria-pressed="false" hidden>字幕</button>
                <button type="button" class="video-fullscreen" data-act="fullscreen">
                  <span v-html="icon('expand')" /><span class="video-enter-fullscreen">全屏</span><span class="video-exit-fullscreen">退出全屏</span>
                </button>
              </div>
            </div>
          </div>
        </div>
        <template v-else>
          <div id="slide-stage" class="slide-stage" data-media-stage>
            <div class="watermarked-media">
              <div id="deck" class="deck" />
              <div class="learning-watermark" aria-hidden="true">
                <span v-for="n in 5" :key="n" class="watermark-mark">{{ model.watermark }}</span>
              </div>
            </div>
            <div class="media-bar">
              <div class="pages">
                <button class="iconbtn" type="button" data-act="slide-prev" aria-label="上一页"><span v-html="icon('left')" /></button>
                <span id="page-num" />
                <button class="iconbtn" type="button" data-act="slide-next" aria-label="下一页"><span v-html="icon('chevr')" /></button>
              </div>
              <button type="button" class="btn slide-fullscreen" data-act="fullscreen">
                <span v-html="icon('expand')" /><span class="slide-enter-fullscreen">全屏</span><span class="slide-exit-fullscreen">退出全屏</span>
              </button>
            </div>
          </div>
          <p id="slide-rule" class="footnote">每页阅读 {{ model.course.dwell }} 秒后计入完成。可用 ← → 或 PageUp / PageDown 翻页。</p>
        </template>
        <nav v-if="model.course.chapters.length > 1" class="lesson-navigation" aria-label="章节切换">
          <button type="button" class="btn mobile-catalog" data-act="catalog-toggle"><span v-html="icon('menu')" />目录</button>
          <Button v-if="model.next" variant="primary" :href="chapterHref(model.next)"><span v-html="icon('chevr')" />下一节</Button>
        </nav>
        <div v-if="model.quiz" class="actions course-social-actions">
          <Button variant="primary" data-act="quiz-open" :data-id="model.course.id"><span v-html="icon('task')" />去测验</Button>
        </div>
      </div>
    </div>
    <section class="panel pad learn-bottom" v-once>
      <div class="tabbar" role="group" aria-label="课程笔记与资料">
        <button type="button" class="tab" :class="{ sel: model.tab === '笔记' }" data-act="learn-tab" data-val="笔记" :aria-pressed="model.tab === '笔记'" aria-controls="learning-notes">笔记</button>
        <button type="button" class="tab" :class="{ sel: model.tab === '资料' }" data-act="learn-tab" data-val="资料" :aria-pressed="model.tab === '资料'" aria-controls="learning-materials">资料</button>
      </div>
      <div id="learning-notes" :hidden="model.tab !== '笔记'">
        <label class="field">新增笔记
          <textarea id="note" :data-note-key="model.noteKey" placeholder="记下本节学习要点…" maxlength="8000" />
        </label>
        <div class="actions note-actions">
          <Button data-act="note" disabled><span v-html="icon('save')" />保存笔记</Button>
          <span class="footnote note-save-status" role="status" />
        </div>
        <section class="note-history" aria-labelledby="note-history-title">
          <h3 id="note-history-title">本节笔记记录</h3>
          <div id="note-history">
            <p v-if="!notes.length" class="footnote">暂无笔记</p>
            <ol v-else class="note-list">
              <li v-for="note in notes" :key="note.id">
                <span class="note-time"><time v-if="note.savedAt" :datetime="note.savedAt">{{ noteTime(note.savedAt) }}</time><template v-else>历史笔记</template></span>
                <p>{{ note.value }}</p>
              </li>
            </ol>
          </div>
        </section>
      </div>
      <div id="learning-materials" :hidden="model.tab !== '资料'">
        <p v-if="!model.video" class="footnote">PPT 课件仅支持在线预览。</p>
        <template v-else-if="model.download">
          <p class="footnote">本课程允许下载视频。</p>
          <Button data-act="download"><span v-html="icon('download')" />下载视频</Button>
        </template>
        <p v-else class="footnote">讲师已设置为仅在线播放。</p>
      </div>
    </section>
  </template>
</template>
