import { clampRange, rangeErrors, rangeParams, sourcesFor, toInput } from '@/features/reports/dateBounds'

const bounds = { first: new Date('2026-11-01T12:00:00Z'), last: new Date('2026-11-20T18:30:00Z') }
const now = new Date('2026-12-01T10:00:00Z')
const at = (iso: string) => toInput(new Date(iso))

test('acepta un periodo dentro del rango con registros', () => {
  expect(rangeErrors({ date_from: at('2026-11-02T00:00:00Z'), date_to: at('2026-11-10T00:00:00Z') }, bounds, now)).toEqual({})
})

test('rechaza fechas fuera del rango con registros', () => {
  const before = rangeErrors({ date_from: at('2026-10-01T00:00:00Z') }, bounds, now)
  expect(before.from).toMatch(/No hay registros antes del/)
  const afterLast = rangeErrors({ date_from: at('2026-11-25T00:00:00Z') }, bounds, now)
  expect(afterLast.from).toMatch(/El último registro es del/)
  const toTooLate = rangeErrors({ date_to: at('2026-11-25T00:00:00Z') }, bounds, now)
  expect(toTooLate.to).toMatch(/No hay registros después del/)
  const toTooEarly = rangeErrors({ date_to: at('2026-10-25T00:00:00Z') }, bounds, now)
  expect(toTooEarly.to).toMatch(/El primer registro es del/)
})

test('rechaza fechas futuras y periodos invertidos aunque no se conozca el rango', () => {
  expect(rangeErrors({ date_from: at('2026-12-05T00:00:00Z') }, undefined, now).from).toBe('No puede ser una fecha futura')
  const inverted = rangeErrors({ date_from: at('2026-11-10T00:00:00Z'), date_to: at('2026-11-05T00:00:00Z') }, undefined, now)
  expect(inverted.to).toBe('Debe ser posterior a «Desde»')
  expect(rangeErrors({ date_from: 'no-es-fecha' }, undefined, now).from).toBe('Fecha no válida')
})

test('un periodo frecuente se ajusta al rango con registros o se descarta', () => {
  const [from, to] = clampRange(new Date('2026-10-01T00:00:00Z'), now, bounds)!
  expect(from.toISOString()).toBe('2026-11-01T12:00:00.000Z')
  expect(to.toISOString()).toBe('2026-11-20T18:30:00.000Z')
  expect(clampRange(new Date('2026-09-01T00:00:00Z'), new Date('2026-10-01T00:00:00Z'), bounds)).toBeNull()
  expect(clampRange(new Date('2026-09-01T00:00:00Z'), now, { first: null, last: null })).toBeNull()
})

test('un periodo invertido no se envía a la API', () => {
  expect(rangeParams({ date_from: '2026-11-10T00:00', date_to: '2026-11-05T00:00' })).toEqual({})
  expect(rangeParams({ date_from: '2026-11-05T00:00' })).toEqual({ date_from: new Date('2026-11-05T00:00').toISOString() })
})

test('cada reporte toma las fechas de sus registros', () => {
  expect(sourcesFor(['mantenimientos', 'inventario_consumo'])).toEqual(['mantenimientos', 'movimientos'])
  expect(sourcesFor(['analisis'])).toEqual(['lecturas', 'mantenimientos', 'incidencias'])
  expect(sourcesFor(['usuarios'])).toEqual([])
})
