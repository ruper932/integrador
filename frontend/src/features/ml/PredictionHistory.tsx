import { useMutation, useQuery, useQueryClient } from '@tanstack/react-query'
import { History, Plus } from 'lucide-react'
import { useState } from 'react'
import { CartesianGrid, Legend, Line, LineChart, ResponsiveContainer, Tooltip, XAxis, YAxis } from 'recharts'

import { CardHead, EmptyState, ErrorAlert, Field, Loading, NativeSelect } from '@/components/common'
import { Badge } from '@/components/ui/badge'
import { Button } from '@/components/ui/button'
import { Card, CardContent } from '@/components/ui/card'
import { Table, TableBody, TableCell, TableHead, TableHeader, TableRow } from '@/components/ui/table'
import { ChartOrTable } from '@/features/analysis/charts'
import { useHasPermission } from '@/features/auth/useAuth'
import { ExportControls, useModuleReports } from '@/features/reports/FilterToolbar'
import { api } from '@/lib/api'
import { formatCalendarDate, formatNumber } from '@/lib/format'
import type { Prediction, PredictionComparison } from '@/types/api'

const PERIODS = [
  { days: 7, label: 'Últimos 7 días' },
  { days: 30, label: 'Últimos 30 días' },
  { days: 90, label: 'Últimos 90 días' },
]
const ORIGIN: Record<Prediction['origin'], string> = {
  automatica: 'Automática',
  solicitada: 'Solicitada',
  retrospectiva: 'Retrospectiva',
}
// Real en azul y estimado en arcilla con línea discontinua (DESIGN.md), tokens validados en claro y oscuro.
const REAL = 'var(--chart-2)'
const ESTIMATED = 'var(--chart-3)'
const KEY = ['predictions', 'comparison']

function isoDaysAgo(days: number): string {
  const d = new Date(Date.now() - days * 86_400_000)
  return `${d.getFullYear()}-${String(d.getMonth() + 1).padStart(2, '0')}-${String(d.getDate()).padStart(2, '0')}`
}

const liters = (v: number | null) => (v === null ? '—' : `${formatNumber(v, 1)} L`)

function Chart({ items }: { items: Prediction[] }) {
  const data = items.map((p) => ({
    x: formatCalendarDate(p.target_date),
    real: p.actual_liters,
    estimado: p.result_liters,
  }))
  return (
    <div className="h-72 w-full" role="img" aria-label="Volumen real y estimado por día; use «Ver tabla» para leer los valores">
      <ResponsiveContainer>
        <LineChart data={data} margin={{ top: 8, right: 12, bottom: 0, left: -8 }}>
          <CartesianGrid vertical={false} stroke="var(--grid)" strokeDasharray="3 5" />
          <XAxis dataKey="x" tick={{ fill: 'var(--muted-foreground)', fontSize: 12 }} tickLine={false} axisLine={false} minTickGap={24} />
          <YAxis tick={{ fill: 'var(--muted-foreground)', fontSize: 12 }} tickLine={false} axisLine={false} width={48} />
          <Tooltip
            formatter={(value, name) => [value === null || value === undefined ? 'Sin dato' : `${formatNumber(Number(value), 1)} L`, name]}
            contentStyle={{ background: 'var(--popover)', border: '1px solid var(--border)', borderRadius: 8, fontSize: 12 }}
          />
          <Legend wrapperStyle={{ fontSize: 12 }} />
          <Line dataKey="real" name="Real" stroke={REAL} strokeWidth={2} dot={false} connectNulls={false} isAnimationActive={false} />
          <Line dataKey="estimado" name="Estimado" stroke={ESTIMATED} strokeWidth={2} strokeDasharray="6 4" dot={false} isAnimationActive={false} />
        </LineChart>
      </ResponsiveContainer>
    </div>
  )
}

