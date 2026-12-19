<script setup lang="ts">
const props = defineProps<{ name: string }>()
const paths: Record<string, string> = {
  video: 'M3 5h18v14H3z M10 9l5 3-5 3z',
  search: 'M20 20l-5-5 M17 10a7 7 0 1 1-14 0 7 7 0 0 1 14 0z',
  plus: 'M12 5v14 M5 12h14',
  down: 'm5 9 7 7 7-7',
  edit: 'M4 20h16 M5 15l-1 4 4-1L20 6l-3-3z M14 6l3 3',
  trash: 'M4 6h16 M7 6l1 15h8l1-15 M9 6V3h6v3',
  ban: 'M12 3a9 9 0 1 0 0 18 9 9 0 0 0 0-18z M6.2 6.2l11.6 11.6',
  home: 'M3 10 12 3l9 7v10a1 1 0 0 1-1 1h-5v-7H9v7H4a1 1 0 0 1-1-1z',
  grid: 'M3 3h7v7H3z M14 3h7v7h-7z M3 14h7v7H3z M14 14h7v7h-7z',
  book: 'M12 6c-3-2-6-2.5-10-2v15c4-.5 7 0 10 2 3-2 6-2.5 10-2V4c-4-.5-7 0-10 2zm0 0v15',
  task: 'M8 5H5v16h14V5h-3 M9 3h6v4H9z M8 13l3 3 5-6',
  layers: 'm2 8 10-5 10 5-10 5z M3 12l9 5 9-5 M3 16l9 5 9-5',
  ppt: 'M3 3h18v14H3z M12 17v4m-4 1 4-3 4 3 M7 12l3-3 3 2 4-4',
  assign: 'M4 3h12v5 M4 3v18h14v-4 M7 8h5 M7 12h3 M14 12h8m-3-3 3 3-3 3',
  chart: 'M3 3v18h18 M7 17v-6 M12 17V7 M17 17v-9',
  folder: 'M3 5h7l2 3h9v12H3z',
  notice: 'M4 9h5l10-5v15L9 14H4z M6 14l1 6h3l-1-6',
  people: 'M16 21v-2a5 5 0 0 0-5-5H8a5 5 0 0 0-5 5v2 M13 7a4 4 0 1 1-8 0 4 4 0 0 1 8 0z M17 4a4 4 0 0 1 0 7m1 4a5 5 0 0 1 3 5',
  user: 'M12 12a4 4 0 1 0 0-8 4 4 0 0 0 0 8z M3 21c1-9 17-9 18 0',
  shield: 'M12 2l8 4v6c0 5-4 8-8 10-4-2-8-5-8-10V6z M8 12l3 3 5-6',
  settings: 'M12 8a4 4 0 1 0 0 8 4 4 0 0 0 0-8z M12 2v3m0 14v3M2 12h3m14 0h3M5 5l2 2m10 10 2 2M5 19l2-2M17 7l2-2',
  clock: 'M21 12a9 9 0 1 1-18 0 9 9 0 0 1 18 0z M12 6v6l4 2',
  menu: 'M3 6h18M3 12h18M3 18h18',
  sidebar: 'M3 4h18v16H3z M9 4v16',
  x: 'm5 5 14 14M19 5 5 19',
  bell: 'M18 8a6 6 0 0 0-12 0c0 7-3 8-3 9h18c0-1-3-2-3-9z M10 20a2 2 0 0 0 4 0',
  logout: 'M9 21H5a2 2 0 0 1-2-2V5a2 2 0 0 1 2-2h4 M16 17l5-5-5-5 M21 12H9',
  left: 'm15 5-7 7 7 7',
  chevr: 'm9 5 7 7-7 7',
  check: 'm4 12 5 5L20 6',
  play: 'm8 4 12 8-12 8z',
  pause: 'M9 5v14m6-14v14',
  volume: 'M11 5 6 9H3v6h3l5 4z M15 9a4 4 0 0 1 0 6m3-9a8 8 0 0 1 0 12',
  mute: 'M11 5 6 9H3v6h3l5 4z M15 9l6 6m0-6-6 6',
  expand: 'M3 9V3h6m6 0h6v6 M21 15v6h-6 M9 21H3v-6',
  save: 'M4 3h14l3 3v15H3V3z M7 3v6h9V3 M7 20v-7h10v7',
  download: 'M12 3v12m-5-5 5 5 5-5 M4 16v5h16v-5',
  back: 'm10 5-7 7 7 7 M3 12h18',
  filter: 'M4 6h16M7 12h10m-7 6h4',
  cal: 'M4 5h16v16H4z M4 10h16 M8 3v4m8-4v4 M8 14h2m4 0h2',
  copy: 'M8 8h12v13H8z M16 8V3H4v13h4',
  spark: 'm12 2 2.6 7.4L22 12l-7.4 2.6L12 22l-2.6-7.4L2 12l7.4-2.6z',
}
</script>

<template>
  <svg class="icon" viewBox="0 0 24 24" aria-hidden="true">
    <path :d="paths[props.name] || paths.book" />
  </svg>
</template>
