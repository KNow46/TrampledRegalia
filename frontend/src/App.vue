<script setup lang="ts">
import { RouterLink, RouterView, useRouter } from 'vue-router'

import LanguagePicker from '@/components/LanguagePicker.vue'
import { useAuthStore } from '@/stores/auth'

const authStore = useAuthStore()
const router = useRouter()

async function logout() {
  authStore.logout()
  await router.push('/welcome')
}
</script>

<template>
  <div class="app-shell">
    <header class="topbar">
      <RouterLink class="brand" to="/">Trampled Regalia</RouterLink>

      <div class="topbar-end">
        <nav class="nav" :aria-label="$t('nav.label')">
          <template v-if="authStore.isAuthenticated">
            <RouterLink to="/dashboard">{{ $t('nav.dashboard') }}</RouterLink>
            <button type="button" @click="logout">
              {{ $t('nav.logout') }}
            </button>
          </template>
          <template v-else>
            <RouterLink to="/login">{{ $t('nav.login') }}</RouterLink>
            <RouterLink to="/register">{{ $t('nav.register') }}</RouterLink>
          </template>
        </nav>
        <LanguagePicker />
      </div>
    </header>

    <RouterView />
  </div>
</template>
