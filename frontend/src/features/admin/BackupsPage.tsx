import { useMutation, useQuery, useQueryClient } from '@tanstack/react-query'
import { Archive, DatabaseBackup, Play, Settings2 } from 'lucide-react'
import { useState } from 'react'

import { CardHead, ErrorAlert, Field, Loading, Notice, PageHeader } from '@/components/common'
import { FormActions, FormDialog } from '@/components/FormDialog'
import { Badge } from '@/components/ui/badge'
import { Button } from '@/components/ui/button'
import { Card, CardContent } from '@/components/ui/card'
import { Checkbox } from '@/components/ui/checkbox'
import { Input } from '@/components/ui/input'
import { Table, TableBody, TableCell, TableHead, TableHeader, TableRow } from '@/components/ui/table'
import { api } from '@/lib/api'
import { everyText, formErrors, type FormState } from '@/features/admin/backupRules'
import { formatBytes, formatDateTime, relativeTime } from '@/lib/format'
import { ALLOW } from '@/lib/validation'
import type { BackupPolicy, BackupsOverview } from '@/types/api'

const KEY = ['admin', 'backups']

/** Configuración de una política en ventana: frecuencia, compresión, retención y si está activa. */
function PolicySettings({ policy, onClose }: { policy: BackupPolicy; onClose: () => void }) {
  const qc = useQueryClient()
  const [form, setForm] = useState<FormState>({
    enabled: policy.enabled,
    interval_hours: String(policy.interval_hours),
    compress_after_days: String(policy.compress_after_days),
    retention_days: policy.retention_days === null ? '' : String(policy.retention_days),
  })
  const errors = formErrors(form)
  const changed =
    form.enabled !== policy.enabled ||
    Number(form.interval_hours) !== policy.interval_hours ||
    Number(form.compress_after_days) !== policy.compress_after_days ||
    (form.retention_days === '' ? null : Number(form.retention_days)) !== policy.retention_days
  const save = useMutation({
    mutationFn: async () =>
      (
        await api.put<BackupsOverview>(`/admin/backups/${policy.code}`, {
          enabled: form.enabled,
          interval_hours: Number(form.interval_hours),
          compress_after_days: Number(form.compress_after_days),
          retention_days: form.retention_days === '' ? null : Number(form.retention_days),
        })
      ).data,
    onSuccess: (data) => {
      qc.setQueryData(KEY, data)
      onClose()
    },
  })
  const set = (key: keyof FormState, value: string | boolean) => setForm((f) => ({ ...f, [key]: value }))
  const id = (name: string) => `bk-${policy.code}-${name}`

  return (
    <FormDialog
      title={`Configurar: ${policy.name}`}
      description="El servicio de respaldo aplica los cambios en el próximo minuto."
      busy={save.isPending}
      onClose={onClose}
    >
      <form
        className="grid gap-3 sm:grid-cols-2"
        onSubmit={(e) => {
          e.preventDefault()
          if (Object.keys(errors).length === 0) save.mutate()
        }}
      >
        <Field label="Respaldar cada (horas)" htmlFor={id('interval')} error={errors.interval_hours} hint="24 = una vez al día">
          <Input id={id('interval')} inputMode="numeric" maxLength={3} allow={ALLOW.digits} value={form.interval_hours} onChange={(e) => set('interval_hours', e.target.value)} />
        </Field>
        <Field label="Comprimir después de (días)" htmlFor={id('compress')} error={errors.compress_after_days} hint="Los recientes quedan sin comprimir">
          <Input id={id('compress')} inputMode="numeric" maxLength={3} allow={ALLOW.digits} value={form.compress_after_days} onChange={(e) => set('compress_after_days', e.target.value)} />
        </Field>
        <Field label="Eliminar después de (días)" htmlFor={id('retention')} error={errors.retention_days} hint="Vacío: conservar siempre">
          <Input id={id('retention')} inputMode="numeric" maxLength={4} allow={ALLOW.digits} value={form.retention_days} placeholder="Conservar siempre" onChange={(e) => set('retention_days', e.target.value)} />
        </Field>
        <label htmlFor={id('enabled')} className="flex items-center gap-2 self-center text-sm">
          <Checkbox id={id('enabled')} checked={form.enabled} onCheckedChange={(c) => set('enabled', c === true)} />
          Respaldo automático activo
        </label>
        <div className="col-span-full">
          <ErrorAlert error={save.error} />
        </div>
        <FormActions
          submitLabel="Guardar cambios"
          pending={save.isPending}
          disabled={!changed || Object.keys(errors).length > 0}
          onCancel={onClose}
        />
      </form>
    </FormDialog>
  )
}

