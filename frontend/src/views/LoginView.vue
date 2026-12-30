<script setup lang="ts">
import { onMounted, reactive, ref } from 'vue'
import { RouterLink, useRoute, useRouter } from 'vue-router'

import { ApiError } from '@/services/api'
import { isGoogleAuthConfigured, renderGoogleButton } from '@/services/google'
import { useAuthStore } from '@/stores/auth'

const authStore = useAuthStore()
const route = useRoute()
const router = useRouter()

const form = reactive({
  email: '',
  password: '',
})
const resendEmail = ref('')
const isSubmitting = ref(false)
const isResending = ref(false)
const isGoogleSubmitting = ref(false)
const errorMessage = ref('')
const successMessage = ref('')
const showResend = ref(false)
const googleButton = ref<HTMLElement | null>(null)

async function redirectAfterAuth() {
  const redirect =
    typeof route.query.redirect === 'string'
      ? route.query.redirect
      : '/dashboard'
  await router.push(redirect)
}

async function submitLogin() {
  isSubmitting.value = true
  errorMessage.value = ''
  successMessage.value = ''
  showResend.value = false

  try {
    await authStore.login(form)
    await redirectAfterAuth()
  } catch (error) {
    if (error instanceof ApiError) {
      errorMessage.value = error.message
      showResend.value = error.status === 403
      resendEmail.value = form.email
    } else {
      errorMessage.value = 'Could not log in.'
    }
  } finally {
    isSubmitting.value = false
  }
}

async function resendVerification() {
  isResending.value = true
  errorMessage.value = ''
  successMessage.value = ''

  try {
    const response = await authStore.resendVerification(resendEmail.value)
    successMessage.value = response.detail
  } catch (error) {
    errorMessage.value =
      error instanceof Error ? error.message : 'Could not send the email.'
  } finally {
    isResending.value = false
  }
}

async function handleGoogleCredential(credential: string) {
  isGoogleSubmitting.value = true
  errorMessage.value = ''
  successMessage.value = ''
  showResend.value = false

  try {
    await authStore.loginWithGoogle(credential)
    await redirectAfterAuth()
  } catch (error) {
    errorMessage.value =
      error instanceof Error ? error.message : 'Could not log in with Google.'
  } finally {
    isGoogleSubmitting.value = false
  }
}

onMounted(async () => {
  if (!isGoogleAuthConfigured || !googleButton.value) {
    return
  }

  try {
    await renderGoogleButton(
      googleButton.value,
      handleGoogleCredential,
      'signin_with',
    )
  } catch (error) {
    errorMessage.value =
      error instanceof Error
        ? error.message
        : 'Could not initialize Google login.'
  }
})
</script>

<template>
  <main class="page page-center">
    <section class="panel form-panel">
      <h1>Log in</h1>

      <form class="form" @submit.prevent="submitLogin">
        <label>
          Email
          <input
            v-model.trim="form.email"
            type="email"
            autocomplete="email"
            required
          />
        </label>

        <label>
          Password
          <input
            v-model="form.password"
            type="password"
            autocomplete="current-password"
            required
          />
        </label>

        <p v-if="errorMessage" class="alert error">{{ errorMessage }}</p>
        <p v-if="successMessage" class="alert success">{{ successMessage }}</p>

        <button class="button" type="submit" :disabled="isSubmitting">
          {{ isSubmitting ? 'Logging in...' : 'Log in' }}
        </button>
      </form>

      <div v-if="isGoogleAuthConfigured" class="oauth-section">
        <div class="oauth-divider"><span>or</span></div>
        <div ref="googleButton" class="google-button"></div>
        <p v-if="isGoogleSubmitting" class="muted">Logging in with Google...</p>
      </div>

      <form
        v-if="showResend"
        class="form subform"
        @submit.prevent="resendVerification"
      >
        <label>
          Verification email
          <input
            v-model.trim="resendEmail"
            type="email"
            autocomplete="email"
            required
          />
        </label>
        <button class="button ghost" type="submit" :disabled="isResending">
          {{ isResending ? 'Sending...' : 'Send again' }}
        </button>
      </form>

      <div class="links-row">
        <RouterLink to="/register">Create account</RouterLink>
        <RouterLink to="/forgot-password">Reset password</RouterLink>
      </div>
    </section>
  </main>
</template>
