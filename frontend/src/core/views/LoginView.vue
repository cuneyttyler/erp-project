<script setup lang="ts">
import { ref } from 'vue'
import { useI18n } from 'vue-i18n'
import { useRouter } from 'vue-router'

import { apiClient } from '@/shared/api/client'
import AppLogo from '@/shared/components/AppLogo.vue'
import { useAuthStore } from '@/shared/stores/auth'

const { t } = useI18n()

const auth = useAuthStore()
const router = useRouter()

const username = ref('')
const password = ref('')
const error = ref('')
const submitting = ref(false)

const forgotMode = ref(false)
const forgotIdentifier = ref('')
const forgotSent = ref(false)
const forgotError = ref('')
const forgotSubmitting = ref(false)

async function submit() {
  error.value = ''
  submitting.value = true
  try {
    await auth.login(username.value, password.value)
    router.push({ name: 'dashboard' })
  } catch {
    error.value = t('login.invalid')
  } finally {
    submitting.value = false
  }
}

async function submitForgot() {
  forgotError.value = ''
  forgotSent.value = false
  if (!forgotIdentifier.value.trim()) return
  forgotSubmitting.value = true
  try {
    await auth.fetchCsrfCookie()
    await apiClient.post('core/auth/forgot-password/', { identifier: forgotIdentifier.value.trim() })
    forgotSent.value = true
  } catch (err: unknown) {
    const detail = (err as { response?: { data?: { detail?: string } } })?.response?.data?.detail
    forgotError.value = detail || t('login.invalid')
  } finally {
    forgotSubmitting.value = false
  }
}
</script>

<template>
  <div class="flex h-full items-center justify-center bg-neutral-50 dark:bg-neutral-950">
    <form
      v-if="!forgotMode"
      class="w-80 space-y-4 rounded-lg border border-neutral-200 bg-white p-6 shadow-sm dark:border-neutral-800 dark:bg-neutral-900"
      @submit.prevent="submit"
    >
      <RouterLink :to="{ name: 'home' }" class="inline-block" aria-label="ERPIntel"><AppLogo size="md" /></RouterLink>

      <div>
        <label class="mb-1 block text-sm text-neutral-600 dark:text-neutral-400">{{ t('login.username') }}</label>
        <input
          v-model="username"
          type="text"
          required
          class="w-full rounded border border-neutral-300 px-3 py-2 text-sm dark:border-neutral-700 dark:bg-neutral-800"
        />
      </div>

      <div>
        <div class="mb-1 flex items-center justify-between">
          <label class="block text-sm text-neutral-600 dark:text-neutral-400">{{ t('login.password') }}</label>
          <button
            type="button"
            class="text-xs text-blue-600 hover:underline dark:text-blue-400"
            @click="forgotMode = true; forgotIdentifier = username"
          >
            {{ t('login.forgotLink') }}
          </button>
        </div>
        <input
          v-model="password"
          type="password"
          required
          class="w-full rounded border border-neutral-300 px-3 py-2 text-sm dark:border-neutral-700 dark:bg-neutral-800"
        />
      </div>

      <p v-if="error" class="text-sm text-red-600">{{ error }}</p>

      <button
        type="submit"
        :disabled="submitting"
        class="w-full rounded bg-blue-600 px-3 py-2 text-sm font-medium text-white hover:bg-blue-700 disabled:opacity-50"
      >
        {{ t('login.submit') }}
      </button>
    </form>

    <form
      v-else
      class="w-80 space-y-4 rounded-lg border border-neutral-200 bg-white p-6 shadow-sm dark:border-neutral-800 dark:bg-neutral-900"
      @submit.prevent="submitForgot"
    >
      <RouterLink :to="{ name: 'home' }" class="inline-block" aria-label="ERPIntel"><AppLogo size="md" /></RouterLink>
      <div>
        <h2 class="text-base font-semibold text-neutral-900 dark:text-white">{{ t('login.forgotTitle') }}</h2>
        <p class="mt-1 text-xs text-neutral-500 dark:text-neutral-400">{{ t('login.forgotSubtitle') }}</p>
      </div>

      <div>
        <label class="mb-1 block text-sm text-neutral-600 dark:text-neutral-400">{{ t('login.username') }}</label>
        <input
          v-model="forgotIdentifier"
          type="text"
          required
          class="w-full rounded border border-neutral-300 px-3 py-2 text-sm dark:border-neutral-700 dark:bg-neutral-800"
        />
      </div>

      <p v-if="forgotError" class="text-xs text-red-600">{{ forgotError }}</p>
      <p v-if="forgotSent" class="rounded bg-emerald-50 p-2 text-xs text-emerald-700 dark:bg-emerald-950/50 dark:text-emerald-300">
        {{ t('login.forgotSent') }}
      </p>

      <button
        type="submit"
        :disabled="forgotSubmitting"
        class="w-full rounded bg-blue-600 px-3 py-2 text-sm font-medium text-white hover:bg-blue-700 disabled:opacity-50"
      >
        {{ t('login.forgotSubmit') }}
      </button>

      <button
        type="button"
        class="w-full text-center text-xs text-neutral-600 hover:underline dark:text-neutral-400"
        @click="forgotMode = false"
      >
        {{ t('login.backToLogin') }}
      </button>
    </form>

    <p class="mt-4 text-center text-xs text-neutral-600 dark:text-neutral-400">
      <RouterLink to="/#plans" class="font-medium text-blue-600 hover:underline dark:text-blue-400">
        {{ t('landing.hero.ctaPrimary') }}
      </RouterLink>
    </p>
  </div>
</template>
