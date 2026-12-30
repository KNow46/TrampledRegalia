<script setup lang="ts">
import { ref } from 'vue'
import { RouterLink } from 'vue-router'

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
    successMessage.value = response.detail
  } catch (error) {
    errorMessage.value =
      error instanceof Error
        ? error.message
        : 'Could not send the password reset link.'
  } finally {
    isSubmitting.value = false
  }
}
</script>

<template>
  <main class="auth-page">
    <section class="card auth-card">
      <p class="eyebrow">Password reset</p>
      <h1>Forgot your password?</h1>
      <p class="muted">
        Enter your account email and we will send you a link to set a new
        password.
      </p>

      <form class="form" @submit.prevent="submitForgotPassword">
        <label>
          E-mail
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
          {{ isSubmitting ? 'Sending...' : 'Send reset link' }}
        </button>
      </form>

      <p class="auth-links">
        <RouterLink to="/login">Back to login</RouterLink>
      </p>
    </section>
  </main>
</template>
