"""Genera `pert_cpm_sprints.drawio`: un diagrama PERT-CPM por sprint del Sprint Backlog del informe final
(Tablas 12 a 16), con las horas estimadas de cada tarea como duración.

Cada nodo muestra arriba ES | EF, al centro la actividad y abajo LS | LF; el número rojo es la duración en horas.
La ida toma el mayor EF de las predecesoras y la vuelta el menor LS de las sucesoras; la ruta crítica
(holgura cero) va en azul.  Uso: python generar_pert_cpm.py
"""

from html import escape
from math import hypot, sqrt
from pathlib import Path

UNIT = "horas"
# (letra, tarea, historia, horas, predecesoras). Tareas y horas: Sprint Backlog del informe; las predecesoras
# siguen el orden lógico del trabajo.
SPRINTS = [
    ("Sprint 1: Base del sistema y acceso", [
        ("A", "Configurar el repositorio, FastAPI, PostgreSQL y Alembic", "HU-01", 8, []),
        ("B", "Modelar usuarios, roles, permisos y sesiones", "HU-01", 6, ["A"]),
        ("C", "Implementar el inicio y cierre de sesión con cookie HttpOnly y bloqueo por intentos", "HU-01", 10, ["B"]),
        ("D", "Implementar el control de acceso por roles en la API", "HU-02", 6, ["C"]),
        ("E", "Desarrollar la gestión de usuarios con perfil y formación académica", "HU-02", 12, ["D"]),
        ("F", "Desarrollar la recuperación de cuenta y el restablecimiento de contraseña", "HU-03", 8, ["C"]),
        ("G", "Registrar y consultar la auditoría", "HU-04", 5, ["B"]),
        ("H", "Construir las pantallas de acceso, usuarios y recuperaciones en React", "HU-01 a HU-04", 14, ["E", "F"]),
        ("I", "Escribir las pruebas automatizadas de autenticación y permisos", "HU-01 a HU-03", 6, ["D", "F"]),
    ]),
    ("Sprint 2: Infraestructura, estación IoT y monitoreo", [
        ("A", "Modelar ubicaciones, atrapanieblas, tanques e invernaderos", "HU-05", 6, []),
        ("B", "Registrar dispositivos ESP32 con credencial y sensores con tipo y rango", "HU-05", 8, ["A"]),
        ("C", "Desarrollar la recepción de lotes con validación y control de duplicados", "HU-06", 12, ["B"]),
        ("D", "Programar el firmware: lectura de sensores, cola local y reenvío", "HU-06", 16, ["B"]),
        ("E", "Calcular el volumen captado y el nivel del tanque", "HU-07", 6, ["C"]),
        ("F", "Construir el dashboard con indicadores, series y estado de las estaciones", "HU-08", 14, ["E"]),
        ("G", "Construir el histórico de lecturas con filtros", "HU-09", 6, ["C"]),
        ("H", "Escribir las pruebas de recepción y validación de mediciones", "HU-06", 6, ["C", "D"]),
    ]),
    ("Sprint 3: Inventario, mantenimiento y procesos", [
        ("A", "Desarrollar categorías, repuestos, compatibilidad y movimientos de inventario", "HU-10", 12, []),
        ("B", "Desarrollar las alertas de stock y los periodos de inventario", "HU-10, HU-11", 10, ["A"]),
        ("C", "Registrar mantenimientos con salida de inventario", "HU-12", 8, ["A"]),
        ("D", "Desarrollar el proceso de reportes de incidencia", "HU-13, HU-14", 12, ["C"]),
        ("E", "Implementar notificaciones y alertas por prioridad", "HU-13", 6, ["B", "D"]),
        ("F", "Desarrollar las solicitudes de reubicación de atrapanieblas", "HU-15", 10, []),
        ("G", "Generar reportes CSV, Excel y PDF y el análisis estadístico", "HU-16", 14, ["B", "D", "F"]),
        ("H", "Configurar el despliegue local con Docker Compose, Nginx y respaldos", "T-02", 8, ["G"]),
        ("I", "Escribir las pruebas de inventario, mantenimiento e incidencias", "HU-10 a HU-14", 6, ["B", "D"]),
    ]),
    ("Sprint 4: Estación física, firmware y estimación provisional", [
        ("A", "Montar la estación con ESP32 y sensores, y cargar el firmware", "HU-17", 10, []),
        ("B", "Configurar la estación y su conexión a la red local", "HU-17", 4, ["A"]),
        ("C", "Desarrollar la carga de firmware y la actualización remota", "HU-17", 10, ["B"]),
        ("D", "Implementar el intervalo de muestreo y el monitoreo en vivo", "HU-17, HU-18", 10, ["B"]),
        ("E", "Implementar las incidencias automáticas", "HU-19", 6, ["D"]),
        ("F", "Entrenar el modelo con datos simulados y validación temporal", "HU-20", 12, []),
        ("G", "Desarrollar el módulo provisional de estimación del volumen", "HU-20", 8, ["F"]),
        ("H", "Revisar la seguridad y las validaciones; pruebas unitarias de funciones críticas", "T-03", 10, ["C", "E", "G"]),
    ]),
    ("Sprint 5: Datos reales, modelo de producción y validación", [
        ("A", "Recolectar mediciones reales en el sitio", "HU-21", 10, []),
        ("B", "Preparar el conjunto de datos históricos", "HU-21", 8, ["A"]),
        ("C", "Entrenar y evaluar el modelo de producción con validación temporal", "HU-21", 12, ["B"]),
        ("D", "Registrar las predicciones y comparar el volumen real con el estimado", "HU-22", 10, ["C"]),
        ("E", "Ejecutar las pruebas de caja negra y de campo", "T-04, T-05", 10, ["D", "F"]),
        ("F", "Desplegar en el servidor institucional y probar la restauración de respaldos", "T-02", 6, []),
        ("G", "Documentar los resultados y las limitaciones", "—", 6, ["E"]),
    ]),
]

