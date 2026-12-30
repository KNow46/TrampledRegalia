<script setup lang="ts">
import { onMounted, reactive, ref, watch } from 'vue'
import { RouterLink, useRoute, useRouter } from 'vue-router'

import { locale, t } from '@/i18n'
import { isGoogleAuthConfigured, renderGoogleButton } from '@/services/google'
import { useAuthStore } from '@/stores/auth'

const authStore = useAuthStore()
const route = useRoute()
const router = useRouter()

const form = reactive({
  email: '',
  username: '',
  password: '',
  confirmPassword: '',
})
const isSubmitting = ref(false)
const isGoogleSubmitting = ref(false)
const errorMessage = ref('')
const successMessage = ref('')
const googleButton = ref<HTMLElement | null>(null)

async function redirectAfterAuth() {
  const redirect =
    typeof route.query.redirect === 'string'
      ? route.query.redirect
      : '/dashboard'
  await router.push(redirect)
}

async function submitRegister() {
  errorMessage.value = ''
  successMessage.value = ''

  if (form.password !== form.confirmPassword) {
    errorMessage.value = t('register.mismatch')
    return
  }

  isSubmitting.value = true

  try {
    await authStore.register({
      email: form.email,
      username: form.username,
      password: form.password,
    })

    successMessage.value = t('register.success')
    form.email = ''
    form.username = ''
    form.password = ''
    form.confirmPassword = ''
  } catch (error) {
    errorMessage.value =
      error instanceof Error ? error.message : t('register.failed')
  } finally {
    isSubmitting.value = false
  }
}

async function handleGoogleCredential(credential: string) {
  isGoogleSubmitting.value = true
  errorMessage.value = ''
  successMessage.value = ''

  try {
    await authStore.loginWithGoogle(credential)
    await redirectAfterAuth()
  } catch (error) {
    errorMessage.value =
      error instanceof Error ? error.message : t('register.googleFailed')
  } finally {
    isGoogleSubmitting.value = false
  }
}

async function showGoogleButton() {
  if (!isGoogleAuthConfigured || !googleButton.value) {
    return
  }

  try {
    await renderGoogleButton(
      googleButton.value,
      handleGoogleCredential,
      'signup_with',
      locale.value,
    )
  } catch (error) {
    errorMessage.value =
      error instanceof Error ? error.message : t('register.googleInitFailed')
  }
}

onMounted(showGoogleButton)
watch(locale, showGoogleButton)
</script>

<template>
  <main class="page page-center">
    <section class="panel form-panel">
      <h1>{{ $t('register.title') }}</h1>

      <form class="form" @submit.prevent="submitRegister">
        <label>
          {{ $t('common.email') }}
          <input
            v-model.trim="form.email"
            type="email"
            autocomplete="email"
            maxlength="255"
            required
          />
        </label>

        <label>
          {{ $t('register.username') }}
          <input
            v-model.trim="form.username"
            type="text"
            autocomplete="username"
            minlength="3"
            maxlength="50"
            pattern="[A-Za-z0-9_.-]+"
            required
          />
        </label>

        <label>
          {{ $t('common.password') }}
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
          {{ $t('register.confirmPassword') }}
          <input
            v-model="form.confirmPassword"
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
          {{ isSubmitting ? $t('register.submitting') : $t('register.submit') }}
        </button>
      </form>

      <div v-if="isGoogleAuthConfigured" class="oauth-section">
        <div class="oauth-divider">
          <span>{{ $t('common.or') }}</span>
        </div>
        <div ref="googleButton" class="google-button"></div>
        <p v-if="isGoogleSubmitting" class="muted">
          {{ $t('register.google') }}
        </p>
      </div>

      <div class="links-row">
        <RouterLink to="/login">{{ $t('register.haveAccount') }}</RouterLink>
      </div>
    </section>
  </main>
</template>
