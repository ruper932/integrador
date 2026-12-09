# Guía visual del frontend

Estilo vigente: **pastel sobrio, verde y crema** (desde 2026-11-18; última revisión 2026-11-29).

- **Fuente de verdad de los valores:** `frontend/src/index.css` (`:root` para el tema claro y `.dark` para el
  oscuro). Si un valor de este documento difiere del CSS, manda el CSS y este documento se corrige.
- **Nunca** escribir colores hex en los componentes: se usan los tokens (`bg-primary`, `text-muted-foreground`,
  `var(--chart-1)`…).
- El tema oscuro se activa con la clase `.dark` en `<html>` (`useTheme`); todo token tiene su versión oscura.
- Sin recursos remotos (el sistema funciona sin Internet): fuentes del sistema y la mono local de `@fontsource`.

## 1. Principios

1. **El color solo comunica** un estado, una acción o una comparación. Lo demás es neutro.
2. **Lo normal se ve tranquilo:** «válida», «activo», «operativo» o «finalizado» van como texto verde con
   ícono, sin fondo. Las advertencias y los errores conservan su etiqueta de color.
3. **Una acción principal por zona.** Las demás acciones usan `outline`, `secondary` o `ghost`.
4. **Superficies planas:** tarjetas con borde y sin sombra, y sin degradés en ningún elemento.
5. **Lectura cómoda:** contraste verificado, letra mínima de 13 px y sin texto atenuado con opacidad.
6. **Estado nunca solo por color:** siempre con ícono y texto.

## 2. Paleta (tema claro)

| Rol | Token | Valor | Uso |
|---|---|---|---|
| Fondo de página | `--background` | `#FBF7F1` (crema) | Lienzo |
| Tarjetas, ventanas y menús | `--card`, `--popover` | `#FFFFFF` | Superficies |
| Texto y títulos | `--foreground` | `#2B4D3B` (verde bosque) | Todo el texto principal |
| Texto secundario | `--muted-foreground` | `#55675C` | Metadatos, ayudas |
| Superficie de acento | `--primary`, `--sidebar-primary` | `#B9D2C2` (salvia clara) | Superficies y etiquetas de acento |
| Superficie secundaria | `--secondary` | `#E7D7C7` (arena) | Botón `secondary` |
| Fondo suave | `--muted` | `#F4EEE6` | Encabezado de tablas, etiquetas neutras |
| Hover / ítem activo | `--accent` | `#E3EDE6` | Íconos de indicadores, menú |
| Bordes | `--border` | `#E9DFD3` | Líneas finas |
| Borde de campos | `--input` | `#869489` | Campos y botones `outline` (≥ 3:1) |
| Foco | `--ring` | `#5A8768` | Contorno de 3 px en `:focus-visible` |
| Marca del menú activo | `--highlight` | `#2B4D3B` | Ítem activo y pasos completados |
| **Énfasis** (acción principal) | `--emphasis` / `--emphasis-foreground` | `#2B4D3B` / `#FBF7F1` | 8,8:1 |
| **Atención** («le toca a usted») | `--attention`, `--attention-ink`, `--attention-soft` | `#A3561C`, `#8A4512`, `#F8E6D2` | «Su turno», avisos sin leer |
| Destructivo | `--destructive` | `#B03E3E` | Acciones que eliminan o desactivan |

**Estados** (reservados, no se usan como colores de series): éxito `--success` / `--success-soft`
(menta), advertencia `--warning` / `--warning-soft` (durazno), peligro `--danger` / `--danger-soft`
(rosa). La arcilla de atención **no** reemplaza a los estados de error o advertencia.

**Tema oscuro:** fondo verde muy oscuro `#131A16`, tarjetas `#1B241F`, texto crema `#F2ECE3`; el énfasis
pasa a salvia clara con texto verde. Contraste: texto ≥ 5,2:1 en claro y ≥ 7,5:1 en oscuro.

## 3. Gráficos (Recharts)

| Token | Claro | Uso |
|---|---|---|
| `--chart-1` | `#428C5C` (verde) | **Toda serie única**; el título dice qué variable es |
| `--chart-2` / `--chart-pos` | `#6A8ED4` (azul) | Comparación: real (línea continua) · correlación positiva |
| `--chart-3` / `--chart-neg` | `#B87A43` (arcilla) | Comparación: estimado (línea discontinua) · correlación negativa |
| `--chart-4`, `--chart-5` | `#8776BB`, `#C16D7B` | Solo en gráficos con varias categorías |
| `--grid` | `#EEE6DB` | Cuadrícula |

