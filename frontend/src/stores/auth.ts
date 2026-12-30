import { defineStore } from 'pinia'
import { computed, ref } from 'vue'

import { type Locale, locale, setLocale } from '@/i18n'
import {
  apiFetch,
  type MessageResponse,
  type TokenResponse,
  type User,
} from '@/services/api'

const TOKEN_STORAGE_KEY = 'trampled-regalia.access-token'

interface RegisterPayload {
  email: string
  username: string
  password: string
}

interface LoginPayload {
  email: string
  password: string
}

export const useAuthStore = defineStore('auth', () => {
  const token = ref<string | null>(localStorage.getItem(TOKEN_STORAGE_KEY))
  const user = ref<User | null>(null)
  const isLoading = ref(false)
  const hasLoadedCurrentUser = ref(false)

  const isAuthenticated = computed(() => Boolean(token.value && user.value))

  function setSession(payload: TokenResponse) {
    token.value = payload.access_token
    user.value = payload.user
    setLocale(payload.user.language)
    hasLoadedCurrentUser.value = true
    localStorage.setItem(TOKEN_STORAGE_KEY, payload.access_token)
  }

  function logout() {
    token.value = null
    user.value = null
    hasLoadedCurrentUser.value = true
    localStorage.removeItem(TOKEN_STORAGE_KEY)
  }

  async function register(payload: RegisterPayload): Promise<User> {
    return apiFetch<User>('/auth/register', {
      method: 'POST',
      body: { ...payload, language: locale.value },
    })
  }

  async function login(payload: LoginPayload) {
    const session = await apiFetch<TokenResponse>('/auth/login', {
      method: 'POST',
      body: payload,
    })
    setSession(session)
  }

  async function loginWithGoogle(credential: string) {
    const session = await apiFetch<TokenResponse>('/auth/google', {
      method: 'POST',
      body: { credential, language: locale.value },
    })
    setSession(session)
  }

  async function loadCurrentUser(force = false) {
    if (!token.value) {
      logout()
      return null
    }

    if (!force && hasLoadedCurrentUser.value) {
      return user.value
    }

    isLoading.value = true
    try {
      user.value = await apiFetch<User>('/auth/me', { token: token.value })
      hasLoadedCurrentUser.value = true
      setLocale(user.value.language)
      return user.value
    } catch (error) {
      logout()
      throw error
    } finally {
      isLoading.value = false
    }
  }

  async function changeLanguage(language: Locale) {
    const previous = locale.value
    setLocale(language)
    if (!isAuthenticated.value) return

    try {
      user.value = await apiFetch<User>('/auth/me', {
        method: 'PATCH',
        body: { language },
        token: token.value,
      })
    } catch {
      // Not saved: show what the account still has.
      setLocale(previous)
    }
  }

  async function confirmEmail(emailToken: string): Promise<MessageResponse> {
    return apiFetch<MessageResponse>('/auth/confirm-email', {
      method: 'POST',
      body: { token: emailToken },
    })
  }

  async function resendVerification(email: string): Promise<MessageResponse> {
    return apiFetch<MessageResponse>('/auth/resend-verification', {
      method: 'POST',
      body: { email },
    })
  }

  async function requestPasswordReset(email: string): Promise<MessageResponse> {
    return apiFetch<MessageResponse>('/auth/forgot-password', {
      method: 'POST',
      body: { email },
    })
  }

  async function resetPassword(
    resetToken: string,
    newPassword: string,
  ): Promise<MessageResponse> {
    return apiFetch<MessageResponse>('/auth/reset-password', {
      method: 'POST',
      body: { token: resetToken, new_password: newPassword },
    })
  }

  return {
    changeLanguage,
    confirmEmail,
    hasLoadedCurrentUser,
    isAuthenticated,
    isLoading,
    loadCurrentUser,
    login,
    loginWithGoogle,
    logout,
    register,
    requestPasswordReset,
    resendVerification,
    resetPassword,
    token,
    user,
  }
})
