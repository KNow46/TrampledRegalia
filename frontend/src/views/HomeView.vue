<script setup lang="ts">
import { computed, onMounted, ref } from 'vue'
import { RouterLink, useRouter } from 'vue-router'

import { t } from '@/i18n'
import { fetchWorlds, type WorldSummary } from '@/services/worlds'
import { useAuthStore } from '@/stores/auth'

const authStore = useAuthStore()
const router = useRouter()

const verificationStatus = computed(() =>
  authStore.user?.is_verified
    ? t('dashboard.verified')
    : t('dashboard.notVerified'),
)

const worlds = ref<WorldSummary[] | null>(null)
const worldsError = ref('')

onMounted(async () => {
  try {
    worlds.value = await fetchWorlds(authStore.token)
  } catch (error) {
    worldsError.value = error instanceof Error ? error.message : String(error)
  }
})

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

      <div>
        <h2>{{ $t('dashboard.chooseWorld') }}</h2>
        <p v-if="worldsError" class="alert error">{{ worldsError }}</p>
        <p v-else-if="!worlds">{{ $t('dashboard.loadingWorlds') }}</p>
        <p v-else-if="!worlds.length">{{ $t('dashboard.noWorlds') }}</p>
        <ul v-else class="world-list">
          <li v-for="world in worlds" :key="world.id">
            <RouterLink
              class="button"
              :to="{ name: 'world-map', params: { worldId: world.id } }"
            >
              {{ $t('dashboard.world', { id: world.id }) }} ·
              {{ world.nickname }}
            </RouterLink>
          </li>
        </ul>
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

<style scoped>
.world-list {
  display: grid;
  gap: 8px;
  padding: 0;
  list-style: none;
}

.world-list a {
  display: block;
  text-align: center;
  text-decoration: none;
}
</style>