- Colores por categoría en orden fijo: `PALETTE` y `STATE` en `frontend/src/features/analysis/chartColors.ts`.
- Sin animación, ejes de 12 px, ejes de conteos sin decimales, información al pasar el cursor y opción
  «Ver tabla».
- Validados en ambos temas: contraste ≥ 3:1 y separación para daltonismo.

## 4. Tipografía

- **Sans del sistema** para toda la interfaz (`--font-sans` = `--font-heading`). **Mono** (IBM Plex Mono
  local) solo para códigos, claves y versiones.
- Base de 17 px (`html { font-size: 106.25% }`); `text-xs` = 13 px (mínimo para texto pequeño).
- Títulos `font-semibold`, sin tracking negativo y sin mayúsculas sostenidas. Título de página de 24–28 px.
- Descripciones de hasta ~70 caracteres por línea.

## 5. Forma y espaciado

- Radios: 6 px en controles (botones, campos, etiquetas) y 12 px en tarjetas y ventanas.
- Botones y campos de 36 px de alto, a la misma altura en una fila.
- Sombra solo en lo que flota (menús, ventanas, avisos emergentes) y en la opción elegida de un selector
  segmentado.
- Tablas: encabezado suave (`--muted`), líneas finas y sin filas alternas.
- Los controles de una tarjeta pasan a otra línea en teléfonos; nada se desborda de la tarjeta.

## 6. Componentes y patrones

| Necesidad | Usar | Dónde |
|---|---|---|
| Primitivas | shadcn/ui: `Button`, `Card`, `Dialog`, `Table`, `Badge`, `Select`, `Input`… | `frontend/src/components/ui/` |
| Encabezado de página | `PageHeader` (la etiqueta de sección es la categoría del menú) | `components/common.tsx` |
| Avisos y errores | `Notice` (con ícono) y `ErrorAlert` | `components/common.tsx` |
| Alta, edición, configuración y movimientos | `FormDialog` + `FormActions` (pie «Cancelar» + acción) | `components/FormDialog.tsx` |
| Confirmar una acción | `ConfirmDialog` (nunca `confirm()` del navegador) | `components/ConfirmDialog.tsx` |
| Filtros y exportación de un módulo | `FilterToolbar` (plegable; en celular empieza plegado) | `features/reports/FilterToolbar.tsx` |
| Conexión de una estación | `connectionBadge` (usa `connection` del servidor) | `features/devices/api.ts` |
| Procesos (incidencias, reubicaciones) | Recuadro «Siguiente paso»: a quién le toca y los botones ahí mismo | `lib/flow.ts` |

- La vista queda para consultar; agregar y editar se hace en una ventana.
- Una ventana con una operación en curso (p. ej. la instalación por USB) no se puede cerrar.
- Los avisos breves de éxito se muestran en la página, no en una ventana.
- Las acciones poco frecuentes de una fila van en «Más acciones».
- Formularios con React Hook Form + Zod y las mismas reglas que el backend.

## 7. Accesibilidad

- Texto ≥ 4,5:1, bordes de campos y foco ≥ 3:1, y barras de datos ≥ 3:1, en ambos temas.
- Foco visible de 3 px (`--ring`), enlace «Saltar al contenido» y `prefers-reduced-motion` respetado.
- Los íconos que transmiten estado van acompañados de texto.

## 8. Descartado (no reintroducir)

- Estilo editorial «Visual»: serif de póster, monoespaciada en toda la interfaz, amarillo resaltador y
  barras decorativas (2026-10-20).
- Paletas anteriores: plantilla ATINA, crema/espresso/ámbar, pastel con azul/lavanda e Inter Variable.
- Tonos `tone-*` en los indicadores, un color por variable en los gráficos, filas alternas y encabezados de
  tarjeta con fondo (2026-11-29).
- Degradés, sombras en tarjetas y texto atenuado con opacidad.

El historial de cada cambio visual está en [tareas.md](tareas.md); la guía editorial original sigue en el
historial de git de este archivo.
