import { useMutation, useQuery, useQueryClient } from '@tanstack/react-query'
import {
  CalendarClock,
  CheckCircle2,
  CircleDashed,
  Clock,
  HardDriveUpload,
  LoaderCircle,
  TriangleAlert,
  Upload,
  Usb,
  Wifi,
  X,
} from 'lucide-react'
import { useState } from 'react'

import { CardHead, EmptyState, ErrorAlert, Field, Loading, Notice, PageHeader } from '@/components/common'
import { FormDialog } from '@/components/FormDialog'
import { HardwareDiagramButton } from '@/features/firmware/HardwareDiagramButton'
import { Badge } from '@/components/ui/badge'
import { Button } from '@/components/ui/button'
import { Card, CardContent } from '@/components/ui/card'
import { Input } from '@/components/ui/input'
import { Table, TableBody, TableCell, TableHead, TableHeader, TableRow } from '@/components/ui/table'
import { Textarea } from '@/components/ui/textarea'
import { refreshStations, useDevices } from '@/features/devices/api'
import { FirstInstallDialog } from '@/features/firmware/FirstInstallDialog'
import { imageError } from '@/features/firmware/rules'
import { WifiUpdateDialog } from '@/features/firmware/WifiUpdateDialog'
import { api } from '@/lib/api'
import { formatDateTime, formatNumber, relativeTime } from '@/lib/format'
import type { Device, FirmwareRelease, FirmwareUpdateState } from '@/types/api'

const RELEASES_KEY = ['firmware', 'releases']

function UploadForm() {
  const qc = useQueryClient()
  const [file, setFile] = useState<File | null>(null)
  const [notes, setNotes] = useState('')
  const [touched, setTouched] = useState(false)
  const error = imageError(file)
  const upload = useMutation({
    mutationFn: async () =>
      (
        await api.post<FirmwareRelease>('/firmware/releases', file, {
          headers: { 'Content-Type': 'application/octet-stream' },
          params: { notes: notes.trim() || undefined },
        })
      ).data,
    onSuccess: () => {
      qc.invalidateQueries({ queryKey: RELEASES_KEY })
      setFile(null)
      setNotes('')
      setTouched(false)
    },
  })

  return (
    <form
      className="grid gap-3"
      noValidate
      onSubmit={(e) => {
        e.preventDefault()
        setTouched(true)
        if (!error) upload.mutate()
      }}
    >
      <div className="grid gap-3 sm:grid-cols-[minmax(0,1fr)_minmax(0,1.4fr)]">
        <Field
          label="Archivo de firmware"
          htmlFor="fw-file"
          error={touched ? (error ?? undefined) : undefined}
          hint="firmware/.pio/build/esp32dev/firmware.bin · la versión se lee del archivo"
        >
          <Input
            id="fw-file"
            type="file"
            accept=".bin,application/octet-stream"
            key={upload.isSuccess ? upload.data.id : 'nuevo'}
            onChange={(e) => {
              setFile(e.target.files?.[0] ?? null)
              upload.reset()
            }}
          />
        </Field>
        <Field label="Notas de la versión (opcional)" htmlFor="fw-notes">
          <Textarea id="fw-notes" rows={2} maxLength={500} value={notes} onChange={(e) => setNotes(e.target.value)} />
        </Field>
      </div>
      <ErrorAlert error={upload.error} />
      {upload.isSuccess && (
        <Notice tone="success">
          Versión {upload.data.version} cargada. Asígnela primero a una estación de prueba y verifique que siga enviando
          datos antes de extenderla al resto.
        </Notice>
      )}
      <div>
        <Button type="submit" disabled={upload.isPending}>
          <HardDriveUpload /> {upload.isPending ? 'Cargando…' : 'Cargar versión'}
        </Button>
      </div>
    </form>
  )
}

type BadgeVariant = 'secondary' | 'info' | 'warning' | 'success' | 'danger'

/** Estado de la actualización por Wi-Fi tal como lo calcula el servidor (rules/firmware.py). */
const UPDATE_STATES: Record<
  FirmwareUpdateState,
  { label: string; variant: BadgeVariant; icon: typeof Clock; hint?: (d: Device) => string }