# Fila fija de algunas actividades (sprint -> {letra: fila}) para que las flechas no se crucen.
ROWS = {3: {"F": -1}}

BLUE, BLACK, RED = "#1F5FBF", "#000000", "#E02020"
S = 78  # diámetro del nodo
R = S / 2
COL, ROW = 165, 125  # separación entre columnas y filas
PANEL_X, PANEL_Y = 30, 150


def cpm(acts):
    """Ida y vuelta: devuelve {letra: (ES, EF, LS, LF, holgura)} y la duración total."""
    dur = {a[0]: a[3] for a in acts}
    preds = {a[0]: a[4] for a in acts}
    succ = {k: [a for a in dur if k in preds[a]] for k in dur}
    order, seen = [], set()

    def visit(k):
        if k not in seen:
            seen.add(k)
            for p in preds[k]:
                visit(p)
            order.append(k)

    for k in dur:
        visit(k)
    es, ef = {}, {}
    for k in order:  # ida: en las uniones se toma el mayor
        es[k] = max((ef[p] for p in preds[k]), default=0)
        ef[k] = es[k] + dur[k]
    total = max(ef.values())
    ls, lf = {}, {}
    for k in reversed(order):  # vuelta: en las bifurcaciones se toma el menor
        lf[k] = min((ls[s] for s in succ[k]), default=total)
        ls[k] = lf[k] - dur[k]
    return {k: (es[k], ef[k], ls[k], lf[k], ls[k] - es[k]) for k in dur}, total, preds, succ, order


def critical_paths(times, preds, succ, total):
    crit = {k for k, t in times.items() if t[4] == 0}
    starts = [k for k in crit if not preds[k]]
    paths = []

    def walk(k, path):
        nxt = [s for s in succ[k] if s in crit and times[s][0] == times[k][1]]
        if not nxt and times[k][1] == total:
            paths.append(path)
        for s in nxt:
            walk(s, [*path, s])

    for k in sorted(starts):
        walk(k, [k])
    return paths


