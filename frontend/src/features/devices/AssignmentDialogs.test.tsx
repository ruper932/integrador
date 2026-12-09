import { QueryClient, QueryClientProvider } from '@tanstack/react-query'
import { render, screen } from '@testing-library/react'
import userEvent from '@testing-library/user-event'

import { EditDeviceDialog, EditSensorDialog } from '@/features/devices/AssignmentDialogs'
import { api } from '@/lib/api'
import type { Device, FogCollector, Sensor, Tank } from '@/types/api'

const fc = (id: number, location_id: number | null): FogCollector => ({
  id,
  code: `AN-0${id}`,
  name: `Atrapanieblas ${id}`,
  location_id,
  mesh_area_m2: '40',
  mesh_type: null,
  orientation: null,
  installed_on: null,
  is_active: true,
})
const device = { id: 4, code: 'esp32-04', name: 'Estación 4', fog_collector_id: null } as Device
const tank: Tank = { id: 9, code: 'TQ-02', name: 'Tanque sur', location_id: null, fog_collector_id: 2, capacity_liters: null, height_cm: null, is_active: true }

function renderWith(ui: React.ReactNode) {
  vi.spyOn(api, 'get').mockImplementation(async (url: string) => ({
    data: url === '/fog-collectors' ? [fc(1, 10), fc(2, 20)] : url === '/tanks' ? [tank] : [],
  }))
  const put = vi.spyOn(api, 'put').mockResolvedValue({ data: {} })
  render(<QueryClientProvider client={new QueryClient({ defaultOptions: { queries: { retry: false } } })}>{ui}</QueryClientProvider>)
  return put
}

afterEach(() => vi.restoreAllMocks())

test('asignar una estación a un atrapanieblas le da también su ubicación', async () => {
  const put = renderWith(<EditDeviceDialog device={device} onClose={() => {}} />)
  await userEvent.selectOptions(await screen.findByLabelText('Atrapanieblas'), '2')
  await userEvent.click(screen.getByRole('button', { name: 'Guardar cambios' }))
  expect(put).toHaveBeenCalledWith('/devices/4', { name: 'Estación 4', fog_collector_id: 2, location_id: 20 })
})

test('un sensor de nivel no se guarda sin tanque', async () => {
  const sensor = {
    id: 7,
    device_id: 4,
    code: 'nivel',
    model: null,
    fog_collector_id: null,
    tank_id: null,
    sensor_type: { code: 'nivel_almacenamiento', name: 'Nivel de almacenamiento del tanque' },
  } as Sensor
  const put = renderWith(<EditSensorDialog sensor={sensor} device={device} onClose={() => {}} />)
  expect(await screen.findByText('El nivel de almacenamiento requiere un tanque')).toBeInTheDocument()
  expect(screen.getByRole('button', { name: 'Guardar cambios' })).toBeDisabled()
  await userEvent.selectOptions(screen.getByLabelText('Atrapanieblas'), '2')
  await userEvent.selectOptions(screen.getByLabelText('Tanque'), '9')
  await userEvent.click(screen.getByRole('button', { name: 'Guardar cambios' }))
  expect(put).toHaveBeenCalledWith('/sensors/7', { model: null, fog_collector_id: 2, tank_id: 9 })
})
