import { QueryClient, QueryClientProvider } from '@tanstack/react-query'
import { render, screen } from '@testing-library/react'

import { BackupsPage } from '@/features/admin/BackupsPage'
import { everyText, formErrors } from '@/features/admin/backupRules'
import { api } from '@/lib/api'
import type { BackupPolicy, BackupsOverview } from '@/types/api'

const base: Omit<BackupPolicy, 'code' | 'name' | 'interval_hours'> = {
  description: '',
  enabled: true,
  compress_after_days: 7,
  retention_days: 90,
  requested_at: null,
  updated_at: '2026-11-24T12:00:00Z',
  last_ok: null,
  last_error: null,
  next_due: '2026-11-24T12:00:00Z',
  files: 0,
  compressed_files: 0,
  stored_bytes: 0,
}

test('frecuencia en palabras y validación del formulario', () => {
  expect([everyText(6), everyText(24), everyText(72)]).toEqual(['cada 6 h', 'cada día', 'cada 3 días'])
  const ok = { enabled: true, interval_hours: '6', compress_after_days: '7', retention_days: '' }
  expect(formErrors(ok)).toEqual({})
  expect(formErrors({ ...ok, interval_hours: '0' }).interval_hours).toBeDefined()
  expect(formErrors({ ...ok, retention_days: '5' }).retention_days).toMatch(/mayor/)
})

test('muestra los tres respaldos con su frecuencia', async () => {
  const data: BackupsOverview = {
    policies: [
      { ...base, code: 'lecturas', name: 'Lecturas de las estaciones', interval_hours: 6 },
      { ...base, code: 'sistema', name: 'Datos del sistema', interval_hours: 12 },
      { ...base, code: 'usuarios', name: 'Usuarios y administración', interval_hours: 24, enabled: false },
    ],
    recent_runs: [],
  }
  vi.spyOn(api, 'get').mockResolvedValue({ data })
  render(
    <QueryClientProvider client={new QueryClient({ defaultOptions: { queries: { retry: false } } })}>
      <BackupsPage />
    </QueryClientProvider>,
  )
  expect(await screen.findByText('Lecturas de las estaciones')).toBeInTheDocument()
  expect(screen.getByText('cada 6 h')).toBeInTheDocument()
  expect(screen.getByText('cada 12 h')).toBeInTheDocument()
  expect(screen.getByText('Desactivado')).toBeInTheDocument()
  expect(screen.getByText('Todavía no hay respaldos registrados')).toBeInTheDocument()
})
