<script setup>
import { computed } from "vue";

const props = defineProps({
  from: { type: String, default: "" },
  to: { type: String, default: "" },
});
const emit = defineEmits(["change"]);

const range = computed({
  get() {
    return props.from && props.to ? [props.from, props.to] : [];
  },
  set(value) {
    if (!value || value.length < 2) emit("change", { from: "", to: "" });
    else emit("change", { from: value[0], to: value[1] });
  },
});

function shift(days) {
  const date = new Date();
  date.setDate(date.getDate() + days);
  const month = String(date.getMonth() + 1).padStart(2, "0");
  const day = String(date.getDate()).padStart(2, "0");
  return `${date.getFullYear()}-${month}-${day}`;
}

const shortcuts = [
  { text: "今天", value: () => [shift(0), shift(0)] },
  { text: "近 7 天", value: () => [shift(-6), shift(0)] },
  { text: "近 30 天", value: () => [shift(-29), shift(0)] },
  {
    text: "本月",
    value: () => {
      const now = new Date();
      const start = new Date(now.getFullYear(), now.getMonth(), 1);
      const end = new Date(now.getFullYear(), now.getMonth() + 1, 0);
      const iso = (date) => `${date.getFullYear()}-${String(date.getMonth() + 1).padStart(2, "0")}-${String(date.getDate()).padStart(2, "0")}`;
      return [iso(start), iso(end)];
    },
  },
];
</script>

<template>
  <el-date-picker
    v-model="range"
    class="zx-range"
    type="daterange"
    value-format="YYYY-MM-DD"
    range-separator="至"
    start-placeholder="选择日期范围"
    end-placeholder="结束日期"
    unlink-panels
    :shortcuts="shortcuts"
    aria-label="选择日期范围"
  />
</template>
