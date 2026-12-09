import { useQuery } from '@tanstack/react-query'
import { ArrowDownRight, ArrowRight, ArrowUpRight, BrainCircuit, Droplets } from 'lucide-react'
import { Bar, BarChart, CartesianGrid, Cell, ReferenceLine, ResponsiveContainer, Tooltip, XAxis, YAxis } from 'recharts'

import { CardHead, ErrorAlert } from '@/components/common'
import { Badge } from '@/components/ui/badge'
import { Card, CardContent } from '@/components/ui/card'
import { ChartNote } from '@/features/analysis/charts'
import { api } from '@/lib/api'
import { formatCalendarDate, formatNumber } from '@/lib/format'
import { cn } from '@/lib/utils'
import type { OutlookDay, WeeklyOutlook } from '@/types/api'

const REAL = 'var(--chart-1)'
const FORECAST = 'var(--chart-2)'
const BIDON_LITROS = 20 // referencia cotidiana para dimensionar el agua

const weekday = (iso: string) =>
  new Intl.DateTimeFormat('es-BO', { weekday: 'short', day: '2-digit', timeZone: 'UTC' }).format(new Date(`${iso}T00:00:00Z`))
const shortRange = (from: string, to: string) => `${formatCalendarDate(from).slice(0, 5)} – ${formatCalendarDate(to).slice(0, 5)}`

function Total({
  label,
  liters,
  range,
  color,
  foot,
}: {
  label: string
  liters: number | null
  range: string
  color: string
  foot: string
}) {
  return (
    <div className="min-w-0 rounded-xl border p-4" style={{ background: `color-mix(in oklab, ${color} 9%, var(--card))` }}>
      <div className="flex items-center gap-2 text-sm font-medium">
        <span aria-hidden className="inline-block size-2.5 rounded-full" style={{ background: color }} />
        {label}
      </div>
      <div className="mt-2 flex items-baseline gap-1.5">
        <span className="text-4xl font-semibold tracking-tight tabular-nums sm:text-5xl">{formatNumber(liters, 0)}</span>
        <span className="text-muted-foreground text-lg">litros</span>
      </div>
      <div className="text-muted-foreground mt-1 text-xs">{range}</div>
      <div className="mt-2 text-xs">{foot}</div>
    </div>
  )
}

function Change({ value }: { value: number | null }) {
  if (value === null) return null
  const pct = Math.round(value * 100)
  const Icon = pct > 2 ? ArrowUpRight : pct < -2 ? ArrowDownRight : ArrowRight
  const tone = pct > 2 ? 'text-success bg-success-soft' : pct < -2 ? 'text-warning bg-warning-soft' : 'text-muted-foreground bg-muted'
  const text = pct > 2 ? 'más que la semana pasada' : pct < -2 ? 'menos que la semana pasada' : 'similar a la semana pasada'
  return (
    <div className="flex flex-col items-center justify-center gap-1 text-center">
      <span className={cn('inline-flex items-center gap-1 rounded-full px-3 py-1 text-sm font-semibold tabular-nums', tone)}>
        <Icon className="size-4" aria-hidden />
        {pct > 0 ? '+' : ''}
        {pct} %
      </span>
      <span className="text-muted-foreground max-w-36 text-xs">{text}</span>
    </div>
  )
}

