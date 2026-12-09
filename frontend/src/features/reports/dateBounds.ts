import { useQuery } from "@tanstack/react-query";
import { createContext, useContext } from "react";

import type { FilterValues } from "@/features/reports/ReportFilterField";
import { api } from "@/lib/api";
import { formatDateTime } from "@/lib/format";

/** Fuentes con fecha propia (deben coincidir con `DateSource` del backend). */
export type DateSource =
  | "lecturas"
  | "incidencias"
  | "mantenimientos"
  | "movimientos"
  | "auditoria"
  | "predicciones";

/** De qué registros sale el periodo de cada reporte. */
const KIND_SOURCES: Record<string, DateSource[]> = {
  analisis: ["lecturas", "mantenimientos", "incidencias"],
  mediciones: ["lecturas"],
  volumen: ["lecturas"],
  variable: ["lecturas"],
  predicciones: ["predicciones"],
  incidencias: ["incidencias"],
  mantenimientos: ["mantenimientos"],
  inventario_movimientos: ["movimientos"],
  inventario_kardex: ["movimientos"],
  inventario_consumo: ["movimientos"],
  auditoria: ["auditoria"],
};

export function sourcesFor(kinds: string[]): DateSource[] {
  return [...new Set(kinds.flatMap((k) => KIND_SOURCES[k] ?? []))];
}

/** Primer y último registro visibles para el usuario (null: no hay registros). */
export interface DateBounds {
  first: Date | null;
  last: Date | null;
}

export function useDateBounds(sources: DateSource[]): DateBounds | undefined {
  const query = useQuery({
    queryKey: ["reports", "date-bounds", sources],
    queryFn: async () => {
      const { data } = await api.get<{
        first: string | null;
        last: string | null;
      }>("/reports/date-bounds", {
        params: { sources },
        paramsSerializer: { indexes: null }, // sources=a&sources=b, como lo espera FastAPI
      });
      return data;
    },
    enabled: sources.length > 0,
    staleTime: 60_000,
  });
  if (!query.data) return undefined;
  return {
    first: query.data.first ? new Date(query.data.first) : null,
    last: query.data.last ? new Date(query.data.last) : null,
  };
}

/** Rango con registros del módulo en pantalla; sin proveedor, los filtros de fecha no tienen límites. */
export const DateBoundsContext = createContext<DateBounds | undefined>(
  undefined,
);
export const useDateBoundsContext = () => useContext(DateBoundsContext);

// --- Validación ---------------------------------------------------------------------------------

const MINUTE = 60_000;
/** Los campos `datetime-local` trabajan por minuto: el primer registro se redondea hacia abajo y el último hacia arriba. */
export const floorMinute = (d: Date) =>
  new Date(Math.floor(d.getTime() / MINUTE) * MINUTE);
export const ceilMinute = (d: Date) =>
  new Date(Math.ceil(d.getTime() / MINUTE) * MINUTE);

/** Valor para un `<input type="datetime-local">` en la hora del navegador. */
export function toInput(date: Date): string {
  const local = new Date(date.getTime() - date.getTimezoneOffset() * MINUTE);
  return local.toISOString().slice(0, 16);
}

const parse = (value: string | undefined) => {
  if (!value) return null;
  const d = new Date(value);
  return Number.isNaN(d.getTime()) ? null : d;
};

export interface RangeErrors {
  from?: string;
  to?: string;
}

/**
 * Errores del periodo: fechas no válidas, futuras, fuera del rango con registros o «Hasta» no posterior a «Desde».
 * Sin `bounds` (todavía cargando o sin registros) solo se validan el orden y el futuro.
 */
export function rangeErrors(
  values: FilterValues,
  bounds?: DateBounds,
  now = new Date(),
): RangeErrors {
  const errors: RangeErrors = {};
  const from = parse(values.date_from);
  const to = parse(values.date_to);
  const first = bounds?.first ? floorMinute(bounds.first) : null;
  const last = bounds?.last ? ceilMinute(bounds.last) : null;
  const latest = ceilMinute(now);

  if (values.date_from && !from) errors.from = "Fecha no válida";
  else if (from && from > latest) errors.from = "No puede ser una fecha futura";
  else if (from && first && from < first)
    errors.from = `No hay registros antes del ${formatDateTime(first.toISOString())}`;
  else if (from && last && from >= last)
    errors.from = `El último registro es del ${formatDateTime(bounds!.last!.toISOString())}`;

  if (values.date_to && !to) errors.to = "Fecha no válida";
  else if (to && to > latest) errors.to = "No puede ser una fecha futura";
  else if (to && first && to <= first)
    errors.to = `El primer registro es del ${formatDateTime(bounds!.first!.toISOString())}`;
  else if (to && last && to > last)
    errors.to = `No hay registros después del ${formatDateTime(bounds!.last!.toISOString())}`;
  else if (from && to && from >= to) errors.to = "Debe ser posterior a «Desde»";
  return errors;
}

export const hasRangeErrors = (errors: RangeErrors) =>
  Boolean(errors.from || errors.to);

/** Ajusta un periodo frecuente al rango con registros; null si no queda nada dentro. */
export function clampRange(
  from: Date,
  to: Date,
  bounds?: DateBounds,
): [Date, Date] | null {
  if (!bounds) return [from, to];
  if (!bounds.first || !bounds.last) return null;
  const a = new Date(
    Math.max(from.getTime(), floorMinute(bounds.first).getTime()),
  );
  const b = new Date(Math.min(to.getTime(), ceilMinute(bounds.last).getTime()));
  return a < b ? [a, b] : null;
}

/**
 * Fechas del periodo en ISO para la API. Un rango invertido no se envía: el campo ya muestra el error y la
 * consulta sigue con el periodo predeterminado en lugar de fallar.
 */
export function rangeParams(values: FilterValues): Record<string, string> {
  const from = parse(values.date_from);
  const to = parse(values.date_to);
  if (from && to && from >= to) return {};
  const params: Record<string, string> = {};
  if (from) params.date_from = from.toISOString();
  if (to) params.date_to = to.toISOString();
  return params;
}
