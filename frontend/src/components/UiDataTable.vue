<script setup lang="ts">
defineProps<{
  headers: string[]
  rows: { key: string | number; cells: (string | number)[] }[]
}>()
</script>

<template>
  <div class="tablewrap">
    <table class="mobile-table mobile-records" role="table">
      <thead><tr><th v-for="header in headers" :key="header" scope="col">{{ header }}</th></tr></thead>
      <tbody>
        <tr v-for="row in rows" :key="row.key" role="row">
          <td v-for="(cell, index) in row.cells" :key="index" role="cell">
            <span v-if="index > 0" class="mobile-cell-label" aria-hidden="true">{{ headers[index] }}</span>
            <div class="mobile-cell-content"><slot name="cell" :value="cell" :column="index">{{ cell }}</slot></div>
          </td>
        </tr>
      </tbody>
    </table>
  </div>
</template>
