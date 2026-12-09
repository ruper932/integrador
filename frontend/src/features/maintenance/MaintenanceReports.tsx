import { keepPreviousData, useMutation, useQuery, useQueryClient } from '@tanstack/react-query'
import { Eraser, Eye, FileDown } from 'lucide-react'
import { useState } from 'react'

import { FormActions, FormDialog } from '@/components/FormDialog'
import { CardHead, ErrorAlert, Field, Loading, NativeSelect, Notice, Pagination } from '@/components/common'
import { Button } from '@/components/ui/button'
import { Card, CardContent } from '@/components/ui/card'
import { Checkbox } from '@/components/ui/checkbox'
import { Input } from '@/components/ui/input'
import { Table, TableBody, TableCell, TableHead, TableHeader, TableRow } from '@/components/ui/table'
import { Textarea } from '@/components/ui/textarea'
import { useHasPermission } from '@/features/auth/useAuth'
import { useDevices } from '@/features/devices/api'
import { FINAL_LABELS, FINAL_STATUSES, MAINTENANCE_TYPES, TYPE_LABELS } from '@/features/maintenance/labels'
import { dayFromToday, periodErrors } from '@/features/maintenance/reportRules'
import type { FilterValues } from '@/features/reports/ReportFilterField'
import { api, downloadFile } from '@/lib/api'
import { formatCalendarDate, formatDateTime, formatNumber } from '@/lib/format'
import type {
  MaintenanceReport,
  MaintenanceReportDetail,
  MaintenanceReportPreview,
  Page,
  ReportFilterOptions,
} from '@/types/api'

const KEY = ['maintenance-reports']
const LIMIT = 10
const ORIGINS = { incidencia: 'Atención de reportes de incidencia', directo: 'Registro directo' } as const
const period = (r: MaintenanceReport) => `${formatCalendarDate(r.period_from)} al ${formatCalendarDate(r.period_to)}`

/** Filtros del listado de mantenimientos que también eligen qué incluir en el informe. */
const REPORT_FILTER_KEYS = ['device_id', 'maintenance_type', 'final_status', 'origin'] as const
type ScopeKey = (typeof REPORT_FILTER_KEYS)[number]
type Scope = { date_from: string; date_to: string } & Record<ScopeKey, string>

/** Periodo y filtros iniciales a partir de los aplicados en la pantalla (fecha y hora → solo el día). */
function initialScope(filters: FilterValues): Scope {
  const scope = {
    date_from: filters.date_from?.slice(0, 10) || dayFromToday(-6),
    date_to: filters.date_to?.slice(0, 10) || dayFromToday(0),
  } as Scope
  for (const key of REPORT_FILTER_KEYS) scope[key] = filters[key] ?? ''
  return scope
}

const CONTENT_FIELDS = [
  {
    key: 'observations',
    label: 'Resumen del trabajo realizado *',
    hint: 'Qué se hizo y en qué estaciones; por ejemplo, limpieza de mallas y revisión del pluviómetro.',
    rows: 4,
  },
  { key: 'findings', label: 'Problemas encontrados', hint: 'Fallas, daños o lecturas extrañas que vio en campo.', rows: 3 },
  {
    key: 'recommendations',
    label: 'Recomendaciones y repuestos a comprar',
    hint: 'Lo que la dirección debería decidir o adquirir.',
    rows: 3,
  },
  { key: 'pending_work', label: 'Pendientes para el próximo periodo', hint: undefined, rows: 2 },
] as const
type ContentKey = 'title' | (typeof CONTENT_FIELDS)[number]['key']

function contentErrors(c: Record<ContentKey, string>): Partial<Record<ContentKey, string>> {
  const errors: Partial<Record<ContentKey, string>> = {}
  if (c.title.trim().length < 5) errors.title = 'Escriba un asunto de al menos 5 caracteres'
  else if (c.title.trim().length > 150) errors.title = 'Máximo 150 caracteres'
  if (c.observations.trim().length < 10) errors.observations = 'Describa el trabajo en al menos 10 caracteres'
  for (const key of ['observations', 'findings', 'recommendations', 'pending_work'] as const) {
    if (c[key].trim().length > 4000) errors[key] = 'Máximo 4000 caracteres'
  }
  return errors
}

/**
 * El personal de mantenimiento envía al director los mantenimientos que finalizó: elige el periodo y los
 * filtros (parte de los aplicados en la pantalla), marca los que incluye y describe el trabajo.
 */
