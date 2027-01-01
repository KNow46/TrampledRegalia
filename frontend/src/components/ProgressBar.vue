<script setup lang="ts">
/** Progress from 0 to 1. */
defineProps<{ value: number }>()
</script>

<template>
  <span
    class="progress"
    role="progressbar"
    aria-valuemin="0"
    aria-valuemax="100"
    :aria-valuenow="Math.floor(value * 100)"
  >
    <span class="fill" :style="{ width: `${value * 100}%` }"></span>
  </span>
</template>

<style scoped>
.progress {
  display: block;
  width: 100%;
  height: 8px;
  overflow: hidden;
  border: 1px solid #d4a94f;
  border-radius: 999px;
  background: rgb(20 14 8 / 80%);
}

.fill {
  display: block;
  height: 100%;
  background: linear-gradient(180deg, #ffe08a, #c8871f);
  transition: width 0.5s linear;
}
</style>
