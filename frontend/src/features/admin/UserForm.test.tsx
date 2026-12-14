import { QueryClient, QueryClientProvider } from '@tanstack/react-query'
import { render, screen } from '@testing-library/react'
import userEvent from '@testing-library/user-event'

import { UserForm } from '@/features/admin/UserForm'
import { api } from '@/lib/api'

const catalogs: Record<string, unknown> = {
  '/roles': [{ id: 1, name: 'docente', description: '', is_system: true, permissions: [] }],
  '/catalogs/academic-levels': [{ id: 1, code: 'licenciatura', name: 'Licenciatura', min_graduation_age: 21 }],
  '/catalogs/institutions': [{ id: 1, name: 'Universidad Mayor de San Andrés', acronym: 'UMSA', institution_type: 'universidad_publica', city: 'La Paz', is_active: true }],
  '/catalogs/positions': [{ id: 1, code: 'docente', name: 'Docente / facilitador/a' }],
  '/auth/me': { permissions: ['usuarios.gestionar'] },
}

function renderForm() {
  vi.spyOn(api, 'get').mockImplementation(async (url: string) => ({ data: catalogs[url] }))
  const post = vi.spyOn(api, 'post').mockResolvedValue({ data: { user: {}, temporary_password: 'x' } })
  const client = new QueryClient({ defaultOptions: { queries: { retry: false } } })
  render(
    <QueryClientProvider client={client}>
      <UserForm onDone={() => {}} />
    </QueryClientProvider>,
  )
  return post
}

