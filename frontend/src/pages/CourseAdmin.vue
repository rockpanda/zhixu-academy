<script setup>
import { computed } from "vue";
import { ui } from "../bridge.js";
import Button from "../components/Button.vue";
import CourseEditorForm from "../components/CourseEditorForm.vue";
import PageHeader from "../components/PageHeader.vue";
import PathStepper from "../components/PathStepper.vue";
import { icon } from "../icons.js";

const model = computed(() => {
  ui.tick;
  if (!ui.id) return { mode: "list", html: window.editorView() };
  if (ui.ch === "detail") return { mode: "detail", html: window.adminCourseDetails(ui.id) };
  window.editorView(ui.id, ui.ch, ui.fragment);
  const draft = window.zhixu.editDraft;
  const existing = ui.id === "new" ? null : window.zhixu.course(ui.id);
  return {
    mode: "edit",
    draft,
    step: window.zhixu.editorStep || 0,
    steps: window.zhixu.editorSteps,
    existing,
    interactive: Boolean(existing),
    canPublish: window.zhixu.canPublish(),
  };
});

const publishLabel = computed(() => {
  if (!model.value.existing) return "发布课程";
  if (!model.value.canPublish) return "提交审核";
  return model.value.existing.status === "待审核" ? "审核并发布" : "发布课程";
});
</script>

<template>
  <div v-if="model.mode !== 'edit'" v-html="model.html" />
  <template v-else-if="model.draft">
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
</template>