function PredictionsTable({ items }: { items: Prediction[] }) {
  return (
    <div className="max-h-96 overflow-auto">
      <Table>
        <TableHeader>
          <TableRow>
            <TableHead>Día predicho</TableHead>
            <TableHead>Estación</TableHead>
            <TableHead className="text-right">Estimado</TableHead>
            <TableHead className="text-right">Real</TableHead>
            <TableHead className="text-right">Error</TableHead>
            <TableHead>Datos</TableHead>
            <TableHead>Origen</TableHead>
            <TableHead>Modelo</TableHead>
          </TableRow>
        </TableHeader>
        <TableBody>
          {[...items].reverse().map((p) => (
            <TableRow key={p.id}>
              <TableCell>{formatCalendarDate(p.target_date)}</TableCell>
              <TableCell>{p.device_code}</TableCell>
              <TableCell className="text-right tabular-nums">
                {p.status === 'generada' ? liters(p.result_liters) : <Badge variant="warning">Datos insuficientes</Badge>}
              </TableCell>
              <TableCell className="text-right tabular-nums">
                {liters(p.actual_liters)}
                {!p.day_complete && p.actual_liters !== null && <span className="text-muted-foreground"> (en curso)</span>}
              </TableCell>
              <TableCell className="text-right tabular-nums">
                {p.error_liters === null ? '—' : `${p.error_liters > 0 ? '+' : ''}${formatNumber(p.error_liters, 1)} L`}
              </TableCell>
              <TableCell>
                {p.filled.length > 0 ? (
                  <Badge variant="info" title={`Completadas con NASA POWER: ${p.filled.join(', ')}`}>
                    {p.filled.length} con NASA POWER
                  </Badge>
                ) : (
                  <span className="text-muted-foreground">Estación</span>
                )}
              </TableCell>
              <TableCell>{ORIGIN[p.origin]}</TableCell>
              <TableCell className="text-muted-foreground text-xs">{p.model_version}</TableCell>
            </TableRow>
          ))}
        </TableBody>
      </Table>
    </div>
  )
}

