<script setup lang="ts">
import { ref } from 'vue'
import { RouterLink, RouterView, useRoute, useRouter } from 'vue-router'

import LanguagePicker from '@/components/LanguagePicker.vue'
import { canInstall, install, needsManualInstall } from '@/services/install'
import { useAuthStore } from '@/stores/auth'

const authStore = useAuthStore()
const router = useRouter()
const route = useRoute()
const showInstallHelp = ref(false)

function onInstall() {
  if (needsManualInstall) showInstallHelp.value = !showInstallHelp.value
  else void install()
}

async function logout() {
  authStore.logout()
  await router.push('/welcome')
}
</script>

<template>
  <div class="app-shell">
    <header v-if="!route.meta.fullscreen" class="topbar">
      <RouterLink class="brand" to="/">
        <img src="/images/ui/logo.webp" alt="Trampled Regalia" />
      </RouterLink>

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
          <button
            v-if="canInstall"
            type="button"
            :aria-expanded="needsManualInstall ? showInstallHelp : undefined"
            @click="onInstall"
          >
            {{ $t('nav.install') }}
          </button>
        </nav>
        <LanguagePicker />
      </div>
    </header>

    <p v-if="showInstallHelp" class="alert info">
      {{ $t('nav.installHelp') }}
    </p>

    <RouterView />
  </div>
</template>
