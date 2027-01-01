import { t, translateServerMessage } from '@/i18n'

function normalizeApiBaseUrl(value: string): string {
  const trimmedValue = value.trim()
  const urlWithProtocol = /^[a-z][a-z\d+.-]*:\/\//i.test(trimmedValue)
    ? trimmedValue
    : `http://${trimmedValue}`

  return urlWithProtocol.replace(/\/$/, '')
}

const API_BASE_URL = normalizeApiBaseUrl(
  import.meta.env.VITE_API_BASE_URL ?? 'http://localhost:8000',
)

export interface User {
  id: number
  email: string
  username: string
  is_active: boolean
  is_verified: boolean
  language: string
  created_at: string
}

export interface TokenResponse {
  access_token: string
  token_type: string
  expires_in: number
  user: User
}

export interface MessageResponse {
  detail: string
}

export class ApiError extends Error {
  constructor(
    message: string,
    readonly status: number,
  ) {
    super(message)
    this.name = 'ApiError'
  }
}

interface RequestOptions extends Omit<RequestInit, 'body'> {
  body?: unknown
  token?: string | null
}

function isValidationError(value: unknown): value is { msg: string } {
  return (
    typeof value === 'object' &&
    value !== null &&
    'msg' in value &&
    typeof value.msg === 'string'
  )
}

function getErrorMessage(payload: unknown, fallback: string): string {
  if (typeof payload === 'object' && payload !== null && 'detail' in payload) {
    const detail = payload.detail

    if (typeof detail === 'string') {
      return detail
    }

    if (Array.isArray(detail)) {
      const messages = detail
        .filter(isValidationError)
        .map((error) => error.msg)
      if (messages.length > 0) {
        return messages.join(', ')
      }
    }
  }

  return fallback
}

export async function apiFetch<T>(
  path: string,
  options: RequestOptions = {},
): Promise<T> {
  const headers = new Headers(options.headers)

  if (options.body !== undefined && !headers.has('Content-Type')) {
    headers.set('Content-Type', 'application/json')
  }

  if (options.token) {
    headers.set('Authorization', `Bearer ${options.token}`)
  }

  let response: Response

  try {
    response = await fetch(`${API_BASE_URL}${path}`, {
      ...options,
      headers,
      body:
        options.body === undefined ? undefined : JSON.stringify(options.body),
    })
  } catch {
    throw new ApiError(t('api.unreachable', { url: API_BASE_URL }), 0)
  }

  const contentType = response.headers.get('content-type')
  const payload = contentType?.includes('application/json')
    ? await response.json()
    : null

  if (!response.ok) {
    throw new ApiError(
      translateServerMessage(getErrorMessage(payload, response.statusText)),
      response.status,
    )
  }

  return payload as T
}

export { API_BASE_URL }

/**
 * Reads server-sent events until the server ends the stream or `signal` aborts.
 * Not EventSource, which cannot send the token in a header.
 */
export async function apiStream(
  path: string,
  options: {
    token: string | null
    signal: AbortSignal
    onOpen: () => void
    onData: (data: unknown) => void
  },
): Promise<void> {
  const response = await fetch(`${API_BASE_URL}${path}`, {
    headers: { Authorization: `Bearer ${options.token}` },
    signal: options.signal,
  })
  if (!response.ok || !response.body) {
    throw new ApiError(response.statusText, response.status)
  }

  const reader = response.body.pipeThrough(new TextDecoderStream()).getReader()
  let buffer = ''
  let opened = false
  while (true) {
    const { done, value } = await reader.read()
    if (done) return
    if (!opened) {
      opened = true
      options.onOpen()
    }
    // A message ends with an empty line; the last piece may be unfinished.
    const messages = (buffer + value).split('\n\n')
    buffer = messages.pop() ?? ''
    for (const message of messages) {
      if (message.startsWith('data: ')) {
        options.onData(JSON.parse(message.slice('data: '.length)))
      }
    }
  }
}
