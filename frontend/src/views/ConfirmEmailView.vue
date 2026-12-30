<script setup lang="ts">
import { computed, onMounted, ref } from 'vue'
import { RouterLink, useRoute } from 'vue-router'

import { t, translateServerMessage } from '@/i18n'
import { useAuthStore } from '@/stores/auth'

const authStore = useAuthStore()
const route = useRoute()

const token = computed(() =>
  typeof route.query.token === 'string' ? route.query.token : '',
)
const isSubmitting = ref(false)
const errorMessage = ref('')
const successMessage = ref('')

async function confirmEmail() {
  if (!token.value) {
    errorMessage.value = t('confirm.missingToken')
    return
  }

  isSubmitting.value = true
  errorMessage.value = ''
  successMessage.value = ''

  try {
    const response = await authStore.confirmEmail(token.value)
    successMessage.value = translateServerMessage(response.detail)
  } catch (error) {
    errorMessage.value =
      error instanceof Error ? error.message : t('confirm.failed')
  } finally {
    isSubmitting.value = false
  }
}

onMounted(() => {
  void confirmEmail()
})
</script>

<template>
  <main class="auth-page">
    <section class="card auth-card">
      <p class="eyebrow">{{ $t('confirm.eyebrow') }}</p>
      <h1>{{ $t('confirm.title') }}</h1>
      <p class="muted">
        {{ $t('confirm.intro') }}
      </p>

      <p v-if="isSubmitting" class="alert info">
        {{ $t('confirm.confirming') }}
      </p>
      <p v-if="errorMessage" class="alert error">{{ errorMessage }}</p>
      <p v-if="successMessage" class="alert success">{{ successMessage }}</p>

      <div class="actions">
        <button
          v-if="errorMessage"
          class="button secondary"
          type="button"
          @click="confirmEmail"
        >
          {{ $t('confirm.tryAgain') }}
        </button>
        <RouterLink class="button" to="/login">{{
          $t('confirm.goToLogin')
        }}</RouterLink>
      </div>
    </section>
  </main>
</template>
