<script setup lang="ts">
import { ArrowUpTrayIcon, CheckCircleIcon, CreditCardIcon, UserCircleIcon } from '@heroicons/vue/24/outline'
import { computed, ref, watch } from 'vue'
import { useI18n } from 'vue-i18n'
import { useRoute, useRouter } from 'vue-router'

import BillingSettingsPanel from '@/core/components/BillingSettingsPanel.vue'
import DataImportWidget from '@/core/components/DataImportWidget.vue'
import TrafficAnalyticsPanel from '@/core/components/TrafficAnalyticsPanel.vue'
import { useAuthStore } from '@/shared/stores/auth'

const { t, locale } = useI18n()
const auth = useAuthStore()
const route = useRoute()
const router = useRouter()

type SettingsTab = 'profile' | 'import' | 'billing' | 'traffic'

const activeTab = ref<SettingsTab>(
  route.query.tab === 'import' && auth.isOrgAdmin
    ? 'import'
    : route.query.tab === 'billing' && auth.isOrgAdmin
      ? 'billing'
      : route.query.tab === 'traffic' && auth.user?.username === 'admin'
        ? 'traffic'
        : 'profile',
)

watch(
  () => route.query.tab,
  (tab) => {
    if (tab === 'import' && auth.isOrgAdmin) {
      activeTab.value = 'import'
    } else if (tab === 'billing' && auth.isOrgAdmin) {
      activeTab.value = 'billing'
    } else if (tab === 'traffic' && auth.user?.username === 'admin') {
      activeTab.value = 'traffic'
    } else if (tab === 'profile') {
      activeTab.value = 'profile'
    }
  },
)

function selectTab(tab: SettingsTab) {
  activeTab.value = tab
  router.replace({ query: { ...route.query, tab } })
}

const firstName = ref(auth.user?.first_name ?? '')
const lastName = ref(auth.user?.last_name ?? '')
const email = ref(auth.user?.email ?? '')
const preferredLocale = ref<'tr' | 'en'>(auth.user?.preferred_locale ?? 'tr')

watch(
  () => auth.user,
  (u) => {
    if (u) {
      firstName.value = u.first_name ?? ''
      lastName.value = u.last_name ?? ''
      email.value = u.email ?? ''
      preferredLocale.value = u.preferred_locale ?? 'tr'
    }
  },
  { immediate: true },
)

const isSavingProfile = ref(false)
const profileSaved = ref(false)
const profileError = ref('')

async function saveProfile() {
  isSavingProfile.value = true
  profileSaved.value = false
  profileError.value = ''
  try {
    await auth.updateProfile({
      first_name: firstName.value,
      last_name: lastName.value,
      email: email.value,
      preferred_locale: preferredLocale.value,
    })
    locale.value = preferredLocale.value
    profileSaved.value = true
  } catch (err: unknown) {
    const detail = (err as { response?: { data?: { detail?: string } } })?.response?.data?.detail
    profileError.value = detail || t('settings.profile.saveError')
  } finally {
    isSavingProfile.value = false
  }
}

const currentPassword = ref('')
const newPassword = ref('')
const confirmPassword = ref('')
const isSavingPassword = ref(false)
const passwordSaved = ref(false)
const passwordError = ref('')

async function savePassword() {
  passwordSaved.value = false
  passwordError.value = ''
  if (!currentPassword.value || !newPassword.value) {
    passwordError.value = t('settings.password.required')
    return
  }
  if (newPassword.value !== confirmPassword.value) {
    passwordError.value = t('settings.password.mismatch')
    return
  }
  if (newPassword.value.length < 6) {
    passwordError.value = t('settings.password.tooShort')
    return
  }

  isSavingPassword.value = true
  try {
    await auth.updateProfile({
      current_password: currentPassword.value,
      new_password: newPassword.value,
    })
    currentPassword.value = ''
    newPassword.value = ''
    confirmPassword.value = ''
    passwordSaved.value = true
  } catch (err: unknown) {
    const detail = (err as { response?: { data?: { detail?: string } } })?.response?.data?.detail
    passwordError.value = detail || t('settings.password.saveError')
  } finally {
    isSavingPassword.value = false
  }
}

