<script setup>
defineProps({
  open: { type: Boolean, default: false },
  title: { type: String, default: "" },
});
defineEmits(["close"]);
</script>

<template>
  <el-dialog
    :model-value="open"
    :title="title"
    class="zx-dialog"
    append-to-body
    :close-on-click-modal="false"
    @close="$emit('close')"
  >
    <slot />
    <template v-if="$slots.footer" #footer>
      <slot name="footer" />
    </template>
  </el-dialog>
</template>
