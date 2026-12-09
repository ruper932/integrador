import { QueryClient, QueryClientProvider } from '@tanstack/react-query'
import { render, screen } from '@testing-library/react'
import userEvent from '@testing-library/user-event'
import { MemoryRouter } from 'react-router'

import { AnalysisPage } from '@/features/analysis/AnalysisPage'
import { api } from '@/lib/api'

afterEach(() => vi.restoreAllMocks())

test('los filtros del análisis se pueden limpiar', async () => {
  const get = vi.spyOn(api, 'get').mockImplementation(async (url: string) => {
    if (url === '/reports/date-bounds')
      return { data: { first: new Date(Date.now() - 60 * 86_400_000).toISOString(), last: new Date().toISOString() } }
    if (url === '/auth/me') return { data: { permissions: [] } }
    if (url === '/analysis') return { data: { date_from: '', date_to: '' } }
    return { data: [] }
  })
  render(
    <QueryClientProvider client={new QueryClient({ defaultOptions: { queries: { retry: false } } })}>
      <MemoryRouter>
        <AnalysisPage />
      </MemoryRouter>
    </QueryClientProvider>,
  )
  await screen.findByText(/Hay registros del/)
  expect(screen.queryByRole('button', { name: /Limpiar filtros/ })).not.toBeInTheDocument()
  await userEvent.click(screen.getByRole('button', { name: 'Últimos 7 días' }))
  const from = screen.getByLabelText('Desde') as HTMLInputElement
  expect(from.value).not.toBe('')
  await userEvent.click(screen.getByRole('button', { name: /Limpiar filtros/ }))
  expect(from.value).toBe('')
  expect((screen.getByLabelText('Hasta') as HTMLInputElement).value).toBe('')
  // El análisis se consulta sin fechas otra vez (los últimos 30 días del servidor).
  const lastCall = get.mock.calls.filter(([url]) => url === '/analysis').at(-1)
  expect(lastCall?.[1]).toEqual({ params: {} })
})