export function SendReportForm({
  initialFilters = {},
  onDone,
  onCancel,
}: {
  initialFilters?: FilterValues
  onDone: () => void
  onCancel: () => void
}) {
  const qc = useQueryClient()
  const devices = useDevices()
  const [scope, setScope] = useState<Scope>(() => initialScope(initialFilters))
  const [excluded, setExcluded] = useState<Set<number>>(new Set())
  const [content, setContent] = useState<Record<ContentKey, string>>({
    title: '',
    observations: '',
    findings: '',
    recommendations: '',
    pending_work: '',
  })
  const [touched, setTouched] = useState(false)

  const dateErrors = periodErrors(scope.date_from, scope.date_to)
  const defaults = initialScope({})
  const scopeApplied = (Object.keys(defaults) as (keyof Scope)[]).some((k) => scope[k] !== defaults[k])
  const validPeriod = !dateErrors.from && !dateErrors.to
  const params = Object.fromEntries(Object.entries(scope).filter(([, v]) => v))
  const preview = useQuery({
    queryKey: [...KEY, 'preview', params],
    enabled: validPeriod,
    placeholderData: keepPreviousData,
    queryFn: async () => (await api.get<MaintenanceReportPreview>('/maintenance-reports/preview', { params })).data,
  })
  const items = validPeriod ? (preview.data?.items ?? []) : []
  const chosen = items.filter((i) => !excluded.has(i.record.id))
  const errors = contentErrors(content)
  const valid = validPeriod && chosen.length > 0 && Object.keys(errors).length === 0

  const send = useMutation({
    mutationFn: async () =>
      (
        await api.post<MaintenanceReport>('/maintenance-reports', {
          ...params,
          device_id: scope.device_id ? Number(scope.device_id) : undefined,
          title: content.title.trim(),
          observations: content.observations.trim(),
          findings: content.findings.trim() || null,
          recommendations: content.recommendations.trim() || null,
          pending_work: content.pending_work.trim() || null,
          record_ids: chosen.map((i) => i.record.id),
        })
      ).data,
    onSuccess: () => {
      qc.invalidateQueries({ queryKey: KEY })
      onDone()
    },
  })
  const setFilter = (key: keyof Scope, value: string) => {
    setScope((s) => ({ ...s, [key]: value }))
    setExcluded(new Set())
  }
  const toggle = (id: number, on: boolean) =>
    setExcluded((s) => {
      const next = new Set(s)
      if (on) next.delete(id)
      else next.add(id)
      return next
    })
  const bounds = preview.data
  const byType = new Map<string, number>()
  for (const i of chosen) {
    const t = i.record.maintenance_type ? TYPE_LABELS[i.record.maintenance_type] : 'Sin tipo'
    byType.set(t, (byType.get(t) ?? 0) + 1)
  }
  const parts = chosen.reduce((n, i) => n + i.record.items.length, 0)
  const alreadyReported = chosen.filter((i) => i.reported_in.length > 0).length

  return (
    <form
      className="grid gap-5"
      noValidate
      onSubmit={(e) => {
        e.preventDefault()
        setTouched(true)
        if (valid) send.mutate()
      }}
    >
      <section className="grid gap-3" aria-labelledby="ri-scope">
        <div className="flex flex-wrap items-center justify-between gap-2">
          <h3 id="ri-scope" className="text-sm font-semibold">
            1. Periodo y filtros
          </h3>
          <Button
            type="button"
            size="sm"
            variant="outline"
            disabled={!scopeApplied}
            title={scopeApplied ? 'Vuelve a los últimos 7 días, sin filtros' : 'No hay filtros aplicados'}
            onClick={() => {
              setScope(initialScope({}))
              setExcluded(new Set())
            }}
          >
            <Eraser /> Limpiar filtros
          </Button>
        </div>
        <div className="grid gap-3 sm:grid-cols-2">
          <Field label="Desde" htmlFor="ri-from" error={dateErrors.from}>
            <Input
              id="ri-from"
              type="date"
              min={bounds?.min_date}
              max={scope.date_to || bounds?.max_date}
              value={scope.date_from}
              onChange={(e) => setFilter('date_from', e.target.value)}
            />
          </Field>
          <Field label="Hasta" htmlFor="ri-to" error={dateErrors.to}>
            <Input
              id="ri-to"
              type="date"
              min={scope.date_from || bounds?.min_date}
              max={bounds?.max_date ?? dayFromToday(0)}
              value={scope.date_to}
              onChange={(e) => setFilter('date_to', e.target.value)}
            />
          </Field>
        </div>
        <p className="text-muted-foreground text-xs">
          {bounds?.first_date
            ? `Sus mantenimientos finalizados van del ${formatCalendarDate(bounds.first_date)} al ${formatCalendarDate(bounds.last_date)}. `
            : bounds
              ? 'Todavía no tiene mantenimientos finalizados. '
              : ''}
          El periodo puede empezar como máximo 365 días atrás y no puede terminar en el futuro.
        </p>
        <div className="grid gap-3 sm:grid-cols-2">
          <Field label="Dispositivo" htmlFor="ri-device">
            <NativeSelect id="ri-device" value={scope.device_id} onChange={(e) => setFilter('device_id', e.target.value)}>
              <option value="">Todos</option>
              {devices.data?.map((d) => (
                <option key={d.id} value={d.id}>
                  {d.code} — {d.name}
                </option>
              ))}
            </NativeSelect>
          </Field>
          <Field label="Tipo de mantenimiento" htmlFor="ri-type">
            <NativeSelect
              id="ri-type"
              value={scope.maintenance_type}
              onChange={(e) => setFilter('maintenance_type', e.target.value)}
            >
              <option value="">Todos</option>
              {MAINTENANCE_TYPES.map((t) => (
                <option key={t} value={t}>
                  {TYPE_LABELS[t]}
                </option>
              ))}
            </NativeSelect>
          </Field>
          <Field label="Estado final del componente" htmlFor="ri-final">
            <NativeSelect
              id="ri-final"
              value={scope.final_status}
              onChange={(e) => setFilter('final_status', e.target.value)}
            >
              <option value="">Todos</option>
              {FINAL_STATUSES.map((t) => (
                <option key={t} value={t}>
                  {FINAL_LABELS[t]}
                </option>
              ))}
            </NativeSelect>
          </Field>
          <Field label="Origen" htmlFor="ri-origin">
            <NativeSelect id="ri-origin" value={scope.origin} onChange={(e) => setFilter('origin', e.target.value)}>
              <option value="">Todos</option>
              {Object.entries(ORIGINS).map(([k, v]) => (
                <option key={k} value={k}>
                  {v}
                </option>
              ))}
            </NativeSelect>
          </Field>
        </div>
      </section>

      <section className="grid gap-2" aria-labelledby="ri-records">
        <div className="flex flex-wrap items-baseline justify-between gap-2">
          <h3 id="ri-records" className="text-sm font-semibold">
            2. Mantenimientos a incluir
          </h3>
          {items.length > 0 && (
            <div className="flex gap-1">
              <Button type="button" size="sm" variant="ghost" onClick={() => setExcluded(new Set())}>
                Todos
              </Button>
              <Button
                type="button"
                size="sm"
                variant="ghost"
                onClick={() => setExcluded(new Set(items.map((i) => i.record.id)))}
              >
                Ninguno
              </Button>
            </div>
          )}
        </div>
        <ErrorAlert error={preview.error} />
        {validPeriod && preview.isLoading ? (
          <Loading />
        ) : items.length === 0 ? (
          <p className="text-muted-foreground rounded-md border border-dashed p-3 text-sm">
            {validPeriod
              ? 'No tiene mantenimientos finalizados con ese periodo y esos filtros.'
              : 'Corrija las fechas del periodo para ver los mantenimientos.'}
          </p>
        ) : (
          <ul className="grid max-h-64 gap-1.5 overflow-y-auto pr-1" aria-label="Mantenimientos del periodo">
            {items.map(({ record: m, reported_in }) => (
              <li key={m.id}>
                <label className="flex items-start gap-2 rounded-md border p-2 text-sm">
                  <Checkbox
                    className="mt-0.5"
                    checked={!excluded.has(m.id)}
                    onCheckedChange={(c) => toggle(m.id, c === true)}
                    aria-label={`Incluir el mantenimiento del ${formatDateTime(m.performed_at)} en ${m.device_code ?? 'la estación'}`}
                  />
                  <span className="min-w-0">
                    <span className="block font-medium">
                      {formatDateTime(m.performed_at)} · {m.device_code ?? '—'}
                      {m.sensor_code && ` / ${m.sensor_code}`} ·{' '}
                      {m.maintenance_type ? TYPE_LABELS[m.maintenance_type] : '—'}
                    </span>
                    <span className="text-muted-foreground block text-xs whitespace-normal">
                      {m.description}
                      {m.final_status && ` · ${FINAL_LABELS[m.final_status]}`}
                      {m.items.length > 0 &&
                        ` · Repuestos: ${m.items.map((p) => `${p.item_code} × ${formatNumber(p.quantity, 3)}`).join(', ')}`}
                    </span>
                    {reported_in.length > 0 && (
                      <span className="text-warning block text-xs">
                        Ya incluido en {reported_in.length === 1 ? 'el informe' : 'los informes'}{' '}
                        {reported_in.map((id) => `#${id}`).join(', ')}
                      </span>
                    )}
                  </span>
                </label>
              </li>
            ))}
          </ul>
        )}
        {chosen.length > 0 && (
          <p className="text-sm" aria-live="polite">
            Se incluirán <strong>{chosen.length}</strong> de {items.length}:{' '}
            {[...byType].map(([t, n]) => `${t} ${n}`).join(' · ')}
            {parts > 0 && ` · ${parts} ${parts === 1 ? 'repuesto usado' : 'repuestos usados'}`}.
          </p>
        )}
        {touched && validPeriod && items.length > 0 && chosen.length === 0 && (
          <p className="text-destructive text-xs">Marque al menos un mantenimiento.</p>
        )}
        {alreadyReported > 0 && (
          <Notice tone="warning">
            {alreadyReported === 1
              ? 'Un mantenimiento elegido ya se informó'
              : `${alreadyReported} mantenimientos elegidos ya se informaron`}{' '}
            antes. Puede desmarcarlos para no repetirlos.
          </Notice>
        )}
      </section>

      <section className="grid gap-3" aria-labelledby="ri-content">
        <h3 id="ri-content" className="text-sm font-semibold">
          3. Contenido del informe
        </h3>
        <Field label="Asunto *" htmlFor="ri-title" error={touched ? errors.title : undefined}>
          <Input
            id="ri-title"
            maxLength={150}
            placeholder="Por ejemplo: Mantenimiento semanal de las estaciones de la ladera"
            value={content.title}
            onChange={(e) => setContent((c) => ({ ...c, title: e.target.value }))}
          />
        </Field>
        {CONTENT_FIELDS.map((f) => (
          <Field
            key={f.key}
            label={f.label}
            htmlFor={`ri-${f.key}`}
            hint={f.hint}
            error={touched ? errors[f.key] : undefined}
          >
            <Textarea
              id={`ri-${f.key}`}
              rows={f.rows}
              maxLength={4000}
              value={content[f.key]}
              onChange={(e) => setContent((c) => ({ ...c, [f.key]: e.target.value }))}
            />
          </Field>
        ))}
      </section>

      <ErrorAlert error={send.error} />
      <FormActions
        submitLabel={`Enviar informe${chosen.length ? ` (${chosen.length})` : ''}`}
        pending={send.isPending}
        onCancel={onCancel}
      />
    </form>
  )
}

