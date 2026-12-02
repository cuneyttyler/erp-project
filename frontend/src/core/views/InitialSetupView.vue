<script setup lang="ts">
import { ArrowRightIcon, CheckIcon } from '@heroicons/vue/24/outline'
import { computed, ref } from 'vue'
import { useI18n } from 'vue-i18n'
import { useRouter } from 'vue-router'

import DataImportWidget from '@/core/components/DataImportWidget.vue'
import { setLocale } from '@/shared/i18n'
import { useAuthStore } from '@/shared/stores/auth'
import { usePluginStore } from '@/shared/stores/plugins'
import type { PackageKey } from '@/shared/stores/tenant'

const { t, locale } = useI18n()
const router = useRouter()
const auth = useAuthStore()
const pluginStore = usePluginStore()

const step = ref<1 | 2>(1)
const pluginQuery = ref('')
const isSaving = ref(false)
const errorMessage = ref('')

interface PackageOption {
  key: PackageKey
  labelKey: string
  descKey: string
}

const packageOptions: PackageOption[] = [
  { key: 'inventory', labelKey: 'setup.packages.inventory.title', descKey: 'setup.packages.inventory.desc' },
  { key: 'purchasing', labelKey: 'setup.packages.purchasing.title', descKey: 'setup.packages.purchasing.desc' },
  { key: 'manufacturing', labelKey: 'setup.packages.manufacturing.title', descKey: 'setup.packages.manufacturing.desc' },
  { key: 'sales_crm', labelKey: 'setup.packages.sales_crm.title', descKey: 'setup.packages.sales_crm.desc' },
  { key: 'hr_payroll', labelKey: 'setup.packages.hr_payroll.title', descKey: 'setup.packages.hr_payroll.desc' },
  { key: 'pos', labelKey: 'setup.packages.pos.title', descKey: 'setup.packages.pos.desc' },
  { key: 'ecommerce', labelKey: 'setup.packages.ecommerce.title', descKey: 'setup.packages.ecommerce.desc' },
  { key: 'bi_analytics', labelKey: 'setup.packages.bi_analytics.title', descKey: 'setup.packages.bi_analytics.desc' },
]

const initialPackages = auth.user?.tenant?.active_packages?.length
  ? [...auth.user.tenant.active_packages]
  : (['inventory', 'purchasing', 'manufacturing'] as PackageKey[])

const selectedPackages = ref<PackageKey[]>(initialPackages)

const filteredPackages = computed(() => {
  const q = pluginQuery.value.trim().toLowerCase()
  if (!q) return packageOptions
  return packageOptions.filter((pkg) => {
    const title = t(pkg.labelKey).toLowerCase()
    const desc = t(pkg.descKey).toLowerCase()
    return title.includes(q) || desc.includes(q) || pkg.key.includes(q)
  })
})

function togglePackage(key: PackageKey) {
  if (selectedPackages.value.includes(key)) {
    selectedPackages.value = selectedPackages.value.filter((k) => k !== key)
  } else {
    const isTrial = Boolean(auth.user?.tenant?.is_in_trial)
    if (!isTrial && selectedPackages.value.length >= 3) {
      errorMessage.value = 'Base plan includes up to 3 add-on plugins. You can add more in Settings > Subscription.'
      return
    }
    errorMessage.value = ''
    selectedPackages.value = [...selectedPackages.value, key]
  }
}

async function handleNextStep() {
  errorMessage.value = ''
  isSaving.value = true
  try {
    if (step.value === 1) {
      await auth.saveOnboardingSetup(selectedPackages.value, false)
      await pluginStore.load().catch(() => undefined)
      step.value = 2
    } else {
      await auth.saveOnboardingSetup(selectedPackages.value, true)
      await pluginStore.load().catch(() => undefined)
      router.push({ name: 'dashboard' })
    }
  } catch (err: unknown) {
    const detail = (err as { response?: { data?: { detail?: string } } })?.response?.data?.detail
    errorMessage.value = detail || t('setup.errorSaving')
  } finally {
    isSaving.value = false
  }
}
</script>

