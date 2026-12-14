import * as React from "react"
import { cn } from "@/lib/utils"

/**
 * `allow`: expresión de UN carácter permitido (p. ej. `/\d/`). Lo demás se descarta al escribir, pegar o
 * autocompletar, antes de que el formulario lea el valor. La validación del formulario y del servidor sigue
 * siendo la que manda.
 */
function Input({
  className,
  type,
  allow,
  onInput,
  ...props
}: React.ComponentProps<"input"> & { allow?: RegExp }) {
  const handleInput = allow
    ? (e: React.InputEvent<HTMLInputElement>) => {
        filterInput(e.currentTarget, allow)
        onInput?.(e)
      }
    : onInput
  return (
    <input
      type={type}
      data-slot="input"
      className={cn(
        "h-9 w-full min-w-0 bg-card rounded-lg border border-input px-2.5 py-1 text-base transition-colors outline-none file:inline-flex file:h-6 file:border-0 file:bg-transparent file:text-sm file:font-medium file:text-foreground placeholder:text-muted-foreground focus-visible:border-ring focus-visible:ring-3 focus-visible:ring-ring/50 disabled:pointer-events-none disabled:cursor-not-allowed disabled:bg-input/50 disabled:opacity-50 aria-invalid:border-destructive aria-invalid:ring-3 aria-invalid:ring-destructive/20 md:text-sm dark:bg-input/30 dark:disabled:bg-input/80 dark:aria-invalid:border-destructive/50 dark:aria-invalid:ring-destructive/40",
        className
      )}
      onInput={handleInput}
      {...props}
    />
  )
}

function filterInput(el: HTMLInputElement, allow: RegExp) {
  const value = el.value
  const clean = Array.from(value).filter((ch) => allow.test(ch)).join("")
  if (clean === value) return
  const caret = (el.selectionStart ?? value.length) - (value.length - clean.length)
  el.value = clean
  try {
    el.setSelectionRange(Math.max(caret, 0), Math.max(caret, 0))
  } catch {
    // algunos tipos de campo no admiten selección
  }
}

export { Input }