class Page:
    def __init__(self):
        self.cells, self.n = [], 1

    def id(self):
        self.n += 1
        return f"c{self.n}"

    def vertex(self, value, style, x, y, w, h, parent="1"):
        cid = self.id()
        self.cells.append(
            f'<mxCell id="{cid}" value="{escape(value)}" style="{style}" vertex="1" parent="{parent}">'
            f'<mxGeometry x="{x:.1f}" y="{y:.1f}" width="{w:.1f}" height="{h:.1f}" as="geometry"/></mxCell>'
        )
        return cid

    def line(self, x1, y1, x2, y2, parent):
        self.cells.append(
            f'<mxCell id="{self.id()}" style="endArrow=none;html=1;strokeColor=#333333;" edge="1" parent="{parent}">'
            f'<mxGeometry relative="1" as="geometry"><mxPoint x="{x1:.1f}" y="{y1:.1f}" as="sourcePoint"/>'
            f'<mxPoint x="{x2:.1f}" y="{y2:.1f}" as="targetPoint"/></mxGeometry></mxCell>'
        )

    def arrow(self, src, dst, critical, points=()):
        color, width = (BLUE, 2.5) if critical else (BLACK, 1.5)
        pts = "".join(f'<mxPoint x="{x:.1f}" y="{y:.1f}"/>' for x, y in points)
        pts = f'<Array as="points">{pts}</Array>' if pts else ""
        self.cells.append(
            f'<mxCell id="{self.id()}" style="endArrow=block;endFill=1;html=1;strokeColor={color};'
            f'strokeWidth={width};" edge="1" parent="1" source="{src}" target="{dst}">'
            f'<mxGeometry relative="1" as="geometry">{pts}</mxGeometry></mxCell>'
        )

    def node(self, x, y, name, top, bottom, fill, stroke, duration=None):
        """Círculo dividido: ES | EF arriba, nombre al centro, LS | LF abajo. Devuelve el id del círculo."""
        group = self.vertex("", "group;", x, y - 22, S, S + 22)
        if duration is not None:
            self.vertex(str(duration), f"text;html=1;align=center;fontSize=14;fontColor={RED};", 0, 0, S, 20, group)
        oy = 22
        circle = self.vertex(
            "", f"ellipse;whiteSpace=wrap;html=1;fillColor={fill};strokeColor={stroke};strokeWidth=1.5;",
            0, oy, S, S, group,
        )
        third = S / 3
        half = sqrt(R**2 - (R - third) ** 2)
        for yy in (oy + third, oy + 2 * third):
            self.line(R - half, yy, R + half, yy, group)
        self.line(R, oy, R, oy + third, group)
        self.line(R, oy + 2 * third, R, oy + S, group)
        txt = "text;html=1;align=center;verticalAlign=middle;fontSize=12;"
        self.vertex(str(top[0]), txt, R - half + 4, oy + 3, half - 4, third - 3, group)
        self.vertex(str(top[1]), txt, R, oy + 3, half - 4, third - 3, group)
        self.vertex(name, txt + "fontStyle=1;fontSize=13;", 0, oy + third, S, third, group)
        self.vertex(str(bottom[0]), txt, R - half + 4, oy + 2 * third, half - 4, third - 3, group)
        self.vertex(str(bottom[1]), txt, R, oy + 2 * third, half - 4, third - 3, group)
        return circle


def seg_hits(a, b, c, margin=R + 14):
    """¿El segmento a-b pasa a menos de `margin` del centro c?"""
    (ax, ay), (bx, by), (cx, cy) = a, b, c
    dx, dy = bx - ax, by - ay
    t = max(0.0, min(1.0, ((cx - ax) * dx + (cy - ay) * dy) / (dx * dx + dy * dy)))
    return hypot(ax + t * dx - cx, ay + t * dy - cy) < margin