const tenantName = computed(() => auth.user?.tenant?.name || '—')
const subscriptionTier = computed(() => auth.user?.tenant?.subscription_tier || 'starter')
const trialEndsOn = computed(() => auth.user?.tenant?.trial_ends_on || null)
</script>

<template>
  <div class="mx-auto max-w-4xl space-y-6 p-6">
    <div>
      <h1 class="text-2xl font-bold text-neutral-900 dark:text-white">{{ t('settings.title') }}</h1>
      <p class="mt-1 text-sm text-neutral-600 dark:text-neutral-400">
        {{ t('settings.subtitle') }}
      </p>
    </div>

    <!-- Tabs -->
    <div class="flex gap-2 border-b border-neutral-200 dark:border-neutral-800">
      <button
        type="button"
        class="inline-flex items-center gap-2 border-b-2 px-4 py-2.5 text-sm font-medium transition"
        :class="
          activeTab === 'profile'
            ? 'border-blue-600 text-blue-600 dark:border-blue-400 dark:text-blue-400'
            : 'border-transparent text-neutral-600 hover:text-neutral-900 dark:text-neutral-400 dark:hover:text-neutral-200'
        "
        @click="selectTab('profile')"
      >
        <UserCircleIcon class="h-4 w-4" />
        {{ t('settings.tabs.profile') }}
      </button>

      <button
        v-if="auth.user?.username === 'admin'"
        type="button"
        class="inline-flex items-center gap-2 border-b-2 px-4 py-2.5 text-sm font-medium transition"
        :class="
          activeTab === 'billing'
            ? 'border-blue-600 text-blue-600 dark:border-blue-400 dark:text-blue-400'
            : 'border-transparent text-neutral-600 hover:text-neutral-900 dark:text-neutral-400 dark:hover:text-neutral-200'
        "
        @click="selectTab('billing')"
      >
        <CreditCardIcon class="h-4 w-4" />
        {{ t('settings.tabs.billing') }}
      </button>

      <button
        v-if="auth.user?.username === 'admin'"
        type="button"
        class="inline-flex items-center gap-2 border-b-2 px-4 py-2.5 text-sm font-medium transition"
        :class="
          activeTab === 'import'
            ? 'border-blue-600 text-blue-600 dark:border-blue-400 dark:text-blue-400'
            : 'border-transparent text-neutral-600 hover:text-neutral-900 dark:text-neutral-400 dark:hover:text-neutral-200'
        "
        @click="selectTab('import')"
      >
        <ArrowUpTrayIcon class="h-4 w-4" />
        {{ t('settings.tabs.dataImport') }}
      </button>

      <button
        v-if="auth.user?.username === 'admin'"
        type="button"
        class="inline-flex items-center gap-2 border-b-2 px-4 py-2.5 text-sm font-medium transition"
        :class="
          activeTab === 'traffic'
            ? 'border-blue-600 text-blue-600 dark:border-blue-400 dark:text-blue-400'
            : 'border-transparent text-neutral-600 hover:text-neutral-900 dark:text-neutral-400 dark:hover:text-neutral-200'
        "
        @click="selectTab('traffic')"
      >
        Traffic
      </button>
    </div>

    <!-- Profile Tab -->
    <div v-if="activeTab === 'profile'" class="space-y-6">
      <form
        class="space-y-4 rounded-2xl border border-neutral-200 bg-white p-6 shadow-sm dark:border-neutral-800 dark:bg-neutral-900"
        @submit.prevent="saveProfile"
      >
        <div class="flex flex-wrap items-center justify-between gap-2 border-b border-neutral-100 pb-4 dark:border-neutral-800">
          <div>
            <h2 class="text-base font-semibold text-neutral-900 dark:text-white">{{ t('settings.profile.heading') }}</h2>
            <p class="text-xs text-neutral-500 dark:text-neutral-400">{{ t('settings.profile.subheading') }}</p>
          </div>
          <div class="flex items-center gap-2 text-xs">
            <span class="rounded-full bg-blue-50 px-2.5 py-1 font-medium text-blue-700 dark:bg-blue-950/60 dark:text-blue-300">
              {{ tenantName }}
            </span>
            <span class="rounded-full bg-neutral-100 px-2.5 py-1 font-medium uppercase text-neutral-700 dark:bg-neutral-800 dark:text-neutral-300">
              {{ subscriptionTier }}
            </span>
            <span
              v-if="trialEndsOn"
              class="rounded-full bg-emerald-50 px-2.5 py-1 font-medium text-emerald-700 dark:bg-emerald-950/60 dark:text-emerald-300"
            >
              {{ t('settings.profile.trialUntil', { date: trialEndsOn }) }}
            </span>
          </div>
        </div>

        <div class="grid gap-4 sm:grid-cols-2">
          <div>
            <label class="mb-1 block text-xs font-medium text-neutral-600 dark:text-neutral-400">
              {{ t('settings.profile.username') }}
            </label>
            <input
              :value="auth.user?.username ?? ''"
              disabled
              class="w-full rounded-lg border border-neutral-200 bg-neutral-100 px-3 py-2 text-sm text-neutral-500 dark:border-neutral-700 dark:bg-neutral-800/60 dark:text-neutral-400"
            />
          </div>

          <div>
            <label class="mb-1 block text-xs font-medium text-neutral-600 dark:text-neutral-400">
              {{ t('settings.profile.email') }}
            </label>
            <input
              v-model="email"
              type="email"
              class="w-full rounded-lg border border-neutral-300 bg-white px-3 py-2 text-sm text-neutral-900 focus:border-blue-500 focus:outline-none dark:border-neutral-700 dark:bg-neutral-900 dark:text-white"
            />
          </div>

          <div>
            <label class="mb-1 block text-xs font-medium text-neutral-600 dark:text-neutral-400">
              {{ t('settings.profile.firstName') }}
            </label>
            <input
              v-model="firstName"
              type="text"
              class="w-full rounded-lg border border-neutral-300 bg-white px-3 py-2 text-sm text-neutral-900 focus:border-blue-500 focus:outline-none dark:border-neutral-700 dark:bg-neutral-900 dark:text-white"
            />
          </div>

          <div>
            <label class="mb-1 block text-xs font-medium text-neutral-600 dark:text-neutral-400">
              {{ t('settings.profile.lastName') }}
            </label>
            <input
              v-model="lastName"
              type="text"
              class="w-full rounded-lg border border-neutral-300 bg-white px-3 py-2 text-sm text-neutral-900 focus:border-blue-500 focus:outline-none dark:border-neutral-700 dark:bg-neutral-900 dark:text-white"
            />
          </div>

          <div>
            <label class="mb-1 block text-xs font-medium text-neutral-600 dark:text-neutral-400">
              {{ t('settings.profile.language') }}
            </label>
            <select
              v-model="preferredLocale"
              class="w-full rounded-lg border border-neutral-300 bg-white px-3 py-2 text-sm text-neutral-900 focus:border-blue-500 focus:outline-none dark:border-neutral-700 dark:bg-neutral-900 dark:text-white"
            >
              <option value="tr">Türkçe</option>
              <option value="en">English</option>
            </select>
          </div>
        </div>

        <div v-if="profileError" class="rounded-lg border border-red-200 bg-red-50 px-3 py-2 text-xs text-red-700 dark:border-red-900 dark:bg-red-950/50 dark:text-red-300">
          {{ profileError }}
        </div>
        <div v-if="profileSaved" class="inline-flex items-center gap-1.5 text-xs font-medium text-emerald-600 dark:text-emerald-400">
          <CheckCircleIcon class="h-4 w-4" />
          {{ t('settings.profile.saved') }}
        </div>

        <div class="flex justify-end">
          <button
            type="submit"
            :disabled="isSavingProfile"
            class="rounded-lg bg-blue-600 px-4 py-2 text-sm font-semibold text-white hover:bg-blue-700 disabled:opacity-50"
          >
            {{ isSavingProfile ? t('common.saving') : t('settings.profile.saveBtn') }}
          </button>
        </div>
      </form>

      <!-- Password Change -->
      <form
        class="space-y-4 rounded-2xl border border-neutral-200 bg-white p-6 shadow-sm dark:border-neutral-800 dark:bg-neutral-900"
        @submit.prevent="savePassword"
      >
        <div>
          <h2 class="text-base font-semibold text-neutral-900 dark:text-white">{{ t('settings.password.heading') }}</h2>
          <p class="text-xs text-neutral-500 dark:text-neutral-400">{{ t('settings.password.subheading') }}</p>
        </div>

        <div class="grid gap-4 sm:grid-cols-3">
          <div>
            <label class="mb-1 block text-xs font-medium text-neutral-600 dark:text-neutral-400">
              {{ t('settings.password.current') }}
            </label>
            <input
              v-model="currentPassword"
              type="password"
              autocomplete="current-password"
              class="w-full rounded-lg border border-neutral-300 bg-white px-3 py-2 text-sm text-neutral-900 focus:border-blue-500 focus:outline-none dark:border-neutral-700 dark:bg-neutral-900 dark:text-white"
            />
          </div>
          <div>
            <label class="mb-1 block text-xs font-medium text-neutral-600 dark:text-neutral-400">
              {{ t('settings.password.new') }}
            </label>
            <input
              v-model="newPassword"
              type="password"
              autocomplete="new-password"
              class="w-full rounded-lg border border-neutral-300 bg-white px-3 py-2 text-sm text-neutral-900 focus:border-blue-500 focus:outline-none dark:border-neutral-700 dark:bg-neutral-900 dark:text-white"
            />
          </div>
          <div>
            <label class="mb-1 block text-xs font-medium text-neutral-600 dark:text-neutral-400">
              {{ t('settings.password.confirm') }}
            </label>
            <input
              v-model="confirmPassword"
              type="password"
              autocomplete="new-password"
              class="w-full rounded-lg border border-neutral-300 bg-white px-3 py-2 text-sm text-neutral-900 focus:border-blue-500 focus:outline-none dark:border-neutral-700 dark:bg-neutral-900 dark:text-white"
            />
          </div>
        </div>

        <div v-if="passwordError" class="rounded-lg border border-red-200 bg-red-50 px-3 py-2 text-xs text-red-700 dark:border-red-900 dark:bg-red-950/50 dark:text-red-300">
          {{ passwordError }}
        </div>
        <div v-if="passwordSaved" class="inline-flex items-center gap-1.5 text-xs font-medium text-emerald-600 dark:text-emerald-400">
          <CheckCircleIcon class="h-4 w-4" />
          {{ t('settings.password.saved') }}
        </div>

        <div class="flex justify-end">
          <button
            type="submit"
            :disabled="isSavingPassword"
            class="rounded-lg border border-neutral-300 bg-white px-4 py-2 text-sm font-semibold text-neutral-800 hover:bg-neutral-50 disabled:opacity-50 dark:border-neutral-700 dark:bg-neutral-800 dark:text-neutral-100 dark:hover:bg-neutral-700"
          >
            {{ isSavingPassword ? t('common.saving') : t('settings.password.saveBtn') }}
          </button>
        </div>
      </form>
    </div>

    <!-- Billing Tab -->
    <BillingSettingsPanel v-else-if="activeTab === 'billing' && auth.isOrgAdmin" />

    <!-- Data Import Tab -->
    <div
      v-else-if="activeTab === 'import' && auth.isOrgAdmin"
      class="rounded-2xl border border-neutral-200 bg-white p-6 shadow-sm dark:border-neutral-800 dark:bg-neutral-900"
    >
      <div class="mb-4">
        <h2 class="text-base font-semibold text-neutral-900 dark:text-white">{{ t('dataImport.pageTitle') }}</h2>
        <p class="mt-0.5 text-xs text-neutral-500 dark:text-neutral-400">{{ t('dataImport.pageSubtitle') }}</p>
      </div>
      <DataImportWidget />
    </div>

    <div v-else-if="activeTab === 'traffic' && auth.user?.username === 'admin'" class="rounded-2xl border border-neutral-200 bg-white p-6 shadow-sm dark:border-neutral-800 dark:bg-neutral-900">
      <TrafficAnalyticsPanel />
    </div>
  </div>
</template>
