<script setup lang="ts">
import { CheckCircleIcon, CreditCardIcon, ShieldCheckIcon } from '@heroicons/vue/24/outline'
import { computed, onMounted, ref } from 'vue'
import { useI18n } from 'vue-i18n'
import { useRoute } from 'vue-router'

import { apiClient } from '@/shared/api/client'
import { useAuthStore, type CurrentUser } from '@/shared/stores/auth'

interface BillingPlan {
  key: 'starter' | 'growth' | 'professional' | 'enterprise'
  name_tr: string
  name_en: string
  monthly_price_try: number
  packages: string[]
}

interface BillingHistoryItem {
  id: string
  date: string
  plan: string
  billing_cycle: string
  amount: number
  currency: string
  provider: string
  mode: string
  status: string
}

interface BillingState {
  plan: 'starter' | 'growth' | 'professional' | 'enterprise'
  billing_status: string
  trial_ends_on: string | null
  billing_period_end: string | null
  is_in_trial: boolean
  provider: string
  paddle_configured: boolean
  paddle_client_token?: string
  paddle_environment?: 'sandbox' | 'production'
  subscription_ref: string
  plans: BillingPlan[]
  history: BillingHistoryItem[]
}

declare global {
  interface Window {
    Paddle?: {
      Environment: { set: (env: 'sandbox' | 'production') => void }
      Initialize: (opts: { token: string; eventCallback?: (ev: { name?: string }) => void }) => void
      Checkout: {
        open: (opts: { transactionId: string }) => void
        close: () => void
      }
    }
  }
}

const { t, locale } = useI18n()
const auth = useAuthStore()
const route = useRoute()

const loading = ref(true)
const billing = ref<BillingState | null>(null)
const selectedPlan = ref<'starter' | 'growth' | 'professional' | 'enterprise'>('starter')
const billingCycle = ref<'monthly' | 'annual'>('monthly')

const submitting = ref(false)
const cancelling = ref(false)
const errorMsg = ref('')
const successMsg = ref(route.query.paddle_status === 'success' ? t('settings.billing.paymentSuccess') : '')

let paddleReady = false

function ensurePaddleLoaded(token: string, env: 'sandbox' | 'production'): Promise<boolean> {
  if (!token) return Promise.resolve(false)
  if (paddleReady && window.Paddle) return Promise.resolve(true)
  return new Promise((resolve) => {
    const init = () => {
      if (!window.Paddle) return resolve(false)
      if (env === 'sandbox') {
        window.Paddle.Environment.set('sandbox')
      }
      window.Paddle.Initialize({
        token,
        eventCallback: (ev) => {
          if (ev?.name === 'checkout.completed') {
            window.Paddle?.Checkout.close()
            submitting.value = false
            successMsg.value = t('settings.billing.paymentSuccess')
            setTimeout(() => {
              loadBilling()
              auth.fetchMe()
            }, 1500)
          } else if (ev?.name === 'checkout.closed') {
            submitting.value = false
          }
        },
      })
      paddleReady = true
      resolve(true)
    }
    if (window.Paddle) {
      init()
      return
    }
    const script = document.createElement('script')
    script.src = 'https://cdn.paddle.com/paddle/v2/paddle.js'
    script.async = true
    script.onload = init
    script.onerror = () => resolve(false)
    document.head.appendChild(script)
  })
}

async function loadBilling() {
  loading.value = true
  try {
    const { data } = await apiClient.get<BillingState>('core/billing/')
    billing.value = data
    selectedPlan.value = data.plan || 'starter'
    if (data.paddle_client_token) {
      const ok = await ensurePaddleLoaded(data.paddle_client_token, data.paddle_environment || 'production')
      const ptxn = typeof route.query._ptxn === 'string' ? route.query._ptxn : ''
      if (ok && ptxn && window.Paddle) {
        window.Paddle.Checkout.open({ transactionId: ptxn })
      }
    }
  } finally {
    loading.value = false
  }
}

