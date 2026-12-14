import { useMutation, useQueryClient } from '@tanstack/react-query'
import { useState } from 'react'

import { ErrorAlert, Field, Loading, NativeSelect } from '@/components/common'
import { FormActions, FormDialog } from '@/components/FormDialog'
import { Input } from '@/components/ui/input'
import { refreshStations, useFogCollectors, useTanks } from '@/features/devices/api'
import { api } from '@/lib/api'
import type { Device, FogCollector, Sensor, Tank } from '@/types/api'

const VOLUME = 'volumen_captado'
const TANK_LEVEL = 'nivel_almacenamiento'
const idOrNull = (v: string) => (v === '' ? null : Number(v))

/**
 * Editar una estación: nombre y atrapanieblas en que está montada. Al cambiar de atrapanieblas, el servidor mueve
 * también sus sensores (y el sensor de nivel al tanque del nuevo, si tiene uno solo); la estación toma la ubicación
 * del atrapanieblas.
 */
export function EditDeviceDialog({ device, onClose }: { device: Device; onClose: () => void }) {
  const fogCollectors = useFogCollectors()
  return (
    <FormDialog
      title={`Editar ${device.name}`}
      description={`${device.code}: sus sensores pasan al atrapanieblas que elija.`}
      onClose={onClose}
    >
      {fogCollectors.data ? (
        <DeviceFields device={device} fogCollectors={fogCollectors.data.filter((f) => f.is_active)} onClose={onClose} />
      ) : fogCollectors.error ? (
        <ErrorAlert error={fogCollectors.error} />
      ) : (
        <Loading />
      )}
    </FormDialog>
  )
}

function DeviceFields({ device, fogCollectors, onClose }: { device: Device; fogCollectors: FogCollector[]; onClose: () => void }) {
  const qc = useQueryClient()
  const [name, setName] = useState(device.name)
  const [fogId, setFogId] = useState(device.fog_collector_id ? String(device.fog_collector_id) : '')
  const nameError =
    name.trim().length < 2
      ? 'Ingrese un nombre de al menos 2 caracteres'
      : name.trim().length > 120
        ? 'Máximo 120 caracteres'
        : undefined
  const save = useMutation({
    mutationFn: () => {
      const fogCollectorId = idOrNull(fogId)
      const moved = fogCollectorId !== device.fog_collector_id
      const target = fogCollectors.find((f) => f.id === fogCollectorId)
      return api.put(`/devices/${device.id}`, {
        name: name.trim(),
        fog_collector_id: fogCollectorId,
        // La estación va montada en el atrapanieblas: toma su ubicación.
        ...(moved && target?.location_id ? { location_id: target.location_id } : {}),
      })
    },
    onSuccess: () => {
      refreshStations(qc)
      onClose()
    },
  })
  return (
    <form
      className="grid gap-3"
      noValidate
      onSubmit={(e) => {
        e.preventDefault()
        if (!nameError) save.mutate()
      }}
    >
      <Field label="Nombre" htmlFor="ed-name" error={nameError}>
        <Input id="ed-name" maxLength={120} value={name} onChange={(e) => setName(e.target.value)} />
      </Field>
      <Field
        label="Atrapanieblas"
        htmlFor="ed-fc"
        hint="Donde está montada la estación. «Ninguno» la deja sin asignar (sus sensores conservan el actual)."
      >
        <NativeSelect id="ed-fc" value={fogId} onChange={(e) => setFogId(e.target.value)}>
          <option value="">Ninguno</option>
          {fogCollectors.map((f) => (
            <option key={f.id} value={f.id}>
              {f.code} — {f.name}
            </option>
          ))}
        </NativeSelect>
      </Field>
      <ErrorAlert error={save.error} />
      <FormActions submitLabel="Guardar cambios" pending={save.isPending} disabled={Boolean(nameError)} onCancel={onClose} />
    </form>
  )
}

/**
 * Asignar un sensor: atrapanieblas (el de su estación, si la estación tiene uno) y tanque. El volumen captado
 * exige atrapanieblas y el nivel de almacenamiento, tanque; el servidor valida lo mismo.
 */
