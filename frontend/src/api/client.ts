export type ApiRequestOptions = {
  method?: "GET" | "POST" | "PUT" | "PATCH" | "DELETE"
  body?: unknown
  headers?: Record<string, string>
  signal?: AbortSignal
}

export type ApiError = {
  message: string
  status: number
  details?: unknown
}

export class ApiRequestError extends Error implements ApiError {
  status: number
  details?: unknown

  constructor(message: string, status: number, details?: unknown) {
    super(message)
    this.name = "ApiRequestError"
    this.status = status
    this.details = details
  }
}

export function getErrorMessage(cause: unknown, fallback: string): string {
  if (cause instanceof Error && cause.message.trim()) {
    return cause.message.trim()
  }
  if (
    typeof cause === "object" &&
    cause !== null &&
    "message" in cause &&
    typeof (cause as { message?: unknown }).message === "string"
  ) {
    const msg = (cause as { message: string }).message.trim()
    if (msg) return msg
  }
  return fallback
}

const DEFAULT_BASE_URL = "http://localhost:8000/api"

export const API_BASE_URL =
  (typeof import.meta !== "undefined" && import.meta.env?.VITE_API_URL) || DEFAULT_BASE_URL

function isHtmlBody(text: string): boolean {
  const sample = text.trimStart().slice(0, 64).toLowerCase()
  return sample.startsWith("<!doctype") || sample.startsWith("<html")
}

export async function apiRequest<T>(
  endpoint: string,
  options: ApiRequestOptions = {},
): Promise<T> {
  const { method = "GET", body, headers, signal } = options
  const token = typeof window !== "undefined" ? window.localStorage.getItem("token") : null
  const isFormData = typeof FormData !== "undefined" && body instanceof FormData

  const response = await fetch(`${API_BASE_URL}${endpoint}`, {
    method,
    signal,
    headers: {
      Accept: "application/json",
      ...(token && !headers?.Authorization ? { Authorization: `Bearer ${token}` } : {}),
      ...headers,
      ...(body !== undefined && !isFormData ? { "Content-Type": "application/json" } : {}),
    },
    body: body === undefined ? undefined : isFormData ? body : JSON.stringify(body),
  })

  if (!response.ok) {
    const errorBody = await response.text().catch(() => "")
    const defaultStatusMessage = `Ошибка сервера (HTTP ${response.status})`
    let parsedDetails: unknown = errorBody || undefined
    let parsedMessage =
      errorBody && !isHtmlBody(errorBody) ? errorBody.trim() : defaultStatusMessage

    if (errorBody && !isHtmlBody(errorBody)) {
      try {
        const parsed = JSON.parse(errorBody) as {
          error?: unknown
          detail?: unknown
          message?: unknown
        }
        parsedDetails = parsed.error ?? parsed.detail ?? parsed
        if (typeof parsed.error === "string" && parsed.error.trim()) {
          parsedMessage = parsed.error.trim()
        } else if (typeof parsed.detail === "string" && parsed.detail.trim()) {
          parsedMessage = parsed.detail.trim()
        } else if (Array.isArray(parsed.detail)) {
          const joined = parsed.detail
            .map((item) =>
              typeof item === "object" &&
              item !== null &&
              "msg" in item &&
              typeof (item as { msg?: unknown }).msg === "string"
                ? (item as { msg: string }).msg.trim()
                : "",
            )
            .filter(Boolean)
            .join("; ")
          if (joined) parsedMessage = joined
        } else if (typeof parsed.message === "string" && parsed.message.trim()) {
          parsedMessage = parsed.message.trim()
        }
      } catch {
        // Response was not JSON; keep plain text fallback.
      }
    }

    if (
      response.status === 401 &&
      (!parsedMessage ||
        parsedMessage === defaultStatusMessage ||
        parsedMessage === "Not authenticated" ||
        parsedMessage === "Could not validate credentials")
    ) {
      parsedMessage = "Сессия истекла — войдите в аккаунт повторно"
    }

    throw new ApiRequestError(parsedMessage || defaultStatusMessage, response.status, parsedDetails)
  }

  const text = await response.text()
  return text ? (JSON.parse(text) as T) : (undefined as T)
}

export async function apiGet<T>(endpoint: string): Promise<T> {
  return apiRequest<T>(endpoint, { method: "GET" })
}
