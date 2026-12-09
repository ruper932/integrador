import { imageError, MAX_IMAGE_BYTES, scheduleError } from '@/features/firmware/rules'

const file = (name: string, size: number) => new File([new Uint8Array(size)], name)

test('valida el archivo de firmware antes de cargarlo', () => {
  expect(imageError(null)).toMatch(/Seleccione/)
  expect(imageError(file('firmware.elf', 10))).toMatch(/\.bin/)
  expect(imageError(file('firmware.bin', MAX_IMAGE_BYTES + 1))).toMatch(/máximo/)
  expect(imageError(file('firmware.bin', MAX_IMAGE_BYTES))).toBeNull()
})

test('valida la fecha de una actualización programada', () => {
  const now = new Date('2026-12-03T12:00:00').getTime()
  expect(scheduleError('', now)).toMatch(/Indique/)
  expect(scheduleError('2026-12-03T11:00', now)).toMatch(/5 minutos/) // pasada
  expect(scheduleError('2026-12-03T12:03', now)).toMatch(/5 minutos/) // demasiado próxima
  expect(scheduleError('2026-12-03T12:05', now)).toBeNull()
  expect(scheduleError('2027-03-02T12:00', now)).toBeNull() // 89 días
  expect(scheduleError('2027-03-04T12:00', now)).toMatch(/90 días/)
})