function downloadPdf(report: MaintenanceReport) {
  return downloadFile(`/maintenance-reports/${report.id}/pdf`, {}, `informe_mantenimiento_${report.id}.pdf`)
}

const SECTIONS: { key: 'observations' | 'findings' | 'recommendations' | 'pending_work'; label: string }[] = [
  { key: 'observations', label: 'Resumen del trabajo realizado' },
  { key: 'findings', label: 'Problemas encontrados' },
  { key: 'recommendations', label: 'Recomendaciones y repuestos a comprar' },
  { key: 'pending_work', label: 'Pendientes para el próximo periodo' },
]

function ReportDetail({ id, onClose }: { id: number; onClose: () => void }) {
  const detail = useQuery({
    queryKey: [...KEY, id],
    queryFn: async () => (await api.get<MaintenanceReportDetail>(`/maintenance-reports/${id}`)).data,
  })
  const pdf = useMutation({ mutationFn: downloadPdf })
  const r = detail.data
  const filters = r ? Object.entries(r.filters) : []
  return (
    <FormDialog
      size="xl"
      title={r ? r.title : 'Informe de mantenimiento'}
      description={
        r
          ? `Informe #${r.id} · ${r.author_full_name} · ${period(r)} · enviado el ${formatDateTime(r.created_at)}`
          : undefined
      }
      onClose={onClose}
    >
      <ErrorAlert error={detail.error ?? pdf.error} />
      {detail.isLoading && <Loading />}
      {r && (
        <div className="grid gap-4">
          <p className="text-muted-foreground text-xs">
            Filtros aplicados al elegir los mantenimientos:{' '}
            {filters.length ? filters.map(([k, v]) => `${k}: ${v}`).join(' · ') : 'ninguno'}
          </p>
          {SECTIONS.filter((s) => r[s.key]).map((s) => (
            <section key={s.key} className="grid gap-1">
              <h3 className="text-sm font-medium">{s.label}</h3>
              <p className="bg-muted/50 rounded-md p-3 text-sm whitespace-pre-line">{r[s.key]}</p>
            </section>
          ))}
          <section className="grid gap-1">
            <h3 className="text-sm font-medium">Mantenimientos incluidos ({r.records.length})</h3>
            <Table>
              <TableHeader>
                <TableRow>
                  <TableHead>Fecha</TableHead>
                  <TableHead>Componente</TableHead>
                  <TableHead>Tipo</TableHead>
                  <TableHead>Trabajo realizado</TableHead>
                  <TableHead>Repuestos</TableHead>
                  <TableHead>Estado final</TableHead>
                </TableRow>
              </TableHeader>
              <TableBody>
                {r.records.map((m) => (
                  <TableRow key={m.id}>
                    <TableCell>{formatDateTime(m.performed_at)}</TableCell>
                    <TableCell>
                      {m.device_code ?? '—'}
                      {m.sensor_code && ` / ${m.sensor_code}`}
                    </TableCell>
                    <TableCell>{m.maintenance_type ? TYPE_LABELS[m.maintenance_type] : '—'}</TableCell>
                    <TableCell className="min-w-52 whitespace-normal">{m.description}</TableCell>
                    <TableCell className="min-w-28 whitespace-normal">
                      {m.items.length === 0
                        ? '—'
                        : m.items.map((i) => `${i.item_code} × ${formatNumber(i.quantity, 3)}`).join(', ')}
                    </TableCell>
                    <TableCell>{m.final_status ? FINAL_LABELS[m.final_status] : '—'}</TableCell>
                  </TableRow>
                ))}
              </TableBody>
            </Table>
          </section>
          <div className="flex justify-end">
            <Button onClick={() => pdf.mutate(r)} disabled={pdf.isPending}>
              <FileDown /> Descargar PDF
            </Button>
          </div>
        </div>
      )}
    </FormDialog>
  )
}

