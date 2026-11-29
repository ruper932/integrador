import {
  Boxes,
  BrainCircuit,
  ChartColumn,
  ClipboardList,
  CloudFog,
  Cpu,
  DatabaseBackup,
  HardDriveUpload,
  History,
  LayoutDashboard,
  LifeBuoy,
  MessageSquareWarning,
  MonitorDot,
  Truck,
  Users,
  Wrench,
  type LucideIcon,
} from 'lucide-react'

import { INCIDENT_PERMISSIONS, RELOCATION_PERMISSIONS } from '@/lib/permissions'

export type NavBadge = 'lowStock' | 'pendingRecovery' | 'openIncidents' | 'openRelocations'

export interface NavItem {
  to: string
  label: string
  icon: LucideIcon
  /** Permiso requerido; con una lista basta cualquiera de ellos. Sin permiso: visible para cualquier rol. */
  permission?: string | string[]
  badge?: NavBadge
}

export interface NavGroup {
  /** Identificador estable: con él se recuerda si el usuario dejó el grupo plegado. */
  id: string
  label: string
  items: NavItem[]
}

// Secciones agrupadas por la tarea de quien usa el sistema. La visibilidad es solo una ayuda de interfaz:
// el backend valida cada permiso.
export const NAV: NavGroup[] = [
  {
    id: 'monitoreo',
    label: 'Monitoreo',
    items: [
      { to: '/', label: 'Resumen general', icon: LayoutDashboard, permission: 'dashboard.consultar' },
      { to: '/monitoreo', label: 'Monitoreo en vivo', icon: MonitorDot, permission: 'dashboard.consultar' },
      { to: '/historicos', label: 'Histórico de lecturas', icon: History, permission: 'mediciones.consultar' },
    ],
  },
  {
    id: 'analisis',
    label: 'Análisis y predicción',
    items: [
      { to: '/analisis', label: 'Análisis estadístico', icon: ChartColumn, permission: 'reportes.generar' },
      // Provisional: modelo con el clima real de Titicachi y volumen estimado (ver docs/modelo_titicachi.md).
      { to: '/estimacion', label: 'Estimación de volumen', icon: BrainCircuit },
    ],
  },
  {
    id: 'infraestructura',
    label: 'Infraestructura IoT',
    items: [
      { to: '/atrapanieblas', label: 'Atrapanieblas', icon: CloudFog, permission: 'infraestructura.consultar' },
      { to: '/dispositivos', label: 'Dispositivos y sensores', icon: Cpu, permission: 'infraestructura.consultar' },
      { to: '/firmware', label: 'Firmware de estaciones', icon: HardDriveUpload, permission: 'firmware.gestionar' },
    ],
  },
  {
    id: 'campo',
    label: 'Operación en campo',
    items: [
      {
        to: '/incidencias',
        label: 'Reportes de incidencia',
        icon: MessageSquareWarning,
        permission: INCIDENT_PERMISSIONS,
        badge: 'openIncidents',
      },
      { to: '/mantenimiento', label: 'Mantenimiento', icon: Wrench, permission: 'mantenimiento.consultar' },
      {
        to: '/reubicaciones',
        label: 'Reubicaciones',
        icon: Truck,
        permission: RELOCATION_PERMISSIONS,
        badge: 'openRelocations',
      },
      { to: '/inventario', label: 'Inventario IoT', icon: Boxes, permission: 'inventario.consultar', badge: 'lowStock' },
    ],
  },
  {
    id: 'administracion',
    label: 'Administración',
    items: [
      { to: '/usuarios', label: 'Usuarios y permisos', icon: Users, permission: 'usuarios.gestionar' },
      {
        to: '/recuperaciones',
        label: 'Recuperaciones',
        icon: LifeBuoy,
        permission: 'recuperacion.gestionar',
        badge: 'pendingRecovery',
      },
      { to: '/auditoria', label: 'Auditoría', icon: ClipboardList, permission: 'auditoria.consultar' },
      { to: '/respaldos', label: 'Respaldos', icon: DatabaseBackup, permission: 'respaldos.gestionar' },
    ],
  },
]

/** ¿La ruta actual corresponde a esta sección? (el resumen solo en «/»; las demás, también sus subrutas). */
export function isSectionActive(to: string, pathname: string): boolean {
  return to === '/' ? pathname === '/' : pathname === to || pathname.startsWith(`${to}/`)
}
