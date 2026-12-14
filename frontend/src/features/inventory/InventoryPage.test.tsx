import { QueryClient, QueryClientProvider } from '@tanstack/react-query'
import { render, screen, within } from '@testing-library/react'
import userEvent from '@testing-library/user-event'
import { AxiosError, AxiosHeaders } from 'axios'
import { MemoryRouter } from 'react-router'

import { InventoryPage } from '@/features/inventory/InventoryPage'
import { api } from '@/lib/api'

const item = {
  id: 3,
  code: 'DHT22',
  name: 'Sensor DHT22',
  description: null,
  category: { id: 2, name: 'Sensores ambientales', description: null },
  unit: 'unidad',
  current_stock: '4.000',
  min_stock: '1.000',
  condition: 'nuevo',
  storage_location: null,
  is_active: true,
  compatibility: [],
}

function renderPage() {
  vi.spyOn(api, 'get').mockImplementation(async (url: string) => ({
    data:
      url === '/auth/me'
        ? { permissions: ['inventario.consultar', 'inventario.gestionar'] }
        : url === '/inventory/categories'
          ? [item.category]
          : url === '/inventory/items'
            ? { items: [item], total: 1, offset: 0, limit: 50 }
            : url.endsWith('/movements')
              ? { items: [], total: 0, offset: 0, limit: 50 }
              : [],
  }))
  render(
    <QueryClientProvider client={new QueryClient({ defaultOptions: { queries: { retry: false } } })}>
      <MemoryRouter>
        <InventoryPage />
      </MemoryRouter>
    </QueryClientProvider>,
  )
}

afterEach(() => vi.restoreAllMocks())

test('un repuesto nuevo acepta coma decimal, filtra caracteres y envía punto a la API', async () => {
  const post = vi.spyOn(api, 'post').mockResolvedValue({ data: {} })
  renderPage()
  await userEvent.click(await screen.findByRole('button', { name: 'Repuesto' }))
  const dialog = await screen.findByRole('dialog')
  await userEvent.type(within(dialog).getByLabelText('Código'), 'cable 2m!')
  expect(within(dialog).getByLabelText('Código')).toHaveValue('cable2m')
  await userEvent.type(within(dialog).getByLabelText('Nombre'), 'Cable de 2 m')
  await userEvent.selectOptions(within(dialog).getByLabelText('Categoría'), '2')
  const initial = within(dialog).getByLabelText('Stock inicial')
  await userEvent.clear(initial)
  await userEvent.type(initial, '-2,5x')
  expect(initial).toHaveValue('2,5')
  await userEvent.type(within(dialog).getByLabelText('Costo unitario inicial (Bs)'), '12,50')
  await userEvent.click(within(dialog).getByRole('button', { name: 'Guardar repuesto' }))
  await vi.waitFor(() => expect(post).toHaveBeenCalled())
  expect(post.mock.calls[0]?.[1]).toMatchObject({ code: 'cable2m', initial_stock: '2.5', initial_unit_cost: '12.50', category_id: 2 })
})

test('una cantidad con más cifras de las que admite el backend se marca antes de enviar', async () => {
  const post = vi.spyOn(api, 'post')
  renderPage()
  await userEvent.click(await screen.findByRole('button', { name: 'Movimientos' }))
  const dialog = await screen.findByRole('dialog')
  await userEvent.type(within(dialog).getByLabelText('Cantidad (unidad)'), '1234567890')
  await userEvent.tab()
  expect(await within(dialog).findByText('Número de hasta 9 cifras y 3 decimales (ej.: 2,5)')).toBeInTheDocument()
  expect(post).not.toHaveBeenCalled()
})

test('si el stock cambió y el servidor rechaza la salida, el aviso aparece en «Cantidad»', async () => {
  const config = { headers: new AxiosHeaders() }
  vi.spyOn(api, 'post').mockRejectedValue(
    new AxiosError('422', 'ERR_BAD_REQUEST', config, null, {
      status: 422,
      statusText: '',
      headers: {},
      config,
      data: { error: { code: 'stock_insuficiente', message: "Stock insuficiente para 'DHT22': disponible 1 unidad, solicitado 3 unidad.", details: null } },
    }),
  )
  renderPage()
  await userEvent.click(await screen.findByRole('button', { name: 'Movimientos' }))
  const dialog = await screen.findByRole('dialog')
  await userEvent.selectOptions(within(dialog).getByLabelText('Movimiento'), 'salida')
  await userEvent.type(within(dialog).getByLabelText('Cantidad (unidad)'), '3')
  await userEvent.type(within(dialog).getByLabelText('Motivo'), 'Reemplazo en esp32-04')
  await userEvent.click(within(dialog).getByRole('button', { name: 'Registrar movimiento' }))
  expect(await within(dialog).findByText("Stock insuficiente para 'DHT22': disponible 1 unidad, solicitado 3 unidad")).toBeInTheDocument()
  expect(within(dialog).getByLabelText('Cantidad (unidad)')).toHaveFocus()
})