interface ListFilters {
  author_id: string
  period_from: string
  period_to: string
  q: string
}
const NO_FILTERS: ListFilters = { author_id: '', period_from: '', period_to: '', q: '' }

/** Informes enviados: el director y el administrador ven todos; el personal, los suyos. */
export function MaintenanceReportsCard({ openId, onOpen }: { openId: number | null; onOpen: (id: number | null) => void }) {
  const can = useHasPermission()
  const supervises = can('mantenimiento.supervisar')
  const [offset, setOffset] = useState(0)
  const [filters, setFilters] = useState<ListFilters>(NO_FILTERS)
  // Responsables: los mismos que ofrece el filtro de los reportes (solo a quien puede generarlos).
  const people = useQuery({
    queryKey: ['reports', 'filter-options'],
    queryFn: async () => (await api.get<ReportFilterOptions>('/reports/filter-options')).data,
    enabled: supervises && can('reportes.generar'),
  })
  const rangeError =
    filters.period_from && filters.period_to && filters.period_from > filters.period_to
      ? 'Debe ser anterior o igual a «Periodo hasta»'
      : undefined
  const params = {
    offset,
    limit: LIMIT,
    author_id: filters.author_id || undefined,
    period_from: filters.period_from || undefined,
    period_to: filters.period_to || undefined,
    q: filters.q.trim() || undefined,
  }
  const reports = useQuery({
    queryKey: [...KEY, 'list', params],
    enabled: !rangeError,
    placeholderData: keepPreviousData,
    queryFn: async () => (await api.get<Page<MaintenanceReport>>('/maintenance-reports', { params })).data,
  })
  const pdf = useMutation({ mutationFn: downloadPdf })
  const set = (key: keyof ListFilters, value: string) => {
    setOffset(0)
    setFilters((f) => ({ ...f, [key]: value }))
  }
  const applied = Object.values(filters).some(Boolean)

  return (
    <Card className="mb-5">
      <CardHead
        title="Informes de mantenimiento"
        subtitle={
          supervises
            ? 'Informes que el personal de mantenimiento envió a la dirección.'
            : 'Informes que usted envió a la dirección.'
        }
      />
      <CardContent className="grid gap-3">
        <div className="grid items-start gap-3 sm:grid-cols-2 lg:grid-cols-4">
          <Field label="Buscar" htmlFor="rl-q">
            <Input
              id="rl-q"
              type="search"
              placeholder="Asunto o contenido"
              maxLength={100}
              value={filters.q}
              onChange={(e) => set('q', e.target.value)}
            />
          </Field>
          {supervises && people.data && (
            <Field label="Responsable" htmlFor="rl-author">
              <NativeSelect id="rl-author" value={filters.author_id} onChange={(e) => set('author_id', e.target.value)}>
                <option value="">Todos</option>
                {people.data.responsibles.map((u) => (
                  <option key={u.id} value={u.id}>
                    {u.full_name}
                  </option>
                ))}
              </NativeSelect>
            </Field>
          )}
          <Field label="Periodo desde" htmlFor="rl-from" error={rangeError}>
            <Input
              id="rl-from"
              type="date"
              max={filters.period_to || dayFromToday(0)}
              value={filters.period_from}
              onChange={(e) => set('period_from', e.target.value)}
            />
          </Field>
          <Field label="Periodo hasta" htmlFor="rl-to">
            <Input
              id="rl-to"
              type="date"
              min={filters.period_from || undefined}
              max={dayFromToday(0)}
              value={filters.period_to}
              onChange={(e) => set('period_to', e.target.value)}
            />
          </Field>
        </div>
        <div>
          <Button
            type="button"
            size="sm"
            variant="outline"
            disabled={!applied}
            title={applied ? undefined : 'No hay filtros aplicados'}
            onClick={() => {
              setOffset(0)
              setFilters(NO_FILTERS)
            }}
          >
            <Eraser /> Limpiar filtros
          </Button>
        </div>
        <ErrorAlert error={reports.error ?? pdf.error} />
        {reports.isLoading ? (
          <Loading />
        ) : (
          <Table>
            <TableHeader>
              <TableRow>
                <TableHead>Enviado</TableHead>
                <TableHead>Asunto</TableHead>
                {supervises && <TableHead>Responsable</TableHead>}
                <TableHead>Periodo</TableHead>
                <TableHead className="text-right">Mantenimientos</TableHead>
                <TableHead>
                  <span className="sr-only">Acciones</span>
                </TableHead>
              </TableRow>
            </TableHeader>
            <TableBody>
              {reports.data?.items.length === 0 && (
                <TableRow>
                  <TableCell colSpan={6} className="text-muted-foreground text-center">
                    {applied
                      ? 'Ningún informe coincide con los filtros.'
                      : supervises
                        ? 'Todavía no se recibieron informes.'
                        : 'Todavía no envió informes.'}
                  </TableCell>
                </TableRow>
              )}
              {reports.data?.items.map((r) => (
                <TableRow key={r.id}>
                  <TableCell>{formatDateTime(r.created_at)}</TableCell>
                  <TableCell className="max-w-72 whitespace-normal">
                    <span className="block font-medium">{r.title}</span>
                    <span className="text-muted-foreground block truncate text-xs">{r.observations}</span>
                  </TableCell>
                  {supervises && <TableCell className="min-w-36 whitespace-normal">{r.author_full_name}</TableCell>}
                  <TableCell>{period(r)}</TableCell>
                  <TableCell className="text-right tabular-nums">{r.records_count}</TableCell>
                  <TableCell className="text-right whitespace-nowrap">
                    <Button size="sm" variant="ghost" onClick={() => onOpen(r.id)}>
                      <Eye /> Ver
                    </Button>
                    <Button size="sm" variant="ghost" onClick={() => pdf.mutate(r)} disabled={pdf.isPending}>
                      <FileDown /> PDF
                    </Button>
                  </TableCell>
                </TableRow>
              ))}
            </TableBody>
          </Table>
        )}
        {reports.data && <Pagination offset={offset} limit={LIMIT} total={reports.data.total} onChange={setOffset} />}
      </CardContent>
      {openId !== null && <ReportDetail id={openId} onClose={() => onOpen(null)} />}
    </Card>
  )
}
