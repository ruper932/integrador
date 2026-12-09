import { useQuery } from '@tanstack/react-query'
import { BrainCircuit, CloudOff, Cpu } from 'lucide-react'

import { EmptyState, ErrorAlert, Loading, Notice, PageHeader } from '@/components/common'
import { Badge } from '@/components/ui/badge'
import { Card, CardContent } from '@/components/ui/card'
import { Table, TableBody, TableCell, TableRow } from '@/components/ui/table'
import { api } from '@/lib/api'
import { formatCalendarDate, formatNumber, relativeTime } from '@/lib/format'
import { PredictionHistory } from '@/features/ml/PredictionHistory'
import { WeeklyWaterCard } from '@/features/ml/WeeklyWaterCard'
import type { ProvisionalPrediction, ProvisionalStation } from '@/types/api'

// Nombres legibles de las variables del modelo (backend/app/business/ml/features.py).
const VARIABLE_LABELS: Record<string, string> = {
  volumen_dia: 'Volumen del día base (L)',
  volumen_dia_anterior: 'Volumen del día anterior (L)',
  volumen_media_7d: 'Volumen medio de 7 días (L)',
  humedad_media: 'Humedad media (%)',
  humedad_max: 'Humedad máxima (%)',
  horas_humedad_95: 'Horas con humedad ≥ 95 %',
  temperatura_media: 'Temperatura media (°C)',
  temperatura_rango: 'Rango de temperatura (°C)',
  viento_medio: 'Viento medio (m/s)',
  presion_media: 'Presión media (hPa)',
  presion_cambio: 'Cambio de presión (hPa)',
  niebla_media: 'Niebla media (%)',
  horas_niebla_40: 'Horas con niebla ≥ 40 %',
  niebla_ultimas_6h: 'Niebla, últimas 6 h (%)',
  dia_anio_sen: 'Época del año (seno)',
  dia_anio_cos: 'Época del año (coseno)',
}

const litres = (value: number | null) => (value === null ? '—' : `${formatNumber(value, 1)} L`)

function StationCard({ station }: { station: ProvisionalStation }) {
  const generated = station.estado === 'generada'
  const filled = new Set(station.completadas)
  const missingNotFilled = station.faltantes.filter((f) => !filled.has(f))
  return (
    <Card>
      <CardContent className="grid gap-4">
        <div className="flex flex-wrap items-start justify-between gap-2">
          <div>
            <div className="text-muted-foreground text-xs">{station.device_code}</div>
            <h2 className="text-lg font-semibold">{station.device_name}</h2>
            <div className="text-muted-foreground text-sm">
              {station.fog_collector ?? 'Sin atrapanieblas'}
              {station.mesh_area_m2 !== null && ` · malla de ${formatNumber(station.mesh_area_m2, 0)} m²`}
            </div>
          </div>
          <Badge variant="secondary">
            <Cpu aria-hidden /> Último envío {relativeTime(station.last_seen_at)}
          </Badge>
        </div>

        <div className="grid gap-3 sm:grid-cols-3">
          <div className="bg-muted/60 rounded-lg border p-3">
            <div className="text-muted-foreground text-xs">Estimado para hoy</div>
            {generated ? (
              <div className="text-2xl font-semibold tabular-nums">{litres(station.resultado_litros)}</div>
            ) : (
              <div className="text-warning font-medium">Datos insuficientes</div>
            )}
          </div>
          <div className="rounded-lg border p-3">
            <div className="text-muted-foreground text-xs">Referencia: media de 7 días</div>
            <div className="text-xl font-semibold tabular-nums">{litres(station.referencia_media_7d_litros)}</div>
          </div>
          <div className="rounded-lg border p-3">
            <div className="text-muted-foreground text-xs">Captado hoy hasta ahora</div>
            <div className="text-xl font-semibold tabular-nums">{litres(station.captado_hoy_litros)}</div>
          </div>
        </div>

        {station.completadas.length > 0 && (
          <Notice tone="info" title="Completada con el dataset de Titicachi">
            La estación no midió {station.completadas.length} de las variables del modelo; se tomaron de la climatología
            de Titicachi (NASA POWER, media del mismo día del año 2015–2025):{' '}
            {station.completadas.map((f) => VARIABLE_LABELS[f] ?? f).join(', ')}. La estimación orienta, pero no refleja
            las condiciones medidas de hoy.
          </Notice>
        )}
        {missingNotFilled.length > 0 && (
          <p className="text-muted-foreground text-sm">
            {generated ? 'Estimado sin: ' : 'Faltan datos de: '}
            {missingNotFilled.map((f) => VARIABLE_LABELS[f] ?? f).join(', ')}.
          </p>
        )}

        <details>
          <summary className="cursor-pointer text-sm font-medium">Variables usadas por el modelo</summary>
          <Table className="mt-2">
            <TableBody>
              {Object.entries(station.variables).map(([key, value]) => (
                <TableRow key={key}>
                  <TableCell>
                    {VARIABLE_LABELS[key] ?? key}
                    {filled.has(key) && <span className="text-muted-foreground text-xs"> · NASA POWER</span>}
                  </TableCell>
                  <TableCell className="text-right tabular-nums">{value === null ? 'sin dato' : formatNumber(value, 2)}</TableCell>
                </TableRow>
              ))}
            </TableBody>
          </Table>
        </details>
      </CardContent>
    </Card>
  )
}