> = {
  sin_asignar: { label: 'Sin actualización asignada', variant: 'secondary', icon: CircleDashed },
  programada: {
    label: 'Programada',
    variant: 'info',
    icon: CalendarClock,
    hint: (d) => `Desde el ${formatDateTime(d.firmware_scheduled_at)}`,
  },
  en_espera: {
    label: 'En espera',
    variant: 'warning',
    icon: Clock,
    hint: () => 'La instala en su próximo envío de lecturas',
  },
  actualizando: {
    label: 'Actualizando…',
    variant: 'info',
    icon: LoaderCircle,
    hint: (d) => `Descargó la versión ${relativeTime(d.firmware_download_started_at ?? null)}; se reinicia al terminar`,
  },
  reintentando: {
    label: 'No se confirmó',
    variant: 'danger',
    icon: TriangleAlert,
    hint: () => 'No informó la versión nueva: lo reintentará en su próxima consulta',
  },
  actualizada: {
    label: 'Actualizada',
    variant: 'success',
    icon: CheckCircle2,
    hint: (d) => (d.firmware_updated_at ? `Terminó el ${formatDateTime(d.firmware_updated_at)}` : 'Ya ejecuta esa versión'),
  },
}
// Se puede cancelar mientras no empezó a instalarla.
const CANCELABLE: FirmwareUpdateState[] = ['programada', 'en_espera', 'reintentando']

function UpdateState({ device }: { device: Device }) {
  const state = UPDATE_STATES[device.firmware_update_state ?? 'sin_asignar']
  const Icon = state.icon
  return (
    <div className="grid justify-items-start gap-0.5">
      <Badge variant={state.variant}>
        <Icon
          aria-hidden
          className={device.firmware_update_state === 'actualizando' ? 'motion-safe:animate-spin' : undefined}
        />{' '}
        {state.label}
      </Badge>
      {state.hint && <span className="text-muted-foreground max-w-60 text-xs whitespace-normal">{state.hint(device)}</span>}
    </div>
  )
}

/** Cuántas estaciones hay en cada estado (solo los que tienen alguna). */
function StateSummary({ devices }: { devices: Device[] }) {
  const counts = new Map<FirmwareUpdateState, number>()
  for (const d of devices) {
    const key = d.firmware_update_state ?? 'sin_asignar'
    counts.set(key, (counts.get(key) ?? 0) + 1)
  }
  const order: FirmwareUpdateState[] = ['actualizando', 'reintentando', 'en_espera', 'programada', 'actualizada']
  const shown = order.filter((k) => counts.get(k))
  if (shown.length === 0) return null
  return (
    <ul className="flex flex-wrap gap-2" aria-label="Resumen de actualizaciones">
      {shown.map((k) => {
        const { label, variant, icon: Icon } = UPDATE_STATES[k]
        return (
          <li key={k}>
            <Badge variant={variant}>
              <Icon aria-hidden /> {label}: {counts.get(k)}
            </Badge>
          </li>
        )
      })}
    </ul>
  )
}

function DevicesCard({ releases, onUpdate }: { releases: FirmwareRelease[]; onUpdate: (ids: number[]) => void }) {
  const qc = useQueryClient()
  const devices = useDevices()
  // Cancelar: sin versión asignada la estación no descarga nada (también anula una programación).
  const cancel = useMutation({
    mutationFn: (deviceId: number) => api.put('/firmware/assignments', { release_id: null, device_ids: [deviceId] }),
    onSuccess: () => {
      refreshStations(qc)
      qc.invalidateQueries({ queryKey: RELEASES_KEY })
    },
  })

  return (
    <Card>
      <CardHead
        title="Estaciones"
        subtitle="La estación descarga la versión asignada por Wi-Fi, la verifica (MD5) y se reinicia con ella: en su próximo envío o desde la fecha programada."
      />
      <CardContent className="grid gap-3">
        <ErrorAlert error={devices.error ?? cancel.error} />
        {devices.data && <StateSummary devices={devices.data} />}
        {devices.isLoading ? (
          <Loading />
        ) : (
          <Table>
            <TableHeader>
              <TableRow>
                <TableHead>Estación</TableHead>
                <TableHead>Versión instalada</TableHead>
                <TableHead>Versión a instalar</TableHead>
                <TableHead>Estado</TableHead>
                <TableHead>Última comunicación</TableHead>
                <TableHead>
                  <span className="sr-only">Acciones</span>
                </TableHead>
              </TableRow>
            </TableHeader>
            <TableBody>
              {devices.data?.map((d) => (
                <TableRow key={d.id}>
                  <TableCell className="min-w-40 whitespace-normal">
                    {d.name} <span className="text-muted-foreground">({d.code})</span>
                    {d.status !== 'activo' && <span className="text-muted-foreground block text-xs">{d.status}</span>}
                  </TableCell>
                  <TableCell className="tabular-nums">{d.firmware_version ?? '—'}</TableCell>
                  <TableCell className="tabular-nums">{d.target_firmware_version ?? '—'}</TableCell>
                  <TableCell>
                    <UpdateState device={d} />
                  </TableCell>
                  <TableCell className="text-muted-foreground text-sm">{relativeTime(d.last_seen_at)}</TableCell>
                  <TableCell className="text-right whitespace-nowrap">
                    <Button size="sm" variant="ghost" disabled={releases.length === 0} onClick={() => onUpdate([d.id])}>
                      <Wifi /> Actualizar
                    </Button>
                    {CANCELABLE.includes(d.firmware_update_state ?? 'sin_asignar') && (
                      <Button
                        size="icon-sm"
                        variant="ghost"
                        disabled={cancel.isPending}
                        aria-label={`Cancelar la actualización de ${d.name}`}
                        title="Cancelar la actualización"
                        onClick={() => cancel.mutate(d.id)}
                      >
                        <X />
                      </Button>
                    )}
                  </TableCell>
                </TableRow>
              ))}
            </TableBody>
          </Table>
        )}
      </CardContent>
    </Card>
  )
}

