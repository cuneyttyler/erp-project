import { ref } from 'vue'
import { createI18n } from 'vue-i18n'

import en from './locales/en.json'
import tr from './locales/tr.json'

export interface LocaleOption {
  code: string
  label: string
}

export const SUPPORTED_LOCALES: readonly LocaleOption[] = [
  { code: 'tr', label: 'TR — Türkçe' },
  { code: 'en', label: 'EN — English' },
  { code: 'de', label: 'DE — Deutsch' },
  { code: 'fr', label: 'FR — Français' },
  { code: 'es', label: 'ES — Español' },
  { code: 'it', label: 'IT — Italiano' },
  { code: 'pt', label: 'PT — Português' },
  { code: 'nl', label: 'NL — Nederlands' },
  { code: 'pl', label: 'PL — Polski' },
  { code: 'ro', label: 'RO — Română' },
  { code: 'cs', label: 'CS — Čeština' },
  { code: 'sk', label: 'SK — Slovenčina' },
  { code: 'hu', label: 'HU — Magyar' },
  { code: 'el', label: 'EL — Ελληνικά' },
  { code: 'bg', label: 'BG — Български' },
  { code: 'hr', label: 'HR — Hrvatski' },
  { code: 'sv', label: 'SV — Svenska' },
  { code: 'da', label: 'DA — Dansk' },
  { code: 'nb', label: 'NB — Norsk' },
  { code: 'fi', label: 'FI — Suomi' },
  { code: 'uk', label: 'UK — Українська' },
  { code: 'et', label: 'ET — Eesti' },
  { code: 'lv', label: 'LV — Latviešu' },
  { code: 'lt', label: 'LT — Lietuvių' },
  { code: 'sl', label: 'SL — Slovenščina' },
  { code: 'sq', label: 'SQ — Shqip' },
  { code: 'mk', label: 'MK — Македонски' },
  { code: 'is', label: 'IS — Íslenska' },
] as const

export type SupportedLocale = (typeof SUPPORTED_LOCALES)[number]['code']
export type PricingRegion = 'tr' | 'eu' | 'global'

const SUPPORTED_CODES = new Set(SUPPORTED_LOCALES.map((l) => l.code))
const loadedLocales = new Set<string>(['tr', 'en'])

const lazyLocaleModules = import.meta.glob<{ default: Record<string, unknown> }>([
  './locales/*.json',
  '!./locales/en.json',
  '!./locales/tr.json',
])

const savedLocale = localStorage.getItem('locale')
const initialLocale = savedLocale && (savedLocale === 'tr' || savedLocale === 'en') ? savedLocale : 'tr'

// Turkish and English are statically bundled; all European locales load on demand.
export const i18n = createI18n({
  legacy: false,
  locale: initialLocale,
  fallbackLocale: 'en',
  messages: { tr, en },
})

export const pricingRegion = ref<PricingRegion>('tr')
export const detectedCountry = ref<string>('')

// Keep <html lang> in step with the UI language from the first paint, not
// only after a switch: CSS `uppercase` follows it, and English text
// uppercased under lang="tr" comes out with dotted capitals ("FİNANCE").
document.documentElement.setAttribute('lang', i18n.global.locale.value)

export async function setLocale(locale: string, persist = true): Promise<void> {
  const target = SUPPORTED_CODES.has(locale) ? locale : 'en'
  if (!loadedLocales.has(target)) {
    const loader = lazyLocaleModules[`./locales/${target}.json`]
    if (loader) {
      const mod = await loader()
      i18n.global.setLocaleMessage(target, mod.default as any)
      loadedLocales.add(target)
    }
  }
  ;(i18n.global.locale as { value: string }).value = target
  if (persist) {
    localStorage.setItem('locale', target)
  }
  document.documentElement.setAttribute('lang', target)
}

let geoInitPromise: Promise<void> | null = null

export function initGeoLocale(): Promise<void> {
  if (geoInitPromise) return geoInitPromise
  geoInitPromise = (async () => {
    const saved = localStorage.getItem('locale')
    if (saved && SUPPORTED_CODES.has(saved) && !loadedLocales.has(saved)) {
      await setLocale(saved, false)
    }
    try {
      const params = new URLSearchParams(window.location.search)
      const override = params.get('country')
      const url = override
        ? `/api/v1/core/geo/?country=${encodeURIComponent(override)}`
        : '/api/v1/core/geo/'
      const res = await fetch(url, { credentials: 'same-origin' })
      if (!res.ok) return
      const data = (await res.json()) as {
        country?: string
        region?: PricingRegion
        suggested_locale?: string
      }
      if (data.country) detectedCountry.value = data.country
      if (data.region === 'tr' || data.region === 'eu' || data.region === 'global') {
        pricingRegion.value = data.region
      }
      if (!saved && data.suggested_locale) {
        await setLocale(data.suggested_locale, false)
      }
    } catch {
      // Offline or blocked geo endpoint: keep current locale and default pricing.
    }
  })()
  return geoInitPromise
}
