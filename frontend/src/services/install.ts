// Adding the app to the home screen. Imported at startup, because the browser may offer
// installation before any view that shows the button is mounted.
import { computed, ref } from 'vue'

interface BeforeInstallPromptEvent extends Event {
  prompt(): Promise<unknown>
}

const promptEvent = ref<BeforeInstallPromptEvent | null>(null)

const isStandalone =
  window.matchMedia('(display-mode: standalone)').matches ||
  ('standalone' in navigator && navigator.standalone === true)

// iOS has no API for installing, so the user can only be told how to do it.
// iPadOS identifies itself as a Mac, hence the touch check.
export const needsManualInstall =
  !isStandalone &&
  (/iPhone|iPad|iPod/.test(navigator.userAgent) ||
    (/Macintosh/.test(navigator.userAgent) && navigator.maxTouchPoints > 1))

export const canInstall = computed(
  () => needsManualInstall || promptEvent.value !== null,
)

window.addEventListener('beforeinstallprompt', (event) => {
  event.preventDefault()
  promptEvent.value = event as BeforeInstallPromptEvent
})

window.addEventListener('appinstalled', () => {
  promptEvent.value = null
})

export async function install() {
  const event = promptEvent.value
  // The browser allows each event to be used only once.
  promptEvent.value = null
  await event?.prompt()
}
