<script setup lang="ts">
import { useI18n } from 'vue-i18n'
import AppLogo from '@/shared/components/AppLogo.vue'

const { t } = useI18n()
const year = new Date().getFullYear()
</script>

<template>
  <footer class="border-t border-neutral-200 bg-neutral-50 py-12 dark:border-neutral-800 dark:bg-neutral-900/40">
    <div class="mx-auto w-full max-w-6xl px-5 sm:px-8">
      <div class="grid grid-cols-1 gap-8 md:grid-cols-4">
        <div class="space-y-3 md:col-span-2">
          <AppLogo size="md" />
          <p class="max-w-sm text-sm text-neutral-600 dark:text-neutral-400">
            {{ t('landing.footer.tagline') }}
          </p>
          <p class="text-xs text-neutral-500">
            ERPIntel • <a href="tel:+905336321254" class="hover:text-blue-600">+90 533 632 12 54</a> •
            <a href="mailto:support@erpintel.net" class="hover:text-blue-600">support@erpintel.net</a>
          </p>
        </div>

        <div>
          <h3 class="text-xs font-semibold uppercase tracking-wider text-neutral-900 dark:text-neutral-100">
            {{ t('legal.footer.product') }}
          </h3>
          <ul class="mt-3 space-y-2 text-sm text-neutral-600 dark:text-neutral-400">
            <li><RouterLink to="/#plans" class="hover:text-blue-600">{{ t('landing.nav.plans') }}</RouterLink></li>
            <li><RouterLink :to="{ name: 'login' }" class="hover:text-blue-600">{{ t('landing.nav.signIn') }}</RouterLink></li>
            <li><RouterLink :to="{ name: 'contact' }" class="hover:text-blue-600">{{ t('legal.footer.contact') }}</RouterLink></li>
          </ul>
        </div>

        <div>
          <h3 class="text-xs font-semibold uppercase tracking-wider text-neutral-900 dark:text-neutral-100">
            {{ t('legal.footer.legal') }}
          </h3>
          <ul class="mt-3 space-y-2 text-sm text-neutral-600 dark:text-neutral-400">
            <li><RouterLink :to="{ name: 'privacy' }" class="hover:text-blue-600">{{ t('legal.footer.privacy') }}</RouterLink></li>
            <li><RouterLink :to="{ name: 'terms' }" class="hover:text-blue-600">{{ t('legal.footer.terms') }}</RouterLink></li>
            <li><RouterLink :to="{ name: 'payment-terms' }" class="hover:text-blue-600">{{ t('legal.footer.payment') }}</RouterLink></li>
          </ul>
        </div>
      </div>

      <div class="mt-10 flex flex-col items-center justify-between gap-2 border-t border-neutral-200 pt-6 text-xs text-neutral-500 sm:flex-row dark:border-neutral-800">
        <span>© {{ year }} ERPIntel. {{ t('landing.footer.rights') }}</span>
        <span>https://erpintel.net</span>
      </div>
    </div>
  </footer>
</template>
