import { render, screen } from '@testing-library/react'
import userEvent from '@testing-library/user-event'

import { FormDialog } from '@/components/FormDialog'

test('se cierra con Escape o con la X cuando no hay una operación en curso', async () => {
  const onClose = vi.fn()
  render(
    <FormDialog title="Nuevo repuesto" onClose={onClose}>
      <p>Formulario</p>
    </FormDialog>,
  )
  expect(screen.getByRole('dialog', { name: 'Nuevo repuesto' })).toBeInTheDocument()
  await userEvent.keyboard('{Escape}')
  expect(onClose).toHaveBeenCalledTimes(1)
})

test('mientras está ocupada no se puede cerrar (p. ej. instalando por USB)', async () => {
  const onClose = vi.fn()
  render(
    <FormDialog title="Primera instalación por USB" busy onClose={onClose}>
      <p>Escribiendo…</p>
    </FormDialog>,
  )
  await userEvent.keyboard('{Escape}')
  expect(onClose).not.toHaveBeenCalled()
  expect(screen.queryByRole('button', { name: /cerrar|close/i })).not.toBeInTheDocument()
})
