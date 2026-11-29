import { type QueryClient, useQuery } from '@tanstack/react-query'

import { api } from '@/lib/api'
import type { DashboardSummary, Device, FogCollector, Location, Sensor, SensorType, StationLink, Tank } from '@/types/api'

// La última comunicación se refresca con la misma frecuencia que el resumen de estaciones.
const CONNECTION_REFRESH_MS = 30_000

export function useDevices() {
  return useQuery({
    queryKey: ['devices'],
    queryFn: async () => (await api.get<Device[]>('/devices')).data,
    refetchInterval: CONNECTION_REFRESH_MS,
  })
}

export function useSensors() {
  return useQuery({ queryKey: ['sensors'], queryFn: async () => (await api.get<Sensor[]>('/sensors')).data })
}

export function useSensorTypes() {
  return useQuery({
    queryKey: ['sensor-types'],
    queryFn: async () => (await api.get<SensorType[]>('/sensor-types')).data,
    staleTime: Infinity,
  })
}

export function useFogCollectors() {
  return useQuery({
    queryKey: ['fog-collectors'],
    queryFn: async () => (await api.get<FogCollector[]>('/fog-collectors')).data,
  })
}

export function useTanks() {
  return useQuery({ queryKey: ['tanks'], queryFn: async () => (await api.get<Tank[]>('/tanks')).data })
}

/** Ubicaciones activas (destinos posibles de un atrapanieblas o una estación). */
export function useLocations() {
  return useQuery({ queryKey: ['locations'], queryFn: async () => (await api.get<Location[]>('/locations')).data })
}

export type Connection = 'en_linea' | 'reconectando' | 'sin_conexion' | 'mantenimiento'

/** Conexión de una estación para mostrarla (el servidor aplica la regla; aquí solo se presenta). */
export function connection(station: StationLink): Connection {
  if (station.status === 'mantenimiento') return 'mantenimiento'
  if (station.connection === 'al_dia') return 'en_linea'
  if (station.connection === 'reconectando') return 'reconectando'
  return 'sin_conexion'
}

export const RECONNECT_ATTEMPTS = 3

/** Etiqueta y color de la conexión: «Reconectando (2/3)», «Sin conexión», etc. */
export function connectionBadge(station: StationLink): { label: string; variant: 'success' | 'warning' | 'danger' | 'secondary' } {
  switch (connection(station)) {
    case 'en_linea':
      return { label: 'En línea', variant: 'success' }
    case 'reconectando':
      return { label: `Reconectando (${station.reconnect_attempt ?? 1}/${RECONNECT_ATTEMPTS})`, variant: 'warning' }
    case 'mantenimiento':
      return { label: 'En mantenimiento', variant: 'secondary' }
    default:
      return { label: station.connection === 'sin_comunicacion' ? 'Nunca se conectó' : 'Sin conexión', variant: 'danger' }
  }
}

/** Resumen general con la conexión de cada estación; misma clave que el dashboard, así no se pide dos veces. */
export function useStationSummary() {
  return useQuery({
    queryKey: ['dashboard', 'summary'],
    queryFn: async () => (await api.get<DashboardSummary>('/dashboard/summary')).data,
    refetchInterval: CONNECTION_REFRESH_MS,
  })
}

/**
 * Avisa a todos los módulos que muestran estaciones (dispositivos, sensores, resumen y menú lateral,
 * monitoreo y atrapanieblas) que cambió el estado de una estación o sensor: activar/desactivar, el estado
 * final de un mantenimiento o incidencia, el intervalo de envío o la versión de firmware asignada.
 */
export function refreshStations(qc: QueryClient) {
  for (const queryKey of [['devices'], ['sensors'], ['dashboard'], ['monitoring'], ['fog-collectors']]) {
    void qc.invalidateQueries({ queryKey })
  }
}
