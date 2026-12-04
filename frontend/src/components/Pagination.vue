<script setup>
import { computed } from "vue";

const props = defineProps({
  page: { type: Number, default: 1 },
  pageSize: { type: Number, default: 12 },
  total: { type: Number, default: 0 },
  unit: { type: String, default: "条" },
  label: { type: String, default: "列表分页" },
});
defineEmits(["update:page"]);

const pages = computed(() => Math.ceil(props.total / props.pageSize));
const start = computed(() => (props.total ? (props.page - 1) * props.pageSize + 1 : 0));
const end = computed(() => Math.min(props.page * props.pageSize, props.total));
</script>

<template>
  <nav v-if="pages > 1" class="list-pagination" :aria-label="label">
    <span class="list-page-summary" aria-live="polite">{{ start }}–{{ end }} / 共 {{ total }} {{ unit }}</span>
    <el-pagination
      :current-page="page"
      :page-size="pageSize"
      :total="total"
      layout="prev, pager, next"
      :background="false"
      @current-change="$emit('update:page', $event)"
    />
  </nav>
</template>
