import { QueryClient, QueryClientProvider } from '@tanstack/react-query'
import { render, screen } from '@testing-library/react'
import userEvent from '@testing-library/user-event'

import { FirstInstallDialog } from '@/features/firmware/FirstInstallDialog'
import { api } from '@/lib/api'
import type { FirmwareRelease } from '@/types/api'

const release = { id: 1, version: '0.3.8' } as FirmwareRelease

beforeEach(() => {
  Object.defineProperty(window, 'isSecureContext', { value: true, configurable: true })
  Object.defineProperty(navigator, 'serial', { value: {}, configurable: true })
  vi.spyOn(api, 'get').mockImplementation(async (url: string) => ({
    data:
      url === '/devices'
        ? [{ id: 4, code: 'esp32-04', name: 'Estación 4', status: 'activo' }]
        : {
            wifi_ssid: 'CEA-Titicachi',
            wifi_password_saved: false,
            api_url: 'http://10.1.8.63/api/v1/iot/measurements/batch',
            ntp_server: '10.1.8.63',
          },
  }))
})
afterEach(() => vi.restoreAllMocks())

test('la contraseña Wi-Fi debe tener de 8 a 63 caracteres (WPA2) y se avisa al salir del campo', async () => {
  render(
    <QueryClientProvider client={new QueryClient({ defaultOptions: { queries: { retry: false } } })}>
      <FirstInstallDialog releases={[release]} onClose={() => {}} />
    </QueryClientProvider>,
  )
  const install = await screen.findByRole('button', { name: /Conectar e instalar/ })
  await vi.waitFor(() => expect(install).toBeEnabled())

  const password = screen.getByLabelText('Contraseña de la red Wi-Fi')
  await userEvent.type(password, 'corta')
  expect(screen.queryByText(/entre 8 y 63/)).not.toBeInTheDocument()
  expect(install).toBeDisabled()
  await userEvent.tab()
  expect(screen.getByText('La contraseña Wi-Fi debe tener entre 8 y 63 caracteres')).toBeInTheDocument()

  await userEvent.type(password, '-segura')
  expect(install).toBeEnabled()
  expect(screen.getByLabelText('Red Wi-Fi')).toHaveAttribute('maxLength', '32')
})