def detour(a, b, others):
    """Recta si no toca otro nodo; si no, horizontal y diagonal, o por el carril entre dos filas."""
    candidates = [[], [(b[0] - COL, a[1])], [(a[0] + COL, b[1])]]
    for lane in sorted({a[1] + ROW / 2, a[1] - ROW / 2, b[1] + ROW / 2, b[1] - ROW / 2}, key=lambda y: abs(y - a[1])):
        candidates.append([(a[0] + COL / 2, lane), (b[0] - COL / 2, lane)])
    for pts in candidates:
        path = [a, *pts, b]
        if not any(seg_hits(p, q, c) for p, q in zip(path, path[1:]) for c in others):
            return pts
    return []


def layout(order, preds, times, fixed):
    """Columna = profundidad en la red; la ruta crítica va en la fila central y el resto arriba o abajo."""
    level = {}
    for k in order:
        level[k] = 1 + max((level[p] for p in preds[k]), default=0)
    row = dict(fixed)
    used = {(level[k], r) for k, r in fixed.items()}
    for k in sorted((k for k in order if k not in fixed), key=lambda k: (level[k], times[k][4] != 0, k)):
        wanted = [0] if times[k][4] == 0 else []
        wanted += [row[p] for p in preds[k] if p in row and row[p] != 0]
        wanted += [1, -1, 2, -2, 3, -3]
        row[k] = next(r for r in wanted if (level[k], r) not in used)
        used.add((level[k], row[k]))
    return level, row


def page_xml(index, title, acts, with_table=True):
    times, total, preds, succ, order = cpm(acts)
    paths = critical_paths(times, preds, succ, total)
    level, row = layout(order, preds, times, ROWS.get(index, {}))
    last = max(level.values()) + 1
    rows = sorted(set(row.values()))
    top_row = min(rows)
    n_rows = max(rows) - top_row + 1

    p = Page()
    width = PANEL_X * 2 + 80 + last * COL + S
    panel_h = 60 + n_rows * ROW
    table_rows = len(acts) + 1 if with_table else 0
    height = PANEL_Y + panel_h + 125 + table_rows * 30 + (40 if with_table else 0)
    p.vertex("", "rounded=0;whiteSpace=wrap;html=1;fillColor=#A6F2C4;strokeColor=none;", 0, 0, width, height)
    p.vertex("PERT - CPM", f"text;html=1;align=center;fontSize=40;fontStyle=1;fontColor={BLUE};", 0, 22, width, 52)
    p.vertex(title, "text;html=1;align=center;fontSize=19;fontColor=#222222;", 0, 82, width, 30)
    p.vertex("", "rounded=0;whiteSpace=wrap;html=1;fillColor=#DDDDDD;strokeColor=none;",
             PANEL_X, PANEL_Y, width - 2 * PANEL_X, panel_h)

    def pos(col, r):
        return PANEL_X + 40 + col * COL, PANEL_Y + 40 + (r - top_row) * ROW + 20

    center = {k: (pos(level[k], row[k])[0] + R, pos(level[k], row[k])[1] + R) for k in order}
    center["inicio"] = (pos(0, 0)[0] + R, pos(0, 0)[1] + R)
    center["fin"] = (pos(last, 0)[0] + R, pos(last, 0)[1] + R)

    def link(u, v, critical):
        others = [c for k, c in center.items() if k not in (u, v)]
        p.arrow(ids[u], ids[v], critical, detour(center[u], center[v], others))

    ids = {}
    ids["inicio"] = p.node(*pos(0, 0), "Inicio", (0, 0), (0, 0), "#C9E7B4", "#3E7B27")
    for letter in order:
        es, ef, ls, lf, _ = times[letter]
        ids[letter] = p.node(*pos(level[letter], row[letter]), letter, (es, ef), (ls, lf),
                             "#C5D9F1", "#2F4F7F", duration=dict((a[0], a[3]) for a in acts)[letter])
    ids["fin"] = p.node(*pos(last, 0), "Fin", (total, total), (total, total), "#F2B8B8", "#9C2B2B")

    for k in order:
        crit = times[k][4] == 0
        if not preds[k]:
            link("inicio", k, crit and times[k][0] == 0)
        for s in succ[k]:
            link(k, s, crit and times[s][4] == 0 and times[s][0] == times[k][1])
        if not succ[k]:
            link(k, "fin", crit and times[k][1] == total)

    y = PANEL_Y + panel_h + 22
    big = "text;html=1;align=left;fontSize=22;fontStyle=1;"
    p.vertex(f'Duración del sprint = <font color="{BLUE}">{total} {UNIT}</font>', big, 50, y, width - 100, 32)
    route = " / ".join(" - ".join(path) for path in paths)
    p.vertex(f'Ruta Crítica: <font color="{BLUE}">{route}</font>', big, 50, y + 38, width - 100, 32)

    if not with_table:
        table_rows = 0
    head = ["Act.", "Tarea", "Historia", "Predecesoras", "Duración (h)", "ES", "EF", "LS", "LF", "Holgura"]
    th = "".join(f'<th style="border:1px solid #555;padding:3px 6px;background:#C5D9F1;">{h}</th>' for h in head)
    body = ""
    for letter, task, module, dur, pre in acts:
        es, ef, ls, lf, slack = times[letter]
        style = f"color:{BLUE};font-weight:bold;" if slack == 0 else ""
        cells = [letter, task, module, ", ".join(pre) or "—", dur, es, ef, ls, lf, slack]
        body += "<tr>" + "".join(
            f'<td style="border:1px solid #555;padding:3px 6px;{style}{"" if i in (1, 2) else "text-align:center;"}">'
            f"{escape(str(c))}</td>" for i, c in enumerate(cells)
        ) + "</tr>"
    table = (f'<table style="border-collapse:collapse;background:#FFFFFF;font-size:12px;width:100%;">'
             f"<tr>{th}</tr>{body}</table>")
    if with_table:
        p.vertex(table, "text;html=1;whiteSpace=wrap;align=left;verticalAlign=top;overflow=fill;",
                 50, y + 86, width - 100, table_rows * 30)

    cells = "".join(p.cells)
    return (f'<diagram id="pertcpm{index}" name="Sprint {index}"><mxGraphModel dx="{width}" dy="{height}" '
            f'grid="0" gridSize="10" guides="1" tooltips="1" connect="1" arrows="1" fold="1" page="1" '
            f'pageScale="1" pageWidth="{width:.0f}" pageHeight="{height:.0f}" math="0" shadow="0"><root>'
            f'<mxCell id="0"/><mxCell id="1" parent="0"/>{cells}</root></mxGraphModel></diagram>'), total, route


