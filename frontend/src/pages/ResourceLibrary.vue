<script setup>
import { computed, onBeforeUnmount, onMounted, onUpdated, ref, watch } from "vue";
import { ui } from "../bridge.js";
import Button from "../components/Button.vue";
import EmptyState from "../components/EmptyState.vue";
import PageHeader from "../components/PageHeader.vue";
import Pagination from "../components/Pagination.vue";
import { paged, turn } from "../domain/page.js";
import { icon } from "../icons.js";

const rows = ref([]);
const categories = ref([]);
const canManage = ref(false);
const error = ref("");
const queryTick = ref(0);
let timer = 0;

const accept = computed(() => `.mp4,.webm,.pptx${window.zhixu.connected?.supportsConversion ? ",.pdf" : ""}`);
const limit = computed(() => {
  const bytes = window.zhixu.connected?.courseUploadMaxBytes ?? (1024 ** 3);
  return `${bytes / 1024 ** 3} GiB`;
});
const formats = computed(() => `支持 MP4、WebM、PPTX${window.zhixu.connected?.supportsConversion ? " 和 PDF" : ""}，单个最大 ${limit.value}。每个文件可选一个分类。课程编辑里可以直接引用。`);

const filtered = computed(() => {
  queryTick.value;
  const q = window.zhixu.libraryQuery;
  const text = q.q.trim().toLowerCase();
  return rows.value.filter((item) => {
    if (String(item.mime || "").startsWith("image/") || item.filename.toLowerCase() === "course-frame.jpg") return false;
    if (text && !item.filename.toLowerCase().includes(text)) return false;
    const video = String(item.mime || "").startsWith("video/");
    if (q.type === "video" && !video) return false;
    if (q.type === "slides" && video) return false;
    if (q.status && item.storage !== q.status) return false;
    if (q.category === "none" && item.category) return false;
    if (q.category && q.category !== "none" && item.category !== q.category) return false;
    return true;
  });
});

const page = computed(() => paged("library", filtered.value, 8));
const note = computed(() => (rows.value.length ? window.libraryConversionNote(rows.value) : ""));
const assetStates = { original: "原件可用", direct: "原画可播放", queued: "等待转换", working: "转换中", ready: "转换完成", failed: "转换失败" };
const conversionActions = { original: "生成预览", direct: "生成标清 / 高清", failed: "重试转换" };
const headHtml = computed(() => {
  const q = filters.value;
  const typeChoices = [["", "全部"], ["video", "视频"], ["slides", "课件"]];
  const statusChoices = [["", "状态"], ...Object.entries(assetStates)];
  const categoryChoices = [["", "分类"], ["none", "未分类"], ...categories.value.map((item) => [item.id, item.name])];
  const shown = (choices, current, idle) => choices.find(([value]) => value === current)?.[1] || idle;
  const typeShown = q.type ? shown(typeChoices, q.type, "文件") : "文件";
  const filter = window.headFilter;
  return `<tr><th>序号</th><th>${filter("library-head-filter", "type", q.type, typeChoices, typeShown, Boolean(q.type))}</th><th>${filter("library-head-filter", "category", q.category, categoryChoices, shown(categoryChoices, q.category, "分类"), Boolean(q.category))}</th><th>${filter("library-head-filter", "status", q.status, statusChoices, shown(statusChoices, q.status, "状态"), Boolean(q.status))}</th><th>引用课程</th><th>上传人</th><th>上传时间</th><th>大小</th><th>操作</th></tr>`;
});

function remember(list, catalog) {
  rows.value = list;
  categories.value = catalog.categories || [];
  canManage.value = !!catalog.canManage;
  window.zhixu.libraryItems = list;
  window.zhixu.libraryCategories = categories.value;
  window.zhixu.libraryCanManage = canManage.value;
  queryTick.value += 1;
}

async function load() {
  try {
    const list = await window.requestJson("/api/library");
    let catalog = { categories: categories.value, canManage: canManage.value };
    try { catalog = await window.requestJson("/api/library-categories"); } catch { /* keep the file list */ }
    if (document.querySelector("#vue-page .dropdown-popup:popover-open")) {
      window.zhixu.libraryItems = list;
      return;
    }
    remember(list, catalog);
    error.value = "";
  } catch (reason) {
    if (!rows.value.length) error.value = reason.message;
  }
}

function tone(item) {
  if (item.direct || item.quickPreview || item.storage === "ready") return "success";
  if (["queued", "working", "failed"].includes(item.storage)) return "amber";
  return "neutral";
}
function sizeLabel(item) {
  return `${(item.size / 1024 / 1024).toFixed(1)} MB`;
}
function canConvert(item) {
  return !!(window.zhixu.connected?.supportsConversion && item.attachable && Object.hasOwn(conversionActions, item.storage));
}
function convertLabel(item) {
  return item.direct && item.storage === "failed" ? "重试生成清晰度" : conversionActions[item.storage];
}
function showRetry(item) {
  return item.storage === "failed" && window.zhixu.connected?.supportsConversion && item.attachable;
}
function courseHref(course) {
  return window.zhixu.href("editor", course.id, "detail");
}
function progressLabel(item) {
  return window.resourceProgressLabel(item);
}
function timeLabel(value) {
  return window.libraryTime(value);
}
const filters = computed(() => {
  queryTick.value;
  return window.zhixu.libraryQuery;
});

