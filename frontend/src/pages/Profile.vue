<script setup>
import { computed } from "vue";
import { ui } from "../bridge.js";
import Button from "../components/Button.vue";
import PageHeader from "../components/PageHeader.vue";
import UploadField from "../components/UploadField.vue";
import { icon } from "../icons.js";

const model = computed(() => {
  ui.tick;
  const z = window.zhixu;
  const profile = z.connected?.user.profile || z.state.personalProfile || { revision: 0, phone: "", employeeNo: "" };
  return {
    profile,
    name: z.displayName,
    avatar: z.accountAvatar(),
    connected: Boolean(z.connected),
    identity: [
      ["登录账号", z.connected?.user.id || "演示账号"],
      ["所属部门", z.myDept],
      ["账号角色", z.roleLabel()],
    ],
  };
});
</script>

<template>
  <PageHeader title="个人设置" />
  <div class="profile-layout">
    <section class="panel profile-identity">
      <span class="avatar profile-large" v-html="model.avatar" />
      <h2>{{ model.name }}</h2>
      <dl>
        <div v-for="[label, value] in model.identity" :key="label"><dt>{{ label }}</dt><dd>{{ value }}</dd></div>
      </dl>
      <Button v-if="model.connected" data-act="logout"><span v-html="icon('user')" />退出登录</Button>
    </section>
    <form id="profile-form" class="panel pad profile-form">
      <h2>个人资料</h2>
      <div class="profile-photo">
        <span id="photo-preview" class="avatar profile-large" v-html="model.avatar" />
        <div>
          <div class="actions">
            <button id="pick-photo" type="button" class="btn">更换头像</button>
            <button id="remove-photo" type="button" class="linkbtn" :hidden="!(model.profile.hasAvatar || model.profile.preview)">恢复默认</button>
          </div>
          <small>JPG、PNG 或 WebP，最多 5 MB</small>
        </div>
        <UploadField bare id="photo-file" accept="image/jpeg,image/png,image/webp" />
      </div>
      <div class="formgrid">
        <label class="field">手机号<input type="tel" name="phone" autocomplete="tel" inputmode="numeric" maxlength="11" placeholder="请输入 11 位手机号" :value="model.profile.phone"></label>
        <label class="field">工号<input name="employeeNo" maxlength="32" placeholder="请输入工号" :value="model.profile.employeeNo"></label>
      </div>
      <div class="profile-save"><span role="status"></span><button class="btn primary" type="submit" disabled>保存修改</button></div>
    </form>
  </div>
</template>
