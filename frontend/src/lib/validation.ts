import { z } from 'zod'

import { todayIso } from '@/lib/people'

/** Mismas reglas que el backend (CODE_PATTERN). */
export const code = z
  .string()
  .trim()
  .regex(/^[A-Za-z0-9_.-]{2,40}$/, 'Solo letras, números, guion, guion bajo y punto (2 a 40)')

export const name = (max = 120) =>
  z.string().trim().min(2, 'Mínimo 2 caracteres').max(max, `Máximo ${max} caracteres`)

/** Número opcional escrito en un campo de texto: vacío equivale a «sin dato». */
export function optionalNumber(min: number, max: number, { exclusiveMin = false } = {}) {
  return z
    .string()
    .trim()
    .refine((v) => v === '' || Number.isFinite(Number(v.replace(',', '.'))), 'Ingrese un número')
    .refine((v) => {
      if (v === '') return true
      const n = Number(v.replace(',', '.'))
      return (exclusiveMin ? n > min : n >= min) && n <= max
    }, `Debe estar entre ${min} y ${max}${exclusiveMin ? ' (mayor que ' + min + ')' : ''}`)
}

/** Fecha de calendario (AAAA-MM-DD) opcional que no puede estar en el futuro. */
export const pastOrToday = z.string().refine((v) => v === '' || v <= todayIso(), 'No puede ser una fecha futura')

/** Convierte un número opcional del formulario al valor que espera la API. */
export const numberOrNull = (v: string) => (v.trim() === '' ? null : v.trim().replace(',', '.'))

/**
 * Caracteres que admite cada tipo de campo al escribir (`<Input allow={ALLOW.digits} />`). Cada expresión
 * describe UN carácter y no lleva la bandera `g`.
 */
export const ALLOW = {
  /** Celular, CI y cantidades enteras. */
  digits: /\d/,
  /** Cantidades con decimales (coma o punto). */
  decimal: /[\d.,]/,
  /** Números que pueden ser negativos: latitud, longitud, temperatura. */
  signedDecimal: /[-\d.,]/,
  /** Códigos de dispositivos, sensores y repuestos (mismo conjunto que CODE_PATTERN del backend). */
  code: /[A-Za-z0-9_.-]/,
  /** Nombres y apellidos de personas (mismo conjunto que NAME_PATTERN del backend). */
  personName: /[A-Za-zÁÉÍÓÚÜÑáéíóúüñ' .-]/,
  /** Complemento del CI (p. ej. 1A). */
  alphanumeric: /[0-9A-Za-z]/,
} as const

/**
 * Cantidad de inventario (NUMERIC 12,3 en el backend): hasta 9 cifras y 3 decimales, con coma o punto.
 * Se envía a la API con `toApiNumber`.
 */
export const quantity = z
  .string()
  .trim()
  .regex(/^\d{1,9}([.,]\d{1,3})?$/, 'Número de hasta 9 cifras y 3 decimales (ej.: 2,5)')

/** Monto en Bs (NUMERIC 12,4): hasta 8 cifras y 4 decimales; vacío permitido. */
export const money = z
  .string()
  .trim()
  .regex(/^(\d{1,8}([.,]\d{1,4})?)?$/, 'Monto en Bs de hasta 8 cifras y 4 decimales (ej.: 12,50)')

/** Número escrito con coma decimal → formato de la API. */
export const toApiNumber = (v: string) => v.trim().replace(',', '.')
