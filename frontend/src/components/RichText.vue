<script setup>
defineProps({
  id: { type: String, default: "" },
  label: { type: String, default: "" },
  modelValue: { type: String, default: "" },
  maxlength: { type: Number, default: 600 },
  placeholder: { type: String, default: "" },
  required: { type: Boolean, default: false },
});
defineEmits(["update:modelValue"]);
</script>

<template>
  <label class="field">{{ label }}
    <textarea
      :id="id"
      :value="modelValue"
      :maxlength="maxlength"
      :placeholder="placeholder"
      :required="required"
      @input="$emit('update:modelValue', $event.target.value)"
    />
  </label>
</template>