onMounted(loadBilling)

const selectedPlanObj = computed(() => billing.value?.plans.find((p) => p.key === selectedPlan.value) ?? null)
const isCurrentActivePlan = computed(() => billing.value?.billing_status === 'active' && billing.value?.plan === selectedPlan.value)

const EUR_PRICES: Record<string, number> = {
  starter: 200,
  growth: 200,
  professional: 200,
  enterprise: 200,
}

function planMonthlyPrice(p: { key: string; monthly_price_try: number }) {
  if (locale.value === 'tr') return p.monthly_price_try
  return EUR_PRICES[p.key] ?? Math.round(p.monthly_price_try / 38)
}

const totalAmount = computed(() => {
  const monthly = selectedPlanObj.value ? planMonthlyPrice(selectedPlanObj.value) : 0
  if (billingCycle.value === 'annual') {
    return Math.round(monthly * 12 * 0.8)
  }
  return monthly
})

function formatPrice(val: number) {
  if (locale.value === 'tr') {
    return new Intl.NumberFormat('tr-TR', { maximumFractionDigits: 0 }).format(val) + ' TL'
  }
  return '€' + new Intl.NumberFormat('en-US', { maximumFractionDigits: 0 }).format(val)
}

const addonQty = ref(1)
const buyingAddons = ref(false)

async function buyAddons() {
  errorMsg.value = ''
  successMsg.value = ''
  buyingAddons.value = true
  try {
    const { data } = await apiClient.post<{ mode?: string; checkout_url?: string; quantity?: number }>(
      'core/billing/addons/',
      { quantity: addonQty.value },
    )
    if (data.checkout_url) {
      window.location.href = data.checkout_url
      return
    }
    successMsg.value = locale.value === 'tr'
      ? `+${addonQty.value} ek modül hakkı eklendi.`
      : `Added +${addonQty.value} additional plugin slot(s).`
    await loadBilling()
  } catch (err: unknown) {
    errorMsg.value = (err as { response?: { data?: { detail?: string } } })?.response?.data?.detail || 'Failed to purchase additional plugins.'
  } finally {
    buyingAddons.value = false
  }
}

async function submitPayment() {
  errorMsg.value = ''
  successMsg.value = ''
  submitting.value = true
  try {
    const { data } = await apiClient.post<{
      mode: string
      checkout_url?: string
      transaction_id?: string
      billing?: BillingState
      user?: CurrentUser
    }>('core/billing/subscribe/', {
      plan: selectedPlan.value,
      billing_cycle: billingCycle.value,
    })
    if (data.mode === 'paddle_checkout') {
      if (data.transaction_id && billing.value?.paddle_client_token) {
        const ok = await ensurePaddleLoaded(billing.value.paddle_client_token, billing.value.paddle_environment || 'production')
        if (ok && window.Paddle) {
          window.Paddle.Checkout.open({ transactionId: data.transaction_id })
          return
        }
      }
      if (data.checkout_url) {
        window.location.href = data.checkout_url
        return
      }
    }
    if (data.billing) {
      billing.value = data.billing
    }
    if (data.user) {
      await auth.fetchMe()
    }
    successMsg.value = t('settings.billing.paymentSuccess')
  } catch (err: unknown) {
    const detail = (err as { response?: { data?: { detail?: string } } })?.response?.data?.detail
    errorMsg.value = detail || t('settings.billing.paymentError')
  } finally {
    submitting.value = false
  }
}

async function cancelSubscription() {
  errorMsg.value = ''
  successMsg.value = ''
  cancelling.value = true
  try {
    const { data } = await apiClient.post<BillingState>('core/billing/cancel/')
    billing.value = data
    await auth.fetchMe()
    successMsg.value = t('settings.billing.cancelSuccess')
  } catch (err: unknown) {
    const detail = (err as { response?: { data?: { detail?: string } } })?.response?.data?.detail
    errorMsg.value = detail || t('settings.billing.paymentError')
  } finally {
    cancelling.value = false
  }
}
</script>

