<script setup lang="ts">
import { computed, onBeforeUnmount, onMounted, ref } from 'vue'

import { type Locale, locale, LOCALES } from '@/i18n'
import { useAuthStore } from '@/stores/auth'

const authStore = useAuthStore()

const root = ref<HTMLElement | null>(null)
const toggle = ref<HTMLButtonElement | null>(null)
const isOpen = ref(false)
const current = computed(() =>
  LOCALES.find(({ code }) => code === locale.value)!,
)

function choose(code: Locale) {
  close()
  void authStore.changeLanguage(code)
}

function close() {
  isOpen.value = false
  toggle.value?.focus()
}

function onOutside(event: Event) {
  if (!root.value?.contains(event.target as Node)) isOpen.value = false
}

onMounted(() => document.addEventListener('pointerdown', onOutside))
onBeforeUnmount(() => document.removeEventListener('pointerdown', onOutside))
</script>

<template>
  <div ref="root" class="language-picker" @keydown.esc="close">
    <button
      ref="toggle"
      class="language-toggle"
      type="button"
      :aria-label="`${$t('common.language')}: ${current.name}`"
      :aria-expanded="isOpen"
      @click="isOpen = !isOpen"
    >
      <img class="flag" :src="current.flag" alt="" />
      <svg class="chevron" viewBox="0 0 24 24" aria-hidden="true">
        <path d="m6 9 6 6 6-6" />
      </svg>
    </button>

    <ul v-if="isOpen" class="language-menu">
      <li v-for="item in LOCALES" :key="item.code">
        <button
          type="button"
          :lang="item.code"
          :aria-current="item.code === locale"
          @click="choose(item.code)"
        >
          <img class="flag" :src="item.flag" alt="" />
          {{ item.name }}
        </button>
      </li>
    </ul>
  </div>
</template>
