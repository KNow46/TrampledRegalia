<script setup lang="ts">
import { RouterLink, RouterView, useRouter } from 'vue-router'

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

      <nav class="nav" aria-label="Main navigation">
        <template v-if="authStore.isAuthenticated">
          <RouterLink to="/dashboard">Dashboard</RouterLink>
          <button type="button" @click="logout">Log out</button>
        </template>
        <template v-else>
          <RouterLink to="/login">Log in</RouterLink>
          <RouterLink to="/register">Register</RouterLink>
        </template>
      </nav>
    </header>

    <RouterView />
  </div>
</template>
