<script setup lang="ts">
import {
  ArchiveBoxIcon,
  BanknotesIcon,
  BookOpenIcon,
  BuildingOffice2Icon,
  CheckCircleIcon,
  CheckIcon,
  ClipboardDocumentCheckIcon,
  ClockIcon,
  CogIcon,
  ComputerDesktopIcon,
  CubeIcon,
  GlobeAltIcon,
  PresentationChartLineIcon,
  PuzzlePieceIcon,
  ShieldCheckIcon,
  ShoppingCartIcon,
  SparklesIcon,
  UserGroupIcon,
  UserPlusIcon,
} from '@heroicons/vue/24/outline'
import { computed, onMounted, reactive, ref } from 'vue'
import { useI18n } from 'vue-i18n'
import { useRouter } from 'vue-router'

import AppLogo from '@/shared/components/AppLogo.vue'
import AppModal from '@/shared/components/AppModal.vue'
import { initGeoLocale, setLocale, SUPPORTED_LOCALES } from '@/shared/i18n'
import { useAuthStore } from '@/shared/stores/auth'
import PublicFooter from './PublicFooter.vue'

import ScreenFrame from './ScreenFrame.vue'
import assistantEn from './images/assistant-en.webp'
import assistantTr from './images/assistant-tr.webp'
import auditEn from './images/audit-en.webp'
import auditTr from './images/audit-tr.webp'
import panelEn from './images/panel-en.webp'
import panelTr from './images/panel-tr.webp'
import pluginsEn from './images/plugins-en.webp'
import pluginsTr from './images/plugins-tr.webp'

// The public homepage: what ERPIntel is, what it does today, the plans, and
// what's still to come. It is the only page a visitor sees without signing
// in, and it brings its own layout (the route is `bare` -- see App.vue).
//
// Everything said here is meant to be true of the product as it is: the
// "Available today" list is what's built, and anything that isn't
// (e-documents, migration connectors, agents) is under "Coming next". Keep
// it that way when either list changes.
//
// The screenshots are of the real application with sample data, one set per
// language (see ./images/README.md for how they're regenerated).
const { t, tm, rt, locale } = useI18n()

const images = computed(() =>
  locale.value === 'tr'
    ? { panel: panelTr, assistant: assistantTr, audit: auditTr, plugins: pluginsTr }
    : { panel: panelEn, assistant: assistantEn, audit: auditEn, plugins: pluginsEn },
)

const sections = ['modules', 'assistant', 'control', 'plans', 'roadmap', 'faq'] as const

// One card per plugin, in the app's own order -- twelve, matching the
// "12 plugins" figure above.
const modules = [
  { key: 'companies', icon: BuildingOffice2Icon },
  { key: 'ledger', icon: BookOpenIcon },
  { key: 'receivables', icon: BanknotesIcon },
  { key: 'catalog', icon: CubeIcon },
  { key: 'inventory', icon: ArchiveBoxIcon },
  { key: 'purchasing', icon: ShoppingCartIcon },
  { key: 'sales', icon: UserPlusIcon },
  { key: 'manufacturing', icon: CogIcon },
  { key: 'hr', icon: UserGroupIcon },
  { key: 'pos', icon: ComputerDesktopIcon },
  { key: 'ecommerce', icon: GlobeAltIcon },
  { key: 'bi', icon: PresentationChartLineIcon },
]

// List-shaped copy lives in the locale files as arrays; `tm` returns the raw
// message tree and `rt` renders each string in it.
interface Titled {
  title: string
  body: string
}
interface Tier {
  key?: string
  name: string
  audience: string
  price: string
  features: string[]
}
const router = useRouter()
const auth = useAuthStore()

const showSignupModal = ref(false)
const signupForm = reactive({
  company_name: '',
  username: '',
  email: '',
  password: '',
  password_confirm: '',
  plan: 'starter',
})
const signupError = ref('')
const signingUp = ref(false)
const signupDone = ref(false)
const signupEmailSent = ref(false)

function openSignup(planKey = 'starter') {
  signupError.value = ''
  signupDone.value = false
  signupEmailSent.value = false
  signupForm.plan = planKey
  showSignupModal.value = true
}

