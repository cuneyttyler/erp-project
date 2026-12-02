<script setup lang="ts">
import { reactive, ref } from 'vue'
import { useI18n } from 'vue-i18n'
import { useRouter } from 'vue-router'
import AppLogo from '@/shared/components/AppLogo.vue'
import { useAuthStore } from '@/shared/stores/auth'

const { t } = useI18n()
const auth = useAuthStore()
const router = useRouter()

const form = reactive({
  company_name: '',
  username: '',
  email: '',
  password: '',
  password_confirm: '',
  plan: 'starter',
})

const submitting = ref(false)
const error = ref('')
const done = ref(false)

async function submit() {
  error.value = ''
  if (form.password !== form.password_confirm) {
    error.value = t('landing.signup.passwordMismatch')
    return
  }
  submitting.value = true
  try {
    await auth.signup({
      company_name: form.company_name,
      username: form.username,
      email: form.email,
      password: form.password,
      plan: form.plan,
    })
    done.value = true
    setTimeout(() => router.push({ name: 'setup' }), 800)
  } catch (err: unknown) {
    error.value = (err as { response?: { data?: { detail?: string } } })?.response?.data?.detail || t('landing.signup.errorFallback')
  } finally {
    submitting.value = false
  }
}
</script>

<template>
  <div class="flex min-h-screen items-center justify-center bg-neutral-100 p-4 dark:bg-neutral-950">
    <div class="w-96 space-y-4 rounded-lg border border-neutral-200 bg-white p-6 shadow-sm dark:border-neutral-800 dark:bg-neutral-900">
      <RouterLink :to="{ name: 'home' }" class="inline-block" aria-label="ERPIntel">
        <AppLogo size="md" />
      </RouterLink>
      <div>
        <h2 class="text-base font-semibold text-neutral-900 dark:text-white">{{ t('landing.signup.title') }}</h2>
        <p class="mt-1 text-xs text-neutral-500 dark:text-neutral-400">{{ t('landing.signup.subtitle') }}</p>
      </div>

      <p v-if="done" class="rounded bg-green-50 p-3 text-sm text-green-700 dark:bg-green-950/40 dark:text-green-300">
        {{ t('landing.signup.success') }}
      </p>

      <form v-else class="space-y-3" @submit.prevent="submit">
        <div>
          <label class="mb-1 block text-xs text-neutral-600 dark:text-neutral-400">{{ t('landing.signup.companyName') }}</label>
          <input v-model="form.company_name" required class="w-full rounded border border-neutral-300 px-3 py-2 text-sm dark:border-neutral-700 dark:bg-neutral-800" />
        </div>
        <div class="grid grid-cols-2 gap-2">
          <div>
            <label class="mb-1 block text-xs text-neutral-600 dark:text-neutral-400">{{ t('landing.signup.username') }}</label>
            <input v-model="form.username" required class="w-full rounded border border-neutral-300 px-3 py-2 text-sm dark:border-neutral-700 dark:bg-neutral-800" />
          </div>
          <div>
            <label class="mb-1 block text-xs text-neutral-600 dark:text-neutral-400">{{ t('landing.signup.email') }}</label>
            <input v-model="form.email" type="email" required class="w-full rounded border border-neutral-300 px-3 py-2 text-sm dark:border-neutral-700 dark:bg-neutral-800" />
          </div>
        </div>
        <div class="grid grid-cols-2 gap-2">
          <div>
            <label class="mb-1 block text-xs text-neutral-600 dark:text-neutral-400">{{ t('landing.signup.password') }}</label>
            <input v-model="form.password" type="password" required minlength="6" class="w-full rounded border border-neutral-300 px-3 py-2 text-sm dark:border-neutral-700 dark:bg-neutral-800" />
          </div>
          <div>
            <label class="mb-1 block text-xs text-neutral-600 dark:text-neutral-400">{{ t('landing.signup.passwordConfirm') }}</label>
            <input v-model="form.password_confirm" type="password" required minlength="6" class="w-full rounded border border-neutral-300 px-3 py-2 text-sm dark:border-neutral-700 dark:bg-neutral-800" />
          </div>
        </div>
        <p v-if="error" class="text-sm text-red-600">{{ error }}</p>
        <button
          type="submit"
          :disabled="submitting"
          class="w-full rounded bg-blue-600 px-3 py-2 text-sm font-medium text-white hover:bg-blue-700 disabled:opacity-50"
        >
          {{ submitting ? t('landing.signup.submitting') : t('landing.signup.submit') }}
        </button>
      </form>

      <div class="text-center text-xs">
        <RouterLink :to="{ name: 'login' }" class="font-medium text-blue-600 hover:underline dark:text-blue-400">
          {{ t('login.backToLogin') }}
        </RouterLink>
      </div>
    </div>
  </div>
</template>
