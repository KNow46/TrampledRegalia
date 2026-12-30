<script setup lang="ts">
import { computed } from 'vue'
import { useRouter } from 'vue-router'

import { t } from '@/i18n'
import { useAuthStore } from '@/stores/auth'

const authStore = useAuthStore()
const router = useRouter()

const verificationStatus = computed(() =>
  authStore.user?.is_verified
    ? t('dashboard.verified')
    : t('dashboard.notVerified'),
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
        <h1>
          {{ $t('dashboard.greeting', { name: authStore.user.username }) }}
        </h1>
        <p>{{ $t('dashboard.loggedIn') }}</p>
      </div>

      <dl class="account-list">
        <div>
          <dt>{{ $t('common.email') }}</dt>
          <dd>{{ authStore.user.email }}</dd>
        </div>
        <div>
          <dt>{{ $t('dashboard.account') }}</dt>
          <dd>{{ verificationStatus }}</dd>
        </div>
      </dl>

      <button class="button" type="button" @click="logout">
        {{ $t('nav.logout') }}
      </button>
    </section>
  </main>
</template>
