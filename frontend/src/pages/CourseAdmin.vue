<script setup>
import { computed, onUpdated } from "vue";
import { ui } from "../bridge.js";
import Badge from "../components/Badge.vue";
import Button from "../components/Button.vue";
import CourseEditorForm from "../components/CourseEditorForm.vue";
import EmptyState from "../components/EmptyState.vue";
import PageHeader from "../components/PageHeader.vue";
import Pagination from "../components/Pagination.vue";
import PathStepper from "../components/PathStepper.vue";
import { paged, turn } from "../domain/page.js";
import { icon } from "../icons.js";

const sortOptions = [
  ["newest", "最近更新"],
  ["oldest", "最早更新"],
  ["name", "课程名称"],
  ["chapters", "章节最多"],
];
const catalogLabels = { category: "课程分类", tag: "课程标签" };

const model = computed(() => {
  ui.tick;
  const z = window.zhixu;
  if (ui.id && ui.ch !== "detail") {
    window.editorView(ui.id, ui.ch, ui.fragment);
    const existing = ui.id === "new" ? null : z.course(ui.id);
    if (ui.id !== "new" && (!existing || !z.scope(existing))) return { mode: "denied" };
    return {
      mode: "edit",
      draft: z.editDraft,
      step: z.editorStep || 0,
      steps: z.editorSteps,
      existing,
      interactive: Boolean(existing),
      canPublish: z.canPublish(),
    };
  }
  if (ui.ch === "detail") {
    window.adminCourseDetails(ui.id);
    const selected = z.course(ui.id);
    if (!selected || !z.scope(selected)) return { mode: "missing" };
    const draft = z.state.edits[selected.id] || selected;
    return {
      mode: "detail",
      course: selected,
      draft,
      hasVideo: selected.chapters.some((chapter) => chapter.kind === "video"),
      hasSlides: selected.chapters.some((chapter) => chapter.kind === "slides"),
      canLearn: z.visible(selected) && selected.chapters.length > 0,
      editable: new Set(draft.chapters.map((chapter) => chapter.id)),
      quiz: z.platformEnabled() && z.canPublish(),
      canReject: z.platformEnabled() && z.canPublish() && draft.status === "待审核",
      reviewLabel: z.state.edits[selected.id] ? "发布修订" : "发布课程",
    };
  }
  window.editorView();
  const trash = z.courseTrash;
  const managed = trash ? z.recycledCourses() : z.state.courses.filter(z.scope);
  const sort = z.adminCourseSort || "newest";
  const ordered = trash ? managed : [...managed].sort((a, b) => {
    const pin = Number(!!b.managementPinned) - Number(!!a.managementPinned);
    if (!trash && pin) return pin;
    if (sort === "oldest") return (a.date || "").localeCompare(b.date || "");
    if (sort === "name") return a.title.localeCompare(b.title, "zh-CN", { numeric: true });
    if (sort === "chapters") return b.chapters.length - a.chapters.length;
    return (b.date || "").localeCompare(a.date || "");
  });
  const key = trash ? "course-trash" : "management-courses";
  const page = paged(key, ordered, 12);
  const noticeId = z.conversionDraftId;
  const noticeCourse = noticeId ? z.course(noticeId) : null;
  const noticeDraft = noticeCourse && z.scope(noticeCourse) ? (z.state.edits[noticeCourse.id] || noticeCourse) : null;
  return {
    mode: "list",
    trash,
    sort,
    page,
    key,
    tools: z.courseToolsAvailable(),
    purge: z.canPurgeCourses() && z.connected?.supportsConversion,
    retention: z.state.siteSettings?.courseTrashRetentionDays,
    kinds: window.zhixu.courseCatalogKinds(),
    notice: noticeDraft && noticeDraft.status === "草稿" ? noticeDraft : null,
  };
});

const publishLabel = computed(() => {
  if (model.value.mode !== "edit") return "";
  if (!model.value.existing) return "发布课程";
  if (!model.value.canPublish) return "提交审核";
  return model.value.existing.status === "待审核" ? "审核并发布" : "发布课程";
});