/** Agua captada los últimos 7 días y prevista para los 7 siguientes (modelo + climatología de Titicachi). */
export function WeeklyWaterCard({ className }: { className?: string }) {
  const query = useQuery({
    queryKey: ['ml', 'outlook'],
    queryFn: async () => (await api.get<WeeklyOutlook>('/ml/outlook')).data,
    refetchInterval: 10 * 60_000,
  })
  if (query.error) return <ErrorAlert error={query.error} />
  const data = query.data
  if (!data?.estaciones?.length) return null // sin estaciones con volumen no hay nada que mostrar

  const past = data.semana_pasada
  const next = data.proxima_semana
  const chart = [
    ...past.dias.map((d: OutlookDay) => ({ x: weekday(d.fecha), fecha: d.fecha, litros: d.litros, tipo: 'real' as const })),
    ...next.dias.map((d: OutlookDay) => ({
      x: weekday(d.fecha),
      fecha: d.fecha,
      litros: d.litros,
      tipo: d.metodo === 'modelo' ? ('modelo' as const) : ('climatologia' as const),
    })),
  ]
  const today = chart[past.dias.length]?.x
  const bidones = (liters: number | null) => (liters === null ? '—' : formatNumber(Math.round(liters / BIDON_LITROS), 0))

  return (
    <Card className={className}>
      <CardHead
        title={
          <span className="flex items-center gap-2">
            <Droplets className="size-4" aria-hidden /> Agua de la semana
          </span>
        }
        subtitle={`Estaciones: ${data.estaciones.join(', ')}`}
        actions={
          <Badge variant="warning">
            <BrainCircuit aria-hidden /> Previsión provisional
          </Badge>
        }
      />
      <CardContent className="grid gap-5">
        <div className="grid items-stretch gap-3 sm:grid-cols-[1fr_auto_1fr]">
          <Total
            label="Captada la última semana"
            liters={past.total_litros}
            range={`${shortRange(past.desde, past.hasta)} · ${past.dias_con_datos} de 7 días con datos`}
            color={REAL}
            foot={`≈ ${bidones(past.total_litros)} bidones de ${BIDON_LITROS} L`}
          />
          <Change value={data.variacion} />
          <Total
            label="Prevista para la próxima semana"
            liters={next.total_litros}
            range={shortRange(next.desde, next.hasta)}
            color={FORECAST}
            foot={`≈ ${bidones(next.total_litros)} bidones de ${BIDON_LITROS} L`}
          />
        </div>

        <div className="h-56 w-full" role="img" aria-label="Agua captada por día la última semana y prevista la próxima">
          <ResponsiveContainer>
            <BarChart data={chart} margin={{ top: 16, right: 8, bottom: 0, left: -8 }} barCategoryGap="18%">
              <CartesianGrid vertical={false} stroke="var(--grid)" strokeDasharray="3 5" />
              <XAxis dataKey="x" tick={{ fill: 'var(--muted-foreground)', fontSize: 11 }} tickLine={false} axisLine={false} interval={0} />
              <YAxis
                tick={{ fill: 'var(--muted-foreground)', fontSize: 12 }}
                tickLine={false}
                axisLine={false}
                width={48}
                tickFormatter={(v: number) => formatNumber(v, 0)}
              />
              <Tooltip
                cursor={{ fill: 'var(--muted)' }}
                labelFormatter={(_label, items) => formatCalendarDate(items?.[0]?.payload?.fecha)}
                formatter={(value, _name, item) => [
                  `${formatNumber(Number(value), 1)} L`,
                  item.payload.tipo === 'real' ? 'Captado' : item.payload.tipo === 'modelo' ? 'Previsto (modelo)' : 'Previsto (clima histórico)',
                ]}
                contentStyle={{ background: 'var(--popover)', border: '1px solid var(--border)', borderRadius: 8, fontSize: 12 }}
                labelStyle={{ color: 'var(--foreground)', fontWeight: 584 }}
                itemStyle={{ color: 'var(--foreground)' }}
              />
              {today && (
                <ReferenceLine
                  x={today}
                  stroke="var(--muted-foreground)"
                  strokeDasharray="3 3"
                  label={{ value: 'hoy', position: 'top', fill: 'var(--muted-foreground)', fontSize: 11 }}
                />
              )}
              <Bar dataKey="litros" radius={[4, 4, 0, 0]} maxBarSize={36} isAnimationActive={false}>
                {chart.map((d) => (
                  <Cell
                    key={d.fecha}
                    fill={d.tipo === 'real' ? REAL : FORECAST}
                    fillOpacity={d.tipo === 'climatologia' ? 0.5 : 1}
                  />
                ))}
              </Bar>
            </BarChart>
          </ResponsiveContainer>
        </div>
        <ChartNote
          legend={[
            { color: REAL, label: 'Captado (medido)' },
            { color: FORECAST, label: 'Hoy: estimado por el modelo' },
            { color: FORECAST, label: 'Días siguientes: clima histórico', faded: true },
          ]}
        >
          La última semana suma lo que midieron las estaciones (días sin datos no se cuentan como cero). La previsión de
          hoy viene del modelo de predicción; para los días siguientes el modelo todavía no tiene datos, así que se usa
          el promedio de esas fechas en Titicachi (NASA POWER 2015–2025)
          {next.ajuste_climatologia !== null && next.ajuste_climatologia !== 1
            ? `, ajustado según cómo viene la semana (×${formatNumber(next.ajuste_climatologia, 2)})`
            : ''}
          . Es una orientación: la niebla real puede variar mucho de un día a otro.
        </ChartNote>
      </CardContent>
    </Card>
  )
}
