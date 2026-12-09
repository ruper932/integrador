import { formatNumber } from '@/lib/format'

// Igual que el backend: ranura de aplicación OTA de la tabla de particiones por defecto (0x140000).
export const MAX_IMAGE_BYTES = 0x140000

/** Validación previa al envío; el backend además revisa el contenido (cabecera ESP32 y versión). */
export function imageError(file: File | null): string | null {
  if (!file) return 'Seleccione el archivo firmware.bin'
  if (!file.name.toLowerCase().endsWith('.bin')) return 'El archivo debe ser .bin (el firmware.bin generado por PlatformIO)'
  if (file.size > MAX_IMAGE_BYTES) return `Supera el máximo de ${formatNumber(MAX_IMAGE_BYTES / 1024, 0)} KB de una ranura OTA`
  return null
}

// Igual que el backend (rules/firmware.py): de 5 minutos a 90 días desde ahora.
export const MIN_SCHEDULE_LEAD_MS = 5 * 60_000
export const MAX_SCHEDULE_AHEAD_MS = 90 * 24 * 3_600_000

/** Valida la fecha y hora (de un campo datetime-local) de una actualización programada. */
export function scheduleError(value: string, now = Date.now()): string | null {
  if (!value) return 'Indique la fecha y hora de la actualización'
  const at = new Date(value).getTime()
  if (Number.isNaN(at)) return 'Fecha y hora inválidas'
  if (at < now + MIN_SCHEDULE_LEAD_MS) return 'Debe ser al menos 5 minutos posterior a la hora actual'
  if (at > now + MAX_SCHEDULE_AHEAD_MS) return 'Se puede programar como máximo con 90 días de anticipación'
  return null
}
