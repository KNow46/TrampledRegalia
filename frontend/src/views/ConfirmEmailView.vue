<script setup lang="ts">
import { computed, onMounted, ref } from 'vue'
import { RouterLink, useRoute } from 'vue-router'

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
    errorMessage.value = 'The confirmation token is missing from the URL.'
    return
  }

  isSubmitting.value = true
  errorMessage.value = ''
  successMessage.value = ''

  try {
    const response = await authStore.confirmEmail(token.value)
    successMessage.value = response.detail
  } catch (error) {
    errorMessage.value =
      error instanceof Error
        ? error.message
        : 'Could not confirm the email address.'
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
      <p class="eyebrow">Email confirmation</p>
      <h1>Account activation</h1>
      <p class="muted">
        We are verifying the activation link sent to your email address.
      </p>

      <p v-if="isSubmitting" class="alert info">
        Confirming your email address...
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
          Try again
        </button>
        <RouterLink class="button" to="/login">Go to login</RouterLink>
      </div>
    </section>
  </main>
</template>
