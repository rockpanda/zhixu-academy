<script setup>
defineProps({
  columns: { type: Array, required: true },
  rows: { type: Array, default: () => [] },
  rowKey: { type: String, default: "id" },
  empty: { type: String, default: "没有数据。" },
});
</script>

<template>
  <div class="tablewrap zx-table">
    <el-table :data="rows" :row-key="rowKey" empty-text=" ">
      <el-table-column
        v-for="column in columns"
        :key="column.key"
        :prop="column.key"
        :label="column.label"
        :min-width="column.minWidth"
        :width="column.width"
      >
        <template #header>
          <slot :name="`header-${column.key}`">{{ column.label }}</slot>
        </template>
        <template #default="{ row }">
          <slot :name="column.key" :row="row">{{ row[column.key] }}</slot>
        </template>
      </el-table-column>
      <template #empty>
        <p class="empty-inline">{{ empty }}</p>
      </template>
    </el-table>
  </div>
</template>