<template>
  <div v-if="loading" class="rounded-2xl border border-neutral-200 bg-white p-6 text-sm text-neutral-500 dark:border-neutral-800 dark:bg-neutral-900">
    {{ t('common.loading') }}
  </div>

  <div v-else-if="billing" class="space-y-6">
    <!-- Current Subscription Summary -->
    <div class="rounded-2xl border border-neutral-200 bg-white p-6 shadow-sm dark:border-neutral-800 dark:bg-neutral-900">
      <div class="flex flex-wrap items-center justify-between gap-4">
        <div>
          <div class="flex items-center gap-2">
            <h2 class="text-base font-semibold text-neutral-900 dark:text-white">{{ t('settings.billing.currentHeading') }}</h2>
            <span
              class="rounded-full px-2.5 py-0.5 text-xs font-semibold uppercase"
              :class="
                billing.billing_status === 'active'
                  ? 'bg-emerald-100 text-emerald-800 dark:bg-emerald-950 dark:text-emerald-300'
                  : billing.billing_status === 'cancelled'
                    ? 'bg-red-100 text-red-700 dark:bg-red-950 dark:text-red-300'
                    : 'bg-blue-100 text-blue-700 dark:bg-blue-950 dark:text-blue-300'
              "
            >
              {{ billing.billing_status }}
            </span>
          </div>
          <p class="mt-1 text-xs text-neutral-500 dark:text-neutral-400">
            {{ t('settings.billing.activePlanLabel') }}: <strong class="uppercase text-neutral-800 dark:text-neutral-200">{{ billing.plan }}</strong>
            <span v-if="billing.billing_period_end"> • {{ t('settings.billing.renewsOn', { date: billing.billing_period_end }) }}</span>
            <span v-else-if="billing.trial_ends_on"> • {{ t('settings.profile.trialUntil', { date: billing.trial_ends_on }) }}</span>
          </p>
        </div>

        <button
          v-if="billing.billing_status === 'active'"
          type="button"
          :disabled="cancelling"
          class="rounded-lg border border-red-300 px-3 py-1.5 text-xs font-medium text-red-700 hover:bg-red-50 disabled:opacity-50 dark:border-red-900 dark:text-red-400 dark:hover:bg-red-950/40"
          @click="cancelSubscription"
        >
          {{ t('settings.billing.cancelBtn') }}
        </button>
      </div>
    </div>

    <!-- Plan Selector & Paddle Checkout -->
    <form
      class="space-y-5 rounded-2xl border border-neutral-200 bg-white p-6 shadow-sm dark:border-neutral-800 dark:bg-neutral-900"
      @submit.prevent="submitPayment"
    >
      <div class="flex flex-wrap items-center justify-between gap-3">
        <div>
          <h3 class="text-base font-semibold text-neutral-900 dark:text-white">{{ t('settings.billing.checkoutHeading') }}</h3>
          <p class="text-xs text-neutral-500 dark:text-neutral-400">{{ t('settings.billing.checkoutSubheading') }}</p>
        </div>
        <div class="inline-flex rounded-lg border border-neutral-300 p-0.5 text-xs font-medium dark:border-neutral-700">
          <button
            type="button"
            class="rounded-md px-3 py-1"
            :class="billingCycle === 'monthly' ? 'bg-blue-600 text-white' : 'text-neutral-600 dark:text-neutral-300'"
            @click="billingCycle = 'monthly'"
          >
            {{ t('settings.billing.monthly') }}
          </button>
          <button
            type="button"
            class="rounded-md px-3 py-1"
            :class="billingCycle === 'annual' ? 'bg-blue-600 text-white' : 'text-neutral-600 dark:text-neutral-300'"
            @click="billingCycle = 'annual'"
          >
            {{ t('settings.billing.annualDiscount') }}
          </button>
        </div>
      </div>

      <!-- Base Plan -->
      <div class="grid gap-3 sm:grid-cols-1 max-w-md">
        <button
          v-for="p in billing.plans.filter((x) => x.key === 'starter')"
          :key="p.key"
          type="button"
          class="rounded-xl border p-3.5 text-left transition"
          :class="
            selectedPlan === p.key
              ? 'border-blue-600 bg-blue-50/70 ring-1 ring-blue-600 dark:border-blue-400 dark:bg-blue-950/40'
              : 'border-neutral-200 hover:border-blue-400 dark:border-neutral-700'
          "
          @click="selectedPlan = p.key"
        >
          <div class="text-xs font-semibold text-neutral-900 dark:text-white">
            {{ locale === 'tr' ? 'Temel Paket' : 'Base Plan' }}
          </div>
          <div class="mt-0.5 text-[11px] text-neutral-500 dark:text-neutral-400">
            {{ locale === 'tr' ? '4 Çekirdek Modül + 3 ek modül' : '4 Core Plugins + 3 additional plugins' }}
          </div>
          <div class="mt-1 text-lg font-bold text-blue-600 dark:text-blue-400">
            {{ formatPrice(billingCycle === 'annual' ? Math.round(planMonthlyPrice(p) * 12 * 0.8) : planMonthlyPrice(p)) }}
          </div>
          <div class="mt-0.5 text-[11px] text-neutral-500">
            {{ billingCycle === 'annual' ? t('settings.billing.perYear') : t('settings.billing.perMonth') }}
          </div>
        </button>
      </div>

      <!-- Paddle Hosted Checkout Info -->
      <div class="flex flex-wrap items-center justify-between gap-3 rounded-xl border border-neutral-200 bg-neutral-50/70 p-4 dark:border-neutral-800 dark:bg-neutral-950/40">
        <div class="flex items-center gap-2.5 text-xs text-neutral-700 dark:text-neutral-300">
          <CreditCardIcon class="h-5 w-5 text-blue-600" />
          <div>
            <div class="font-semibold text-neutral-900 dark:text-white">{{ t('settings.billing.paddleTitle') }}</div>
            <div class="text-[11px] text-neutral-500">{{ t('settings.billing.paddleDesc') }}</div>
          </div>
        </div>
        <span class="inline-flex items-center gap-1 rounded bg-emerald-100 px-2.5 py-1 text-[11px] font-medium text-emerald-800 dark:bg-emerald-950 dark:text-emerald-300">
          <ShieldCheckIcon class="h-3.5 w-3.5" />
          {{ billing.paddle_configured ? 'Paddle Billing' : 'Paddle Sandbox Sim' }}
        </span>
      </div>

      <div v-if="errorMsg" class="rounded-lg border border-red-200 bg-red-50 px-3 py-2 text-xs text-red-700 dark:border-red-900 dark:bg-red-950/50 dark:text-red-300">
        {{ errorMsg }}
      </div>
      <div v-if="successMsg" class="inline-flex items-center gap-1.5 text-xs font-medium text-emerald-600 dark:text-emerald-400">
        <CheckCircleIcon class="h-4 w-4" />
        {{ successMsg }}
      </div>

      <div class="flex flex-wrap items-center justify-between gap-3">
        <div class="text-sm font-semibold text-neutral-900 dark:text-white">
          {{ t('settings.billing.totalLabel') }}: {{ formatPrice(totalAmount) }}
        </div>
        <button
          type="submit"
          :disabled="submitting || isCurrentActivePlan"
          class="rounded-lg bg-blue-600 px-5 py-2.5 text-sm font-semibold text-white shadow-sm hover:bg-blue-700 disabled:cursor-not-allowed disabled:opacity-50"
        >
          {{
            isCurrentActivePlan
              ? t('settings.billing.alreadyActiveBtn')
              : submitting
                ? t('settings.billing.processing')
                : t('settings.billing.payBtn')
          }}
        </button>
      </div>
    </form>

    <!-- Additional Plugins -->
    <div class="rounded-2xl border border-neutral-200 bg-white p-6 shadow-sm dark:border-neutral-800 dark:bg-neutral-900">
      <div class="flex flex-wrap items-center justify-between gap-4">
        <div>
          <h3 class="text-base font-semibold text-neutral-900 dark:text-white">
            {{ locale === 'tr' ? 'Ek Modül Satın Al' : 'Additional Plugins' }}
          </h3>
          <p class="mt-1 text-xs text-neutral-500 dark:text-neutral-400">
            {{ locale === 'tr'
              ? `Temel pakete 3 modül dahildir. Mevcut ek modül hakkınız: ${(billing as any).extra_plugin_slots ?? 0} (Toplam: ${(billing as any).max_addons ?? 3})`
              : `Base plan includes 3 add-on plugins. Current extra slots: ${(billing as any).extra_plugin_slots ?? 0} (Total allowed: ${(billing as any).max_addons ?? 3})` }}
          </p>
        </div>
        <div class="flex items-center gap-3">
          <select
            v-model.number="addonQty"
            class="rounded-lg border border-neutral-300 bg-white px-3 py-2 text-sm dark:border-neutral-700 dark:bg-neutral-900"
          >
            <option v-for="n in 5" :key="n" :value="n">
              +{{ n }} {{ locale === 'tr' ? 'Modül' : 'Plugin(s)' }} ({{ formatPrice(n * (locale === 'tr' ? 2000 : 50)) }}/{{ locale === 'tr' ? 'ay' : 'mo' }})
            </option>
          </select>
          <button
            type="button"
            :disabled="buyingAddons"
            class="rounded-lg bg-blue-600 px-4 py-2 text-sm font-semibold text-white shadow-sm hover:bg-blue-700 disabled:opacity-50"
            @click="buyAddons"
          >
            {{ buyingAddons ? t('settings.billing.processing') : (locale === 'tr' ? 'Ek Modül Öde' : 'Pay for Additional Plugins') }}
          </button>
        </div>
      </div>
    </div>

    <!-- Payment History -->
    <div class="rounded-2xl border border-neutral-200 bg-white p-6 shadow-sm dark:border-neutral-800 dark:bg-neutral-900">
      <h3 class="mb-3 text-base font-semibold text-neutral-900 dark:text-white">{{ t('settings.billing.historyHeading') }}</h3>
      <div v-if="!billing.history.length" class="text-xs text-neutral-500">
        {{ t('settings.billing.noHistory') }}
      </div>
      <div v-else class="overflow-x-auto">
        <table class="w-full text-left text-xs">
          <thead>
            <tr class="border-b border-neutral-200 text-neutral-500 dark:border-neutral-800">
              <th class="py-2 pr-3">{{ t('settings.billing.colDate') }}</th>
              <th class="py-2 pr-3">{{ t('settings.billing.colPlan') }}</th>
              <th class="py-2 pr-3">{{ t('settings.billing.colAmount') }}</th>
              <th class="py-2 pr-3">{{ t('settings.billing.colRef') }}</th>
              <th class="py-2">{{ t('settings.billing.colStatus') }}</th>
            </tr>
          </thead>
          <tbody>
            <tr v-for="item in billing.history" :key="item.id" class="border-b border-neutral-100 dark:border-neutral-800/60">
              <td class="py-2 pr-3">{{ item.date }}</td>
              <td class="py-2 pr-3 uppercase">{{ item.plan }} ({{ item.billing_cycle }})</td>
              <td class="py-2 pr-3 font-medium">{{ formatPrice(item.amount) }}</td>
              <td class="py-2 pr-3 font-mono text-[11px] text-neutral-500">{{ item.id }}</td>
              <td class="py-2">
                <span class="rounded bg-emerald-100 px-2 py-0.5 text-[11px] font-medium uppercase text-emerald-800 dark:bg-emerald-950 dark:text-emerald-300">
                  {{ item.status }}
                </span>
              </td>
            </tr>
          </tbody>
        </table>
      </div>
    </div>
  </div>
</template>
