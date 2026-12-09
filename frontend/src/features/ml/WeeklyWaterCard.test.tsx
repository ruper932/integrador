import { QueryClient, QueryClientProvider } from '@tanstack/react-query'
import { render, screen } from '@testing-library/react'

import { WeeklyWaterCard } from '@/features/ml/WeeklyWaterCard'
import { api } from '@/lib/api'
import type { WeeklyOutlook } from '@/types/api'

afterEach(() => vi.restoreAllMocks())

const day = (n: number) => `2026-12-${String(n).padStart(2, '0')}`

function renderWith(data: Partial<WeeklyOutlook>) {
  vi.spyOn(api, 'get').mockResolvedValue({ data })
  render(
    <QueryClientProvider client={new QueryClient({ defaultOptions: { queries: { retry: false } } })}>
      <WeeklyWaterCard />
    </QueryClientProvider>,
  )
}

test('muestra lo captado la última semana, lo previsto y el cambio', async () => {
  renderWith({
    estaciones: ['esp32-01'],
    variacion: 0.2,
    semana_pasada: {
      desde: day(1),
      hasta: day(7),
      total_litros: 500,
      dias_con_datos: 7,
      dias: Array.from({ length: 7 }, (_, i) => ({ fecha: day(i + 1), litros: 500 / 7 })),
    },
    proxima_semana: {
      desde: day(8),
      hasta: day(14),
      total_litros: 600,
      ajuste_climatologia: 0.9,
      dias: Array.from({ length: 7 }, (_, i) => ({
        fecha: day(i + 8),
        litros: 600 / 7,
        metodo: i === 0 ? ('modelo' as const) : ('climatologia' as const),
      })),
    },
  })
  expect(await screen.findByText('Captada la última semana')).toBeInTheDocument()
  expect(screen.getByText('500')).toBeInTheDocument()
  expect(screen.getByText('600')).toBeInTheDocument()
  expect(screen.getByText(/\+20 %/)).toBeInTheDocument()
  expect(screen.getByText(/≈ 25 bidones/)).toBeInTheDocument() // 500 L / 20 L
})

test('sin estaciones con volumen no muestra nada', async () => {
  renderWith({ estaciones: [] })
  await new Promise((r) => setTimeout(r, 50))
  expect(screen.queryByText('Captada la última semana')).not.toBeInTheDocument()
})
