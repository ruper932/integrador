import { QueryClient, QueryClientProvider } from '@tanstack/react-query'
import { render, screen, waitFor } from '@testing-library/react'
import userEvent from '@testing-library/user-event'
import { useState } from 'react'

import { FilterToolbar } from '@/features/reports/FilterToolbar'
import type { FilterValues } from '@/features/reports/ReportFilterField'
import { api } from '@/lib/api'

const last = new Date(Date.now() - 3_600_000).toISOString()
const first = new Date(Date.now() - 90 * 86_400_000).toISOString()

function mockApi(bounds: { first: string | null; last: string | null }) {
  return vi.spyOn(api, 'get').mockImplementation(async (url: string) => {
    if (url === '/reports/date-bounds') return { data: bounds }
    if (url === '/auth/me') return { data: { permissions: [] } }
    return { data: [] }
  })
}

function Harness() {
  const [values, setValues] = useState<FilterValues>({})
  return (
    <FilterToolbar kinds={['auditoria']} keys={['date_range']} values={values} onChange={setValues} />
  )
}

function renderToolbar() {
  render(
    <QueryClientProvider client={new QueryClient({ defaultOptions: { queries: { retry: false } } })}>
      <Harness />
    </QueryClientProvider>,
  )
}

afterEach(() => vi.restoreAllMocks())

test('un periodo frecuente fija «Desde» y «Hasta» y «Limpiar filtros» los vacía', async () => {
  mockApi({ first, last })
  renderToolbar()
  expect(await screen.findByText(/Hay registros del/)).toBeInTheDocument()
  await userEvent.click(screen.getByRole('button', { name: 'Últimos 7 días' }))
  const from = screen.getByLabelText('Desde') as HTMLInputElement
  const to = screen.getByLabelText('Hasta') as HTMLInputElement
  // Antes, el segundo cambio pisaba al primero y «Desde» quedaba vacío.
  expect(from.value).not.toBe('')
  expect(to.value).not.toBe('')
  expect(from.value < to.value).toBe(true)
  await userEvent.click(screen.getByRole('button', { name: /Limpiar filtros/ }))
  expect(from.value).toBe('')
  expect(to.value).toBe('')
})

test('las fechas quedan limitadas al rango con registros', async () => {
  mockApi({ first, last })
  renderToolbar()
  await screen.findByText(/Hay registros del/)
  const from = screen.getByLabelText('Desde') as HTMLInputElement
  expect(from.min).not.toBe('')
  expect(from.max).not.toBe('')
  await userEvent.type(from, '2020-01-01T00:00')
  expect(await screen.findByText(/No hay registros antes del/)).toBeInTheDocument()
})

test('sin registros, las fechas se desactivan y se avisa', async () => {
  mockApi({ first: null, last: null })
  renderToolbar()
  expect(await screen.findByText('Todavía no hay registros para filtrar por fecha.')).toBeInTheDocument()
  await waitFor(() => expect(screen.getByLabelText('Desde')).toBeDisabled())
  expect(screen.getByRole('button', { name: 'Últimos 7 días' })).toBeDisabled()
})