def main():
    pages, summary = [], []
    for i, (title, acts) in enumerate(SPRINTS, start=1):
        xml, total, route = page_xml(i, title, acts)
        pages.append(xml)
        summary.append((total, route))
    # Comprobación del cálculo hecho a mano (ida y vuelta).
    assert summary == [
        (56, "A - B - C - D - E - H"),
        (46, "A - B - C - E - F"),
        (54, "A - C - D - G - H"),
        (40, "A - B - D - E - H"),
        (56, "A - B - C - D - E - G"),
    ], summary
    out = Path(__file__).with_name("pert_cpm_sprints.drawio")
    out.write_text(f'<mxfile host="generar_pert_cpm.py">{"".join(pages)}</mxfile>', encoding="utf-8")
    # Versión del informe: la tabla de tiempos va aparte, como tabla de Word (Anexo 2).
    report = [page_xml(i, title, acts, with_table=False)[0] for i, (title, acts) in enumerate(SPRINTS, start=1)]
    Path(__file__).with_name("pert_cpm_informe.drawio").write_text(
        f'<mxfile host="generar_pert_cpm.py">{"".join(report)}</mxfile>', encoding="utf-8")
    for (title, _), (total, route) in zip(SPRINTS, summary):
        print(f"{title}: {total} {UNIT}, ruta crítica {route}")


if __name__ == "__main__":
    main()
