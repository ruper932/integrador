import { useMutation, useQueryClient } from '@tanstack/react-query'
import { useState } from 'react'

import { Field, ErrorAlert, NativeSelect, Notice } from '@/components/common'
import { FormActions, FormDialog } from '@/components/FormDialog'
import { Checkbox } from '@/components/ui/checkbox'
import { Input } from '@/components/ui/input'
import { refreshStations } from '@/features/devices/api'
import { MAX_SCHEDULE_AHEAD_MS, MIN_SCHEDULE_LEAD_MS, scheduleError } from '@/features/firmware/rules'
import { api } from '@/lib/api'
import { formatDateTime, localInputToIso, relativeTime } from '@/lib/format'
import type { Device, FirmwareRelease } from '@/types/api'

type Mode = 'ahora' | 'programar'

/** Valor de un campo datetime-local (hora del equipo) para un instante dado. */
function inputAt(ms: number): string {
  const d = new Date(ms)
  d.setMinutes(d.getMinutes() - d.getTimezoneOffset())
  return d.toISOString().slice(0, 16)
}

/**
 * Asigna una versión a una o varias estaciones para instalarla por Wi-Fi (OTA): ya, en la próxima
 * consulta de la estación, o desde una fecha y hora programadas.
 */
export function WifiUpdateDialog({
  releases,
  devices,
  initialDeviceIds,
  onClose,
}: {
  releases: FirmwareRelease[]
  devices: Device[]
  initialDeviceIds: number[]
  onClose: () => void
}) {
  const qc = useQueryClient()
  const [releaseId, setReleaseId] = useState(releases[0] ? String(releases[0].id) : '')
  const [selected, setSelected] = useState<Set<number>>(new Set(initialDeviceIds))
  const [mode, setMode] = useState<Mode>('ahora')
  const [when, setWhen] = useState(() => inputAt(Date.now() + 60 * 60_000))
  // Límites del selector al abrir la ventana; la validación al enviar usa la hora del momento.
  const [limits] = useState(() => ({
    min: inputAt(Date.now() + MIN_SCHEDULE_LEAD_MS),
    max: inputAt(Date.now() + MAX_SCHEDULE_AHEAD_MS),
  }))
  const [touched, setTouched] = useState(false)

  const release = releases.find((r) => String(r.id) === releaseId)
  const chosen = devices.filter((d) => selected.has(d.id))
  const errors = {
    release: release ? null : 'Elija la versión a instalar',
    devices: chosen.length ? null : 'Elija al menos una estación',
    when: mode === 'programar' ? scheduleError(when) : null,
  }
  const valid = !errors.release && !errors.devices && !errors.when
  const inactive = chosen.filter((d) => d.status !== 'activo')

  const save = useMutation({
    mutationFn: () =>
      api.put('/firmware/assignments', {
        release_id: Number(releaseId),
        device_ids: chosen.map((d) => d.id),
        scheduled_at: mode === 'programar' ? localInputToIso(when) : null,
      }),
    onSuccess: () => {
      refreshStations(qc)
      qc.invalidateQueries({ queryKey: ['firmware', 'releases'] })
      onClose()
    },
  })
  const toggle = (id: number, on: boolean) =>
    setSelected((s) => {
      const next = new Set(s)
      if (on) next.add(id)
      else next.delete(id)
      return next
    })

  return (
    <FormDialog
      size="lg"
      title="Actualizar firmware por Wi-Fi"
      description="Las estaciones descargan la versión por la red local, verifican el archivo (MD5), la instalan y se reinician. Las lecturas pendientes no se pierden."
      busy={save.isPending}
      onClose={onClose}
    >
      <form
        className="grid gap-4"
        noValidate
        onSubmit={(e) => {
          e.preventDefault()
          setTouched(true)
          if (valid) save.mutate()
        }}
      >
        <Field
          label="Versión a instalar"
          htmlFor="ota-release"
          error={touched ? (errors.release ?? undefined) : undefined}
        >
          <NativeSelect id="ota-release" value={releaseId} onChange={(e) => setReleaseId(e.target.value)}>
            <option value="">Seleccione…</option>
            {releases.map((r) => (
              <option key={r.id} value={r.id}>
                {r.version} · cargada el {formatDateTime(r.created_at)}
              </option>
            ))}
          </NativeSelect>
        </Field>

        <fieldset className="grid gap-2">
          <legend className="mb-1 text-sm font-medium">Estaciones</legend>
          <div className="grid gap-1.5 sm:grid-cols-2">
            {devices.map((d) => (
              <label key={d.id} className="flex items-start gap-2 rounded-md border p-2 text-sm">
                <Checkbox
                  className="mt-0.5"
                  checked={selected.has(d.id)}
                  onCheckedChange={(c) => toggle(d.id, c === true)}
                />
                <span className="min-w-0">
                  <span className="block font-medium">
                    {d.name} <span className="text-muted-foreground font-normal">({d.code})</span>
                  </span>
                  <span className="text-muted-foreground block text-xs">
                    Instalada: {d.firmware_version ?? '—'} · {relativeTime(d.last_seen_at)}
                    {d.status !== 'activo' && ` · ${d.status}`}
                  </span>
                </span>
              </label>
            ))}
          </div>
          {touched && errors.devices && <p className="text-destructive text-xs">{errors.devices}</p>}
        </fieldset>

        <fieldset className="grid gap-2">
          <legend className="mb-1 text-sm font-medium">Cuándo instalarla</legend>
          <label className="flex items-start gap-2 text-sm">
            <input
              type="radio"
              name="ota-mode"
              className="accent-primary mt-1"
              checked={mode === 'ahora'}
              onChange={() => setMode('ahora')}
            />
            <span>
              <span className="block font-medium">Ahora</span>
              <span className="text-muted-foreground block text-xs">
                En el próximo envío de lecturas de cada estación (firmware 0.3.6 o posterior); las de versiones
                anteriores la instalan dentro de la hora.
              </span>
            </span>
          </label>
          <label className="flex items-start gap-2 text-sm">
            <input
              type="radio"
              name="ota-mode"
              className="accent-primary mt-1"
              checked={mode === 'programar'}
              onChange={() => setMode('programar')}
            />
            <span>
              <span className="block font-medium">Programar</span>
              <span className="text-muted-foreground block text-xs">
                Desde una fecha y hora, por ejemplo fuera del horario de clases o de mayor niebla.
              </span>
            </span>
          </label>
          {mode === 'programar' && (
            <Field
              label="Fecha y hora"
              htmlFor="ota-when"
              error={touched ? (errors.when ?? undefined) : undefined}
              hint="De 5 minutos a 90 días desde ahora (hora de Bolivia). Si la estación está sin conexión a esa hora, la instala al volver."
            >
              <Input
                id="ota-when"
                type="datetime-local"
                className="sm:w-64"
                min={limits.min}
                max={limits.max}
                value={when}
                onChange={(e) => setWhen(e.target.value)}
              />
            </Field>
          )}
        </fieldset>

        {inactive.length > 0 && (
          <Notice tone="warning">
            Desactivadas: {inactive.map((d) => d.code).join(', ')}. No envían datos, así que no se actualizarán hasta
            reactivarlas.
          </Notice>
        )}
        <ErrorAlert error={save.error} />
        <FormActions
          submitLabel={mode === 'programar' ? 'Programar actualización' : 'Actualizar ahora'}
          pending={save.isPending}
          onCancel={onClose}
        />
      </form>
    </FormDialog>
  )
}
