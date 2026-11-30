<script setup lang="ts">
import { useI18n } from 'vue-i18n'

import DataImportWidget from '@/core/components/DataImportWidget.vue'

const { t } = useI18n()
</script>

<template>
  <div class="mx-auto max-w-4xl space-y-6 p-6">
    <div>
      <h1 class="text-2xl font-bold text-neutral-900 dark:text-white">{{ t('dataImport.pageTitle') }}</h1>
      <p class="mt-1 text-sm text-neutral-600 dark:text-neutral-400">
        {{ t('dataImport.pageSubtitle') }}
      </p>
    </div>

    <div class="rounded-2xl border border-neutral-200 bg-white p-6 shadow-sm dark:border-neutral-800 dark:bg-neutral-900">
      <DataImportWidget />
    </div>
  </div>
</template>