describe('UserForm', () => {
  beforeEach(() => vi.restoreAllMocks())

  it('valida CI, celular de Bolivia y apellido antes de enviar', async () => {
    const post = renderForm()
    await userEvent.type(await screen.findByLabelText('Usuario'), 'juana')
    await userEvent.type(screen.getByLabelText('Nombres'), 'Juana')
    await userEvent.type(screen.getByLabelText('Cédula de identidad (CI)'), '12AB')
    await userEvent.type(screen.getByLabelText('Número de celular'), '22445566')
    await userEvent.click(screen.getByRole('button', { name: 'Crear usuario' }))
    // Las letras no se pueden escribir en el CI: queda «12», que es demasiado corto.
    expect(screen.getByLabelText('Cédula de identidad (CI)')).toHaveValue('12')
    expect(await screen.findByText('Ingrese el CI: solo números, de 4 a 10 dígitos')).toBeInTheDocument()
    expect(screen.getByText('Ingrese un celular de 8 dígitos que empiece con 6 o 7')).toBeInTheDocument()
    expect(screen.getByText('Indique al menos un apellido')).toBeInTheDocument()
    expect(post).not.toHaveBeenCalled()
  })

  it('envía el perfil normalizado con sus títulos', async () => {
    const post = renderForm()
    await userEvent.type(await screen.findByLabelText('Usuario'), 'juana')
    await userEvent.click(screen.getByRole('checkbox'))
    await userEvent.type(screen.getByLabelText('Nombres'), 'Juana')
    await userEvent.type(screen.getByLabelText('Apellido materno'), 'Quispe')
    await userEvent.type(screen.getByLabelText('Cédula de identidad (CI)'), '4567890')
    await userEvent.type(screen.getByLabelText('Número de celular'), '71234567')
    await userEvent.type(screen.getByLabelText('Fecha de nacimiento'), '1990-04-12')
    await userEvent.click(screen.getByRole('button', { name: 'Título' }))
    await userEvent.selectOptions(screen.getByLabelText('Nivel'), '1')
    await userEvent.type(screen.getByLabelText('Título obtenido'), 'Licenciatura en Agronomía')
    await userEvent.selectOptions(screen.getByLabelText('Institución de egreso'), '1')
    await userEvent.click(screen.getByRole('button', { name: 'Crear usuario' }))
    await vi.waitFor(() => expect(post).toHaveBeenCalled())
    const [url, body] = post.mock.calls[0]!
    expect(url).toBe('/users')
    expect(body).toMatchObject({
      username: 'juana',
      role_ids: [1],
      profile: {
        first_names: 'Juana',
        paternal_surname: null,
        maternal_surname: 'Quispe',
        ci_number: '4567890',
        mobile_phone: '71234567',
        birth_date: '1990-04-12',
      },
      degrees: [{ academic_level_id: 1, title: 'Licenciatura en Agronomía', institution_id: 1, graduation_year: null }],
    })
  })

  async function fillRequired(birthDate: string) {
    await userEvent.type(await screen.findByLabelText('Usuario'), 'pedro')
    await userEvent.click(screen.getByRole('checkbox'))
    await userEvent.type(screen.getByLabelText('Nombres'), 'Pedro')
    await userEvent.type(screen.getByLabelText('Apellido paterno'), 'Mamani')
    await userEvent.type(screen.getByLabelText('Cédula de identidad (CI)'), '4567891')
    await userEvent.type(screen.getByLabelText('Número de celular'), '71234568')
    await userEvent.type(screen.getByLabelText('Fecha de nacimiento'), birthDate)
  }

  it('rechaza a una persona menor de 18 años', async () => {
    const post = renderForm()
    const today = new Date()
    const minor = `${today.getFullYear() - 17}-01-01`
    await fillRequired(minor)
    await userEvent.click(screen.getByRole('button', { name: 'Crear usuario' }))
    expect(await screen.findByText(/Debe ser mayor de edad/)).toBeInTheDocument()
    expect(post).not.toHaveBeenCalled()
  })

  it('rechaza un año de egreso imposible para la edad y el nivel', async () => {
    const post = renderForm()
    const birthYear = new Date().getFullYear() - 30
    await fillRequired(`${birthYear}-06-15`)
    await userEvent.click(screen.getByRole('button', { name: 'Título' }))
    await userEvent.selectOptions(screen.getByLabelText('Nivel'), '1')
    expect(screen.getByText(`Desde ${birthYear + 21}`)).toBeInTheDocument()
    await userEvent.type(screen.getByLabelText('Título obtenido'), 'Licenciatura en Agronomía')
    await userEvent.selectOptions(screen.getByLabelText('Institución de egreso'), '1')
    await userEvent.type(screen.getByLabelText('Año de egreso'), String(birthYear + 18))
    await userEvent.click(screen.getByRole('button', { name: 'Crear usuario' }))
    expect(await screen.findByText(new RegExp(`el egreso debe ser desde ${birthYear + 21}`))).toBeInTheDocument()
    expect(post).not.toHaveBeenCalled()
  })

  it('no deja escribir caracteres inválidos en celular, nombres, complemento y año de egreso', async () => {
    renderForm()
    const phone = await screen.findByLabelText('Número de celular')
    await userEvent.type(phone, '+591 7-123')
    expect(phone).toHaveValue('5917123')
    await userEvent.type(screen.getByLabelText('Nombres'), 'Ana2 María_')
    expect(screen.getByLabelText('Nombres')).toHaveValue('Ana María')
    await userEvent.type(screen.getByLabelText('Complemento'), '-1a')
    expect(screen.getByLabelText('Complemento')).toHaveValue('1a')
    await userEvent.type(screen.getByLabelText('Usuario'), 'ana maría')
    expect(screen.getByLabelText('Usuario')).toHaveValue('anamara')
    await userEvent.click(screen.getByRole('button', { name: 'Título' }))
    await userEvent.type(screen.getByLabelText('Año de egreso'), '20a1x5')
    expect(screen.getByLabelText('Año de egreso')).toHaveValue('2015')
  })

  it('muestra el error al salir del campo, no mientras se escribe por primera vez', async () => {
    renderForm()
    const phone = await screen.findByLabelText('Número de celular')
    await userEvent.type(phone, '7')
    expect(screen.queryByText(/celular de 8 dígitos/)).not.toBeInTheDocument()
    await userEvent.tab()
    expect(await screen.findByText('Ingrese un celular de 8 dígitos que empiece con 6 o 7')).toBeInTheDocument()
  })

  it('marca en el campo el CI que el servidor rechaza por duplicado', async () => {
    const post = renderForm()
    const { AxiosError, AxiosHeaders } = await import('axios')
    const config = { headers: new AxiosHeaders() }
    post.mockRejectedValue(
      new AxiosError('409', 'ERR_BAD_REQUEST', config, null, {
        status: 409,
        statusText: '',
        headers: {},
        config,
        data: { error: { code: 'ci_duplicado', message: 'Ya existe un usuario registrado con ese número de CI.', details: null } },
      }),
    )
    await fillRequired('1990-04-12')
    await userEvent.click(screen.getByRole('button', { name: 'Crear usuario' }))
    expect(await screen.findByText('Ya existe un usuario registrado con ese número de CI')).toBeInTheDocument()
    expect(screen.getByLabelText('Cédula de identidad (CI)')).toHaveFocus()
  })

  it('Enter en «Nueva institución» no envía el formulario del usuario', async () => {
    const post = renderForm()
    await screen.findByLabelText('Usuario')
    await userEvent.click(screen.getByRole('button', { name: 'Título' }))
    await userEvent.click(screen.getByRole('button', { name: /Agregar institución/ }))
    await userEvent.type(screen.getByLabelText('Nueva institución'), 'Un{Enter}')
    expect(post).not.toHaveBeenCalled()
    expect(screen.getByText('Mínimo 3 caracteres')).toBeInTheDocument()
  })
})