<template>
  <div class="flex min-h-full flex-col bg-neutral-50 text-neutral-900 dark:bg-neutral-950 dark:text-neutral-100">
    <!-- Minimalist Top Bar -->
    <header class="flex items-center justify-between px-6 py-4">
      <div class="flex items-center gap-2.5">
        <img src="/favicon.svg" alt="ERPIntel" class="h-7 w-7" />
        <span class="text-base font-bold tracking-tight text-neutral-900 dark:text-white">ERPIntel</span>
      </div>
      <div class="flex items-center gap-3">
        <span class="text-xs font-medium text-neutral-500">
          {{ t('setup.stepCounter', { current: step, total: 2 }) }}
        </span>
        <select
          class="rounded border border-neutral-300 bg-white px-2 py-1 text-xs dark:border-neutral-700 dark:bg-neutral-900"
          :value="locale"
          @change="setLocale(($event.target as HTMLSelectElement).value as 'tr' | 'en')"
        >
          <option value="tr">TR</option>
          <option value="en">EN</option>
        </select>
      </div>
    </header>

    <!-- Centered Minimalist Step Area -->
    <main class="flex flex-1 items-center justify-center px-4 py-8">
      <div class="w-full max-w-2xl space-y-6 text-center">
        <!-- Step 1: Plugin Selection -->
        <template v-if="step === 1">
          <div class="space-y-2">
            <p class="text-xs font-semibold uppercase tracking-widest text-blue-600">
              {{ t('setup.step1.eyebrow') }}
            </p>
            <div class="inline-flex items-center rounded-full border border-emerald-200 bg-emerald-50 px-3 py-1 text-xs font-semibold text-emerald-700 dark:border-emerald-800 dark:bg-emerald-950/40 dark:text-emerald-300">
              {{ t('setup.trialBanner') }}
            </div>
            <h1 class="text-2xl font-bold tracking-tight text-neutral-900 dark:text-white sm:text-3xl">
              {{ t('setup.step1.title') }}
            </h1>
            <p class="mx-auto max-w-xl text-sm text-neutral-600 dark:text-neutral-400">
              {{ t('setup.step1.description') }}
            </p>
          </div>

          <!-- Centered Text Field + Arrow Button -->
          <div class="mx-auto flex max-w-xl items-center gap-2">
            <input
              v-model="pluginQuery"
              type="text"
              :placeholder="t('setup.step1.inputPlaceholder')"
              class="w-full rounded-xl border border-neutral-300 bg-white px-4 py-3 text-sm shadow-sm focus:border-blue-500 focus:outline-none focus:ring-2 focus:ring-blue-500/20 dark:border-neutral-700 dark:bg-neutral-900"
            />
            <button
              type="button"
              :disabled="isSaving"
              :aria-label="t('setup.nextStep')"
              class="flex h-11 w-11 shrink-0 items-center justify-center rounded-xl bg-blue-600 text-white shadow-sm transition hover:bg-blue-700 disabled:opacity-50"
              @click="handleNextStep"
            >
              <ArrowRightIcon class="h-5 w-5" />
            </button>
          </div>

          <!-- Core Starter Packages (Always Included, Locked) -->
          <div class="text-left">
            <p class="mb-2 text-xs font-semibold uppercase tracking-wider text-neutral-500 dark:text-neutral-400">
              {{ locale === 'tr' ? 'Çekirdek Paketler (Her Zaman Dahil)' : 'Core Starter Packages (Included)' }}
            </p>
            <div class="grid grid-cols-2 gap-2 sm:grid-cols-4">
              <div
                v-for="core in (locale === 'tr'
                  ? [
                      { name: 'Çoklu Şirket', desc: 'Birden fazla şirket ve şube yapısını tek panelden yönetin.' },
                      { name: 'Genel Muhasebe', desc: 'Hesap planı, yevmiye kayıtları, mizan ve mali tablolar.' },
                      { name: 'Cari (Alacak/Borç)', desc: 'Müşteri ve tedarikçi faturaları, ödemeler ve yaşlandırma.' },
                      { name: 'Ürün Kataloğu', desc: 'Stok kartları, SKU tanımları, birimler ve fiyatlandırma.' },
                    ]
                  : [
                      { name: 'Multi-Entity', desc: 'Manage multiple companies, branches, and intercompany entities.' },
                      { name: 'General Ledger', desc: 'Chart of accounts, journal entries, trial balance, and statements.' },
                      { name: 'AR / AP', desc: 'Customer invoices, vendor bills, payments, and aging reports.' },
                      { name: 'Item Catalog', desc: 'SKUs, product definitions, units of measure, and pricing.' },
                    ])"
                :key="core.name"
                class="flex items-center justify-between gap-1.5 rounded-lg border border-blue-200 bg-blue-50/50 px-3 py-2 text-xs font-medium text-neutral-700 opacity-90 dark:border-blue-900/50 dark:bg-blue-950/20 dark:text-neutral-300"
              >
                <span class="flex items-center gap-1.5 truncate">
                  <span class="truncate">{{ core.name }}</span>
                  <span
                    :title="core.desc"
                    class="inline-flex h-4 w-4 shrink-0 cursor-help items-center justify-center rounded-full border border-neutral-400 text-[10px] font-bold text-neutral-500 dark:border-neutral-600 dark:text-neutral-400"
                  >?</span>
                </span>
                <CheckIcon class="h-4 w-4 shrink-0 text-blue-600 dark:text-blue-400" />
              </div>
            </div>
          </div>

          <div class="flex items-center justify-between text-xs text-neutral-500 dark:text-neutral-400">
            <span>
              {{ auth.user?.tenant?.is_in_trial
                ? (locale === 'tr' ? 'Ek Modüller (Deneme süresinde sınırsız)' : 'Add-on Plugins (All available during trial)')
                : (locale === 'tr' ? 'Ek Modüller (En fazla 3 seçin)' : 'Add-on Plugins (Select up to 3)') }}
            </span>
            <span class="font-semibold text-neutral-700 dark:text-neutral-200">
              {{ auth.user?.tenant?.is_in_trial ? selectedPackages.length : `${selectedPackages.length} / 3` }}
            </span>
          </div>

          <!-- Selectable Plugin Grid -->
          <div class="grid grid-cols-1 gap-2.5 text-left sm:grid-cols-2">
            <button
              v-for="pkg in filteredPackages"
              :key="pkg.key"
              type="button"
              class="flex items-start justify-between gap-3 rounded-xl border p-3.5 transition"
              :class="
                selectedPackages.includes(pkg.key)
                  ? 'border-blue-600 bg-blue-50/70 dark:border-blue-500 dark:bg-blue-950/30'
                  : 'border-neutral-200 bg-white hover:border-neutral-300 dark:border-neutral-800 dark:bg-neutral-900'
              "
              @click="togglePackage(pkg.key)"
            >
              <div>
                <div class="flex items-center gap-1.5 text-sm font-semibold text-neutral-900 dark:text-white">
                  <span>{{ t(pkg.labelKey) }}</span>
                  <span
                    :title="t(pkg.descKey)"
                    class="inline-flex h-4 w-4 shrink-0 cursor-help items-center justify-center rounded-full border border-neutral-400 text-[10px] font-bold text-neutral-500 dark:border-neutral-600 dark:text-neutral-400"
                    @click.stop
                  >?</span>
                </div>
                <div class="mt-0.5 text-xs text-neutral-500 dark:text-neutral-400">
                  {{ t(pkg.descKey) }}
                </div>
              </div>
              <span
                class="mt-0.5 flex h-5 w-5 shrink-0 items-center justify-center rounded-full border"
                :class="
                  selectedPackages.includes(pkg.key)
                    ? 'border-blue-600 bg-blue-600 text-white'
                    : 'border-neutral-300 dark:border-neutral-600'
                "
              >
                <CheckIcon v-if="selectedPackages.includes(pkg.key)" class="h-3.5 w-3.5" />
              </span>
            </button>
          </div>
        </template>

        <!-- Step 2: Data Import -->
        <template v-else>
          <div class="space-y-2">
            <p class="text-xs font-semibold uppercase tracking-widest text-blue-600">
              {{ t('setup.step2.eyebrow') }}
            </p>
            <h1 class="text-2xl font-bold tracking-tight text-neutral-900 dark:text-white sm:text-3xl">
              {{ t('setup.step2.title') }}
            </h1>
            <p class="mx-auto max-w-xl text-sm text-neutral-600 dark:text-neutral-400">
              {{ t('setup.step2.description') }}
            </p>
          </div>

          <div class="rounded-2xl border border-neutral-200 bg-white p-5 text-left shadow-sm dark:border-neutral-800 dark:bg-neutral-900">
            <DataImportWidget compact />
          </div>

          <!-- Arrow Button to Finish Setup -->
          <div class="flex items-center justify-center gap-3 pt-2">
            <button
              type="button"
              class="rounded-xl border border-neutral-300 bg-white px-4 py-2.5 text-xs font-medium text-neutral-600 hover:bg-neutral-100 dark:border-neutral-700 dark:bg-neutral-900 dark:text-neutral-300"
              @click="step = 1"
            >
              {{ t('setup.back') }}
            </button>
            <button
              type="button"
              :disabled="isSaving"
              class="inline-flex items-center gap-2 rounded-xl bg-blue-600 px-5 py-2.5 text-sm font-semibold text-white shadow-sm transition hover:bg-blue-700 disabled:opacity-50"
              @click="handleNextStep"
            >
              <span>{{ t('setup.finishSetup') }}</span>
              <ArrowRightIcon class="h-4 w-4" />
            </button>
          </div>
        </template>

        <p v-if="errorMessage" class="text-xs text-red-600 dark:text-red-400">
          {{ errorMessage }}
        </p>
      </div>
    </main>
  </div>
</template>
