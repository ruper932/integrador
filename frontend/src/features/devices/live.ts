import { type QueryClient, useQueryClient } from '@tanstack/react-query'
import { useEffect } from 'react'

import { ME_KEY } from '@/features/auth/useAuth'
import { refreshStations } from '@/features/devices/api'

const FIRST_RETRY_MS = 1_000
const MAX_RETRY_MS = 30_000
// El servidor cierra con 1008 si la sesión ya no es válida (se cerró, expiró o se restableció la contraseña).
const POLICY_VIOLATION = 1008

interface LiveMessage {
  tipo: 'cambio' | 'ping'
  temas?: ('dispositivos' | 'sensores' | 'mediciones')[]
}

/** Lee un aviso del servidor; un mensaje mal formado se ignora. */
export function parseLiveMessage(data: unknown): LiveMessage | null {
  if (typeof data !== 'string') return null
  try {
    const message = JSON.parse(data) as Partial<LiveMessage> | null
    return message && (message.tipo === 'cambio' || message.tipo === 'ping') ? (message as LiveMessage) : null
  } catch {
    return null
  }
}

/** Aplica un aviso del servidor: vuelve a pedir por la API REST solo lo que cambió. */
export function applyLiveMessage(qc: QueryClient, message: LiveMessage) {
  if (message.tipo !== 'cambio' || !message.temas?.length) return
  refreshStations(qc) // estaciones, sensores, resumen, monitoreo y atrapanieblas
  if (message.temas.includes('mediciones')) void qc.invalidateQueries({ queryKey: ['measurements'] })
}

/**
 * Avisos en tiempo real del estado de estaciones, sensores y mediciones (WebSocket). Se reconecta solo
 * si se corta; el refresco periódico de 30 s de cada pantalla sigue como respaldo.
 */
export function useLiveStations(enabled: boolean) {
  const qc = useQueryClient()
  useEffect(() => {
    if (!enabled || typeof WebSocket === 'undefined' || import.meta.env.MODE === 'test') return
    let socket: WebSocket | null = null
    let timer: ReturnType<typeof setTimeout> | undefined
    let retry = FIRST_RETRY_MS
    let stopped = false
    const connect = () => {
      const protocol = window.location.protocol === 'https:' ? 'wss' : 'ws'
      socket = new WebSocket(`${protocol}://${window.location.host}/api/v1/ws/estaciones`)
      socket.onopen = () => {
        retry = FIRST_RETRY_MS
        refreshStations(qc) // lo que haya cambiado mientras estaba desconectado
      }
      socket.onmessage = (event: MessageEvent<unknown>) => {
        const message = parseLiveMessage(event.data)
        if (message) applyLiveMessage(qc, message)
      }
      socket.onclose = (event: CloseEvent) => {
        if (stopped) return
        if (event.code === POLICY_VIOLATION) {
          // Se vuelve a consultar la sesión: si expiró, la interfaz pasa al inicio de sesión.
          void qc.invalidateQueries({ queryKey: ME_KEY })
          retry = MAX_RETRY_MS
        }
        timer = setTimeout(connect, retry)
        retry = Math.min(retry * 2, MAX_RETRY_MS)
      }
    }
    connect()
    return () => {
      stopped = true
      clearTimeout(timer)
      socket?.close()
    }
  }, [enabled, qc])
}
