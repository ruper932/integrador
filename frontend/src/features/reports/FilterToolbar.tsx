import { useMutation, useQuery } from "@tanstack/react-query";
import { ChevronDown, Download, Eraser, SlidersHorizontal } from "lucide-react";
import { useRef, useState, type ReactNode } from "react";

import { ErrorAlert, Field, NativeSelect, Notice } from "@/components/common";
import { Button } from "@/components/ui/button";
import { Card, CardContent } from "@/components/ui/card";
import { useHasPermission } from "@/features/auth/useAuth";
import { ReportCharts } from "@/features/reports/ReportCharts";
import {
  DateBoundsContext,
  hasRangeErrors,
  rangeErrors,
  sourcesFor,
  useDateBounds,
  useDateBoundsContext,
} from "@/features/reports/dateBounds";
import {
  ReportFilterField,
  type FilterValues,
} from "@/features/reports/ReportFilterField";
import {
  buildParams,
  FILTER_LABELS,
  FORMATS,
  isApplied,
  type Format,
} from "@/features/reports/params";
import { api, downloadFile } from "@/lib/api";
import type { ReportDefinition, ReportFilterOptions } from "@/types/api";

// Filtros de personas: sus opciones solo las entrega el backend a quien puede generar reportes.
const PEOPLE_FILTERS = ["responsible_id", "reporter_id", "actor_id", "action"];

/** Reportes del módulo que el rol puede generar (vacío si no tiene `reportes.generar`). */
export function useModuleReports(kinds: string[]): ReportDefinition[] {
  const can = useHasPermission();
  const catalog = useQuery({
    queryKey: ["reports", "catalog"],
    queryFn: async () =>
      (await api.get<ReportDefinition[]>("/reports/catalog")).data,
    staleTime: Infinity,
    enabled: can("reportes.generar"),
  });
  return (catalog.data ?? []).filter((r) => kinds.includes(r.kind));
}

function useFilterOptions(enabled: boolean) {
  return useQuery({
    queryKey: ["reports", "filter-options"],
    queryFn: async () =>
      (await api.get<ReportFilterOptions>("/reports/filter-options")).data,
    enabled,
  });
}

/**
 * Filtros del módulo en la vista principal: el listado se actualiza con ellos y el botón «Exportar»
 * descarga el reporte elegido con esos mismos filtros, en el formato indicado (sin ventana intermedia).
 * `keys` son los filtros que el listado aplica; los propios de un reporte (p. ej. agrupación o periodo
 * de inventario) aparecen junto al botón al elegir ese reporte.
 */
export function FilterToolbar({
  kinds,
  keys,
  values,
  onChange,
  children,
}: {
  kinds: string[];
  keys: string[];
  values: FilterValues;
  onChange: (values: FilterValues) => void;
  children?: ReactNode;
}) {
  const reports = useModuleReports(kinds);
  const options = useFilterOptions(
    reports.length > 0 && keys.some((k) => PEOPLE_FILTERS.includes(k)),
  );
  const visible = keys.filter(
    (k) => !PEOPLE_FILTERS.includes(k) || options.data,
  );
  // Varios cambios en el mismo evento (p. ej. un periodo frecuente fija «Desde» y «Hasta») se acumulan:
  // cada llamada parte de la anterior y no de `values`, que todavía no se actualizó.
  const pending = useRef<FilterValues | null>(null);
  const set = (key: string, value: string) => {
    const next = { ...(pending.current ?? values), [key]: value };
    pending.current = next;
    queueMicrotask(() => {
      pending.current = null;
    });
    onChange(next);
  };
  // Las fechas válidas son las del rango con registros de los reportes del módulo.
  const bounds = useDateBounds(sourcesFor(kinds));
  const applied = visible.filter((k) => isApplied(k, values)).length;
  // En pantallas angostas el panel empieza plegado para que la lista quede a la vista.
  const [open, setOpen] = useState(
    () =>
      typeof window === "undefined" ||
      !window.matchMedia ||
      window.matchMedia("(min-width: 768px)").matches,
  );
  // Un solo reporte elegido para los gráficos y la exportación, así ambos coinciden.
  const [kind, setKind] = useState<string>();
  const report = reports.find((r) => r.kind === kind) ?? reports[0];

  return (
    <DateBoundsContext.Provider value={bounds}>
      <Card className="mb-4" aria-labelledby="filtros-titulo">
        <CardContent className="grid gap-4">
          <div className="flex flex-wrap items-center justify-between gap-2">
            <h2 id="filtros-titulo" className="text-sm font-semibold">
              <button
                type="button"
                aria-expanded={open}
                aria-controls="filtros-cuerpo"
                onClick={() => setOpen(!open)}
                className="hover:text-foreground flex items-center gap-2 rounded-md"
              >
                <SlidersHorizontal className="size-4" aria-hidden /> Filtros
                <span className="text-muted-foreground font-normal">
                  {applied
                    ? `· ${applied} aplicado${applied > 1 ? "s" : ""}`
                    : "· ninguno"}
                </span>
                <ChevronDown
                  className={`size-4 transition-transform ${open ? "rotate-180" : ""}`}
                  aria-hidden
                />
              </button>
            </h2>
            {applied > 0 && (
              <Button
                type="button"
                size="sm"
                variant="ghost"
                onClick={() => onChange({})}
              >
                <Eraser /> Limpiar filtros
              </Button>
            )}
          </div>
          <div id="filtros-cuerpo" hidden={!open} className="grid gap-4">
            <div className="grid gap-3 sm:grid-cols-2 lg:grid-cols-4">
              {children}
              {visible.map((key) => (
                <ReportFilterField
                  key={key}
                  def={{
                    key,
                    label: FILTER_LABELS[key] ?? key,
                    required: false,
                  }}
                  values={values}
                  set={set}
                  options={options.data}
                />
              ))}
            </div>
            {report && (
              <ExportRow
                reports={reports}
                report={report}
                setKind={setKind}
                listKeys={keys}
                values={values}
                set={set}
                options={options.data}
              />
            )}
          </div>
        </CardContent>
      </Card>
      {report && <ReportCharts report={report} values={values} />}
    </DateBoundsContext.Provider>
  );
}

