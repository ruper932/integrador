/** Fechas del periodo de un informe de mantenimiento: la misma regla que el backend (maintenance_report_service). */

/** Fecha local (AAAA-MM-DD) a `days` días de hoy. */
export function dayFromToday(days: number, now = new Date()): string {
  const d = new Date(now.getFullYear(), now.getMonth(), now.getDate() + days)
  return d.toLocaleDateString('en-CA')
}

export const MAX_PAST_DAYS = 365

export interface PeriodErrors {
  from?: string
  to?: string
}

/** Errores del periodo: ambas fechas, «desde» ≤ «hasta», sin días futuros y como máximo 365 días atrás. */
export function periodErrors(from: string, to: string, now = new Date()): PeriodErrors {
  const today = dayFromToday(0, now)
  const oldest = dayFromToday(-MAX_PAST_DAYS, now)
  const errors: PeriodErrors = {}
  if (!from) errors.from = 'Indique la fecha inicial'
  else if (from < oldest) errors.from = `Como máximo ${MAX_PAST_DAYS} días atrás: revise el año`
  else if (from > today) errors.from = 'No puede estar en el futuro'
  if (!to) errors.to = 'Indique la fecha final'
  else if (to > today) errors.to = 'No puede estar en el futuro'
  else if (to < oldest) errors.to = `Como máximo ${MAX_PAST_DAYS} días atrás: revise el año`
  if (!errors.from && !errors.to && from > to) errors.from = 'Debe ser anterior o igual a la fecha final'
  return errors
}
