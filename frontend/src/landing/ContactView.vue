<script setup lang="ts">
import { reactive, ref } from 'vue'
import { useI18n } from 'vue-i18n'
import AppLogo from '@/shared/components/AppLogo.vue'
import { setLocale } from '@/shared/i18n'
import PublicFooter from './PublicFooter.vue'

const { t, locale } = useI18n()

const form = reactive({ name: '', company: '', email: '', phone: '', message: '' })
const sent = ref(false)
const sending = ref(false)
const sendError = ref('')

async function submit() {
  if (!form.name.trim() || !form.message.trim() || sending.value) return
  sending.value = true
  sent.value = false
  sendError.value = ''
  try {
    const res = await fetch('/api/v1/core/contact/', {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify({
        name: form.name.trim(),
        company: form.company.trim(),
        email: form.email.trim(),
        phone: form.phone.trim(),
        message: form.message.trim(),
      }),
    })
    if (!res.ok) {
      const data = await res.json().catch(() => ({}))
      throw new Error(data.detail || 'Failed to send message.')
    }
    sent.value = true
    form.message = ''
  } catch (e: any) {
    sendError.value = e?.message || 'Failed to send message.'
  } finally {
    sending.value = false
  }
}
</script>

<template>
  <div class="flex min-h-full flex-col bg-white text-neutral-800 dark:bg-neutral-950 dark:text-neutral-200">
    <header class="sticky top-0 z-30 border-b border-neutral-200 bg-white/90 backdrop-blur dark:border-neutral-800 dark:bg-neutral-950/90">
      <div class="mx-auto flex h-16 w-full max-w-6xl items-center justify-between px-5 sm:px-8">
        <RouterLink :to="{ name: 'home' }"><AppLogo size="md" /></RouterLink>
        <div class="flex items-center gap-3">
          <select
            class="rounded border border-neutral-300 bg-transparent px-2 py-1 text-xs dark:border-neutral-700"
            :value="locale"
            @change="setLocale(($event.target as HTMLSelectElement).value as 'tr' | 'en')"
          >
            <option value="tr">TR</option>
            <option value="en">EN</option>
          </select>
          <RouterLink :to="{ name: 'home' }" class="text-sm font-medium text-blue-600 hover:underline">{{ t('legal.backHome') }}</RouterLink>
        </div>
      </div>
    </header>

    <main class="mx-auto w-full max-w-5xl flex-1 px-5 py-12 sm:px-8">
      <div class="grid grid-cols-1 gap-10 md:grid-cols-2">
        <div class="space-y-4">
          <h1 class="text-3xl font-bold text-neutral-900 dark:text-neutral-50">{{ t('legal.contactPage.title') }}</h1>
          <p class="text-sm leading-relaxed text-neutral-600 dark:text-neutral-400">
            {{ t('legal.contactPage.subtitle') }}
          </p>
          <div class="space-y-2 rounded-xl border border-neutral-200 bg-neutral-50 p-5 text-sm dark:border-neutral-800 dark:bg-neutral-900">
            <p><strong>{{ t('legal.contactPage.phoneLabel') }}:</strong> <a href="tel:+905336321254" class="text-blue-600 hover:underline">+90 533 632 12 54</a></p>
            <p><strong>{{ t('legal.contactPage.emailLabel') }}:</strong> <a href="mailto:support@erpintel.net" class="text-blue-600 hover:underline">support@erpintel.net</a></p>
            <p><strong>Web:</strong> <a href="https://erpintel.net" class="text-blue-600 hover:underline">https://erpintel.net</a></p>
          </div>
        </div>

        <form class="space-y-3 rounded-xl border border-neutral-200 bg-white p-6 shadow-sm dark:border-neutral-800 dark:bg-neutral-900" @submit.prevent="submit">
          <div>
            <label class="mb-1 block text-xs text-neutral-500">{{ t('legal.contactPage.form.name') }}</label>
            <input v-model="form.name" required class="w-full rounded border border-neutral-300 px-3 py-2 text-sm dark:border-neutral-700 dark:bg-neutral-800" />
          </div>
          <div class="grid grid-cols-2 gap-2">
            <div>
              <label class="mb-1 block text-xs text-neutral-500">{{ t('legal.contactPage.form.company') }}</label>
              <input v-model="form.company" class="w-full rounded border border-neutral-300 px-3 py-2 text-sm dark:border-neutral-700 dark:bg-neutral-800" />
            </div>
            <div>
              <label class="mb-1 block text-xs text-neutral-500">{{ t('legal.contactPage.form.phone') }}</label>
              <input v-model="form.phone" class="w-full rounded border border-neutral-300 px-3 py-2 text-sm dark:border-neutral-700 dark:bg-neutral-800" />
            </div>
          </div>
          <div>
            <label class="mb-1 block text-xs text-neutral-500">{{ t('legal.contactPage.form.email') }}</label>
            <input v-model="form.email" type="email" class="w-full rounded border border-neutral-300 px-3 py-2 text-sm dark:border-neutral-700 dark:bg-neutral-800" />
          </div>
          <div>
            <label class="mb-1 block text-xs text-neutral-500">{{ t('legal.contactPage.form.message') }}</label>
            <textarea v-model="form.message" rows="4" required class="w-full rounded border border-neutral-300 px-3 py-2 text-sm dark:border-neutral-700 dark:bg-neutral-800" />
          </div>
          <p v-if="sent" class="text-sm font-medium text-emerald-600">{{ t('legal.contactPage.form.sent') }}</p>
          <p v-if="sendError" class="text-sm font-medium text-red-600">{{ sendError }}</p>
          <button type="submit" :disabled="sending" class="w-full rounded-lg bg-blue-600 px-4 py-2.5 text-sm font-semibold text-white hover:bg-blue-700 disabled:opacity-50">
            {{ t('legal.contactPage.form.submit') }}
          </button>
        </form>
      </div>
    </main>

    <PublicFooter />
  </div>
</template>
