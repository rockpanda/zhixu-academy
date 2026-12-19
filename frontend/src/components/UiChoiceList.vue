<script setup lang="ts">
import { computed, ref } from 'vue'
import UiSearch from './UiSearch.vue'

export interface ChoiceListItem {
  id: string
  label: string
  detail?: string
  keywords?: string
}

const props = withDefaults(
  defineProps<{
    legend: string
    items: ChoiceListItem[]
    modelValue: string[]
    searchable?: boolean
    ordered?: boolean
    placeholder?: string
    emptyText?: string
    noMatchText?: string
  }>(),
  {
    searchable: false,
    ordered: false,
    placeholder: '',
    emptyText: '暂无可选项',
    noMatchText: '没有匹配项',
  },
)

const emit = defineEmits<{
  'update:modelValue': [value: string[]]
}>()

const query = ref('')

const filtered = computed(() => {
  const words = query.value.trim().toLowerCase().split(/\s+/).filter(Boolean)
  if (!words.length) return props.items
  return props.items.filter(item => {
    const haystack = [item.label, item.detail, item.keywords].filter(Boolean).join(' ').toLowerCase()
    return words.every(word => haystack.includes(word))
  })
})

const selectedSet = computed(() => new Set(props.modelValue))

const orderById = computed(() => {
  const map = new Map<string, number>()
  if (props.ordered) {
    props.modelValue.forEach((id, index) => map.set(id, index + 1))
  }
  return map
})

function toggle(id: string, checked: boolean) {
  if (checked) {
    if (!props.modelValue.includes(id)) emit('update:modelValue', [...props.modelValue, id])
  } else {
    emit('update:modelValue', props.modelValue.filter(value => value !== id))
  }
}
</script>

<template>
  <fieldset class="batch-choices">
    <div class="batch-choices-head">
      <legend>{{ legend }}</legend>
      <span class="batch-choices-count" :class="{ 'is-selected': modelValue.length > 0 }">
        {{ modelValue.length ? `已选 ${modelValue.length}` : `${items.length} 项` }}
      </span>
    </div>
    <div class="batch-choices-card">
      <UiSearch
        v-if="searchable && items.length"
        v-model="query"
        class="batch-search"
        :label="placeholder || `搜索${legend}`"
        :placeholder="placeholder || `搜索${legend}`"
        @keydown.enter.prevent
      />
      <div v-if="filtered.length" class="batch-choices-list">
        <label
          v-for="item in filtered"
          :key="item.id"
          class="batch-choice"
          :class="{ 'is-checked': selectedSet.has(item.id) }"
        >
          <input
            type="checkbox"
            :checked="selectedSet.has(item.id)"
            @change="toggle(item.id, ($event.target as HTMLInputElement).checked)"
          />
          <span class="batch-choice-copy">
            <strong>{{ item.label }}</strong>
            <small v-if="item.detail">{{ item.detail }}</small>
          </span>
          <span v-if="ordered && orderById.has(item.id)" class="batch-choice-order">
            {{ orderById.get(item.id) }}
          </span>
        </label>
      </div>
      <p v-else class="footnote batch-empty">{{ items.length ? noMatchText : emptyText }}</p>
    </div>
  </fieldset>
</template>
