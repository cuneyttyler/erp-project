<script setup lang="ts">
import { useI18n } from 'vue-i18n'
import AppLogo from '@/shared/components/AppLogo.vue'
import { setLocale } from '@/shared/i18n'
import PublicFooter from './PublicFooter.vue'

const { t, tm, rt, locale } = useI18n()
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

    <main class="mx-auto w-full max-w-4xl flex-1 px-5 py-12 sm:px-8">
      <h1 class="text-3xl font-bold text-neutral-900 dark:text-neutral-50">{{ t('legal.payment.title') }}</h1>
      <p class="mt-2 text-sm text-neutral-500">{{ t('legal.lastUpdated') }}</p>
      <div class="mt-8 space-y-6 text-sm leading-relaxed text-neutral-700 dark:text-neutral-300">
        <section v-for="sec in (tm('legal.payment.sections') as { heading: string; body: string }[])" :key="rt(sec.heading)">
          <h2 class="text-lg font-semibold text-neutral-900 dark:text-neutral-100">{{ rt(sec.heading) }}</h2>
          <p class="mt-2">{{ rt(sec.body) }}</p>
        </section>
      </div>
    </main>

    <PublicFooter />
  </div>
</template>
