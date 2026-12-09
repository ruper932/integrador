import { QueryClient, QueryClientProvider } from '@tanstack/react-query'
import { render, screen, within } from '@testing-library/react'

import { FirmwarePage } from '@/features/firmware/FirmwarePage'
import { api } from '@/lib/api'
import type { Device, FirmwareUpdateState } from '@/types/api'

afterEach(() => vi.restoreAllMocks())

const device = (id: number, state: FirmwareUpdateState, extra: Partial<Device> = {}) =>
  ({
    id,
    code: `esp32-0${id}`,
    name: `Estación ${id}`,
    firmware_version: '0.3.5',
    target_firmware_version: state === 'sin_asignar' ? null : '0.3.6',
    firmware_update_state: state,
    status: 'activo',
    last_seen_at: new Date().toISOString(),
    ...extra,
  }) as Device

test('indica si la actualización está en espera, en curso, sin confirmar o terminada', async () => {
  const devices = [
    device(1, 'en_espera'),
    device(2, 'actualizando', { firmware_download_started_at: new Date().toISOString() }),
    device(3, 'reintentando'),
    device(4, 'actualizada', { firmware_version: '0.3.6', firmware_updated_at: '2026-12-03T15:30:00Z' }),
  ]
  vi.spyOn(api, 'get').mockImplementation(async (url: string) => ({
    data:
      url === '/devices'
        ? devices
        : [
            {
              id: 3,
              version: '0.3.6',
              size_bytes: 1024,
              sha256: 'ab'.repeat(32),
              notes: null,
              uploaded_by: 'Admin',
              created_at: '2026-12-03T12:00:00Z',
              assigned_devices: 3,
            },
          ],
  }))
  render(
    <QueryClientProvider client={new QueryClient({ defaultOptions: { queries: { retry: false } } })}>
      <FirmwarePage />
    </QueryClientProvider>,
  )
  await screen.findByText('Estación 1', { exact: false })
  const row = async (name: string) =>
    within(screen.getAllByRole('row').find((r) => r.textContent?.startsWith(`${name} (`)) as HTMLElement)
  expect((await row('Estación 1')).getByText('En espera')).toBeInTheDocument()
  expect((await row('Estación 2')).getByText(/Actualizando/)).toBeInTheDocument()
  expect((await row('Estación 3')).getByText('No se confirmó')).toBeInTheDocument()
  expect((await row('Estación 4')).getByText('Actualizada')).toBeInTheDocument()
  expect((await row('Estación 4')).getByText(/Terminó el/)).toBeInTheDocument()
  // Mientras instala no se puede cancelar; en espera sí.
  expect((await row('Estación 2')).queryByRole('button', { name: /Cancelar/ })).toBeNull()
  expect((await row('Estación 1')).getByRole('button', { name: /Cancelar/ })).toBeInTheDocument()
  const summary = screen.getByRole('list', { name: 'Resumen de actualizaciones' })
  expect(within(summary).getByText(/Actualizando…: 1/)).toBeInTheDocument()
})
