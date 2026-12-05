<script setup>
import { onUpdated, ref } from "vue";
import { ui } from "../bridge.js";
import Button from "../components/Button.vue";
import PageHeader from "../components/PageHeader.vue";
import { icon } from "../icons.js";

const saved = window.zhixu.state.dingtalkDeptMap || [];
const rows = ref(saved.map((item) => ({ ding_dept_id: item.ding_dept_id, dept_name: item.dept_name })));
const depts = window.zhixu.depts;
const saving = ref(false);

function add() {
  rows.value.push({ ding_dept_id: "", dept_name: depts[0] || "" });
}
function remove(index) {
  rows.value.splice(index, 1);
}
onUpdated(() => {
  const root = document.getElementById("vue-page");
  if (root) window.mountDropdowns?.(root);
});
async function save() {
  const items = rows.value
    .map((row) => ({ ding_dept_id: row.ding_dept_id.trim(), dept_name: row.dept_name }))
    .filter((row) => row.ding_dept_id && row.dept_name);
  saving.value = true;
  try {
    await window.zhixu.post("dingtalk-dept-map", { items });
    window.zhixu.toast("钉钉部门映射已保存");
    ui.tick += 1;
  } catch (error) {
    window.zhixu.toast(error.message);
  } finally {
    saving.value = false;
  }
}
</script>

<template>
  <PageHeader title="钉钉设置" description="把钉钉里的部门对应到本平台的部门。没有对应关系的部门不能登录。" />
  <section class="panel pad">
    <div class="sec-title"><h2>部门映射</h2></div>
    <p class="footnote">部门名称来自部门管理。保存后立即用于钉钉登录。</p>
    <p v-if="!rows.length" class="footnote">暂无映射。</p>
    <div v-for="(row, index) in rows" :key="index" class="formgrid dingtalk-map-row">
      <label class="field">钉钉部门 ID<input v-model="row.ding_dept_id" maxlength="64"></label>
      <label class="field">映射到部门
        <select v-model="row.dept_name">
          <option v-for="dept in depts" :key="dept">{{ dept }}</option>
        </select>
      </label>
      <Button variant="text" @click="remove(index)">移除</Button>
    </div>
    <div class="actions">
      <Button @click="add"><span v-html="icon('plus')" />添加映射</Button>
      <Button variant="primary" :disabled="saving" @click="save"><span v-html="icon('save')" />保存映射</Button>
    </div>
  </section>
</template>
