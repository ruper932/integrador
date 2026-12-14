import { QueryClient, QueryClientProvider } from '@tanstack/react-query'
import { fireEvent, render, screen } from '@testing-library/react'
import userEvent from '@testing-library/user-event'

import { MaintenanceForm } from '@/features/maintenance/MaintenanceForm'
import { api } from '@/lib/api'

const item = { id: 3, code: 'DHT22', name: 'Sensor DHT22', unit: 'unidad', current_stock: '4.000', is_active: true }

function renderForm() {
  vi.spyOn(api, 'get').mockImplementation(async (url: string) => ({
    data:
      url === '/devices'
        ? [{ id: 4, code: 'esp32-04', name: 'Estación 4', status: 'activo' }]
        : url === '/inventory/items'
          ? { items: [item], total: 1, offset: 0, limit: 500 }
          : [],
  }))
  const post = vi.spyOn(api, 'post').mockResolvedValue({ data: {} })
  render(
    <QueryClientProvider client={new QueryClient({ defaultOptions: { queries: { retry: false } } })}>
      <MaintenanceForm onDone={() => {}} />
    </QueryClientProvider>,
  )
  return post
}

afterEach(() => vi.restoreAllMocks())

test('rechaza una fecha de más de 365 días (año mal escrito) antes de enviar', async () => {
  const post = renderForm()
  const date = await screen.findByLabelText('Fecha y hora')
  fireEvent.change(date, { target: { value: '2020-05-10T08:00' } })
  fireEvent.blur(date)
  expect(await screen.findByText('No puede tener más de 365 días: revise el año')).toBeInTheDocument()
  expect(post).not.toHaveBeenCalled()
})

test('la cantidad del repuesto acepta coma decimal, no admite letras y se envía con punto', async () => {
  const post = renderForm()
  await userEvent.selectOptions(await screen.findByLabelText('Dispositivo atendido'), '4')
  await userEvent.type(screen.getByLabelText('Trabajo realizado'), 'Cambio del sensor de humedad')
  await userEvent.click(screen.getByRole('button', { name: 'Repuesto' }))
  await userEvent.selectOptions(screen.getByLabelText('Repuesto'), '3')
  const qty = screen.getByLabelText('Cantidad (unidad)')
  expect(qty).toHaveValue('1')
  await userEvent.clear(qty)
  await userEvent.type(qty, '1,5kg')
  expect(qty).toHaveValue('1,5')
  await userEvent.click(screen.getByRole('button', { name: 'Registrar mantenimiento' }))
  await vi.waitFor(() => expect(post).toHaveBeenCalled())
  expect(post.mock.calls[0]?.[1]).toMatchObject({ device_id: 4, parts: [{ item_id: 3, quantity: '1.5' }] })
})
