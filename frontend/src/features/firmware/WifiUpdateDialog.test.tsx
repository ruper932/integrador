import { QueryClient, QueryClientProvider } from '@tanstack/react-query'
import { fireEvent, render, screen } from '@testing-library/react'
import userEvent from '@testing-library/user-event'

import { WifiUpdateDialog } from '@/features/firmware/WifiUpdateDialog'
import { api } from '@/lib/api'
import type { Device, FirmwareRelease } from '@/types/api'

afterEach(() => vi.restoreAllMocks())

const release = { id: 3, version: '0.3.6', created_at: '2026-12-03T12:00:00Z' } as FirmwareRelease
const device = {
  id: 1,
  code: 'esp32-01',
  name: 'Estación 1',
  firmware_version: '0.3.5',
  status: 'activo',
  last_seen_at: null,
} as Device

function renderDialog() {
  const put = vi.spyOn(api, 'put').mockResolvedValue({ data: [] })
  const onClose = vi.fn()
  render(
    <QueryClientProvider client={new QueryClient()}>
      <WifiUpdateDialog releases={[release]} devices={[device]} initialDeviceIds={[1]} onClose={onClose} />
    </QueryClientProvider>,
  )
  return { put, onClose }
}

test('actualizar ahora asigna la versión sin fecha programada', async () => {
  const { put, onClose } = renderDialog()
  await userEvent.click(screen.getByRole('button', { name: 'Actualizar ahora' }))
  expect(put).toHaveBeenCalledWith('/firmware/assignments', { release_id: 3, device_ids: [1], scheduled_at: null })
  expect(onClose).toHaveBeenCalled()
})

test('programar valida la fecha antes de enviar', async () => {
  const { put } = renderDialog()
  await userEvent.click(screen.getByRole('radio', { name: /Programar/ }))
  fireEvent.change(screen.getByLabelText('Fecha y hora'), { target: { value: '2020-01-01T08:00' } })
  await userEvent.click(screen.getByRole('button', { name: 'Programar actualización' }))
  expect(screen.getByText(/al menos 5 minutos posterior/)).toBeInTheDocument()
  expect(put).not.toHaveBeenCalled()

  const tomorrow = new Date(Date.now() + 24 * 3_600_000)
  tomorrow.setMinutes(tomorrow.getMinutes() - tomorrow.getTimezoneOffset())
  fireEvent.change(screen.getByLabelText('Fecha y hora'), { target: { value: tomorrow.toISOString().slice(0, 16) } })
  await userEvent.click(screen.getByRole('button', { name: 'Programar actualización' }))
  expect(put).toHaveBeenCalledWith(
    '/firmware/assignments',
    expect.objectContaining({ release_id: 3, device_ids: [1], scheduled_at: expect.stringMatching(/Z$/) }),
  )
})

test('sin estaciones elegidas no envía', async () => {
  const { put } = renderDialog()
  await userEvent.click(screen.getByRole('checkbox'))
  await userEvent.click(screen.getByRole('button', { name: 'Actualizar ahora' }))
  expect(screen.getByText('Elija al menos una estación')).toBeInTheDocument()
  expect(put).not.toHaveBeenCalled()
})
