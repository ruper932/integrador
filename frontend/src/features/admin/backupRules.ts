/** Reglas de la pantalla de respaldos (las mismas que valida el backend). */

/** Frecuencia en palabras: «cada 6 h», «cada día», «cada 3 días». */
export function everyText(hours: number): string {
  if (hours % 24 === 0) return hours === 24 ? 'cada día' : `cada ${hours / 24} días`
  return `cada ${hours} h`
}

export interface FormState {
  enabled: boolean
  interval_hours: string
  compress_after_days: string
  retention_days: string // vacío: conservar siempre
}

/** Errores de la configuración (el backend valida lo mismo). */
export function formErrors(f: FormState): Partial<Record<keyof FormState, string>> {
  const errors: Partial<Record<keyof FormState, string>> = {}
  const interval = Number(f.interval_hours)
  const compress = Number(f.compress_after_days)
  if (!Number.isInteger(interval) || interval < 1 || interval > 720) errors.interval_hours = 'Entre 1 y 720 horas'
  if (!Number.isInteger(compress) || compress < 1 || compress > 365) errors.compress_after_days = 'Entre 1 y 365 días'
  if (f.retention_days !== '') {
    const retention = Number(f.retention_days)
    if (!Number.isInteger(retention) || retention > 3650) errors.retention_days = 'Hasta 3650 días'
    else if (retention <= compress) errors.retention_days = 'Debe ser mayor que «comprimir después de»'
  }
  return errors
}
