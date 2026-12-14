import { QueryClient, QueryClientProvider } from '@tanstack/react-query'
import { render, screen } from '@testing-library/react'
import userEvent from '@testing-library/user-event'
import { AxiosError, AxiosHeaders } from 'axios'

import { ChangePasswordForm, changePasswordSchema } from '@/features/auth/ChangePasswordForm'
import { api } from '@/lib/api'

function renderForm() {
  const client = new QueryClient({ defaultOptions: { mutations: { retry: false } } })
  return render(
    <QueryClientProvider client={client}>
      <ChangePasswordForm username="ana" />
    </QueryClientProvider>,
  )
}

beforeEach(() => vi.restoreAllMocks())

test('la política coincide con la del backend (letras con tilde o ñ cuentan como letras)', () => {
  const schema = changePasswordSchema('ana')
  const ok = (new_password: string) =>
    schema.safeParse({ current_password: 'x', new_password, confirm: new_password }).success
  expect(ok('ñññññññññ1')).toBe(true)
  expect(ok('123456789012')).toBe(false)
  expect(ok('abcdefghij')).toBe(false)
  expect(ok('corta1')).toBe(false)
  expect(ok('mi-ana-segura-1')).toBe(false)
  expect(schema.safeParse({ current_password: 'x', new_password: 'clave-segura-1', confirm: '' }).success).toBe(false)
})

test('si el servidor rechaza la contraseña actual, el error aparece en ese campo', async () => {
  const config = { headers: new AxiosHeaders() }
  vi.spyOn(api, 'post').mockRejectedValue(
    new AxiosError('422', 'ERR_BAD_REQUEST', config, null, {
      status: 422,
      statusText: '',
      headers: {},
      config,
      data: { error: { code: 'contrasena_actual_incorrecta', message: 'La contraseña actual no es correcta.', details: null } },
    }),
  )
  renderForm()
  await userEvent.type(screen.getByLabelText('Contraseña actual'), 'equivocada')
  await userEvent.type(screen.getByLabelText('Nueva contraseña'), 'clave-segura-1')
  await userEvent.type(screen.getByLabelText('Repita la nueva contraseña'), 'clave-segura-1')
  await userEvent.click(screen.getByRole('button', { name: 'Cambiar contraseña' }))
  expect(await screen.findByText('La contraseña actual no es correcta')).toBeInTheDocument()
  expect(screen.getByLabelText('Contraseña actual')).toHaveFocus()
})
