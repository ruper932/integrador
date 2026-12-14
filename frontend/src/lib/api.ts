import axios, { AxiosError } from 'axios'

import type { ApiErrorBody } from '@/types/api'

// La sesión viaja en una cookie HttpOnly emitida por la API; el frontend nunca maneja el token.
export const api = axios.create({
  baseURL: '/api/v1',
  withCredentials: true,
  headers: { 'Content-Type': 'application/json' },
  timeout: 20_000,
})

const STATUS_MESSAGES: Record<number, string> = {
  400: 'La solicitud no es válida. Revise los datos e intente de nuevo.',
  401: 'Su sesión terminó. Inicie sesión de nuevo.',
  403: 'No tiene permiso para realizar esta acción.',
  404: 'El registro no existe o ya fue eliminado. Actualice la página.',
  409: 'Los datos cambiaron o ya existen. Actualice la página e intente de nuevo.',
  413: 'El archivo es demasiado grande.',
  422: 'Los datos enviados no son válidos. Revise el formulario.',
  429: 'Demasiados intentos. Espere unos minutos e intente de nuevo.',
}

export function errorMessage(error: unknown, fallback = 'Ocurrió un error inesperado.'): string {
  if (error instanceof AxiosError) {
    const body = error.response?.data as ApiErrorBody | undefined
    if (body?.error?.message) return body.error.message
    if (error.code === AxiosError.ECONNABORTED || error.code === AxiosError.ETIMEDOUT) {
      return 'El servidor tardó demasiado en responder. Intente de nuevo.'
    }
    if (!error.response) return 'No hay conexión con el servidor local.'
    const status = error.response.status
    if (STATUS_MESSAGES[status]) return STATUS_MESSAGES[status]
    if (status >= 500) return 'El servidor tuvo un problema. Intente de nuevo; si persiste, avise al administrador.'
  }
  return fallback
}

/** Errores de validación del servidor por campo (`details[].field` de un 422), para mostrarlos junto al campo. */
export function fieldErrors(error: unknown): Record<string, string> {
  if (!(error instanceof AxiosError)) return {}
  const details = (error.response?.data as ApiErrorBody | undefined)?.error?.details
  if (!Array.isArray(details)) return {}
  const out: Record<string, string> = {}
  for (const d of details as { field?: unknown; msg?: unknown }[]) {
    if (typeof d.field === 'string' && typeof d.msg === 'string' && !out[d.field]) {
      out[d.field] = d.msg.charAt(0).toUpperCase() + d.msg.slice(1)
    }
  }
  return out
}

/**
 * Marca en el formulario los campos que el servidor rechazó: los de un 422 de validación (`fields`) y los de una
 * regla de negocio cuyo código se conoce (`byCode`, p. ej. `{ ci_duplicado: 'ci_number' }`). Devuelve `true` si
 * marcó alguno; el mensaje general se sigue mostrando arriba del formulario.
 */
export function applyFieldErrors(
  error: unknown,
  setError: (name: never, error: { type: string; message: string }, options?: { shouldFocus: boolean }) => void,
  fields: readonly string[],
  byCode: Record<string, string> = {},
): boolean {
  const errors = fieldErrors(error)
  const codeField = byCode[errorCode(error) ?? '']
  if (codeField) errors[codeField] = errorMessage(error).replace(/\.$/, '')
  let first = true
  for (const name of codeField ? [...fields, codeField] : fields) {
    if (!errors[name]) continue
    setError(name as never, { type: 'server', message: errors[name] }, { shouldFocus: first })
    first = false
  }
  return !first
}

export function errorCode(error: unknown): string | undefined {
  if (error instanceof AxiosError) {
    return (error.response?.data as ApiErrorBody | undefined)?.error?.code
  }
  return undefined
}

export function httpStatus(error: unknown): number | undefined {
  return error instanceof AxiosError ? error.response?.status : undefined
}

/** Descarga un archivo generado por el backend (los reportes se generan en el servidor). */
export async function downloadFile(url: string, params: Record<string, unknown>, filename: string): Promise<void> {
  let response
  try {
    response = await api.get<Blob>(url, { params, responseType: 'blob' })
  } catch (error) {
    // Con responseType 'blob' el error JSON llega como Blob: se convierte para mostrar el mensaje.
    const data = (error as { response?: { data?: unknown } }).response?.data
    if (data instanceof Blob && data.type.includes('json')) {
      try {
        ;(error as { response: { data: unknown } }).response.data = JSON.parse(await data.text())
      } catch {
        // se muestra el mensaje genérico
      }
    }
    throw error
  }
  const href = URL.createObjectURL(response.data)
  const link = document.createElement('a')
  link.href = href
  link.download = filename
  link.click()
  URL.revokeObjectURL(href)
}