export function ProvisionalPredictionPage() {
  const query = useQuery({
    queryKey: ['ml', 'provisional'],
    queryFn: async () => (await api.get<ProvisionalPrediction>('/ml/provisional')).data,
    refetchInterval: 5 * 60_000, // «en vivo»: se recalcula con las lecturas que van llegando
  })
  const data = query.data
  const model = data?.metricas_simulacion?.modelo
  const reference = data?.metricas_simulacion?.referencia_media_7d

  return (
    <>
      <PageHeader
        eyebrow="Análisis y predicción"
        title="Estimación de volumen"
        description={
          data
            ? `Volumen estimado para hoy (${formatCalendarDate(data.fecha_predicha)}) con los datos de cada estación hasta el cierre de ayer; lo que no midió se completa con el clima histórico de Titicachi.`
            : 'Volumen estimado para hoy con los datos de las estaciones.'
        }
        actions={
          <Badge variant="warning">
            <BrainCircuit aria-hidden /> Provisional
          </Badge>
        }
      />
      <ErrorAlert error={query.error} />
      {query.isLoading && <Loading />}
      {data && (
        <div className="grid gap-5">
          <Notice tone="warning" title="Módulo provisional">
            El modelo {data.version_modelo ?? ''} se entrenó con el clima real de Titicachi (NASA POWER, 2015–2022) y
            un volumen estimado con la fórmula física de captación de niebla, porque todavía no hay mediciones de
            volumen. Sus cifras orientan, pero no reemplazan las mediciones: se reentrenará con el volumen que registre
            la estación del C.E.A.
          </Notice>
          {!data.modelo_disponible && <Notice tone="danger" title="Modelo no disponible">{data.motivo}</Notice>}
          {data.modelo_disponible && <WeeklyWaterCard />}

          {data.modelo_disponible &&
            (data.estaciones.length === 0 ? (
              <Card>
                <CardContent>
                  <EmptyState
                    icon={CloudOff}
                    title="Sin datos disponibles"
                    description="No hay estaciones activas. La estimación aparece cuando se registra y activa una estación."
                  />
                </CardContent>
              </Card>
            ) : (
              <div className="grid gap-5 xl:grid-cols-2">
                {data.estaciones.map((s) => (
                  <StationCard key={s.device_id} station={s} />
                ))}
              </div>
            ))}

          {model && reference && (
            <p className="text-muted-foreground text-xs">
              En la prueba con 2023–2025 (días nunca vistos al entrenar, malla de 40 m²) el modelo se equivocó en
              promedio {formatNumber(model.mae_litros, 1)} L/día; la referencia simple (media de 7 días),{' '}
              {formatNumber(reference.mae_litros, 1)} L/día.
            </p>
          )}
        </div>
      )}
      <div className="mt-5">
        <PredictionHistory />
      </div>
    </>
  )
}
