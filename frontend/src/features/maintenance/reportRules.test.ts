import { periodErrors } from '@/features/maintenance/reportRules'

test('valida el periodo del informe como el backend', () => {
  const now = new Date(2026, 11, 3, 12) // 03/12/2026
  expect(periodErrors('2026-11-26', '2026-12-03', now)).toEqual({})
  expect(periodErrors('2026-12-03', '2026-12-03', now)).toEqual({}) // un solo día
  expect(periodErrors('', '2026-12-03', now).from).toMatch(/Indique/)
  expect(periodErrors('2026-12-02', '2026-12-05', now).to).toMatch(/futuro/)
  expect(periodErrors('2026-12-03', '2026-12-01', now).from).toMatch(/anterior/)
  expect(periodErrors('2025-12-01', '2025-12-10', now).from).toMatch(/365 días/) // año mal escrito
  expect(periodErrors('2025-12-03', '2026-01-10', now)).toEqual({}) // justo 365 días
})
