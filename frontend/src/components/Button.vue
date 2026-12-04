<script setup>
defineProps({
  variant: { type: String, default: "secondary" },
  size: { type: String, default: "default" },
  href: { type: String, default: "" },
  type: { type: String, default: "button" },
  danger: { type: Boolean, default: false },
});

function elType(variant, danger) {
  if (danger) return "danger";
  if (variant === "primary") return "primary";
  return "default";
}
</script>

<template>
  <el-button
    v-if="href"
    tag="a"
    :href="href"
    :type="elType(variant, danger)"
    :link="variant === 'text'"
    class="zx-button"
    :class="[variant, size, { danger }]"
  >
    <slot />
  </el-button>
  <el-button
    v-else
    :native-type="type"
    :type="elType(variant, danger)"
    :link="variant === 'text'"
    class="zx-button"
    :class="[variant, size, { danger }]"
  >
    <slot />
  </el-button>
</template>
