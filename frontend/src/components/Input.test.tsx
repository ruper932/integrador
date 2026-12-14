import { render, screen } from '@testing-library/react'
import userEvent from '@testing-library/user-event'
import { useForm } from 'react-hook-form'

import { Input } from '@/components/ui/input'
import { ALLOW } from '@/lib/validation'

function Form({ onSubmit }: { onSubmit: (v: { phone: string }) => void }) {
  const form = useForm({ defaultValues: { phone: '' } })
  return (
    <form onSubmit={form.handleSubmit(onSubmit)}>
      <Input aria-label="Celular" allow={ALLOW.digits} {...form.register('phone')} />
      <button type="submit">Enviar</button>
    </form>
  )
}

test('un campo con allow descarta al escribir los caracteres no permitidos y el formulario recibe el valor limpio', async () => {
  const onSubmit = vi.fn()
  render(<Form onSubmit={onSubmit} />)
  const input = screen.getByLabelText('Celular')
  await userEvent.type(input, '7a1-2 b3')
  expect(input).toHaveValue('7123')
  await userEvent.click(screen.getByRole('button', { name: 'Enviar' }))
  expect(onSubmit.mock.calls[0]?.[0]).toEqual({ phone: '7123' })
})

test('también limpia lo pegado', async () => {
  render(<Form onSubmit={vi.fn()} />)
  const input = screen.getByLabelText('Celular')
  input.focus()
  await userEvent.paste('+591 71234567')
  expect(input).toHaveValue('59171234567')
})

test('los conjuntos de caracteres cubren los casos esperados', () => {
  const ok = (re: RegExp, text: string) => Array.from(text).every((c) => re.test(c))
  expect(ok(ALLOW.personName, "María José O'Neil-Ñuflo")).toBe(true)
  expect(ok(ALLOW.personName, 'Zoë')).toBe(false) // el backend no la acepta
  expect(ok(ALLOW.personName, 'Ana2')).toBe(false)
  expect(ok(ALLOW.code, 'esp32-04_a.b')).toBe(true)
  expect(ok(ALLOW.code, 'esp 32')).toBe(false)
  expect(ok(ALLOW.signedDecimal, '-16,5')).toBe(true)
  expect(ok(ALLOW.decimal, '-1')).toBe(false)
})
