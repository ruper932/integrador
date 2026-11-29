import { render, screen } from '@testing-library/react'
import userEvent from '@testing-library/user-event'
import { MemoryRouter } from 'react-router'

import { NAV } from '@/app/navigation'
import { CLOSED_GROUPS_KEY, SidebarNav } from '@/app/SidebarNav'

const NO_BADGES = { lowStock: 0, pendingRecovery: 0, openIncidents: 0, openRelocations: 0 }

function renderNav({ pathname = '/', collapsed = false, badges = NO_BADGES } = {}) {
  return render(
    <MemoryRouter initialEntries={[pathname]}>
      <SidebarNav groups={NAV} badges={badges} collapsed={collapsed} pathname={pathname} />
    </MemoryRouter>,
  )
}

const header = (name: string) => screen.getByRole('button', { name: new RegExp(`^${name}`) })

afterEach(() => localStorage.clear())

test('agrupa las secciones por categoría y cada grupo se pliega y despliega', async () => {
  renderNav()
  for (const label of ['Monitoreo', 'Análisis y predicción', 'Infraestructura IoT', 'Operación en campo']) {
    expect(header(label)).toHaveAttribute('aria-expanded', 'true')
  }
  await userEvent.click(header('Infraestructura IoT'))
  expect(header('Infraestructura IoT')).toHaveAttribute('aria-expanded', 'false')
  // Plegado, su contenido no recibe el foco del teclado.
  expect(document.getElementById('menu-grupo-infraestructura')?.firstElementChild).toHaveAttribute('inert')
  expect(JSON.parse(localStorage.getItem(CLOSED_GROUPS_KEY) ?? '[]')).toEqual(['infraestructura'])

  await userEvent.click(header('Infraestructura IoT'))
  expect(header('Infraestructura IoT')).toHaveAttribute('aria-expanded', 'true')
  expect(localStorage.getItem(CLOSED_GROUPS_KEY)).toBe('[]')
})

test('recuerda los grupos plegados y muestra los pendientes de un grupo cerrado', () => {
  localStorage.setItem(CLOSED_GROUPS_KEY, JSON.stringify(['campo']))
  renderNav({ badges: { ...NO_BADGES, openIncidents: 2, lowStock: 1 } })
  const campo = header('Operación en campo')
  expect(campo).toHaveAttribute('aria-expanded', 'false')
  expect(campo).toHaveTextContent('3 pendientes')
})

test('el grupo de la página actual se muestra desplegado aunque se haya dejado plegado', () => {
  localStorage.setItem(CLOSED_GROUPS_KEY, JSON.stringify(['campo', 'infraestructura']))
  renderNav({ pathname: '/mantenimiento' })
  expect(header('Operación en campo')).toHaveAttribute('aria-expanded', 'true')
  expect(header('Infraestructura IoT')).toHaveAttribute('aria-expanded', 'false')
  expect(screen.getByRole('link', { name: 'Mantenimiento' })).toHaveAttribute('aria-current', 'page')
})

test('en el riel de iconos se ven todas las secciones, sin encabezados de grupo', () => {
  localStorage.setItem(CLOSED_GROUPS_KEY, JSON.stringify(['campo']))
  renderNav({ collapsed: true })
  expect(screen.queryByRole('button')).toBeNull()
  expect(screen.getByRole('link', { name: 'Inventario IoT' })).toBeInTheDocument()
  expect(screen.getAllByRole('navigation')).toHaveLength(NAV.length)
})

test('un valor guardado dañado no rompe el menú', () => {
  localStorage.setItem(CLOSED_GROUPS_KEY, '{no es json')
  renderNav()
  expect(header('Monitoreo')).toHaveAttribute('aria-expanded', 'true')
})
