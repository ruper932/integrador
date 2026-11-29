import { QueryClient, QueryClientProvider } from '@tanstack/react-query'
import { render, screen } from '@testing-library/react'

import { PredictionHistory } from '@/features/ml/PredictionHistory'
import { api } from '@/lib/api'
import type { Prediction, PredictionComparison, ReportDefinition } from '@/types/api'

const base: Prediction = {
  id: 1,
  device_id: 4,
  device_code: 'esp32-01',
  device_name: 'Estación norte',
  base_date: '2026-11-24',
  target_date: '2026-11-25',
  generated_at: '2026-11-25T04:00:00Z',
  origin: 'automatica',
  status: 'generada',
  result_liters: 43.8,
  actual_liters: 38.1,
  error_liters: 5.7,
  day_complete: true,
  model_version: 'titicachi-0.2.0',
  mesh_area_m2: 40,
  variables: {},
  missing: [],
  filled: [],
}

function renderWith(permissions: string[], items: Prediction[]) {
  const comparison: PredictionComparison = {
    date_from: '2026-10-28',
    date_to: '2026-11-26',
    summary: { days_compared: 1, mae_liters: 5.7, bias_liters: 5.7, total_estimated_liters: 43.8, total_actual_liters: 38.1 },
    items,
  }
  vi.spyOn(api, 'get').mockImplementation(async (url: string) =>
    url === '/auth/me'
      ? { data: { permissions } }
      : url === '/reports/catalog'
        ? { data: [PREDICTION_REPORT] }
        : { data: comparison },
  )
  render(
    <QueryClientProvider client={new QueryClient({ defaultOptions: { queries: { retry: false } } })}>
      <PredictionHistory />
    </QueryClientProvider>,
  )
}

const PREDICTION_REPORT: ReportDefinition = {
  kind: 'predicciones',
  module: 'Estimación de volumen',
  label: 'Predicciones y volumen real',
  description: '',
  filters: [
    { key: 'date_range', label: 'Periodo', required: false },
    { key: 'device_id', label: 'Dispositivo', required: false },
  ],
}

afterEach(() => vi.restoreAllMocks())

test('muestra el resumen, el error y quién puede registrar la de hoy', async () => {
  renderWith(['predicciones.consultar', 'predicciones.generar'], [
    base,
    { ...base, id: 2, target_date: '2026-11-26', origin: 'retrospectiva', actual_liters: 4.5, error_liters: null, day_complete: false },
  ])
  expect(await screen.findByText('Sobreestima 5,7 L')).toBeInTheDocument()
  expect(screen.getAllByText('+5,7 L').length).toBeGreaterThan(0)
  expect(screen.getAllByText('(en curso)').length).toBeGreaterThan(0)
  expect(screen.getByRole('button', { name: /Registrar predicción de hoy/ })).toBeInTheDocument()
})

test('sin permiso de consulta no se muestra; sin permiso de generar no hay botón', async () => {
  renderWith(['predicciones.consultar'], [base])
  expect(await screen.findByText('Historial de predicciones')).toBeInTheDocument()
  expect(screen.queryByRole('button', { name: /Registrar/ })).not.toBeInTheDocument()
})

test('con permiso de reportes exporta el historial con sus filtros', async () => {
  renderWith(['predicciones.consultar', 'reportes.generar'], [{ ...base, filled: ['humedad_media'] }])
  expect(await screen.findByRole('button', { name: /Exportar/ })).toBeInTheDocument()
  expect(screen.getAllByText('1 con NASA POWER').length).toBeGreaterThan(0)
})
