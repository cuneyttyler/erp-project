<script setup lang="ts">
import { onMounted, ref } from 'vue'
import { useI18n } from 'vue-i18n'
import { useRoute } from 'vue-router'

import { apiClient } from '@/shared/api/client'
import AppLogo from '@/shared/components/AppLogo.vue'
import PublicFooter from './PublicFooter.vue'

const { t } = useI18n()
const route = useRoute()

const status = ref<'loading' | 'ok' | 'error'>('loading')
const company = ref('')
const username = ref('')
const errorMessage = ref('')

onMounted(async () => {
  const token = String(route.query.token || '')
  if (!token) {
    status.value = 'error'
    errorMessage.value = t('legal.confirmEmail.missing')
    return
  }
  try {
    const { data } = await apiClient.get<{ confirmed: boolean; username: string; company: string }>(
      'core/auth/confirm-email/',
      { params: { token } },
    )
    company.value = data.company
    username.value = data.username
    status.value = 'ok'
  } catch (e: any) {
    status.value = 'error'
    errorMessage.value = e?.response?.data?.detail ?? t('legal.confirmEmail.invalid')
  }
})
</script>

<template>
  <div class="flex min-h-full flex-col bg-neutral-50 text-neutral-800 dark:bg-neutral-950 dark:text-neutral-200">
    <header class="border-b border-neutral-200 bg-white dark:border-neutral-800 dark:bg-neutral-950">
      <div class="mx-auto flex h-16 max-w-6xl items-center justify-between px-5 sm:px-8">
        <RouterLink :to="{ name: 'home' }"><AppLogo size="md" /></RouterLink>
        <RouterLink :to="{ name: 'home' }" class="text-sm font-medium text-blue-600 hover:underline">{{ t('legal.backHome') }}</RouterLink>
      </div>
    </header>

    <main class="flex flex-1 items-center justify-center px-4 py-12">
      <div class="w-full max-w-md rounded-2xl border border-neutral-200 bg-white p-8 text-center shadow-sm dark:border-neutral-800 dark:bg-neutral-900">
        <p v-if="status === 'loading'" class="text-sm text-neutral-500">{{ t('common.loading') }}</p>
        <template v-else-if="status === 'ok'">
          <h1 class="text-xl font-bold text-neutral-900 dark:text-neutral-50">{{ t('legal.confirmEmail.successTitle') }}</h1>
          <p class="mt-2 text-sm text-neutral-600 dark:text-neutral-400">
            {{ t('legal.confirmEmail.successBody', { company, username }) }}
          </p>
          <RouterLink
            :to="{ name: 'setup' }"
            class="mt-6 inline-flex items-center justify-center rounded-lg bg-blue-600 px-5 py-2.5 text-sm font-semibold text-white hover:bg-blue-700"
          >
            {{ t('legal.confirmEmail.continueSetup') }}
          </RouterLink>
        </template>
        <template v-else>
          <h1 class="text-xl font-bold text-red-600">{{ t('legal.confirmEmail.errorTitle') }}</h1>
          <p class="mt-2 text-sm text-neutral-600 dark:text-neutral-400">{{ errorMessage }}</p>
          <RouterLink :to="{ name: 'home' }" class="mt-6 inline-block text-sm font-medium text-blue-600 hover:underline">
            {{ t('legal.backHome') }}
          </RouterLink>
        </template>
      </div>
    </main>

    <PublicFooter />
  </div>
</template>