export function FirmwarePage() {
  const releases = useQuery({
    queryKey: RELEASES_KEY,
    queryFn: async () => (await api.get<FirmwareRelease[]>('/firmware/releases')).data,
  })
  const [dialog, setDialog] = useState<'upload' | 'usb' | null>(null)
  const [wifiFor, setWifiFor] = useState<number[] | null>(null) // estaciones preseleccionadas
  const devices = useDevices()

  return (
    <>
      <PageHeader
        eyebrow="Infraestructura IoT"
        title="Firmware de estaciones"
        description="Cargue el firmware compilado del ESP32 (DHT11 + BME280), instálelo por USB en una estación nueva y actualice las demás por la red local."
        actions={
          <>
            <HardwareDiagramButton />
            <Button variant="outline" onClick={() => setDialog('usb')}>
              <Usb /> Instalar por USB
            </Button>
            <Button variant="outline" disabled={!releases.data?.length} onClick={() => setWifiFor([])}>
              <Wifi /> Actualizar por Wi-Fi
            </Button>
            <Button onClick={() => setDialog('upload')}>
              <Upload /> Cargar versión
            </Button>
          </>
        }
      />
      {dialog === 'upload' && (
        <FormDialog
          title="Cargar versión"
          description="Antes de compilar, aumente FIRMWARE_VERSION en include/config.h; la versión se lee del archivo."
          onClose={() => setDialog(null)}
        >
          <UploadForm />
        </FormDialog>
      )}
      {dialog === 'usb' && <FirstInstallDialog releases={releases.data ?? []} onClose={() => setDialog(null)} />}
      {wifiFor && (
        <WifiUpdateDialog
          releases={releases.data ?? []}
          devices={devices.data ?? []}
          initialDeviceIds={wifiFor}
          onClose={() => setWifiFor(null)}
        />
      )}
      <div className="grid gap-5">

        <Card>
          <CardHead title="Versiones cargadas" subtitle="No se eliminan: quedan como historial y permiten volver atrás." />
          <CardContent>
            <ErrorAlert error={releases.error} />
            {releases.isLoading ? (
              <Loading />
            ) : releases.data?.length === 0 ? (
              <EmptyState icon={HardDriveUpload} title="Todavía no se cargó ninguna versión" />
            ) : (
              <Table>
                <TableHeader>
                  <TableRow>
                    <TableHead>Versión</TableHead>
                    <TableHead>Cargada</TableHead>
                    <TableHead className="text-right">Tamaño</TableHead>
                    <TableHead>SHA-256</TableHead>
                    <TableHead>Notas</TableHead>
                    <TableHead className="text-right">Estaciones</TableHead>
                  </TableRow>
                </TableHeader>
                <TableBody>
                  {releases.data?.map((r) => (
                    <TableRow key={r.id}>
                      <TableCell className="font-medium">{r.version}</TableCell>
                      <TableCell>
                        {formatDateTime(r.created_at)}
                        <span className="text-muted-foreground block text-xs">{r.uploaded_by}</span>
                      </TableCell>
                      <TableCell className="text-right tabular-nums">{formatNumber(r.size_bytes / 1024, 0)} KB</TableCell>
                      <TableCell>
                        <code className="text-xs" title={r.sha256}>
                          {r.sha256.slice(0, 12)}…
                        </code>
                      </TableCell>
                      <TableCell className="max-w-xs whitespace-normal">{r.notes ?? '—'}</TableCell>
                      <TableCell className="text-right tabular-nums">{r.assigned_devices}</TableCell>
                    </TableRow>
                  ))}
                </TableBody>
              </Table>
            )}
          </CardContent>
        </Card>

        <DevicesCard releases={releases.data ?? []} onUpdate={setWifiFor} />
      </div>
    </>
  )
}