function PolicyCard({ policy }: { policy: BackupPolicy }) {
  const qc = useQueryClient()
  const [editing, setEditing] = useState(false)
  const runNow = useMutation({
    mutationFn: async () => (await api.post<BackupsOverview>(`/admin/backups/${policy.code}/run`)).data,
    onSuccess: (data) => qc.setQueryData(KEY, data),
  })
  const pending = policy.requested_at && (!policy.last_ok || policy.requested_at > policy.last_ok.started_at)

  return (
    <Card>
      <CardHead
        title={
          <span className="flex flex-wrap items-center gap-2">
            {policy.name}
            {policy.enabled ? <Badge variant="success">{everyText(policy.interval_hours)}</Badge> : <Badge variant="secondary">Desactivado</Badge>}
          </span>
        }
        subtitle={policy.description}
        actions={
          <>
            <Button size="sm" variant="outline" onClick={() => setEditing(true)}>
              <Settings2 /> Configurar
            </Button>
            <Button size="sm" variant="outline" onClick={() => runNow.mutate()} disabled={!policy.enabled || Boolean(pending) || runNow.isPending}>
              <Play /> Respaldar ahora
            </Button>
          </>
        }
      />
      <CardContent className="grid gap-4">
        <dl className="grid gap-3 text-sm sm:grid-cols-2 lg:grid-cols-4">
          <div>
            <dt className="text-muted-foreground text-xs">Último respaldo</dt>
            <dd>{policy.last_ok ? `${relativeTime(policy.last_ok.started_at)} · ${formatBytes(policy.last_ok.size_bytes)}` : 'Todavía ninguno'}</dd>
          </div>
          <div>
            <dt className="text-muted-foreground text-xs">Próximo</dt>
            <dd>{pending ? 'En el próximo minuto (solicitado)' : policy.next_due ? formatDateTime(policy.next_due) : '—'}</dd>
          </div>
          <div>
            <dt className="text-muted-foreground text-xs">Archivos en el servidor</dt>
            <dd>
              {policy.files} ({policy.compressed_files} comprimidos)
            </dd>
          </div>
          <div>
            <dt className="text-muted-foreground text-xs">Espacio ocupado</dt>
            <dd>{formatBytes(policy.stored_bytes)}</dd>
          </div>
        </dl>
        <p className="text-muted-foreground text-xs">
          Se comprimen después de {policy.compress_after_days} días;{' '}
          {policy.retention_days === null ? 'se conservan siempre' : `se eliminan después de ${policy.retention_days} días`}.
        </p>
        {policy.last_error && (
          <Notice tone="danger" title={`Falló el último intento (${formatDateTime(policy.last_error.started_at)})`}>
            {policy.last_error.detail ?? 'Sin detalle.'} Se reintentará en unos minutos.
          </Notice>
        )}
        <ErrorAlert error={runNow.error} />
      </CardContent>
      {editing && <PolicySettings policy={policy} onClose={() => setEditing(false)} />}
    </Card>
  )
}

export function BackupsPage() {
  const overview = useQuery({
    queryKey: KEY,
    queryFn: async () => (await api.get<BackupsOverview>('/admin/backups')).data,
    refetchInterval: 30_000,
  })
  const data = overview.data
  const names = Object.fromEntries((data?.policies ?? []).map((p) => [p.code, p.name]))
  return (
    <>
      <PageHeader
        eyebrow="Administración"
        title="Respaldos automáticos"
        description="Tres respaldos en archivos distintos, cada uno con su frecuencia. Los antiguos se comprimen para ahorrar espacio y, si se indica, se eliminan pasado un tiempo."
      />
      <ErrorAlert error={overview.error} />
      {overview.isLoading && <Loading />}
      {data && (
        <div className="grid gap-5">
          {data.recent_runs.length === 0 && (
            <Notice tone="info" title="Todavía no hay respaldos registrados">
              Los genera el servicio <code>backup</code> del servidor (Docker Compose), que revisa esta configuración cada minuto.
              Se guardan en la carpeta <code>backups/</code> del servidor; para restaurarlos, <code>deployment/scripts/restore.sh</code>.
            </Notice>
          )}
          {data.policies.map((p) => (
            <PolicyCard key={`${p.code}-${p.updated_at}`} policy={p} />
          ))}
          <Card>
            <CardHead title="Últimas ejecuciones" subtitle="Los archivos están en la carpeta backups/ del servidor, una subcarpeta por respaldo." />
            <CardContent>
              {data.recent_runs.length === 0 ? (
                <p className="text-muted-foreground flex items-center gap-2 text-sm">
                  <DatabaseBackup className="size-4" aria-hidden /> Sin ejecuciones todavía.
                </p>
              ) : (
                <Table>
                  <TableHeader>
                    <TableRow>
                      <TableHead>Fecha</TableHead>
                      <TableHead>Respaldo</TableHead>
                      <TableHead>Estado</TableHead>
                      <TableHead>Archivo</TableHead>
                      <TableHead className="text-right">Tamaño</TableHead>
                    </TableRow>
                  </TableHeader>
                  <TableBody>
                    {data.recent_runs.map((r) => (
                      <TableRow key={r.id}>
                        <TableCell>{formatDateTime(r.started_at)}</TableCell>
                        <TableCell>{names[r.policy_code] ?? r.policy_code}</TableCell>
                        <TableCell>
                          {r.status === 'error' ? (
                            <Badge variant="danger" title={r.detail ?? undefined}>Error</Badge>
                          ) : r.removed_at ? (
                            <Badge variant="secondary">Eliminado por antigüedad</Badge>
                          ) : r.compressed ? (
                            <Badge variant="secondary">
                              <Archive aria-hidden /> Comprimido
                            </Badge>
                          ) : (
                            <Badge variant="success">Correcto</Badge>
                          )}
                        </TableCell>
                        <TableCell className="font-mono text-xs">{r.file_name ?? r.detail ?? '—'}</TableCell>
                        <TableCell className="text-right tabular-nums">{formatBytes(r.size_bytes)}</TableCell>
                      </TableRow>
                    ))}
                  </TableBody>
                </Table>
              )}
            </CardContent>
          </Card>
        </div>
      )}
    </>
  )
}
