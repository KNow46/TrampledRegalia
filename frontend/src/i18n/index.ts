import { watch } from 'vue'
import { createI18n } from 'vue-i18n'

import enFlag from '@/assets/flags/en.svg'
import plFlag from '@/assets/flags/pl.svg'

import en from './locales/en.json'
import pl from './locales/pl.json'

// Adding a language: add its locale file and flag here and extend the backend's Language type.
const messages = { en, pl }

export type Locale = keyof typeof messages

export const LOCALES: { code: Locale; name: string; flag: string }[] = [
  { code: 'en', name: 'English', flag: enFlag },
  { code: 'pl', name: 'Polski', flag: plFlag },
]

const STORAGE_KEY = 'trampled-regalia.language'

const isLocale = (value: unknown): value is Locale =>
  LOCALES.some(({ code }) => code === value)

function initialLocale(): Locale {
  const stored = localStorage.getItem(STORAGE_KEY)
  if (isLocale(stored)) return stored
  const preferred = navigator.language.split('-')[0]
  return isLocale(preferred) ? preferred : 'en'
}

export const i18n = createI18n({
  legacy: false,
  locale: initialLocale(),
  fallbackLocale: 'en',
  messages,
})

export const locale = i18n.global.locale
export const t = i18n.global.t

export function setLocale(value: string) {
  if (!isLocale(value)) return
  locale.value = value
  localStorage.setItem(STORAGE_KEY, value)
}

watch(locale, (value) => (document.documentElement.lang = value), {
  immediate: true,
})

export function translateServerMessage(message: string): string {
  const entry = Object.entries(en.server).find(([, text]) => text === message)
  return entry ? t(`server.${entry[0]}`) : message
}
