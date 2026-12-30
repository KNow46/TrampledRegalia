<script setup lang="ts">
import { ref } from 'vue'
import { RouterLink } from 'vue-router'

import { t, translateServerMessage } from '@/i18n'
import { useAuthStore } from '@/stores/auth'

const authStore = useAuthStore()
const email = ref('')
const isSubmitting = ref(false)
const errorMessage = ref('')
const successMessage = ref('')

async function submitForgotPassword() {
  isSubmitting.value = true
  errorMessage.value = ''
  successMessage.value = ''

  try {
    const response = await authStore.requestPasswordReset(email.value)
    successMessage.value = translateServerMessage(response.detail)
  } catch (error) {
    errorMessage.value =
      error instanceof Error ? error.message : t('forgot.failed')
  } finally {
    isSubmitting.value = false
  }
}
</script>

<template>
  <main class="auth-page">
    <section class="card auth-card">
      <p class="eyebrow">{{ $t('forgot.eyebrow') }}</p>
      <h1>{{ $t('forgot.title') }}</h1>
      <p class="muted">
        {{ $t('forgot.intro') }}
      </p>

      <form class="form" @submit.prevent="submitForgotPassword">
        <label>
          {{ $t('common.email') }}
          <input
            v-model.trim="email"
            type="email"
            autocomplete="email"
            required
          />
        </label>

        <p v-if="errorMessage" class="alert error">{{ errorMessage }}</p>
        <p v-if="successMessage" class="alert success">{{ successMessage }}</p>

        <button class="button" type="submit" :disabled="isSubmitting">
          {{ isSubmitting ? $t('common.sending') : $t('forgot.submit') }}
        </button>
      </form>

      <p class="auth-links">
        <RouterLink to="/login">{{ $t('common.backToLogin') }}</RouterLink>
      </p>
    </section>
  </main>
</template>
