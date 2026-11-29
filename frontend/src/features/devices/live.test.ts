import { QueryClient } from '@tanstack/react-query'

import { applyLiveMessage, parseLiveMessage } from '@/features/devices/live'

function keysAfter(message: Parameters<typeof applyLiveMessage>[1]) {
  const qc = new QueryClient()
  const invalidate = vi.spyOn(qc, 'invalidateQueries')
  applyLiveMessage(qc, message)
  return invalidate.mock.calls.map(([filters]) => filters?.queryKey?.[0])
}

test('un aviso de cambio actualiza los módulos de estaciones; las mediciones, también los históricos', () => {
  expect(keysAfter({ tipo: 'cambio', temas: ['dispositivos'] })).toEqual(['devices', 'sensors', 'dashboard', 'monitoring', 'fog-collectors'])
  expect(keysAfter({ tipo: 'cambio', temas: ['mediciones'] })).toContain('measurements')
  expect(keysAfter({ tipo: 'cambio', temas: ['sensores'] })).not.toContain('measurements')
})

test('el ping del servidor no provoca consultas', () => {
  expect(keysAfter({ tipo: 'ping' })).toEqual([])
})

test('un mensaje mal formado o desconocido se ignora sin lanzar errores', () => {
  expect(parseLiveMessage('no es json')).toBeNull()
  expect(parseLiveMessage('{"tipo":"otro"}')).toBeNull()
  expect(parseLiveMessage(new Blob())).toBeNull()
  expect(parseLiveMessage('{"tipo":"cambio","temas":["sensores"]}')).toEqual({ tipo: 'cambio', temas: ['sensores'] })
})