async function submitSignup() {
  signupError.value = ''
  if (signupForm.password !== signupForm.password_confirm) {
    signupError.value = t('landing.signup.passwordMismatch')
    return
  }
  signingUp.value = true
  try {
    const res = await auth.signup({
      company_name: signupForm.company_name,
      username: signupForm.username,
      email: signupForm.email,
      password: signupForm.password,
      plan: signupForm.plan,
    })
    signupDone.value = true
    signupEmailSent.value = Boolean(res.email_sent)
  } catch (e: any) {
    const data = e?.response?.data
    signupError.value =
      data?.company_name?.[0] ??
      data?.username?.[0] ??
      data?.email?.[0] ??
      data?.password?.[0] ??
      data?.detail ??
      t('landing.signup.error')
  } finally {
    signingUp.value = false
  }
}

function proceedToSetup() {
  showSignupModal.value = false
  router.push({ name: 'setup' })
}
const facts = computed(() => tm('landing.facts') as { value: string; label: string }[])
const assistantPoints = computed(() => tm('landing.assistant.points') as Titled[])
const assistantExamples = computed(() => tm('landing.assistant.examples') as string[])
const safetySteps = computed(() => tm('landing.safety.steps') as Titled[])
const migrationSources = computed(() => tm('landing.migration.sources') as string[])
const migrationSteps = computed(() => tm('landing.migration.steps') as Titled[])
const tiers = computed(() => tm('landing.plans.tiers') as Tier[])

const REGIONAL_PRICES: Record<'tr' | 'eu' | 'global', readonly string[]> = {
  tr: ['10.000 TL'],
  eu: ['€200'],
  global: ['$200'],
}

function tierPrice(tier: Tier, index: number): string {
  const region = locale.value === 'tr' ? 'tr' : 'eu'
  return REGIONAL_PRICES[region][index] ?? rt(tier.price)
}

onMounted(() => {
  void initGeoLocale()
})
const todayItems = computed(() => tm('landing.roadmap.today.items') as string[])
const nextItems = computed(() => tm('landing.roadmap.next.items') as string[])
const faqItems = computed(() => tm('landing.faq.items') as { q: string; a: string }[])

// The plan most OSB factories land on (Category 2: 15-40 users).
const HIGHLIGHTED_TIER = 2

const container = 'mx-auto w-full max-w-6xl px-5 sm:px-8'
// Side-by-side sections give the screenshot the wider column: it's a full
// application screen and needs the room to stay legible.
const textThenImage = 'lg:grid-cols-[minmax(0,5fr)_minmax(0,7fr)]'
const imageThenText = 'lg:grid-cols-[minmax(0,7fr)_minmax(0,5fr)]'
const eyebrow = 'text-sm font-semibold uppercase tracking-wide text-blue-700 dark:text-blue-400'
const heading = 'mt-2 text-3xl font-semibold tracking-tight text-neutral-900 sm:text-4xl dark:text-neutral-50'
const lead = 'mt-4 text-lg text-neutral-600 dark:text-neutral-400'
const primaryButton = 'inline-flex items-center justify-center rounded-lg bg-blue-600 px-5 py-2.5 text-sm font-semibold text-white shadow-sm hover:bg-blue-700'
const secondaryButton =
  'inline-flex items-center justify-center rounded-lg border border-neutral-300 bg-white px-5 py-2.5 text-sm font-semibold text-neutral-800 hover:bg-neutral-50 dark:border-neutral-700 dark:bg-neutral-900 dark:text-neutral-200 dark:hover:bg-neutral-800'
</script>

