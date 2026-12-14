import { QueryClient, QueryClientProvider } from '@tanstack/react-query'
import { render, screen, within } from '@testing-library/react'
import userEvent from '@testing-library/user-event'
import { AxiosError, AxiosHeaders } from 'axios'
import { MemoryRouter } from 'react-router'

import { DevicesPage } from '@/features/devices/DevicesPage'
import { api } from '@/lib/api'

function renderPage() {
  vi.spyOn(api, 'get').mockImplementation(async (url: string) => ({
    data: url === '/auth/me' ? { permissions: ['infraestructura.gestionar'] } : url === '/dashboard/summary' ? { devices: [] } : [],
  }))
  render(
    <QueryClientProvider client={new QueryClient({ defaultOptions: { queries: { retry: false } } })}>
      <MemoryRouter>
        <DevicesPage />
      </MemoryRouter>
    </QueryClientProvider>,
  )
}

function conflict(message: string) {
  const config = { headers: new AxiosHeaders() }
  return new AxiosError('409', 'ERR_BAD_REQUEST', config, null, {
    status: 409,
    statusText: '',
    headers: {},
    config,
    data: { error: { code: 'duplicado', message, details: null } },
  })
}

afterEach(() => vi.restoreAllMocks())

test('el identificador del dispositivo solo admite los caracteres del código y el nombre es obligatorio', async () => {
  const post = vi.spyOn(api, 'post')
  renderPage()
  await userEvent.click(await screen.findByRole('button', { name: 'Dispositivo' }))
  const dialog = await screen.findByRole('dialog')
  const id = within(dialog).getByLabelText('Identificador (X-Device-Id)')
  await userEvent.type(id, 'esp 32/04ñ')
  expect(id).toHaveValue('esp3204')
  await userEvent.click(within(dialog).getByRole('button', { name: 'Registrar dispositivo' }))
  expect(await within(dialog).findByText('Mínimo 2 caracteres')).toBeInTheDocument()
  expect(within(dialog).getByLabelText('Nombre')).toHaveFocus()
  expect(post).not.toHaveBeenCalled()
})

test('un código repetido se marca en el campo del código', async () => {
  vi.spyOn(api, 'post').mockRejectedValue(conflict('Ya existe un atrapanieblas con ese código.'))
  renderPage()
  await userEvent.click(await screen.findByRole('button', { name: 'Atrapanieblas' }))
  const dialog = await screen.findByRole('dialog')
  await userEvent.type(within(dialog).getByLabelText('Código'), 'AN-01')
  await userEvent.type(within(dialog).getByLabelText('Nombre'), 'Atrapanieblas norte')
  const area = within(dialog).getByLabelText('Área de malla (m²)')
  await userEvent.type(area, '-4a0,5')
  expect(area).toHaveValue('40,5')
  await userEvent.click(within(dialog).getByRole('button', { name: 'Guardar atrapanieblas' }))
  expect(await within(dialog).findByText('Ya existe un atrapanieblas con ese código')).toBeInTheDocument()
  expect(within(dialog).getByLabelText('Código')).toHaveFocus()
})
