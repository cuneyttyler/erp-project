<script setup lang="ts">
import { ref } from 'vue'
import { useI18n } from 'vue-i18n'
import { useRoute } from 'vue-router'

import { apiClient } from '@/shared/api/client'
import AppLogo from '@/shared/components/AppLogo.vue'
import { useAuthStore } from '@/shared/stores/auth'

const { t } = useI18n()
const route = useRoute()
const auth = useAuthStore()

const token = String(route.query.token ?? '')
const newPassword = ref('')
const confirmPassword = ref('')
const submitting = ref(false)
const error = ref('')
const success = ref(false)

async function submit() {
  error.value = ''
  if (!token) {
    error.value = t('login.resetInvalid')
    return
  }
  if (newPassword.value.length < 6) {
    error.value = t('login.resetTooShort')
    return
  }
  if (newPassword.value !== confirmPassword.value) {
    error.value = t('login.resetMismatch')
    return
  }

  submitting.value = true
  try {
    await auth.fetchCsrfCookie()
    await apiClient.post('core/auth/reset-password/', {
      token,
      new_password: newPassword.value,
    })
    success.value = true
  } catch (err: unknown) {
    const detail = (err as { response?: { data?: { detail?: string } } })?.response?.data?.detail
    error.value = detail || t('login.resetInvalid')
  } finally {
    submitting.value = false
  }
}
</script>

<template>
  <div class="flex min-h-screen items-center justify-center bg-neutral-50 px-4 dark:bg-neutral-950">
    <form
      class="w-80 space-y-4 rounded-lg border border-neutral-200 bg-white p-6 shadow-sm dark:border-neutral-800 dark:bg-neutral-900"
      @submit.prevent="submit"
    >
      <RouterLink :to="{ name: 'home' }" class="inline-block" aria-label="ERPIntel"><AppLogo size="md" /></RouterLink>
      <h1 class="text-base font-semibold text-neutral-900 dark:text-white">{{ t('login.resetTitle') }}</h1>

      <template v-if="!success">
        <div>
          <label class="mb-1 block text-sm text-neutral-600 dark:text-neutral-400">{{ t('login.resetNewPassword') }}</label>
          <input
            v-model="newPassword"
            type="password"
            required
            class="w-full rounded border border-neutral-300 px-3 py-2 text-sm dark:border-neutral-700 dark:bg-neutral-800"
          />
        </div>

        <div>
          <label class="mb-1 block text-sm text-neutral-600 dark:text-neutral-400">{{ t('login.resetConfirmPassword') }}</label>
          <input
            v-model="confirmPassword"
            type="password"
            required
            class="w-full rounded border border-neutral-300 px-3 py-2 text-sm dark:border-neutral-700 dark:bg-neutral-800"
          />
        </div>

        <p v-if="error" class="text-xs text-red-600">{{ error }}</p>

        <button
          type="submit"
          :disabled="submitting"
          class="w-full rounded bg-blue-600 px-3 py-2 text-sm font-medium text-white hover:bg-blue-700 disabled:opacity-50"
        >
          {{ t('login.resetSubmit') }}
        </button>
      </template>

      <template v-else>
        <p class="rounded bg-emerald-50 p-3 text-xs text-emerald-700 dark:bg-emerald-950/50 dark:text-emerald-300">
          {{ t('login.resetSuccess') }}
        </p>
        <RouterLink
          :to="{ name: 'login' }"
          class="block w-full rounded bg-blue-600 px-3 py-2 text-center text-sm font-medium text-white hover:bg-blue-700"
        >
          {{ t('login.submit') }}
        </RouterLink>
      </template>
    </form>
  </div>
</template>
