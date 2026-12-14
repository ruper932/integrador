import { AxiosError, AxiosHeaders } from 'axios'

import { applyFieldErrors, errorMessage, fieldErrors } from '@/lib/api'

function httpError(status: number, data?: unknown, code?: string): AxiosError {
  const config = { headers: new AxiosHeaders() }
  return new AxiosError('x', code, config, {}, { status, statusText: '', headers: {}, config, data })
}

describe('errorMessage', () => {
  it('usa el mensaje del servidor cuando existe', () => {
    const e = httpError(409, { error: { code: 'conflicto', message: 'El código ya existe.', details: null } })
    expect(errorMessage(e)).toBe('El código ya existe.')
  })

  it('da un mensaje según el código HTTP cuando la respuesta no trae el formato de error', () => {
    expect(errorMessage(httpError(403))).toBe('No tiene permiso para realizar esta acción.')
    expect(errorMessage(httpError(502, '<html>'))).toMatch(/El servidor tuvo un problema/)
    expect(errorMessage(httpError(418))).toBe('Ocurrió un error inesperado.')
  })

  it('distingue la falta de conexión del tiempo de espera agotado', () => {
    expect(errorMessage(new AxiosError('x', 'ERR_NETWORK'))).toBe('No hay conexión con el servidor local.')
    expect(errorMessage(new AxiosError('x', AxiosError.ECONNABORTED))).toMatch(/tardó demasiado/)
  })
})

describe('errores por campo', () => {
  const e = httpError(422, {
    error: {
      code: 'validacion',
      message: 'Revise «name»: debe tener al menos 2 caracteres.',
      details: [
        { loc: ['body', 'name'], field: 'name', msg: 'debe tener al menos 2 caracteres', type: 'string_too_short' },
        { loc: ['body', 'otro'], field: 'otro', msg: 'es obligatorio', type: 'missing' },
      ],
    },
  })

  it('extrae el mensaje de cada campo', () => {
    expect(fieldErrors(e)).toEqual({ name: 'Debe tener al menos 2 caracteres', otro: 'Es obligatorio' })
    expect(fieldErrors(httpError(500))).toEqual({})
  })

  it('marca solo los campos que tiene el formulario y enfoca el primero', () => {
    const setError = vi.fn()
    expect(applyFieldErrors(e, setError, ['name', 'code'])).toBe(true)
    expect(setError).toHaveBeenCalledTimes(1)
    expect(setError).toHaveBeenCalledWith('name', { type: 'server', message: 'Debe tener al menos 2 caracteres' }, { shouldFocus: true })
    expect(applyFieldErrors(e, vi.fn(), ['code'])).toBe(false)
  })
})