function ExportRow({
  reports,
  report,
  setKind,
  listKeys,
  values,
  set,
  options,
}: {
  reports: ReportDefinition[];
  report: ReportDefinition;
  setKind: (kind: string) => void;
  listKeys: string[];
  values: FilterValues;
  set: (key: string, value: string) => void;
  options?: ReportFilterOptions;
}) {
  const extras = report.filters.filter((f) => !listKeys.includes(f.key));
  return (
    <section aria-label="Exportar reporte" className="grid gap-3 border-t pt-4">
      <div className="grid items-start gap-3 sm:grid-cols-2 lg:grid-cols-4">
        {reports.length > 1 && (
          <Field label="Reporte" htmlFor="x-kind">
            <NativeSelect
              id="x-kind"
              value={report.kind}
              onChange={(e) => setKind(e.target.value)}
            >
              {reports.map((r) => (
                <option key={r.kind} value={r.kind}>
                  {r.label}
                </option>
              ))}
            </NativeSelect>
          </Field>
        )}
        {extras.map((def) => (
          <ReportFilterField
            key={def.key}
            def={def}
            values={values}
            set={set}
            options={options}
          />
        ))}
        <ExportControls report={report} values={values} />
      </div>
      <p className="text-muted-foreground text-xs">
        {/* Qué incluye cada formato ya lo dice «Resumen y gráficos», justo debajo. */}
        {report.description} Usa los filtros de arriba
        {report.filters.some((f) => f.key === "date_range") &&
          "; sin fechas, los últimos 30 días"}
        .
      </p>
    </section>
  );
}

/** Formato y botón de exportación de un reporte con los valores dados (también usado fuera de la barra). */
export function ExportControls({
  report,
  values,
  compact = false,
}: {
  report: ReportDefinition;
  values: FilterValues;
  /** Sin etiqueta visible, para cabeceras con otros selectores en línea. */
  compact?: boolean;
}) {
  const [format, setFormat] = useState<Format>("xlsx");
  const download = useMutation({
    mutationFn: () =>
      downloadFile(
        "/reports/export",
        buildParams(report, values, format),
        `${report.kind}.${format}`,
      ),
  });
  const missing = report.filters.filter((f) => f.required && !values[f.key]);
  // Con fechas fuera del rango con registros, futuras o invertidas no se exporta (el campo explica el motivo).
  const bounds = useDateBoundsContext();
  const usesDates = report.filters.some((f) => f.key === "date_range");
  const badRange = usesDates && hasRangeErrors(rangeErrors(values, bounds));
  const id = `x-format-${report.kind}`;
  const formatSelect = (
    <NativeSelect
      id={id}
      value={format}
      onChange={(e) => setFormat(e.target.value as Format)}
      className="w-36"
    >
      {Object.entries(FORMATS).map(([value, label]) => (
        <option key={value} value={value}>
          {label}
        </option>
      ))}
    </NativeSelect>
  );
  return (
    <>
      <div className="flex items-end gap-2">
        {compact ? (
          <>
            <label className="sr-only" htmlFor={id}>
              Formato
            </label>
            {formatSelect}
          </>
        ) : (
          <Field label="Formato" htmlFor={id}>
            {formatSelect}
          </Field>
        )}
        <Button
          onClick={() => download.mutate()}
          disabled={download.isPending || missing.length > 0 || badRange}
          title={
            missing.length
              ? `Indique: ${missing.map((f) => f.label.toLowerCase()).join(", ")}`
              : undefined
          }
        >
          <Download /> {download.isPending ? "Generando…" : "Exportar"}
        </Button>
      </div>
      {(missing.length > 0 || download.isSuccess || download.error) && (
        <div className="basis-full sm:col-span-full">
          {missing.length > 0 && (
            <Notice tone="info">
              Para este reporte indique:{" "}
              {missing.map((f) => f.label.toLowerCase()).join(", ")}.
            </Notice>
          )}
          {download.isSuccess && (
            <Notice tone="success">
              Reporte descargado; su encabezado indica los filtros aplicados.
            </Notice>
          )}
          <ErrorAlert error={download.error} />
        </div>
      )}
    </>
  );
}
