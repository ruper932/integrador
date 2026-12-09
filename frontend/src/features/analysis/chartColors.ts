// Colores del tema para los gráficos del análisis (validados en claro y oscuro).

/** Colores por categoría, en orden fijo: el color sigue a la categoría, no a su posición. */
export const PALETTE = ['var(--chart-1)', 'var(--chart-2)', 'var(--chart-3)', 'var(--chart-4)', 'var(--chart-5)']

/** Colores de estado: reservados para bien / atención / problema / sin dato / informativo. */
export const STATE = {
  good: 'var(--success)',
  warning: 'var(--warning)',
  bad: 'var(--destructive)',
  neutral: 'var(--muted-foreground)',
  info: 'var(--chart-2)',
} as const

export const paletteAt = (i: number) => PALETTE[i % PALETTE.length] ?? STATE.neutral