function statusTone(status) {
  if (status === "待审核") return "amber";
  if (status === "已发布") return "success";
  return "neutral";
}
function revision(course) {
  const draft = window.zhixu.state.edits[course.id];
  if (!draft) return "";
  return draft.status === "待审核" ? "修订待审核" : "有修订";
}
function assetsOf(course) {
  const source = window.zhixu.state.edits[course.id] || course;
  return [...new Set(source.chapters.map((chapter) => chapter.asset).filter(Boolean))];
}
function art(course) {
  return window.zhixu.courseArt(course);
}
function editHref(id) {
  return window.zhixu.href("editor", id);
}
function detailHref(id) {
  return window.zhixu.href("editor", id, "detail");
}
function learnHref(course, chapter) {
  return window.zhixu.href("learn", course.id, chapter.id);
}
function chapterEditHref(course, chapter) {
  return window.zhixu.href("editor", course.id, "chapters", chapter.id);
}
function timeLabel(chapter) {
  return chapter.kind === "video" ? `视频 · ${window.zhixu.time(chapter.duration)}` : `课件 · ${chapter.slides.length} 页`;
}
function canFeature(course) {
  const z = window.zhixu;
  return !!z.connected && z.state.featuredConfigured && canChange(course) && course.status === "已发布";
}
function conversionKind(course) {
  const source = window.zhixu.state.edits[course.id] || course;
  return source.status === "草稿" && window.zhixu.conversionDraftId !== course.id ? "draft" : "card";
}
function showConversion(course) {
  return window.zhixu.platformEnabled() && assetsOf(course).length > 0;
}
function republishBlocked(course) {
  return !!(window.zhixu.connected && !window.zhixu.connected.supportsRepublish);
}
function canChange(course) {
  return window.canChangeCourseVisibility(course);
}
function showRepublish(course) {
  return canChange(course) && course.status === "已下架" && course.version > 0;
}
function showReview(course) {
  const z = window.zhixu;
  const current = z.state.edits[course.id] || course;
  return z.connected && canChange(course) && current.status === "待审核";
}
function reviewLabel(course) {
  return window.zhixu.state.edits[course.id] ? "发布修订" : "发布";
}
function deletedWhen(value) {
  return new Intl.DateTimeFormat("zh-CN", { dateStyle: "medium", timeStyle: "short", timeZone: "Asia/Shanghai" }).format(new Date(value));
}
const tabs = computed(() => {
  if (!model.value.kinds?.length) return [];
  return [
    { href: "#/editor", label: "课程", current: true },
    ...model.value.kinds.map((kind) => ({ href: `#/catalog-settings/${kind}`, label: catalogLabels[kind] || kind, current: false })),
  ];
});

onUpdated(() => {
  window.zhixu.refreshArt();
  window.zhixu.refreshCourseCovers();
});
</script>