watch(() => ui.tick, () => load());
onUpdated(() => {
  const root = document.getElementById("vue-page");
  if (root) window.mountDropdowns?.(root);
});
onMounted(() => {
  window.zhixu.refreshLibraryPage = () => { queryTick.value += 1; };
  load();
  timer = window.setInterval(load, 4000);
});
onBeforeUnmount(() => {
  window.clearInterval(timer);
  window.zhixu.refreshLibraryPage = undefined;
});
</script>

<template>
  <PageHeader title="资源库" description="按分类整理课件，搜索、预览，并删除没有被课程引用的文件。" />
  <p class="footnote">{{ formats }}</p>
  <div v-once>
    <div id="library-upload-status" class="library-upload-result" role="status" hidden />
  </div>
  <input id="library-upload" type="file" hidden multiple :accept="accept">
  <section class="panel pad resource-panel">
    <div class="sec-title"><h2>课件与素材</h2></div>
    <div class="library-toolbar-actions">
      <div class="filterbar library-filters">
        <input name="q" placeholder="搜索文件名" aria-label="搜索文件名">
      </div>
      <Button v-if="canManage" data-act="library-categories"><span v-html="icon('folder')" />管理分类</Button>
      <Button variant="primary" data-act="library-upload-pick"><span v-html="icon('plus')" />批量上传</Button>
    </div>
    <p v-if="error" class="error" role="alert">{{ error }}</p>
    <EmptyState v-else-if="!rows.length" level="page" icon-name="folder" title="还没有上传资源" description="可以批量上传课件，课程编辑里可以直接引用。" />
    <template v-else>
      <div v-if="note" v-html="note" />
      <div class="tablewrap library-table">
        <table>
          <thead v-html="headHtml" />
          <tbody>
            <tr v-if="!page.items.length"><td class="library-none" colspan="9">没有符合筛选条件的资源。</td></tr>
            <tr v-for="(item, index) in page.items" :key="item.id">
              <td><span class="library-index">{{ (page.page - 1) * 8 + index + 1 }}</span></td>
              <td>
                <strong class="library-name" :class="{ 'is-long': item.filename.length > 18 }" :title="item.filename.length > 18 ? item.filename : undefined">
                  <span>{{ item.filename }}</span>
                </strong>
              </td>
              <td>{{ item.categoryName || "—" }}</td>
              <td><span class="chip" :class="tone(item)">{{ progressLabel(item) }}</span></td>
              <td>
                <template v-if="item.courses.length">
                  <a v-for="(course, courseIndex) in item.courses" :key="course.id" class="linkbtn" :href="courseHref(course)">{{ courseIndex ? " · " : "" }}{{ course.title }}</a>
                </template>
                <template v-else>—</template>
              </td>
              <td>{{ item.ownerName || "—" }}</td>
              <td class="library-time">{{ timeLabel(item.created) }}</td>
              <td>{{ sizeLabel(item) }}</td>
              <td class="library-actions">
                <button type="button" class="btn" data-act="library-preview" :data-id="item.id">预览</button>
                <button v-if="showRetry(item)" type="button" class="btn" data-act="queue-resource" :data-id="item.id">重试</button>
                <button type="button" class="btn row-action-trigger" :popovertarget="`lib-${item.id}`" :aria-label="`${item.filename}的更多操作`">更多<span v-html="icon('down')" /></button>
                <div :id="`lib-${item.id}`" class="dropdown-popup row-action-menu" popover="auto">
                  <button type="button" class="btn" data-act="library-download" :data-id="item.id">下载</button>
                  <button v-if="item.canRename" type="button" class="btn" data-act="library-rename" :data-id="item.id">改名</button>
                  <button type="button" class="btn" data-act="library-categorize" :data-id="item.id">分类</button>
                  <button v-if="canConvert(item)" type="button" class="btn" data-act="queue-resource" :data-id="item.id">{{ convertLabel(item) }}</button>
                  <button v-if="item.deletable" type="button" class="btn" data-act="delete-resource" :data-id="item.id" :data-name="item.filename" data-danger>删除</button>
                </div>
              </td>
            </tr>
          </tbody>
        </table>
      </div>
      <p v-if="page.total && page.total <= 8" class="list-page-summary">共 {{ page.total }} 个</p>
      <Pagination :page="page.page" :page-size="8" :total="page.total" unit="个" label="资源分页" @update:page="turn('library', $event)" />
    </template>
  </section>
</template>
