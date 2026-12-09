import type { ReactNode } from 'react'

import { Button } from '@/components/ui/button'
import { Dialog, DialogContent, DialogDescription, DialogHeader, DialogTitle } from '@/components/ui/dialog'
import { cn } from '@/lib/utils'

const WIDTH = {
  sm: 'sm:max-w-md',
  md: 'sm:max-w-xl',
  lg: 'sm:max-w-2xl',
  xl: 'sm:max-w-4xl',
} as const

/**
 * Ventana para agregar o editar datos sin cargar la vista: el formulario se abre encima de la página y,
 * al guardar o cancelar, la lista queda como estaba. Con `busy` no se puede cerrar (una operación en curso,
 * p. ej. una instalación por USB, no debe interrumpirse).
 */
export function FormDialog({
  title,
  description,
  size = 'md',
  busy = false,
  children,
  onClose,
}: {
  title: ReactNode
  description?: ReactNode
  size?: keyof typeof WIDTH
  busy?: boolean
  children: ReactNode
  onClose: () => void
}) {
  return (
    <Dialog open onOpenChange={(open) => !open && !busy && onClose()}>
      <DialogContent className={cn('max-h-[92dvh] overflow-y-auto', WIDTH[size])} showCloseButton={!busy}>
        <DialogHeader>
          <DialogTitle>{title}</DialogTitle>
          {description && <DialogDescription>{description}</DialogDescription>}
        </DialogHeader>
        {children}
      </DialogContent>
    </Dialog>
  )
}

/** Pie de un formulario en ventana: «Cancelar» y la acción principal, que dice exactamente qué hace. */
export function FormActions({
  submitLabel,
  pendingLabel = 'Guardando…',
  pending = false,
  disabled = false,
  onCancel,
}: {
  submitLabel: ReactNode
  pendingLabel?: string
  pending?: boolean
  disabled?: boolean
  onCancel: () => void
}) {
  return (
    <div className="col-span-full flex flex-wrap justify-end gap-2 border-t pt-4">
      <Button type="button" variant="outline" onClick={onCancel} disabled={pending}>
        Cancelar
      </Button>
      <Button type="submit" disabled={pending || disabled}>
        {pending ? pendingLabel : submitLabel}
      </Button>
    </div>
  )
}
