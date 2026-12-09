import { QueryClient, QueryClientProvider } from '@tanstack/react-query'
import { fireEvent, render, screen } from '@testing-library/react'
import userEvent from '@testing-library/user-event'

import { SendReportForm } from '@/features/maintenance/MaintenanceReports'
import { api } from '@/lib/api'
import type { MaintenanceRecord } from '@/types/api'

afterEach(() => vi.restoreAllMocks())

const record = (id: number, type: MaintenanceRecord['maintenance_type'], reported_in: number[] = []) => ({
  record: {
    id,
    device_code: 'esp32-01',
    sensor_code: null,
    performed_at: '2026-12-01T14:00:00Z',
    maintenance_type: type,
    description: `Trabajo ${id}`,
    final_status: 'operativo',
    items: [],
  } as unknown as MaintenanceRecord,
  reported_in,
})

function renderForm(items: ReturnType<typeof record>[], initialFilters = {}) {
  const get = vi.spyOn(api, 'get').mockImplementation(async (url: string) => ({
    data:
      url === '/maintenance-reports/preview'
        ? { items, first_date: '2026-11-01', last_date: '2026-12-01', min_date: '2025-12-03', max_date: '2026-12-03' }
        : [],
  }))
  const post = vi.spyOn(api, 'post').mockResolvedValue({ data: { id: 9 } })
  const onDone = vi.fn()
  render(
    <QueryClientProvider client={new QueryClient({ defaultOptions: { queries: { retry: false } } })}>
      <SendReportForm initialFilters={initialFilters} onDone={onDone} onCancel={() => {}} />
    </QueryClientProvider>,
  )
  return { get, post, onDone }
}

test('parte de los filtros aplicados, deja elegir los mantenimientos y envía el contenido', async () => {
  const { get, post, onDone } = renderForm([record(1, 'limpieza'), record(2, 'calibracion', [4])], {
    date_from: '2026-11-20T08:00',
    maintenance_type: 'limpieza',
  })
  expect(await screen.findByText('Trabajo 1', { exact: false })).toBeInTheDocument()
  expect(get).toHaveBeenCalledWith(
    '/maintenance-reports/preview',
    expect.objectContaining({
      params: expect.objectContaining({ date_from: '2026-11-20', maintenance_type: 'limpieza' }),
    }),
  )
  expect(screen.getByText(/Ya incluido en el informe #4/)).toBeInTheDocument()
  expect(screen.getByText(/ya se informó/)).toBeInTheDocument()

  // Desmarca el que ya se informó.
  await userEvent.click(screen.getAllByRole('checkbox')[1] as HTMLElement)
  expect(screen.getByText(/Se incluirán/)).toHaveTextContent('Se incluirán 1 de 2')

  await userEvent.type(screen.getByLabelText('Asunto *'), 'Limpieza semanal')
  await userEvent.type(screen.getByLabelText('Resumen del trabajo realizado *'), 'Se limpiaron las mallas.')
  await userEvent.type(screen.getByLabelText('Recomendaciones y repuestos a comprar'), 'Comprar un DHT22.')
  await userEvent.click(screen.getByRole('button', { name: /Enviar informe/ }))
  expect(post).toHaveBeenCalledWith(
    '/maintenance-reports',
    expect.objectContaining({
      title: 'Limpieza semanal',
      recommendations: 'Comprar un DHT22.',
      findings: null,
      maintenance_type: 'limpieza',
      record_ids: [1],
    }),
  )
  expect(onDone).toHaveBeenCalled()
})

test('valida las fechas y el contenido antes de enviar', async () => {
  const { post } = renderForm([record(1, 'limpieza')])
  await screen.findByText('Trabajo 1', { exact: false })
  fireEvent.change(screen.getByLabelText('Desde'), { target: { value: '2999-01-01' } })
  expect(screen.getByText('No puede estar en el futuro')).toBeInTheDocument()
  expect(screen.getByText(/Corrija las fechas/)).toBeInTheDocument()
  await userEvent.click(screen.getByRole('button', { name: /Enviar informe/ }))
  expect(screen.getByText(/asunto de al menos 5/)).toBeInTheDocument()
  expect(post).not.toHaveBeenCalled()
})

test('limpiar filtros vuelve a los últimos 7 días sin filtros', async () => {
  const { get } = renderForm([record(1, 'limpieza')], { maintenance_type: 'limpieza', device_id: '3' })
  await screen.findByText('Trabajo 1', { exact: false })
  const clear = screen.getByRole('button', { name: /Limpiar filtros/ })
  expect(clear).toBeEnabled()
  await userEvent.click(clear)
  expect(screen.getByLabelText('Tipo de mantenimiento')).toHaveValue('')
  expect(clear).toBeDisabled()
  const last = get.mock.calls.at(-1)?.[1] as { params: Record<string, string> }
  expect(last.params.maintenance_type).toBeUndefined()
  expect(last.params.device_id).toBeUndefined()
})
