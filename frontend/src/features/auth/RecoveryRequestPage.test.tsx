import { QueryClient, QueryClientProvider } from '@tanstack/react-query'
import { render, screen } from '@testing-library/react'
import userEvent from '@testing-library/user-event'
import { MemoryRouter } from 'react-router'

import { RecoveryRequestPage } from '@/features/auth/RecoveryRequestPage'
import { api } from '@/lib/api'

function renderPage() {
  const client = new QueryClient({ defaultOptions: { mutations: { retry: false } } })
  return render(
    <QueryClientProvider client={client}>
      <MemoryRouter>
        <RecoveryRequestPage />
      </MemoryRouter>
    </QueryClientProvider>,
  )
}

beforeEach(() => vi.restoreAllMocks())

test('el usuario solo admite los caracteres de un nombre de usuario y el mensaje vacío se envía como null', async () => {
  const post = vi.spyOn(api, 'post').mockResolvedValue({ data: { message: 'Solicitud registrada.' } })
  renderPage()
  const user = screen.getByLabelText('Usuario')
  await userEvent.type(user, ' ana lópez!')
  expect(user).toHaveValue('analpez')
  await userEvent.click(screen.getByRole('button', { name: 'Enviar solicitud' }))
  expect(post).toHaveBeenCalledWith('/auth/recovery-requests', { username: 'analpez', message: null })
  expect(await screen.findByText('Solicitud registrada.')).toBeInTheDocument()
})

test('exige el usuario al salir del campo, sin llamar a la API', async () => {
  const post = vi.spyOn(api, 'post')
  renderPage()
  await userEvent.click(screen.getByLabelText('Usuario'))
  await userEvent.tab()
  expect(await screen.findByText('Ingrese su usuario')).toBeInTheDocument()
  expect(post).not.toHaveBeenCalled()
  expect(screen.getByLabelText(/Mensaje para el administrador/)).toHaveAttribute('maxLength', '500')
})
