import { ChevronDown } from 'lucide-react'
import { useState } from 'react'
import { NavLink } from 'react-router'

import { isSectionActive, type NavBadge, type NavGroup, type NavItem } from '@/app/navigation'
import { cn } from '@/lib/utils'

// Grupos que el usuario dejó plegados (solo en este navegador; es una comodidad, no un dato del sistema).
export const CLOSED_GROUPS_KEY = 'atina.menu.grupos-plegados'

function readClosed(): Set<string> {
  try {
    const saved: unknown = JSON.parse(localStorage.getItem(CLOSED_GROUPS_KEY) ?? '[]')
    return new Set(Array.isArray(saved) ? saved.filter((id): id is string => typeof id === 'string') : [])
  } catch {
    return new Set()
  }
}

function saveClosed(closed: Set<string>) {
  try {
    localStorage.setItem(CLOSED_GROUPS_KEY, JSON.stringify([...closed]))
  } catch {
    // Sin almacenamiento (ventana privada o bloqueado): el menú funciona igual, solo no lo recuerda.
  }
}

function Item({ item, count, collapsed }: { item: NavItem; count: number; collapsed: boolean }) {
  const { to, label, icon: Icon } = item
  return (
    <NavLink
      to={to}
      end={to === '/'}
      title={collapsed ? label : undefined}
      aria-label={collapsed ? label : undefined}
      className={({ isActive }) =>
        cn(
          'text-sidebar-foreground hover:text-foreground hover:bg-transparent hover:shadow-[var(--hover-shadow)] relative my-0.5 flex items-center gap-3 rounded-lg px-3 py-2.5 text-sm',
          collapsed && 'justify-center px-0',
          isActive &&
            'bg-sidebar-accent text-sidebar-accent-foreground hover:bg-sidebar-accent font-medium shadow-[inset_3px_0_0_var(--highlight)] hover:shadow-[inset_3px_0_0_var(--highlight),var(--hover-shadow)]',
        )
      }
    >
      <Icon className="size-5 shrink-0" aria-hidden />
      {!collapsed && <span className="truncate">{label}</span>}
      {count > 0 &&
        (collapsed ? (
          <span className="bg-warning absolute top-1.5 right-3 size-2.5 rounded-full" aria-label={`${count} pendientes`} />
        ) : (
          <span className="bg-warning-soft text-warning ml-auto min-w-6 rounded-md px-1.5 py-0.5 text-center text-xs font-semibold">
            {count}
            <span className="sr-only"> pendientes</span>
          </span>
        ))}
    </NavLink>
  )
}

/**
 * Secciones del menú lateral agrupadas por categoría. Con el menú desplegado, cada grupo se pliega o
 * despliega con su encabezado y se recuerda la elección; en el riel de iconos se muestran todas las
 * secciones separadas por grupo. Un grupo plegado muestra sus pendientes, para que ninguna alerta quede oculta.
 */
export function SidebarNav({
  groups,
  badges,
  collapsed,
  pathname,
}: {
  /** Grupos con las secciones que el usuario puede ver. */
  groups: NavGroup[]
  badges: Record<NavBadge, number>
  /** Riel de iconos (menú contraído). */
  collapsed: boolean
  pathname: string
}) {
  const activeGroup = groups.find((g) => g.items.some((i) => isSectionActive(i.to, pathname)))?.id
  // El grupo de la página actual empieza desplegado aunque se haya dejado plegado: muestra dónde está el usuario.
  const [closed, setClosed] = useState(() => {
    const saved = readClosed()
    if (activeGroup) saved.delete(activeGroup)
    return saved
  })
  // Lo mismo al llegar a otra sección (desde un aviso o un enlace). Se ajusta durante el render, cuando
  // cambia la ruta; solo se guarda lo que el usuario pliega o despliega a mano.
  const [seenPath, setSeenPath] = useState(pathname)
  if (seenPath !== pathname) {
    setSeenPath(pathname)
    if (activeGroup && closed.has(activeGroup)) {
      const next = new Set(closed)
      next.delete(activeGroup)
      setClosed(next)
    }
  }

  const toggle = (id: string) => {
    setClosed((current) => {
      const next = new Set(current)
      if (!next.delete(id)) next.add(id)
      saveClosed(next)
      return next
    })
  }

  const countOf = (item: NavItem) => (item.badge ? badges[item.badge] : 0)

  return groups.map((group, index) => {
    if (collapsed) {
      return (
        <nav key={group.id} aria-label={group.label}>
          <div className={cn('bg-sidebar-border mx-3 h-px', index === 0 ? 'my-3' : 'my-4')} aria-hidden />
          {group.items.map((item) => (
            <Item key={item.to} item={item} count={countOf(item)} collapsed />
          ))}
        </nav>
      )
    }

    const open = !closed.has(group.id)
    const pending = group.items.reduce((total, item) => total + countOf(item), 0)
    const panelId = `menu-grupo-${group.id}`
    return (
      <nav key={group.id} aria-label={group.label} className="mt-3">
        <button
          type="button"
          aria-expanded={open}
          aria-controls={panelId}
          onClick={() => toggle(group.id)}
          className="text-muted-foreground hover:text-foreground flex w-full items-center gap-2 rounded-md px-3 py-1.5 text-left text-xs font-medium tracking-wide"
        >
          <span className="flex-1 truncate">{group.label}</span>
          {!open && pending > 0 && (
            <span className="bg-warning-soft text-warning min-w-6 rounded-md px-1.5 py-0.5 text-center font-semibold">
              {pending}
              <span className="sr-only"> pendientes</span>
            </span>
          )}
          <ChevronDown
            className={cn('size-4 shrink-0 transition-transform duration-200', !open && '-rotate-90')}
            aria-hidden
          />
        </button>
        {/* Altura animada con grid (0fr ↔ 1fr); plegado, su contenido no recibe el foco del teclado. */}
        <div
          id={panelId}
          className={cn(
            '-mx-1 grid transition-[grid-template-rows] duration-200 ease-out',
            open ? 'grid-rows-[1fr]' : 'grid-rows-[0fr]',
          )}
        >
          <div className="min-h-0 overflow-hidden" inert={!open}>
            <div className="px-1 pb-0.5">
              {group.items.map((item) => (
                <Item key={item.to} item={item} count={countOf(item)} collapsed={false} />
              ))}
            </div>
          </div>
        </div>
      </nav>
    )
  })
}
