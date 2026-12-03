const baseUrl = import.meta.env.VITE_API_BASE_URL ?? ''

export interface ApiErrorDetail {
  loc: string
  message: string
  type: string
}

interface ErrorEnvelope {
  error?: {
    code?: string
    message?: string
    details?: ApiErrorDetail[]
  }
}

export class ApiError extends Error {
  status: number
  code: string
  details: ApiErrorDetail[]

  constructor(
    message: string,
    status: number,
    code = 'http_error',
    details: ApiErrorDetail[] = [],
  ) {
    super(message)
    this.name = 'ApiError'
    this.status = status
    this.code = code
    this.details = details
  }
}

interface AuthClientHooks {
  getAccessToken: () => string | null
  refreshAccessToken: () => Promise<string | null>
}

let authHooks: AuthClientHooks | null = null
let inflightRefresh: Promise<string | null> | null = null

export function configureAuthClient(hooks: AuthClientHooks | null): void {
  authHooks = hooks
}

async function runSingleFlightRefresh(): Promise<string | null> {
  if (!authHooks) return null
  if (!inflightRefresh) {
    inflightRefresh = authHooks.refreshAccessToken().finally(() => {
      inflightRefresh = null
    })
  }
  return inflightRefresh
}

export async function fetchApi(path: string, signal?: AbortSignal): Promise<Response> {
  try {
    return await fetch(`${baseUrl}${path}`, {
      headers: { Accept: 'application/json' },
      credentials: 'include',
      signal,
    })
  } catch (error) {
    if (error instanceof DOMException && error.name === 'AbortError') {
      throw error
    }
    throw new ApiError('The API is not reachable.', 0, 'network_error')
  }
}

export interface RequestJsonOptions {
  method?: 'GET' | 'POST' | 'PATCH' | 'PUT' | 'DELETE'
  body?: unknown
  signal?: AbortSignal
  auth?: boolean
  retryOnUnauthorized?: boolean
}

async function parseErrorResponse(response: Response): Promise<ApiError> {
  try {
    const data = (await response.json()) as ErrorEnvelope
    if (data?.error) {
      return new ApiError(
        data.error.message ?? `Request failed (${response.status}).`,
        response.status,
        data.error.code ?? 'http_error',
        Array.isArray(data.error.details) ? data.error.details : [],
      )
    }
  } catch {
    // Response was not JSON; fall through to generic message.
  }
  return new ApiError(`Request failed (${response.status}).`, response.status)
}

export async function requestJson<T>(path: string, options: RequestJsonOptions = {}): Promise<T> {
  const {
    method = 'GET',
    body,
    signal,
    auth = false,
    retryOnUnauthorized = auth,
  } = options

  const isFormData = typeof FormData !== 'undefined' && body instanceof FormData
  const headers: Record<string, string> = {
    Accept: 'application/json',
  }
  if (body !== undefined && !isFormData) {
    headers['Content-Type'] = 'application/json'
  }
  if (auth && authHooks) {
    const token = authHooks.getAccessToken()
    if (token) {
      headers.Authorization = `Bearer ${token}`
    }
  }

  let response: Response
  try {
    response = await fetch(`${baseUrl}${path}`, {
      method,
      headers,
      body: body === undefined ? undefined : isFormData ? body : JSON.stringify(body),
      credentials: 'include',
      signal,
    })
  } catch (error) {
    if (error instanceof DOMException && error.name === 'AbortError') {
      throw error
    }
    throw new ApiError('The API is not reachable.', 0, 'network_error')
  }

  if (response.status === 401 && retryOnUnauthorized && authHooks) {
    const newToken = await runSingleFlightRefresh()
    if (newToken) {
      return requestJson<T>(path, {
        ...options,
        retryOnUnauthorized: false,
      })
    }
  }

  if (!response.ok) {
    throw await parseErrorResponse(response)
  }

  if (response.status === 204) {
    return undefined as T
  }

  return (await response.json()) as T
}
