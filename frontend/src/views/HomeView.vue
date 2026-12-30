<script setup lang="ts">
import { computed } from 'vue'
import { useRouter } from 'vue-router'

import { useAuthStore } from '@/stores/auth'

const authStore = useAuthStore()
const router = useRouter()

const verificationStatus = computed(() =>
  authStore.user?.is_verified ? 'Verified' : 'Not verified',
)

async function logout() {
  authStore.logout()
  await router.push('/welcome')
}
</script>

<template>
  <main class="page page-center">
    <section v-if="authStore.user" class="panel dashboard-panel">
      <div>
        <h1>Hello, {{ authStore.user.username }}</h1>
        <p>You are logged in.</p>
      </div>

      <dl class="account-list">
        <div>
          <dt>Email</dt>
          <dd>{{ authStore.user.email }}</dd>
        </div>
        <div>
          <dt>Account</dt>
          <dd>{{ verificationStatus }}</dd>
        </div>
      </dl>

      <button class="button" type="button" @click="logout">Log out</button>
    </section>
  </main>
</template>
