const GOOGLE_SCRIPT_SRC = 'https://accounts.google.com/gsi/client'

export const GOOGLE_CLIENT_ID = import.meta.env.VITE_GOOGLE_CLIENT_ID
export const isGoogleAuthConfigured = Boolean(GOOGLE_CLIENT_ID)

type GoogleButtonText =
  'signin_with' | 'signup_with' | 'continue_with' | 'signin'

interface GoogleCredentialResponse {
  credential?: string
  select_by?: string
}

interface GoogleIdConfiguration {
  client_id: string
  callback: (response: GoogleCredentialResponse) => void
}

interface GoogleButtonConfiguration {
  theme: 'outline' | 'filled_blue' | 'filled_black'
  size: 'large' | 'medium' | 'small'
  text: GoogleButtonText
  shape: 'pill' | 'rectangular'
  width?: number
  locale?: string
}

interface GoogleAccountsId {
  initialize: (configuration: GoogleIdConfiguration) => void
  renderButton: (
    parent: HTMLElement,
    options: GoogleButtonConfiguration,
  ) => void
}

interface GoogleAccounts {
  accounts: {
    id: GoogleAccountsId
  }
}

declare global {
  interface Window {
    google?: GoogleAccounts
  }
}

let googleScriptPromise: Promise<void> | null = null

function loadGoogleScript(): Promise<void> {
  if (window.google?.accounts.id) {
    return Promise.resolve()
  }

  if (googleScriptPromise) {
    return googleScriptPromise
  }

  googleScriptPromise = new Promise((resolve, reject) => {
    const existingScript = document.querySelector<HTMLScriptElement>(
      `script[src="${GOOGLE_SCRIPT_SRC}"]`,
    )
    if (existingScript) {
      existingScript.addEventListener('load', () => resolve(), { once: true })
      existingScript.addEventListener(
        'error',
        () => reject(new Error('Could not load Google login.')),
        { once: true },
      )
      return
    }

    const script = document.createElement('script')
    script.src = GOOGLE_SCRIPT_SRC
    script.async = true
    script.defer = true
    script.onload = () => resolve()
    script.onerror = () => reject(new Error('Could not load Google login.'))
    document.head.appendChild(script)
  })

  return googleScriptPromise
}

export async function renderGoogleButton(
  container: HTMLElement,
  onCredential: (credential: string) => void,
  text: GoogleButtonText,
  locale: string,
): Promise<void> {
  if (!GOOGLE_CLIENT_ID) {
    throw new Error('Google login is not configured.')
  }

  await loadGoogleScript()

  if (!window.google?.accounts.id) {
    throw new Error('Google login is not available.')
  }

  window.google.accounts.id.initialize({
    client_id: GOOGLE_CLIENT_ID,
    callback: (response) => {
      if (response.credential) {
        onCredential(response.credential)
      }
    },
  })

  container.replaceChildren()
  window.google.accounts.id.renderButton(container, {
    locale,
    theme: 'filled_black',
    size: 'large',
    text,
    shape: 'rectangular',
    width: Math.min(container.clientWidth || 320, 400),
  })
}