<template>
  <template v-if="model.mode === 'edit' && model.draft">
    <PageHeader :title="ui.id === 'new' ? '新建课程' : '编辑课程'" :description="ui.id === 'new' ? '设置课程内容和发布范围。' : `${model.existing?.title || ''} · ${model.existing?.status || ''}`">
      <Button variant="text" href="#/editor"><span v-html="icon('back')" />课程列表</Button>
    </PageHeader>
    <div class="panel pad">
      <PathStepper :steps="model.steps" :current="model.step" :interactive="model.interactive" label="课程编辑步骤" />
      <h2>{{ model.steps[model.step] }}</h2>
      <p v-if="model.draft.reviewNote" class="prompt">审核退回　{{ model.draft.reviewNote }}</p>
      <form id="editor-form" @submit.prevent>
        <CourseEditorForm :draft="model.draft" :step="model.step" />
        <hr class="rule">
        <div class="editor-actions">
          <Button data-act="save-draft"><span v-html="icon('save')" />保存草稿</Button>
          <div class="editor-step-actions">
            <Button v-if="model.step" data-act="ed-prev"><span v-html="icon('left')" />上一步</Button>
            <Button v-if="model.step < 3" variant="primary" data-act="ed-next">下一步</Button>
            <Button v-else variant="primary" data-act="publish"><span v-html="icon('check')" />{{ publishLabel }}</Button>
          </div>
        </div>
      </form>
    </div>
  </template>

  <EmptyState v-else-if="model.mode === 'missing' || model.mode === 'denied'" level="page" :title="model.mode === 'denied' ? '无权编辑此课程。' : '课程不存在或无权查看。'" :action="{ label: '返回课程列表', href: '#/editor' }" />

  <div v-else-if="model.mode === 'detail'" class="admin-course-detail">
    <PageHeader :title="model.course.title">
      <div class="actions">
        <Button variant="text" href="#/editor"><span v-html="icon('back')" />返回课程列表</Button>
        <Button v-if="model.quiz" data-act="quiz-edit" :data-id="model.course.id"><span v-html="icon('edit')" />配置测验</Button>
        <a class="btn" :class="{ primary: !showRepublish(model.course) && !showReview(model.course) }" :href="editHref(model.course.id)">编辑课程</a>
        <button v-if="showRepublish(model.course)" type="button" class="btn primary" data-act="republish" :data-id="model.course.id" :disabled="republishBlocked(model.course)" :title="republishBlocked(model.course) ? '重新启动本地服务后可上架' : undefined">上架</button>
        <Button v-if="showReview(model.course) && model.canReject" data-act="reject-course" :data-id="model.course.id">退回审核</Button>
        <Button v-if="showReview(model.course)" variant="primary" data-act="publish-reviewed" :data-id="model.course.id">{{ model.reviewLabel }}</Button>
      </div>
    </PageHeader>
    <div class="split">
      <section class="panel pad">
        <div class="detailhead">
          <div class="detailart" v-html="art(model.course)" />
          <div class="grow">
            <div class="chips">
              <Badge :text="model.course.status" :tone="statusTone(model.course.status)" />
              <Badge v-if="revision(model.course)" :text="revision(model.course)" tone="amber" />
            </div>
            <h2>课程简介</h2>
            <p class="admin-course-intro">{{ model.course.intro || "暂无课程简介。" }}</p>
          </div>
        </div>
        <dl class="admin-course-facts">
          <div><dt>主讲人</dt><dd>{{ model.course.author || "未填写" }}</dd></div>
          <div><dt>课程分类</dt><dd>{{ model.course.category || "未填写" }}</dd></div>
          <div><dt>发布部门</dt><dd>{{ model.course.dept || "未填写" }}</dd></div>
          <div><dt>可见范围</dt><dd>{{ model.course.visible || "未填写" }}</dd></div>
        </dl>
      </section>
      <section class="panel pad">
        <h2>学习规则</h2>
        <dl class="admin-course-facts">
          <template v-if="model.hasVideo">
            <div><dt>视频</dt><dd>有效观看达到 {{ model.course.threshold }}%（全站规则）</dd></div>
            <div><dt>视频下载</dt><dd>{{ model.course.download ? "允许学员下载视频" : "仅在线播放" }}</dd></div>
          </template>
          <div v-if="model.hasSlides"><dt>课件</dt><dd>逐页阅读，每页至少停留 {{ model.course.dwell }} 秒（全站规则），仅在线预览</dd></div>
        </dl>
      </section>
    </div>
    <section class="panel pad tabsection">
      <div class="sec-title"><h2>章节目录 <span class="count">{{ model.course.chapters.length }}</span></h2></div>
      <ol v-if="model.course.chapters.length" class="admin-course-chapters">
        <li v-for="(chapter, index) in model.course.chapters" :key="chapter.id" class="row">
          <span class="tileicon" v-html="icon(chapter.kind === 'video' ? 'video' : 'ppt')" />
          <div class="grow">
            <b>{{ index + 1 }}. {{ chapter.title }}</b>
            <p>{{ timeLabel(chapter) }}</p>
          </div>
          <div class="actions">
            <a v-if="model.canLearn" class="btn" :href="learnHref(model.course, chapter)">{{ chapter.kind === "video" ? "播放" : "预览" }}</a>
            <a v-if="model.editable.has(chapter.id)" class="btn" :href="chapterEditHref(model.course, chapter)">编辑章节</a>
          </div>
        </li>
      </ol>
      <p v-else class="footnote">暂无章节。</p>
    </section>
  </div>

  <div v-else class="admin-course-page">
    <PageHeader :title="model.trash ? '课程回收站' : '课程管理'" :description="`共 ${model.page.total} 门课程${model.trash ? (model.retention ? ` · 保留 ${model.retention} 天` : ' · 自动清理已关闭') : ''}`">
      <div class="actions course-header-actions">
        <div v-if="!model.trash" class="course-sort" v-once>
          <select id="admin-course-sort" class="searchinput" aria-label="课程排序" data-sort-icon>
            <option v-for="[value, label] in sortOptions" :key="value" :value="value" :selected="value === model.sort">{{ label }}</option>
          </select>
        </div>
        <Button v-if="model.trash || model.tools" data-act="course-trash-view"><span v-html="icon(model.trash ? 'back' : 'trash')" />{{ model.trash ? "返回课程列表" : "回收站" }}</Button>
        <Button v-if="model.trash && model.purge" data-act="course-trash-settings">自动清理</Button>
        <Button v-if="!model.trash" variant="primary" href="#/editor/new"><span v-html="icon('plus')" />新建课程</Button>
      </div>
    </PageHeader>
    <nav v-if="tabs.length && !model.trash" class="tabbar course-module-tabs" aria-label="课程管理">
      <a v-for="tab in tabs" :key="tab.href" class="tab" :class="{ sel: tab.current }" :href="tab.href" :aria-current="tab.current ? 'page' : undefined">{{ tab.label }}</a>
    </nav>
    <section v-if="model.notice" class="panel pad conversion-saved">
      <div class="grow">
        <h2>「{{ model.notice.title }}」已保存为草稿</h2>
        <p class="footnote">可以离开此页，转换完成后再回来发布。</p>
        <p v-if="showConversion(model.notice)" v-once class="conversion-summary conversion-summary--saved" :data-conversion-assets="assetsOf(model.notice).join(',')" data-conversion-kind="saved" role="status" />
      </div>
      <div class="actions">
        <Button variant="text" href="#/resources">查看资源库</Button>
        <Button variant="text" :href="editHref(model.notice.id)">继续编辑</Button>
      </div>
    </section>
    <EmptyState v-if="!model.page.total" level="page" icon-name="ppt" :title="model.trash ? '还没有回收站里的课程' : '还没有可管理的课程'" />
    <template v-else-if="model.trash">
      <section class="panel pad"><div class="tablewrap">
        <table>
          <thead><tr><th>课程名称</th><th>发布部门</th><th>原状态</th><th>删除时间</th><th>操作</th></tr></thead>
          <tbody>
            <tr v-for="course in model.page.items" :key="course.id">
              <td><b>{{ course.title }}</b></td>
              <td>{{ course.dept }}</td>
              <td><Badge :text="course.status" :tone="statusTone(course.status)" /></td>
              <td>{{ deletedWhen(course.deletedAt) }}</td>
              <td>
                <button type="button" class="btn" data-act="apply-course-operation" data-operation="restore" :data-id="course.id">恢复</button>
                <button v-if="model.purge" type="button" class="btn" data-act="course-purge" :data-id="course.id" data-danger>永久删除</button>
              </td>
            </tr>
          </tbody>
        </table>
      </div>
      <Pagination :page="model.page.page" :page-size="12" :total="model.page.total" unit="门" @update:page="turn(model.key, $event)" />
      </section>
    </template>
    <template v-else>
      <div class="coursegrid catalog-grid">
        <article v-for="course in model.page.items" :key="course.id" class="course course-tile admin-course-card">
          <a class="admin-course-link" :href="detailHref(course.id)" :aria-label="`查看${course.title}详情`">
            <div class="cover" v-html="art(course)" />
            <div class="coursebody">
              <div class="tinyrow"><span>{{ course.category }}</span><span>·</span><span>{{ course.dept }}</span></div>
              <h3 class="cardname">{{ course.title }}</h3>
              <div class="coursebottom">
                <span class="withicon"><span v-html="icon('user')" />{{ course.author || "讲师未填写" }}</span>
                <span class="withicon"><span v-html="icon('layers')" />{{ course.chapters.length }} 个章节</span>
              </div>
            </div>
            <p v-if="showConversion(course)" v-once class="conversion-summary" :class="`conversion-summary--${conversionKind(course)}`" :data-conversion-assets="assetsOf(course).join(',')" :data-conversion-kind="conversionKind(course)" role="status" />
          </a>
          <div class="admin-course-controls">
            <div class="admin-course-controls-row">
              <Badge v-if="course.featured && course.status === '已发布'" text="精选" tone="amber" />
              <Badge :text="course.status" :tone="statusTone(course.status)" />
              <button type="button" class="btn row-action-trigger" :popovertarget="`course-${course.id}`" :aria-label="`${course.title}的更多操作`">更多<span v-html="icon('down')" /></button>
              <div :id="`course-${course.id}`" class="dropdown-popup row-action-menu" popover="auto">
                <a class="btn" :href="editHref(course.id)">编辑</a>
                <button v-if="showReview(course)" type="button" class="btn" data-act="publish-reviewed" :data-id="course.id">{{ reviewLabel(course) }}</button>
                <button v-if="canChange(course) && course.status === '已发布'" type="button" class="btn" data-act="unpublish" :data-id="course.id">下架</button>
                <button v-if="showRepublish(course)" type="button" class="btn" data-act="republish" :data-id="course.id" :disabled="republishBlocked(course)" :title="republishBlocked(course) ? '重新启动本地服务后可上架' : undefined">上架</button>
                <button v-if="canFeature(course)" type="button" class="btn" data-act="toggle-featured" :data-id="course.id">{{ course.featured ? "取消精选" : "设置精选" }}</button>
                <button v-if="model.tools && canChange(course)" type="button" class="btn" data-act="apply-course-operation" :data-operation="course.managementPinned ? 'unpin' : 'pin'" :data-id="course.id" title="同时影响课程管理列表和首页推荐">{{ course.managementPinned ? "取消置顶" : "置顶" }}</button>
                <button v-if="model.tools && canChange(course)" type="button" class="btn" data-act="course-delete" :data-id="course.id" data-danger>删除课程</button>
              </div>
            </div>
            <div v-if="revision(course) || course.managementPinned" class="admin-course-extra-status">
              <Badge v-if="revision(course)" :text="revision(course)" tone="amber" />
              <Badge v-if="course.managementPinned" text="置顶" tone="amber" />
            </div>
          </div>
        </article>
      </div>
      <Pagination :page="model.page.page" :page-size="12" :total="model.page.total" unit="门" @update:page="turn(model.key, $event)" />
    </template>
  </div>
</template>
