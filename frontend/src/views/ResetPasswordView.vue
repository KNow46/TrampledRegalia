<script setup lang="ts">
import { computed, reactive, ref } from 'vue'
import { RouterLink } from 'vue-router'
import { useRoute } from 'vue-router'

import { useAuthStore } from '@/stores/auth'

const authStore = useAuthStore()
const route = useRoute()

const token = computed(() =>
  typeof route.query.token === 'string' ? route.query.token : '',
)
const form = reactive({
  password: '',
  repeatedPassword: '',
})
const isSubmitting = ref(false)
const errorMessage = ref('')
const successMessage = ref('')

async function submitResetPassword() {
  errorMessage.value = ''
  successMessage.value = ''

  if (!token.value) {
    errorMessage.value = 'The password reset token is missing from the URL.'
    return
  }

  if (form.password !== form.repeatedPassword) {
    errorMessage.value = 'The passwords do not match.'
    return
  }

  isSubmitting.value = true

  try {
    const response = await authStore.resetPassword(token.value, form.password)
    successMessage.value = response.detail
    form.password = ''
    form.repeatedPassword = ''
  } catch (error) {
    errorMessage.value =
      error instanceof Error ? error.message : 'Could not set the new password.'
  } finally {
    isSubmitting.value = false
  }
}
</script>

<template>
  <main class="auth-page">
    <section class="card auth-card">
      <p class="eyebrow">New password</p>
      <h1>Set a new password</h1>
      <p class="muted">Your password must be at least 8 characters long.</p>

      <form class="form" @submit.prevent="submitResetPassword">
        <label>
          New password
          <input
            v-model="form.password"
            type="password"
            autocomplete="new-password"
            minlength="8"
            maxlength="128"
            required
          />
        </label>

        <label>
          Repeat password
          <input
            v-model="form.repeatedPassword"
            type="password"
            autocomplete="new-password"
            minlength="8"
            maxlength="128"
            required
          />
        </label>

        <p v-if="errorMessage" class="alert error">{{ errorMessage }}</p>
        <p v-if="successMessage" class="alert success">{{ successMessage }}</p>

        <button class="button" type="submit" :disabled="isSubmitting">
          {{ isSubmitting ? 'Saving...' : 'Save new password' }}
        </button>
      </form>

      <p class="auth-links">
        <RouterLink to="/login">Back to login</RouterLink>
      </p>
    </section>
  </main>
</template>
