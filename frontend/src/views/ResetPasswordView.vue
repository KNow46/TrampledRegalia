<script setup lang="ts">
import { computed, reactive, ref } from 'vue'
import { RouterLink } from 'vue-router'
import { useRoute } from 'vue-router'

import { t, translateServerMessage } from '@/i18n'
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
    errorMessage.value = t('reset.missingToken')
    return
  }

  if (form.password !== form.repeatedPassword) {
    errorMessage.value = t('reset.mismatch')
    return
  }

  isSubmitting.value = true

  try {
    const response = await authStore.resetPassword(token.value, form.password)
    successMessage.value = translateServerMessage(response.detail)
    form.password = ''
    form.repeatedPassword = ''
  } catch (error) {
    errorMessage.value =
      error instanceof Error ? error.message : t('reset.failed')
  } finally {
    isSubmitting.value = false
  }
}
</script>

<template>
  <main class="auth-page">
    <section class="card auth-card">
      <p class="eyebrow">{{ $t('reset.eyebrow') }}</p>
      <h1>{{ $t('reset.title') }}</h1>
      <p class="muted">{{ $t('reset.intro') }}</p>

      <form class="form" @submit.prevent="submitResetPassword">
        <label>
          {{ $t('reset.newPassword') }}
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
          {{ $t('reset.repeatPassword') }}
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
          {{ isSubmitting ? $t('common.saving') : $t('reset.submit') }}
        </button>
      </form>

      <p class="auth-links">
        <RouterLink to="/login">{{ $t('common.backToLogin') }}</RouterLink>
      </p>
    </section>
  </main>
</template>
