<script setup lang="ts">
import { unitIcon } from '@/services/army'

defineProps<{
  label: string
  /** Unit type -> percent. */
  values: Record<string, number>
  /** Whether a positive percent is bad for the unit, as with damage taken. */
  moreIsBad?: boolean
}>()
</script>

<template>
  <div class="modifiers">
    <!-- A button, so that a tap or the keyboard opens the list too. -->
    <button type="button">{{ label }} ⓘ</button>
    <ul class="game-frame">
      <li v-for="(percent, unitType) in values" :key="unitType">
        <img :src="unitIcon(String(unitType))" alt="" />
        <span>{{ $t(`units.${unitType}`) }}</span>
        <strong :class="percent > 0 !== moreIsBad ? 'good' : 'bad'">
          {{ percent > 0 ? '+' : '−' }}{{ Math.abs(percent) }}%
        </strong>
      </li>
      <li v-if="!Object.keys(values).length">{{ $t('recruit.none') }}</li>
    </ul>
  </div>
</template>

<style scoped>
.modifiers {
  position: relative;
}

button {
  padding: 4px 10px;
  border: 1px solid #d4a94f;
  border-radius: 999px;
  background: rgb(20 14 8 / 60%);
  color: var(--color-text);
  font: inherit;
  font-size: 0.85rem;
}

ul {
  position: absolute;
  z-index: 2;
  bottom: calc(100% + 4px);
  left: 50%;
  translate: -50% 0;
  display: none;
  margin: 0;
  padding: 8px 12px;
  border-radius: 10px;
  list-style: none;
  white-space: nowrap;
  text-align: left;
}

.modifiers:hover ul,
.modifiers:focus-within ul {
  display: block;
}

li {
  display: flex;
  align-items: center;
  gap: 8px;
}

li img {
  width: 24px;
  height: 24px;
  object-fit: contain;
}

li strong {
  margin-left: auto;
}

.good {
  color: #9fdc7f;
}

.bad {
  color: #ff8a70;
}
</style>