export function EditSensorDialog({ sensor, device, onClose }: { sensor: Sensor; device: Device; onClose: () => void }) {
  const tanks = useTanks()
  const fogCollectors = useFogCollectors()
  const ready = tanks.data && fogCollectors.data
  return (
    <FormDialog
      title={`Editar sensor ${sensor.code}`}
      description={`${sensor.sensor_type.name} de ${device.name}.`}
      onClose={onClose}
    >
      {ready ? (
        <SensorFields
          sensor={sensor}
          device={device}
          tanks={tanks.data!.filter((t) => t.is_active)}
          fogCollectors={fogCollectors.data!.filter((f) => f.is_active)}
          onClose={onClose}
        />
      ) : tanks.error || fogCollectors.error ? (
        <ErrorAlert error={tanks.error ?? fogCollectors.error} />
      ) : (
        <Loading />
      )}
    </FormDialog>
  )
}

function SensorFields({
  sensor,
  device,
  tanks,
  fogCollectors,
  onClose,
}: {
  sensor: Sensor
  device: Device
  tanks: Tank[]
  fogCollectors: FogCollector[]
  onClose: () => void
}) {
  const qc = useQueryClient()
  // Si la estación está montada en un atrapanieblas, el sensor pertenece a ese atrapanieblas.
  const fixedFc = device.fog_collector_id ? String(device.fog_collector_id) : null
  const [model, setModel] = useState(sensor.model ?? '')
  const [fogId, setFogId] = useState(fixedFc ?? (sensor.fog_collector_id ? String(sensor.fog_collector_id) : ''))
  const [tankId, setTankId] = useState(sensor.tank_id ? String(sensor.tank_id) : '')
  // Solo los tanques sin atrapanieblas o del atrapanieblas del sensor.
  const tankOptions = tanks.filter((t) => t.fog_collector_id === null || String(t.fog_collector_id) === fogId)
  const errors = {
    fog: sensor.sensor_type.code === VOLUME && !fogId ? 'El volumen captado requiere un atrapanieblas' : undefined,
    tank: sensor.sensor_type.code === TANK_LEVEL && !tankId ? 'El nivel de almacenamiento requiere un tanque' : undefined,
    model: model.trim().length > 80 ? 'Máximo 80 caracteres' : undefined,
  }
  const invalid = Object.values(errors).some(Boolean)
  const save = useMutation({
    mutationFn: () =>
      api.put(`/sensors/${sensor.id}`, {
        model: model.trim() || null,
        fog_collector_id: idOrNull(fogId),
        tank_id: idOrNull(tankId),
      }),
    onSuccess: () => {
      refreshStations(qc)
      onClose()
    },
  })
  return (
    <form
      className="grid gap-3 sm:grid-cols-2"
      noValidate
      onSubmit={(e) => {
        e.preventDefault()
        if (!invalid) save.mutate()
      }}
    >
      <div className="col-span-full">
        <Field label="Modelo" htmlFor="es-model" error={errors.model}>
          <Input id="es-model" placeholder="SHT31" maxLength={80} value={model} onChange={(e) => setModel(e.target.value)} />
        </Field>
      </div>
      <Field
        label="Atrapanieblas"
        htmlFor="es-fc"
        error={errors.fog}
        hint={fixedFc ? 'El de su estación (se cambia editando la estación)' : undefined}
      >
        <NativeSelect
          id="es-fc"
          value={fogId}
          disabled={Boolean(fixedFc)}
          onChange={(e) => {
            setFogId(e.target.value)
            // Un tanque de otro atrapanieblas deja de ser válido.
            const tank = tanks.find((t) => String(t.id) === tankId)
            if (tank?.fog_collector_id && String(tank.fog_collector_id) !== e.target.value) setTankId('')
          }}
        >
          <option value="">—</option>
          {fogCollectors.map((f) => (
            <option key={f.id} value={f.id}>
              {f.code} — {f.name}
            </option>
          ))}
        </NativeSelect>
      </Field>
      <Field label="Tanque" htmlFor="es-tank" error={errors.tank}>
        <NativeSelect id="es-tank" value={tankId} onChange={(e) => setTankId(e.target.value)}>
          <option value="">—</option>
          {tankOptions.map((t) => (
            <option key={t.id} value={t.id}>
              {t.code} — {t.name}
            </option>
          ))}
        </NativeSelect>
      </Field>
      <div className="col-span-full">
        <ErrorAlert error={save.error} />
      </div>
      <FormActions submitLabel="Guardar cambios" pending={save.isPending} disabled={invalid} onCancel={onClose} />
    </form>
  )
}