<template>
  <div class="text-neutral-800 dark:text-neutral-200">
    <!-- ================================================================ Nav -->
    <header class="sticky top-0 z-30 border-b border-neutral-200/80 bg-white/85 backdrop-blur dark:border-neutral-800/80 dark:bg-neutral-950/85">
      <div :class="[container, 'flex h-16 items-center justify-between gap-4']">
        <a href="#top" aria-label="ERPIntel"><AppLogo size="md" /></a>
        <nav class="hidden items-center gap-6 lg:flex" aria-label="Sections">
          <a
            v-for="section in sections"
            :key="section"
            :href="`#${section}`"
            class="text-sm font-medium text-neutral-600 hover:text-neutral-900 dark:text-neutral-400 dark:hover:text-neutral-100"
          >
            {{ t(`landing.nav.${section}`) }}
          </a>
          <RouterLink
            :to="{ name: 'contact' }"
            class="text-sm font-medium text-neutral-600 hover:text-neutral-900 dark:text-neutral-400 dark:hover:text-neutral-100"
          >
            {{ t('legal.contactPage.title') }}
          </RouterLink>
        </nav>
        <div class="flex items-center gap-3">
          <select
            aria-label="Language"
            class="rounded-lg border border-neutral-300 bg-white px-2.5 py-1.5 text-xs font-semibold text-neutral-700 dark:border-neutral-700 dark:bg-neutral-900 dark:text-neutral-200"
            :value="locale"
            @change="setLocale(($event.target as HTMLSelectElement).value)"
          >
            <option v-for="opt in SUPPORTED_LOCALES" :key="opt.code" :value="opt.code">
              {{ opt.label }}
            </option>
          </select>
          <RouterLink :to="{ name: 'login' }" :class="[secondaryButton, '!px-4 !py-2']">{{ t('landing.nav.signIn') }}</RouterLink>
          <button type="button" :class="[primaryButton, '!px-4 !py-2']" @click="openSignup('starter')">{{ t('landing.nav.signUp') }}</button>
        </div>
      </div>
    </header>

    <main id="top">
      <!-- ============================================================= Hero -->
      <section class="relative overflow-hidden border-b border-neutral-200 bg-gradient-to-b from-blue-50 via-white to-white dark:border-neutral-800 dark:from-blue-950/40 dark:via-neutral-950 dark:to-neutral-950">
        <div :class="[container, 'pb-16 pt-16 sm:pt-24']">
          <div class="mx-auto max-w-3xl text-center">
            <p :class="eyebrow">{{ t('landing.hero.eyebrow') }}</p>
            <h1 class="mt-3 text-4xl font-semibold tracking-tight text-neutral-900 sm:text-5xl sm:leading-[1.1] dark:text-neutral-50">
              {{ t('landing.hero.title') }}
            </h1>
            <p class="mt-5 text-lg text-neutral-600 sm:text-xl dark:text-neutral-400">{{ t('landing.hero.body') }}</p>
            <div class="mt-8 flex flex-wrap items-center justify-center gap-3">
              <button type="button" :class="primaryButton" @click="openSignup('starter')">{{ t('landing.hero.primary') }}</button>
              <a href="#plans" :class="secondaryButton">{{ t('landing.hero.secondary') }}</a>
            </div>
          </div>
          <ScreenFrame class="mx-auto mt-14 max-w-5xl" :src="images.panel" :alt="t('landing.hero.imageAlt')" eager />
          <p class="mt-3 text-center text-xs text-neutral-500">{{ t('landing.hero.imageNote') }}</p>
        </div>
      </section>

      <!-- ============================================================ Facts -->
      <section class="border-b border-neutral-200 dark:border-neutral-800">
        <dl :class="[container, 'grid grid-cols-2 gap-y-8 py-10 lg:grid-cols-4']">
          <div v-for="fact in facts" :key="rt(fact.label)" class="px-2 text-center">
            <dt class="sr-only">{{ rt(fact.label) }}</dt>
            <dd class="text-3xl font-semibold tracking-tight text-neutral-900 dark:text-neutral-50">{{ rt(fact.value) }}</dd>
            <dd class="mt-1 text-sm text-neutral-600 dark:text-neutral-400">{{ rt(fact.label) }}</dd>
          </div>
        </dl>
      </section>

      <!-- ========================================================== Modules -->
      <section id="modules" class="scroll-mt-16 py-20">
        <div :class="container">
          <div class="max-w-3xl">
            <p :class="eyebrow">{{ t('landing.nav.modules') }}</p>
            <h2 :class="heading">{{ t('landing.modules.title') }}</h2>
            <p :class="lead">{{ t('landing.modules.body') }}</p>
          </div>
          <ul class="mt-12 grid grid-cols-1 gap-5 sm:grid-cols-2 lg:grid-cols-3">
            <li
              v-for="module in modules"
              :key="module.key"
              class="rounded-xl border border-neutral-200 bg-white p-5 dark:border-neutral-800 dark:bg-neutral-900"
            >
              <span class="flex h-10 w-10 items-center justify-center rounded-lg bg-blue-50 text-blue-700 dark:bg-blue-950 dark:text-blue-300">
                <component :is="module.icon" class="h-5 w-5" />
              </span>
              <h3 class="mt-4 text-base font-semibold text-neutral-900 dark:text-neutral-100">{{ t(`landing.modules.items.${module.key}.title`) }}</h3>
              <p class="mt-1.5 text-sm leading-relaxed text-neutral-600 dark:text-neutral-400">{{ t(`landing.modules.items.${module.key}.body`) }}</p>
            </li>
          </ul>
        </div>
      </section>

      <!-- ======================================================== Assistant -->
      <section id="assistant" class="scroll-mt-16 border-y border-neutral-200 bg-neutral-50 py-20 dark:border-neutral-800 dark:bg-neutral-900/40">
        <div :class="[container, 'grid grid-cols-1 items-center gap-12', textThenImage]">
          <div>
            <p :class="[eyebrow, 'flex items-center gap-1.5']"><SparklesIcon class="h-4 w-4" />{{ t('landing.assistant.eyebrow') }}</p>
            <h2 :class="heading">{{ t('landing.assistant.title') }}</h2>
            <p :class="lead">{{ t('landing.assistant.body') }}</p>
            <ul class="mt-8 space-y-6">
              <li v-for="point in assistantPoints" :key="rt(point.title)" class="flex gap-3">
                <CheckCircleIcon class="mt-0.5 h-6 w-6 shrink-0 text-blue-600 dark:text-blue-400" />
                <div>
                  <h3 class="font-semibold text-neutral-900 dark:text-neutral-100">{{ rt(point.title) }}</h3>
                  <p class="mt-1 text-sm leading-relaxed text-neutral-600 dark:text-neutral-400">{{ rt(point.body) }}</p>
                </div>
              </li>
            </ul>
            <p class="mt-8 text-sm font-medium text-neutral-500">{{ t('landing.assistant.examplesTitle') }}</p>
            <ul class="mt-3 flex flex-wrap gap-2">
              <li
                v-for="example in assistantExamples"
                :key="rt(example)"
                class="rounded-full border border-neutral-300 bg-white px-3 py-1.5 text-sm text-neutral-700 dark:border-neutral-700 dark:bg-neutral-900 dark:text-neutral-300"
              >
                {{ rt(example) }}
              </li>
            </ul>
          </div>
          <ScreenFrame :src="images.assistant" :alt="t('landing.assistant.imageAlt')" />
        </div>
      </section>

      <!-- ========================================================== Control -->
      <section id="control" class="scroll-mt-16 py-20">
        <div :class="container">
          <div class="max-w-3xl">
            <p :class="eyebrow">{{ t('landing.control.eyebrow') }}</p>
            <h2 :class="heading">{{ t('landing.control.title') }}</h2>
          </div>

          <div class="mt-14 grid grid-cols-1 items-center gap-12" :class="imageThenText">
            <ScreenFrame :src="images.audit" :alt="t('landing.control.audit.imageAlt')" />
            <div class="space-y-10">
              <div class="flex gap-4">
                <span class="flex h-10 w-10 shrink-0 items-center justify-center rounded-lg bg-blue-50 text-blue-700 dark:bg-blue-950 dark:text-blue-300">
                  <ClipboardDocumentCheckIcon class="h-5 w-5" />
                </span>
                <div>
                  <h3 class="text-lg font-semibold text-neutral-900 dark:text-neutral-100">{{ t('landing.control.audit.title') }}</h3>
                  <p class="mt-1.5 leading-relaxed text-neutral-600 dark:text-neutral-400">{{ t('landing.control.audit.body') }}</p>
                </div>
              </div>
              <div class="flex gap-4">
                <span class="flex h-10 w-10 shrink-0 items-center justify-center rounded-lg bg-blue-50 text-blue-700 dark:bg-blue-950 dark:text-blue-300">
                  <ShieldCheckIcon class="h-5 w-5" />
                </span>
                <div>
                  <h3 class="text-lg font-semibold text-neutral-900 dark:text-neutral-100">{{ t('landing.control.permissions.title') }}</h3>
                  <p class="mt-1.5 leading-relaxed text-neutral-600 dark:text-neutral-400">{{ t('landing.control.permissions.body') }}</p>
                </div>
              </div>
            </div>
          </div>

          <div class="mt-20 grid grid-cols-1 items-center gap-12" :class="textThenImage">
            <div class="flex gap-4 lg:order-1">
              <span class="flex h-10 w-10 shrink-0 items-center justify-center rounded-lg bg-blue-50 text-blue-700 dark:bg-blue-950 dark:text-blue-300">
                <PuzzlePieceIcon class="h-5 w-5" />
              </span>
              <div>
                <h3 class="text-lg font-semibold text-neutral-900 dark:text-neutral-100">{{ t('landing.control.plugins.title') }}</h3>
                <p class="mt-1.5 leading-relaxed text-neutral-600 dark:text-neutral-400">{{ t('landing.control.plugins.body') }}</p>
              </div>
            </div>
            <ScreenFrame class="lg:order-2" :src="images.plugins" :alt="t('landing.control.plugins.imageAlt')" />
          </div>
        </div>
      </section>

      <!-- =========================================================== Safety -->
      <section class="border-y border-neutral-200 bg-neutral-50 py-20 dark:border-neutral-800 dark:bg-neutral-900/40">
        <div :class="container">
          <h2 :class="[heading, 'mt-0 max-w-3xl']">{{ t('landing.safety.title') }}</h2>
          <ol class="mt-12 grid grid-cols-1 gap-6 sm:grid-cols-2 lg:grid-cols-4">
            <li v-for="(step, index) in safetySteps" :key="rt(step.title)" class="rounded-xl border border-neutral-200 bg-white p-5 dark:border-neutral-800 dark:bg-neutral-900">
              <span class="flex h-8 w-8 items-center justify-center rounded-full bg-blue-600 text-sm font-semibold text-white">{{ index + 1 }}</span>
              <h3 class="mt-4 font-semibold text-neutral-900 dark:text-neutral-100">{{ rt(step.title) }}</h3>
              <p class="mt-1.5 text-sm leading-relaxed text-neutral-600 dark:text-neutral-400">{{ rt(step.body) }}</p>
            </li>
          </ol>
        </div>
      </section>

      <!-- ====================================================== Data Import -->
      <section id="migration" class="scroll-mt-16 border-b border-neutral-200 bg-neutral-50 py-20 dark:border-neutral-800 dark:bg-neutral-900/40">
        <div :class="container">
          <div class="mx-auto max-w-3xl text-center">
            <p :class="eyebrow">{{ t('landing.migration.eyebrow') }}</p>
            <h2 :class="heading">{{ t('landing.migration.title') }}</h2>
            <p :class="lead">{{ t('landing.migration.body') }}</p>
            <div class="mt-6 flex flex-wrap justify-center gap-2">
              <span
                v-for="src in migrationSources"
                :key="rt(src)"
                class="rounded-full border border-neutral-200 bg-white px-3.5 py-1 text-xs font-semibold text-neutral-700 shadow-sm dark:border-neutral-700 dark:bg-neutral-900 dark:text-neutral-200"
              >
                {{ rt(src) }}
              </span>
            </div>
          </div>

          <div class="mt-10 grid grid-cols-1 gap-6 md:grid-cols-3">
            <div
              v-for="step in migrationSteps"
              :key="rt(step.title)"
              class="rounded-xl border border-neutral-200 bg-white p-6 shadow-sm dark:border-neutral-800 dark:bg-neutral-900"
            >
              <h3 class="text-base font-semibold text-neutral-900 dark:text-neutral-100">{{ rt(step.title) }}</h3>
              <p class="mt-2 text-sm leading-relaxed text-neutral-600 dark:text-neutral-400">{{ rt(step.body) }}</p>
            </div>
          </div>
        </div>
      </section>

      <!-- ============================================================ Plans -->
      <section id="plans" class="scroll-mt-16 py-20">
        <div :class="container">
          <div class="mx-auto max-w-3xl text-center">
            <p :class="eyebrow">{{ t('landing.plans.eyebrow') }}</p>
            <h2 :class="heading">{{ t('landing.plans.title') }}</h2>
            <p :class="lead">{{ t('landing.plans.body') }}</p>
          </div>
          <div class="mx-auto mt-12 grid max-w-4xl grid-cols-1 gap-6 md:grid-cols-2">
            <div class="relative flex flex-col rounded-xl border border-blue-600 bg-white p-6 shadow-lg ring-1 ring-blue-600 dark:bg-neutral-900">
              <span class="absolute -top-3 left-6 rounded-full bg-blue-600 px-2.5 py-0.5 text-xs font-semibold text-white">
                {{ locale === 'tr' ? 'Tek Paket · Tüm Temel Modüller' : 'Single Base Plan' }}
              </span>
              <h3 class="text-lg font-semibold text-neutral-900 dark:text-neutral-100">
                {{ locale === 'tr' ? 'ERPIntel Base (4 Çekirdek + 3 Seçmeli Modül)' : 'ERPIntel Base (4 Core + 3 Add-on Plugins)' }}
              </h3>
              <p class="mt-1 text-sm text-neutral-600 dark:text-neutral-400">
                {{ locale === 'tr' ? 'İhtiyacınız olan 3 ek modülü seçin, hemen başlayın.' : 'Pick any 3 add-on plugins on top of the 4 core modules.' }}
              </p>
              <p class="mt-5 text-3xl font-semibold tracking-tight text-neutral-900 dark:text-neutral-50">
                {{ locale === 'tr' ? '10.000 TL' : '€200' }}
                <span class="text-sm font-normal text-neutral-500">{{ locale === 'tr' ? '/ ay' : '/ month' }}</span>
              </p>
              <ul class="mt-6 flex-1 space-y-2.5 border-t border-neutral-200 pt-5 text-sm dark:border-neutral-800">
                <li class="flex gap-2.5">
                  <CheckIcon class="mt-0.5 h-4 w-4 shrink-0 text-blue-600 dark:text-blue-400" />
                  <span class="text-neutral-700 dark:text-neutral-300">
                    {{ locale === 'tr' ? '4 Çekirdek Modül: Çoklu Şirket, Genel Muhasebe, Cari (Alacak/Borç), Ürün Kataloğu' : '4 Core Plugins: Multi-Entity, General Ledger, AR/AP, Item Catalog' }}
                  </span>
                </li>
                <li class="flex gap-2.5">
                  <CheckIcon class="mt-0.5 h-4 w-4 shrink-0 text-blue-600 dark:text-blue-400" />
                  <span class="text-neutral-700 dark:text-neutral-300">
                    {{ locale === 'tr' ? '3 Ek Modül Dahil (Stok, Satın Alma, Satış/CRM, Üretim/MRP, İK/Bordro, POS, E-Ticaret, BI arasından)' : '3 Add-on Plugins Included (choose from Inventory, Purchasing, Sales/CRM, Manufacturing, HR/Payroll, POS, E-Commerce, BI)' }}
                  </span>
                </li>
                <li class="flex gap-2.5">
                  <CheckIcon class="mt-0.5 h-4 w-4 shrink-0 text-blue-600 dark:text-blue-400" />
                  <span class="text-neutral-700 dark:text-neutral-300">
                    {{ locale === 'tr' ? 'Yapay Zekâ Asistanı ve 1 Günde Veri Aktarımı dahil' : 'AI Assistant & 1-Day Data Import included' }}
                  </span>
                </li>
              </ul>
              <button type="button" class="mt-6 w-full" :class="primaryButton" @click="openSignup('starter')">
                {{ t('landing.plans.cta') }}
              </button>
            </div>

            <div class="flex flex-col rounded-xl border border-neutral-200 bg-white p-6 dark:border-neutral-800 dark:bg-neutral-900">
              <h3 class="text-lg font-semibold text-neutral-900 dark:text-neutral-100">
                {{ locale === 'tr' ? 'Ek Modül Fiyatlandırması' : 'Additional Plugins' }}
              </h3>
              <p class="mt-1 text-sm text-neutral-600 dark:text-neutral-400">
                {{ locale === 'tr' ? '3 seçmeli modülün üzerine istediğiniz zaman ekleyin.' : 'Add more plugins anytime beyond the 3 included.' }}
              </p>
              <p class="mt-5 text-3xl font-semibold tracking-tight text-neutral-900 dark:text-neutral-50">
                +{{ locale === 'tr' ? '2.000 TL' : '€50' }}
                <span class="text-sm font-normal text-neutral-500">{{ locale === 'tr' ? '/ modül / ay' : '/ plugin / month' }}</span>
              </p>
              <ul class="mt-6 flex-1 space-y-2 border-t border-neutral-200 pt-5 text-sm text-neutral-700 dark:border-neutral-800 dark:text-neutral-300">
                <li>• Inventory / WMS</li>
                <li>• Purchasing</li>
                <li>• Sales &amp; CRM</li>
                <li>• Manufacturing / MRP</li>
                <li>• HR &amp; Payroll</li>
                <li>• POS, E-Commerce, BI Analytics</li>
              </ul>
            </div>
          </div>
          <p class="mt-8 text-center text-sm text-neutral-600 dark:text-neutral-400">{{ t('landing.plans.addOn') }}</p>
          <p class="mt-2 text-center text-xs text-neutral-500">{{ t('landing.plans.indicative') }}</p>
        </div>
      </section>

      <!-- ========================================================== Roadmap -->
      <section id="roadmap" class="scroll-mt-16 border-y border-neutral-200 bg-neutral-50 py-20 dark:border-neutral-800 dark:bg-neutral-900/40">
        <div :class="container">
          <div class="max-w-3xl">
            <p :class="eyebrow">{{ t('landing.roadmap.eyebrow') }}</p>
            <h2 :class="heading">{{ t('landing.roadmap.title') }}</h2>
            <p :class="lead">{{ t('landing.roadmap.body') }}</p>
          </div>
          <div class="mt-12 grid grid-cols-1 gap-6 lg:grid-cols-2">
            <div class="rounded-xl border border-neutral-200 bg-white p-6 dark:border-neutral-800 dark:bg-neutral-900">
              <h3 class="flex items-center gap-2 text-lg font-semibold text-neutral-900 dark:text-neutral-100">
                <CheckCircleIcon class="h-6 w-6 text-green-600 dark:text-green-500" />{{ t('landing.roadmap.today.title') }}
              </h3>
              <ul class="mt-5 space-y-3">
                <li v-for="item in todayItems" :key="rt(item)" class="flex gap-2.5 text-neutral-700 dark:text-neutral-300">
                  <CheckIcon class="mt-1 h-4 w-4 shrink-0 text-green-600 dark:text-green-500" />{{ rt(item) }}
                </li>
              </ul>
            </div>
            <div class="rounded-xl border border-dashed border-neutral-300 bg-white p-6 dark:border-neutral-700 dark:bg-neutral-900">
              <h3 class="flex items-center gap-2 text-lg font-semibold text-neutral-900 dark:text-neutral-100">
                <ClockIcon class="h-6 w-6 text-neutral-500" />{{ t('landing.roadmap.next.title') }}
              </h3>
              <ul class="mt-5 space-y-3">
                <li v-for="item in nextItems" :key="rt(item)" class="flex gap-2.5 text-neutral-700 dark:text-neutral-300">
                  <span class="mt-2 h-1.5 w-1.5 shrink-0 rounded-full bg-neutral-400" />{{ rt(item) }}
                </li>
              </ul>
            </div>
          </div>
        </div>
      </section>

      <!-- ============================================================== FAQ -->
      <section id="faq" class="scroll-mt-16 py-20">
        <div :class="[container, 'max-w-3xl']">
          <h2 :class="[heading, 'mt-0']">{{ t('landing.faq.title') }}</h2>
          <div class="mt-8 divide-y divide-neutral-200 border-y border-neutral-200 dark:divide-neutral-800 dark:border-neutral-800">
            <details v-for="item in faqItems" :key="rt(item.q)" class="group py-4">
              <summary class="flex cursor-pointer list-none items-center justify-between gap-4 font-medium text-neutral-900 dark:text-neutral-100">
                {{ rt(item.q) }}
                <span class="text-xl leading-none text-neutral-400 transition-transform group-open:rotate-45" aria-hidden="true">+</span>
              </summary>
              <p class="mt-3 leading-relaxed text-neutral-600 dark:text-neutral-400">{{ rt(item.a) }}</p>
            </details>
          </div>
        </div>
      </section>
    </main>

    <PublicFooter />

    <AppModal v-if="showSignupModal" :title="t('landing.signup.title')" @close="showSignupModal = false">
      <div v-if="signupDone" class="space-y-4">
        <div class="rounded-lg border border-emerald-200 bg-emerald-50 p-4 text-sm text-emerald-900 dark:border-emerald-800 dark:bg-emerald-950/40 dark:text-emerald-200">
          <p class="font-semibold">{{ t('landing.signup.createdTitle') }}</p>
          <p class="mt-1 text-xs">
            {{ t('landing.signup.emailSentNotice', { email: signupForm.email }) }}
          </p>
        </div>
        <div class="flex justify-end gap-2 pt-2">
          <button type="button" class="rounded bg-blue-600 px-4 py-2 text-sm font-semibold text-white hover:bg-blue-700" @click="proceedToSetup">
            {{ t('landing.signup.continueSetup') }}
          </button>
        </div>
      </div>

      <form v-else class="space-y-3" @submit.prevent="submitSignup">
        <p class="text-xs text-neutral-500">{{ t('landing.signup.subtitle') }}</p>
        <div>
          <label class="mb-1 block text-xs text-neutral-500">{{ t('landing.signup.companyName') }}</label>
          <input v-model="signupForm.company_name" required class="w-full rounded border border-neutral-300 px-2.5 py-1.5 text-sm dark:border-neutral-700 dark:bg-neutral-800" />
        </div>
        <div class="grid grid-cols-2 gap-2">
          <div>
            <label class="mb-1 block text-xs text-neutral-500">{{ t('landing.signup.username') }}</label>
            <input v-model="signupForm.username" required class="w-full rounded border border-neutral-300 px-2.5 py-1.5 text-sm dark:border-neutral-700 dark:bg-neutral-800" />
          </div>
          <div>
            <label class="mb-1 block text-xs text-neutral-500">{{ t('landing.signup.email') }}</label>
            <input v-model="signupForm.email" type="email" required class="w-full rounded border border-neutral-300 px-2.5 py-1.5 text-sm dark:border-neutral-700 dark:bg-neutral-800" />
          </div>
        </div>
        <div class="grid grid-cols-2 gap-2">
          <div>
            <label class="mb-1 block text-xs text-neutral-500">{{ t('landing.signup.password') }}</label>
            <input v-model="signupForm.password" type="password" minlength="6" required class="w-full rounded border border-neutral-300 px-2.5 py-1.5 text-sm dark:border-neutral-700 dark:bg-neutral-800" />
          </div>
          <div>
            <label class="mb-1 block text-xs text-neutral-500">{{ t('landing.signup.passwordConfirm') }}</label>
            <input v-model="signupForm.password_confirm" type="password" minlength="6" required class="w-full rounded border border-neutral-300 px-2.5 py-1.5 text-sm dark:border-neutral-700 dark:bg-neutral-800" />
          </div>
        </div>
        <div>
          <label class="mb-1 block text-xs text-neutral-500">{{ t('landing.signup.plan') }}</label>
          <select v-model="signupForm.plan" class="w-full rounded border border-neutral-300 px-2.5 py-1.5 text-sm dark:border-neutral-700 dark:bg-neutral-800">
            <option v-for="tier in tiers" :key="rt(tier.name)" :value="tier.key ? rt(tier.key) : 'starter'">
              {{ rt(tier.name) }}
            </option>
          </select>
        </div>
        <p v-if="signupError" class="text-sm text-red-600">{{ signupError }}</p>
        <div class="flex justify-end gap-2 pt-2">
          <button type="button" class="rounded border border-neutral-300 px-3 py-1.5 text-sm dark:border-neutral-700" @click="showSignupModal = false">{{ t('common.cancel') }}</button>
          <button type="submit" :disabled="signingUp" class="rounded bg-blue-600 px-4 py-1.5 text-sm font-semibold text-white hover:bg-blue-700 disabled:opacity-50">
            {{ signingUp ? t('landing.signup.submitting') : t('landing.signup.submit') }}
          </button>
        </div>
      </form>
    </AppModal>
  </div>
</template>