/** Historial de predicciones guardadas y comparación con el volumen real medido (permiso predicciones.consultar). */
export function PredictionHistory() {
  const can = useHasPermission()
  const qc = useQueryClient()
  const [days, setDays] = useState(30)
  const [deviceId, setDeviceId] = useState('')
  const params = { date_from: isoDaysAgo(days - 1), ...(deviceId ? { device_id: deviceId } : {}) }
  const comparison = useQuery({
    queryKey: [...KEY, params],
    queryFn: async () => (await api.get<PredictionComparison>('/predictions/comparison', { params })).data,
    enabled: can('predicciones.consultar'),
  })
  const [report] = useModuleReports(['predicciones'])
  const record = useMutation({
    mutationFn: async () => (await api.post<Prediction[]>('/predictions', {})).data,
    onSuccess: () => qc.invalidateQueries({ queryKey: KEY }),
  })
  if (!can('predicciones.consultar')) return null

  const data = comparison.data
  const stations = [...new Map((data?.items ?? []).map((p) => [p.device_id, p.device_code])).entries()]
  // El gráfico necesita una estación: la elegida o, si hay varias, la primera.
  const shownId = deviceId ? Number(deviceId) : stations[0]?.[0]
  const chartItems = (data?.items ?? []).filter((p) => p.device_id === shownId)
  const s = data?.summary

  return (
    <Card>
      <CardHead
        title={
          <span className="flex items-center gap-2">
            <History className="size-4" aria-hidden /> Historial de predicciones
          </span>
        }
        subtitle="Cada predicción queda guardada con sus variables, el modelo usado y, al terminar el día, el volumen real medido."
        actions={
          can('predicciones.generar') && (
            <Button size="sm" variant="outline" onClick={() => record.mutate()} disabled={record.isPending}>
              <Plus /> Registrar predicción de hoy
            </Button>
          )
        }
      />
      <CardContent className="grid gap-4">
        <div className="grid gap-3 sm:grid-cols-2 lg:grid-cols-4">
          <Field label="Periodo" htmlFor="ph-days">
            <NativeSelect id="ph-days" value={days} onChange={(e) => setDays(Number(e.target.value))}>
              {PERIODS.map((p) => (
                <option key={p.days} value={p.days}>
                  {p.label}
                </option>
              ))}
            </NativeSelect>
          </Field>
          <Field label="Estación" htmlFor="ph-device">
            <NativeSelect id="ph-device" value={deviceId} onChange={(e) => setDeviceId(e.target.value)}>
              <option value="">Todas</option>
              {stations.map(([id, code]) => (
                <option key={id} value={id}>
                  {code}
                </option>
              ))}
            </NativeSelect>
          </Field>
          {report && (
            <div className="flex items-end sm:col-span-2">
              <ExportControls report={report} values={{ date_from: `${isoDaysAgo(days - 1)}T00:00`, device_id: deviceId }} />
            </div>
          )}
        </div>
        <ErrorAlert error={comparison.error ?? record.error} />
        {comparison.isLoading && <Loading />}
        {data && data.items.length === 0 && (
          <EmptyState icon={History} title="Sin predicciones en el periodo" description="El sistema registra una por día y estación activa." />
        )}
        {data && data.items.length > 0 && (
          <>
            <dl className="grid gap-3 sm:grid-cols-2 lg:grid-cols-4">
              <div className="bg-muted/60 rounded-lg px-3 py-2">
                <dt className="text-muted-foreground text-xs">Días comparados</dt>
                <dd className="text-lg font-semibold tabular-nums">{s?.days_compared ?? 0}</dd>
              </div>
              <div className="bg-muted/60 rounded-lg px-3 py-2">
                <dt className="text-muted-foreground text-xs">Error medio</dt>
                <dd className="text-lg font-semibold tabular-nums">{s?.mae_liters === null ? '—' : `${formatNumber(s?.mae_liters, 1)} L/día`}</dd>
              </div>
              <div className="bg-muted/60 rounded-lg px-3 py-2">
                <dt className="text-muted-foreground text-xs">Tendencia</dt>
                <dd className="text-lg font-semibold">
                  {s?.bias_liters === null || s?.bias_liters === undefined
                    ? '—'
                    : `${s.bias_liters >= 0 ? 'Sobreestima' : 'Subestima'} ${formatNumber(Math.abs(s.bias_liters), 1)} L`}
                </dd>
              </div>
              <div className="bg-muted/60 rounded-lg px-3 py-2">
                <dt className="text-muted-foreground text-xs">Total real / estimado</dt>
                <dd className="text-lg font-semibold tabular-nums">
                  {s?.total_actual_liters === null ? '—' : `${formatNumber(s?.total_actual_liters, 0)} / ${formatNumber(s?.total_estimated_liters, 0)} L`}
                </dd>
              </div>
            </dl>
            {chartItems.length > 0 && (
              <figure className="grid gap-2">
                <figcaption className="text-sm">
                  <span className="font-semibold">Real vs. estimado</span> · {stations.find(([id]) => id === shownId)?.[1]}
                </figcaption>
                <ChartOrTable title="Real vs. estimado" chart={<Chart items={chartItems} />} table={<PredictionsTable items={chartItems} />} />
              </figure>
            )}
            <PredictionsTable items={data.items} />
            <p className="text-muted-foreground text-xs">
              «Retrospectiva»: calculada después para un día pasado, solo con los datos que había al cierre del día anterior.
              El error se muestra cuando el día predicho terminó. «Con NASA POWER»: variables que la estación no midió,
              tomadas de la climatología de Titicachi (media del mismo día del año, 2015–2025). Excel y PDF incluyen el resumen
              y los gráficos; CSV, solo los datos.
            </p>
          </>
        )}
      </CardContent>
    </Card>
  )
}
