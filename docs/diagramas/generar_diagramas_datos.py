"""Genera el diagrama de clases de alto nivel, el de bajo nivel y el diagrama físico de la base de datos.

- Diagrama físico: se lee de la base de datos PostgreSQL real (catálogo pg_catalog), con sus tablas, columnas,
  tipos, PK, FK, NN y UQ y una relación por cada clave foránea, en notación de pata de gallo.
- Diagramas de clases: se leen de los modelos SQLAlchemy del backend (los que crean las migraciones de Alembic).
  Siguen UML: clases con nombre, atributos (visibilidad, tipo y multiplicidad) y operaciones; asociaciones con
  multiplicidad en los dos extremos, nombre de rol cuando el de la clase no basta, composición (rombo relleno en
  el todo) cuando la parte se borra con el todo, y paquetes por módulo. Las claves foráneas no se repiten como
  atributos: las representa la asociación.

Las tablas y clases se ubican por módulo en una cuadrícula fija y las líneas las traza el enrutador ortogonal
de draw.io (libavoid, el del servidor MCP de draw.io), que las desvía para que no crucen ninguna caja.

Uso (desde la raíz del repositorio, con la base de datos en marcha):
    backend/.venv/bin/python docs/diagramas/generar_diagramas_datos.py
Salida: docs/diagramas/datos_uml.drawio (tres páginas). Las imágenes y la lámina para plotear las genera
exportar_diagramas.py.
"""

from __future__ import annotations

import html
import inspect
import json
import os
import subprocess
import sys
import tempfile
import typing
from dataclasses import dataclass, field
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "backend"))
sys.path.append(f"/usr/lib/python{sys.version_info.major}.{sys.version_info.minor}/site-packages")


def _env_file() -> dict[str, str]:
    env = {}
    for line in (ROOT / "backend" / ".env").read_text().splitlines():
        if "=" in line and not line.lstrip().startswith("#"):
            k, v = line.split("=", 1)
            env[k.strip()] = v.strip()
    return env


ENV = _env_file()
os.environ.setdefault("DATABASE_URL", ENV["DATABASE_URL"])
os.environ.setdefault("SECRET_KEY", ENV.get("SECRET_KEY") or "solo-para-generar-diagramas-" + "x" * 32)

import app.data.models  # noqa: F401  (registra todos los modelos)
import psycopg
from app.data.database import Base
from PIL import ImageFont

OUT = ROOT / "docs" / "diagramas"
DRAWIO = OUT / "datos_uml.drawio"
ROUTER = OUT / "enrutar_libavoid.mjs"

FONT = "/usr/share/fonts/TTF/Arial.TTF"
FONT_B = "/usr/share/fonts/TTF/Arialbd.TTF"
FS = 12          # atributos, columnas y multiplicidades
FS_NAME = 13     # nombre de clase o tabla
LINE = 15        # alto de una línea de texto
HEAD = 26
PAD = 7

MAPPERS = {m.local_table.name: m for m in Base.registry.mappers}
TABLES = Base.metadata.tables

# Módulo de cada tabla (archivo app/data/models/<módulo>.py) y nombre del paquete UML.
PACKAGES = {
    "security": "Seguridad", "people": "Datos personales", "infrastructure": "Infraestructura física",
    "iot": "IoT", "ml": "Machine learning", "inventory": "Inventario y mantenimiento",
    "incidents": "Incidencias", "relocations": "Reubicaciones", "backups": "Respaldos",
}

# Ubicación: cada módulo ocupa una celda de la cuadrícula (columna, fila) y dentro de ella sus tablas van por
# filas. Se eligió para que las tablas más relacionadas queden cerca (users al centro arriba, IoT a la derecha).
LAYOUT = {
    "people": ((0, 0), [["positions", "academic_levels", "institutions"], ["user_profiles", "user_degrees"]]),
    "security": ((1, 0), [["audit_logs", "account_recovery_requests", "user_sessions"],
                          ["users", "user_roles", "roles", "role_permissions", "permissions"]]),
    "backups": ((2, 0), [["backup_policies", "backup_runs"]]),
    "inventory": ((0, 1), [["inventory_categories", "inventory_movement_types", "inventory_period_balances"],
                           ["inventory_items", "inventory_movements", "inventory_periods"],
                           ["inventory_item_compatibility", "maintenance_items", "inventory_counts"],
                           ["maintenance_reports", "maintenance_records"]]),
    "incidents": ((1, 1), [["notifications", "incident_reports"]]),
    "relocations": ((1, 2), [["fog_collector_relocations"]]),
    "iot": ((2, 1), [["devices", "device_credentials", "firmware_releases"],
                     ["measurement_batches", "device_locations", "sensors"],
                     ["sensor_readings", "sensor_types", "sensor_calibrations"]]),
    "infrastructure": ((2, 2), [["locations", "fog_collectors"], ["greenhouses", "tanks"]]),
    "ml": ((0, 2), [["predictions", "ml_models"]]),
}
ASSOCIATION_TABLES = {"user_roles", "role_permissions"}  # tablas puras de muchos a muchos

_fonts: dict = {}


def text_w(text: str, size: int = FS, bold: bool = False) -> float:
    key = (bold, size)
    if key not in _fonts:
        _fonts[key] = ImageFont.truetype(FONT_B if bold else FONT, size)
    return _fonts[key].getlength(text)


def esc(text: object) -> str:
    return html.escape(str(text), quote=True)


def module_of(table: str) -> str:
    return next(m for m, (_, rows) in LAYOUT.items() if any(table in r for r in rows))


# --- Lectura de la base de datos real -------------------------------------------------------------------


@dataclass
class DbTable:
    name: str
    columns: list[tuple[str, str, bool]] = field(default_factory=list)  # nombre, tipo, NOT NULL
    pk: list[str] = field(default_factory=list)
    unique: set[str] = field(default_factory=set)
    fks: list[tuple[str, str, bool]] = field(default_factory=list)  # columna, tabla destino, única


def read_database() -> dict[str, DbTable]:
    url = ENV["DATABASE_URL"].replace("postgresql+psycopg", "postgresql")
    with psycopg.connect(url) as conn:
        q = lambda sql: conn.execute(sql).fetchall()
        tables = {r[0]: DbTable(r[0]) for r in q(
            "select table_name from information_schema.tables where table_schema='public' "
            "and table_type='BASE TABLE' and table_name <> 'alembic_version' order by 1")}
        for t, col, typ, nn in q(
                "select c.relname, a.attname, format_type(a.atttypid, a.atttypmod), a.attnotnull "
                "from pg_attribute a join pg_class c on c.oid=a.attrelid join pg_namespace n on n.oid=c.relnamespace "
                "where n.nspname='public' and c.relkind='r' and a.attnum>0 and not a.attisdropped "
                "order by c.relname, a.attnum"):
            if t in tables:
                tables[t].columns.append((col, typ, nn))
        cons = q("select cl.relname, con.contype, array(select attname from unnest(con.conkey) with ordinality "
                 "k(n,o) join pg_attribute on attrelid=con.conrelid and attnum=k.n order by o), fcl.relname "
                 "from pg_constraint con join pg_class cl on cl.oid=con.conrelid join pg_namespace n "
                 "on n.oid=cl.relnamespace left join pg_class fcl on fcl.oid=con.confrelid "
                 "where n.nspname='public' and con.contype in ('p','f','u') order by 1, 3")
        uidx = q("select t.relname, array(select attname from unnest(ix.indkey) k(n) join pg_attribute "
                 "on attrelid=t.oid and attnum=k.n) from pg_index ix join pg_class t on t.oid=ix.indrelid "
                 "join pg_namespace n on n.oid=t.relnamespace where n.nspname='public' and ix.indisunique "
                 "and not ix.indisprimary")
    for t, kind, cols, ref in cons:
        if t not in tables:
            continue
        if kind == "p":
            tables[t].pk = list(cols)
        elif kind == "u" and len(cols) == 1:
            tables[t].unique.add(cols[0])
    for t, cols in uidx:
        if t in tables and len(cols) == 1:
            tables[t].unique.add(cols[0])
    for t, kind, cols, ref in cons:
        if kind == "f" and t in tables:
            only = cols[0] in tables[t].unique or tables[t].pk == list(cols)
            tables[t].fks.append((cols[0], ref, only))
    return tables


def short_type(typ: str) -> str:
    return (typ.replace("timestamp with time zone", "timestamptz").replace("timestamp without time zone", "timestamp")
            .replace("character varying", "varchar").replace("double precision", "float8"))


# --- Cajas -------------------------------------------------------------------------------------------------


@dataclass
class Box:
    key: str
    label: str
    width: float
    height: float
    children: list[str]
    x: float = 0
    y: float = 0


BOX_STYLE = ("swimlane;html=1;fontStyle=1;align=center;verticalAlign=middle;startSize={head};collapsible=0;"
             "fillColor=#FFFFFF;swimlaneFillColor=#FFFFFF;strokeColor=#000000;fontColor=#000000;fontFamily=Arial;"
             "fontSize={fs};strokeWidth=1;swimlaneLine=1;rounded=0;shadow=0;")
TEXT_STYLE = ("text;html=1;align=left;verticalAlign=top;spacingLeft={pad};spacingRight=2;spacingTop=0;"
              "spacingBottom=0;overflow=visible;rotatable=0;fontFamily=Arial;fontSize={fs};fontColor=#000000;"
              "whiteSpace=nowrap;resizable=0;movable=0;")
LINE_STYLE = "line;strokeWidth=1;strokeColor=#000000;fillColor=none;html=1;rotatable=0;resizable=0;movable=0;"


def text_cell(value: str, x: float, y: float, w: float, h: float, *, pad: int = PAD, extra: str = "") -> str:
    return (f'<mxCell id="@ID@" value="{esc(value)}" style="{TEXT_STYLE.format(pad=pad, fs=FS)}{extra}" '
            f'vertex="1" parent="@PARENT@"><mxGeometry x="{x:.1f}" y="{y:.1f}" width="{w:.1f}" height="{h:.1f}" '
            'as="geometry"/></mxCell>')


def line_cell(y: float, w: float) -> str:
    return (f'<mxCell id="@ID@" value="" style="{LINE_STYLE}" vertex="1" parent="@PARENT@">'
            f'<mxGeometry y="{y:.1f}" width="{w:.1f}" height="1" as="geometry"/></mxCell>')


def py_type(column) -> str:
    name = column.type.__class__.__name__.lower()
    if name in ("inet", "cidr"):
        return "inet"
    if "json" in name:
        return "json"
    try:
        py = column.type.python_type.__name__
    except NotImplementedError:
        py = "json"
    return {"Decimal": "decimal", "datetime": "datetime", "date": "date", "UUID": "uuid", "dict": "json"}.get(py, py)


def uml_type(hint: object) -> str:
    args = typing.get_args(hint)
    if type(None) in args:
        rest = [a for a in args if a is not type(None)]
        return uml_type(rest[0]) + "[0..1]" if len(rest) == 1 else " | ".join(uml_type(a) for a in rest)
    if typing.get_origin(hint) in (list, set, frozenset, tuple) and args:
        return f"{uml_type(args[0])}[*]"
    return getattr(hint, "__name__", str(hint))


def operations(cls: type) -> list[str]:
    out = []
    for attr, value in cls.__dict__.items():
        if attr.startswith("_"):
            continue
        if isinstance(value, property) and value.fget:
            out.append(f"+ {attr}(): {uml_type(typing.get_type_hints(value.fget).get('return'))}")
        elif inspect.isfunction(value):
            hints = typing.get_type_hints(value)
            params = [f"{p}: {uml_type(hints[p])}" if p in hints else p
                      for p in inspect.signature(value).parameters if p != "self"]
            ret = hints.get("return")
            out.append(f"+ {attr}({', '.join(params)})" + (f": {uml_type(ret)}" if ret not in (None, type(None)) else ""))
    return out


DEGREE: dict[str, int] = {}


def class_box(table: str, *, detail: bool) -> Box:
    mapper = MAPPERS[table]
    name = mapper.class_.__name__
    if not detail:
        deg = DEGREE.get(table, 0)
        w = max(text_w(name, FS_NAME, True) + 26, deg * 20)
        return Box(table, name, w, max(HEAD + 4, deg * 5), [])
    attrs = []
    for c in mapper.columns:
        if c.foreign_keys and not c.primary_key:
            continue  # la clave foránea la representa la asociación
        mult = "[0..1]" if c.nullable and not c.primary_key else ""
        attrs.append(f"+ {c.key}: {py_type(c)}{mult}" + (" {id}" if c.primary_key else ""))
    ops = operations(mapper.class_)
    w = max([text_w(name, FS_NAME, True) + 26, 110] + [text_w(a) + 2 * PAD + 6 for a in attrs + ops])
    h_a = len(attrs) * LINE + 8 if attrs else 10
    h_o = len(ops) * LINE + 8 if ops else 10
    kids = []
    if attrs:
        kids.append(text_cell("<br>".join(esc(a) for a in attrs), 0, HEAD + 3, w, h_a - 6))
    kids.append(line_cell(HEAD + h_a, w))
    if ops:
        kids.append(text_cell("<br>".join(esc(o) for o in ops), 0, HEAD + h_a + 3, w, h_o - 6))
    return Box(table, name, w, HEAD + h_a + h_o, kids)


def table_box(t: DbTable) -> Box:
    fk_cols = {c for c, _, _ in t.fks}
    rows = []
    for col, typ, nn in t.columns:
        pk = col in t.pk
        keys = ", ".join(k for k in ("PK" if pk else "", "FK" if col in fk_cols else "") if k)
        flags = " ".join(f for f in ("NN" if nn and not pk else "", "UQ" if col in t.unique and not pk else "") if f)
        rows.append((keys, col, short_type(typ), flags, pk))
    w_key = max([text_w(r[0], FS, True) for r in rows] + [0]) + PAD + 10
    w_name = max(text_w(r[1], FS, r[4]) for r in rows) + 14
    w_type = max(text_w(r[2]) for r in rows) + 12
    w_flag = max([text_w(r[3]) for r in rows] + [0]) + 8
    w = max(w_key + w_name + w_type + w_flag, text_w(t.name, FS_NAME, True) + 26)
    kids, y = [], HEAD + 4
    for keys, col, typ, flags, pk in rows:
        kids.append(text_cell(keys, 0, y, w_key, LINE, extra="fontStyle=1;"))
        kids.append(text_cell(col, w_key, y, w_name, LINE, pad=0, extra="fontStyle=1;" if pk else ""))
        kids.append(text_cell(typ, w_key + w_name, y, w_type, LINE, pad=0))
        kids.append(text_cell(flags, w - w_flag, y, w_flag, LINE, pad=0))
        y += LINE
    return Box(t.name, t.name, w, y + 6, kids)


# --- Relaciones --------------------------------------------------------------------------------------------


@dataclass
class Link:
    src: str            # tabla o clase que tiene la clave foránea (la parte)
    dst: str            # tabla o clase referida (el todo)
    style: str
    src_label: str = ""  # multiplicidad junto a src
    dst_label: str = ""  # multiplicidad junto a dst
    role: str = ""       # rol de dst visto desde src


def is_composition(table, col) -> bool:
    fk = next(iter(col.foreign_keys))
    if fk.ondelete == "CASCADE" and not col.nullable:
        return True
    parent = MAPPERS.get(fk.column.table.name)
    return bool(parent) and any(r.cascade.delete_orphan and r.mapper.local_table is table for r in parent.relationships)


def unique_column(table, col) -> bool:
    if col.unique or (col.primary_key and len(table.primary_key.columns) == 1):
        return True
    return any(c.__class__.__name__ == "UniqueConstraint" and list(c.columns) == [col] for c in table.constraints)


def class_links(*, detail: bool) -> list[Link]:
    links, seen = [], set()
    for name, table in TABLES.items():
        fks = [(c, fk) for c in table.columns for fk in c.foreign_keys]
        if name in ASSOCIATION_TABLES:
            a, b = (fk.column.table.name for _, fk in fks)
            links.append(Link(a, b, "endArrow=none;", "*", "*"))
            continue
        for col, fk in fks:
            target = fk.column.table.name
            pair = frozenset((name, target))
            if not detail and pair in seen:
                continue  # en el alto nivel basta una asociación por par de clases
            seen.add(pair)
            role = col.name.removesuffix("_id").removesuffix("_code")
            singular = target[:-3] + "y" if target.endswith("ies") else target.removesuffix("s")
            if not detail or singular.endswith(role) or role.endswith(singular):
                role = ""
            comp = is_composition(table, col)
            style = "endArrow=diamondThin;endFill=1;endSize=16;" if comp else "endArrow=none;"
            links.append(Link(name, target, style, "0..1" if unique_column(table, col) else "*",
                              "1" if not col.nullable else "0..1", role))
    return links


def physical_links(tables: dict[str, DbTable]) -> list[Link]:
    links = []
    for t in tables.values():
        nn = {c: n for c, _, n in t.columns}
        for col, ref, only in t.fks:
            child = "startArrow=ERzeroToOne;" if only else "startArrow=ERzeroToMany;"
            parent = "endArrow=ERmandOne;" if nn[col] else "endArrow=ERzeroToOne;"
            links.append(Link(t.name, ref, child + parent + "startFill=0;endFill=0;startSize=12;endSize=12;"))
    return links


# --- Ubicación, enrutado y XML -----------------------------------------------------------------------------

GAP_BOX = 56     # entre cajas de un mismo módulo
GAP_ROW = 60
GAP_MOD = 140    # entre módulos (pasillo para las líneas)
PKG_PAD = 26     # margen del paquete UML alrededor de sus clases
PKG_TAB = 26


def place(boxes: dict[str, Box], *, packages: bool) -> dict[str, tuple[float, float, float, float]]:
    """Ubica las cajas; devuelve el rectángulo de cada módulo."""
    sizes = {}
    for mod, (_, rows) in LAYOUT.items():
        w = max(sum(boxes[t].width for t in r) + GAP_BOX * (len(r) - 1) for r in rows)
        h = sum(max(boxes[t].height for t in r) for r in rows) + GAP_ROW * (len(rows) - 1)
        pad = PKG_PAD if packages else 0
        sizes[mod] = (w + 2 * pad, h + 2 * pad + (PKG_TAB if packages else 0))
    ncol = max(c for (c, _), _ in LAYOUT.values()) + 1
    col_w = [max([sizes[m][0] for m, ((c, _), _) in LAYOUT.items() if c == i] + [0]) for i in range(ncol)]
    # Cada columna apila sus módulos uno debajo del otro (sin dejar el alto de la fila más alta).
    top = {}
    for mod, ((c, r), _) in sorted(LAYOUT.items(), key=lambda kv: (kv[1][0][0], kv[1][0][1])):
        top[mod] = top.get(("col", c), 20)
        top[("col", c)] = top[mod] + sizes[mod][1] + GAP_MOD
    rects = {}
    for mod, ((c, r), rows) in LAYOUT.items():
        mw, mh = sizes[mod]
        x0 = 20 + sum(col_w[:c]) + GAP_MOD * c + (col_w[c] - mw) / 2
        y0 = top[mod]
        rects[mod] = (x0, y0, mw, mh)
        pad = PKG_PAD if packages else 0
        y = y0 + pad + (PKG_TAB if packages else 0)
        for row in rows:
            rw = sum(boxes[t].width for t in row) + GAP_BOX * (len(row) - 1)
            x = x0 + (mw - rw) / 2
            for t in row:
                boxes[t].x, boxes[t].y = x, y
                x += boxes[t].width + GAP_BOX
            y += max(boxes[t].height for t in row) + GAP_ROW
    return rects


def optimize(boxes: dict[str, Box], links: list[Link], *, packages: bool) -> None:
    """Acomoda los módulos en la cuadrícula y las cajas dentro de cada módulo para acortar las líneas.

    Primero prueba todas las formas de repartir los módulos en las celdas (con su número de relaciones entre
    módulos) y después intercambia cajas dentro de cada módulo mientras la suma de las longitudes baje.
    """
    import itertools

    mods = list(LAYOUT)
    cells = [pos for pos, _ in LAYOUT.values()]
    idx = {m: i for i, m in enumerate(mods)}
    mod_of = {t: m for m, (_, rows) in LAYOUT.items() for r in rows for t in r}
    weight: dict[tuple[int, int], int] = {}
    for ln in links:
        a, b = idx[mod_of[ln.src]], idx[mod_of[ln.dst]]
        if a != b:
            key = (min(a, b), max(a, b))
            weight[key] = weight.get(key, 0) + 1
    pairs = list(weight.items())
    best, best_cost = None, None
    for perm in itertools.permutations(range(len(cells))):
        cost = 0
        for (a, b), w in pairs:
            (ca, ra), (cb, rb) = cells[perm[a]], cells[perm[b]]
            cost += w * (abs(ca - cb) * 1.3 + abs(ra - rb))
            if best_cost is not None and cost >= best_cost:
                break
        else:
            best, best_cost = perm, cost
    for m in mods:
        LAYOUT[m] = (cells[best[idx[m]]], LAYOUT[m][1])

    def total() -> float:
        place(boxes, packages=packages)
        c = lambda b: (b.x + b.width / 2, b.y + b.height / 2)
        return sum(abs(c(boxes[ln.src])[0] - c(boxes[ln.dst])[0]) + abs(c(boxes[ln.src])[1] - c(boxes[ln.dst])[1])
                   for ln in links)

    current = total()
    improved = True
    while improved:
        improved = False
        for m, (_, rows) in LAYOUT.items():
            slots = [(i, j) for i, r in enumerate(rows) for j in range(len(r))]
            for (i1, j1), (i2, j2) in itertools.combinations(slots, 2):
                rows[i1][j1], rows[i2][j2] = rows[i2][j2], rows[i1][j1]
                cost = total()
                if cost < current - 1:
                    current, improved = cost, True
                else:
                    rows[i1][j1], rows[i2][j2] = rows[i2][j2], rows[i1][j1]
    place(boxes, packages=packages)


def route(boxes: dict[str, Box], links: list[Link]) -> list[list[tuple[float, float]]]:
    """Traza las líneas con el enrutador ortogonal de draw.io (libavoid) y devuelve los puntos de cada una."""
    data = {"vertices": [{"id": b.key, "x": b.x, "y": b.y, "w": b.width, "h": b.height} for b in boxes.values()],
            "edges": [{"id": f"e{i}", "source": ln.src, "target": ln.dst} for i, ln in enumerate(links)],
            # Separa las líneas que llegan a una misma caja para que no compartan el primer tramo.
            "opts": {"shapeBufferDistance": 16, "idealNudgingDistance": 22, "nudgeShapeSegments": True}}
    with tempfile.TemporaryDirectory() as tmp:
        src, dst = Path(tmp, "in.json"), Path(tmp, "out.json")
        src.write_text(json.dumps(data))
        subprocess.run(["node", str(ROUTER), str(src), str(dst)], check=True, capture_output=True)
        out = json.loads(dst.read_text())
    routes = []
    for i, ln in enumerate(links):
        pts = [(p["x"], p["y"]) for p in out.get(f"e{i}", [])]
        routes.append(terminals(boxes[ln.src], boxes[ln.dst], pts))
    return routes


def _attach(b: Box, bend: tuple[float, float]) -> list[tuple[float, float]]:
    """Puntos desde el borde de la caja hasta el primer quiebre, siempre en tramos horizontales o verticales."""
    x, y = bend
    if b.x + 3 < x < b.x + b.width - 3:
        return [(x, b.y if y < b.y else b.y + b.height)]
    if b.y + 3 < y < b.y + b.height - 3:
        return [(b.x if x < b.x else b.x + b.width, y)]
    # El quiebre queda en diagonal respecto de la caja: se sale por el centro del lado y se agrega una esquina.
    cy = b.y + b.height / 2
    return [(b.x if x < b.x else b.x + b.width, cy), (x, cy)]


def terminals(s: Box, t: Box, pts: list[tuple[float, float]]) -> list[tuple[float, float]]:
    if not pts:  # cajas alineadas: línea recta por la zona que comparten
        ox = (max(s.x, t.x), min(s.x + s.width, t.x + t.width))
        oy = (max(s.y, t.y), min(s.y + s.height, t.y + t.height))
        if ox[1] - ox[0] > 2:
            x = (ox[0] + ox[1]) / 2
            up = t.y < s.y
            return [(x, s.y if up else s.y + s.height), (x, t.y + t.height if up else t.y)]
        y = (oy[0] + oy[1]) / 2
        left = t.x < s.x
        return [(s.x if left else s.x + s.width, y), (t.x + t.width if left else t.x, y)]
    return _attach(s, pts[0]) + pts + _attach(t, pts[-1])[::-1]


class Labels:
    """Ubica multiplicidades y roles junto al extremo de cada línea sin encimarlos con otros rótulos ni cajas."""

    def __init__(self, boxes: dict[str, Box]) -> None:
        self.taken = [(b.x, b.y, b.x + b.width, b.y + b.height) for b in boxes.values()]

    def free(self, r: tuple[float, float, float, float]) -> bool:
        return all(r[2] <= o[0] or r[0] >= o[2] or r[3] <= o[1] or r[1] >= o[3] for o in self.taken)

    def cell(self, eid: str, n: int, value: str, end: int, a: tuple[float, float], b: tuple[float, float],
             *, prefer_other: bool = False) -> str:
        w, h = text_w(value) + 4, LINE
        dx, dy = b[0] - a[0], b[1] - a[1]
        sides = (1, -1) if prefer_other else (-1, 1)
        cands = []
        for d in (4, 22, 40, 58):
            for side in sides:
                if abs(dx) >= abs(dy):  # tramo horizontal: arriba o abajo de la línea
                    cx = a[0] + (1 if dx > 0 else -1) * (d + w / 2)
                    cy = a[1] + side * (h / 2 + 2)
                else:  # tramo vertical: a la derecha o a la izquierda
                    cx = a[0] + side * (w / 2 + 3)
                    cy = a[1] + (1 if dy > 0 else -1) * (d + h / 2 + 2)
                cands.append((cx, cy))
        for cx, cy in cands:
            r = (cx - w / 2, cy - h / 2, cx + w / 2, cy + h / 2)
            if self.free(r):
                break
        else:
            cx, cy = cands[0]
            r = (cx - w / 2, cy - h / 2, cx + w / 2, cy + h / 2)
        self.taken.append(r)
        return (f'<mxCell id="{eid}_l{n}" value="{esc(value)}" style="edgeLabel;html=1;resizable=0;fontFamily=Arial;'
                f'fontSize={FS};fontColor=#000000;labelBackgroundColor=#FFFFFF;align=center;verticalAlign=middle;" '
                f'vertex="1" connectable="0" parent="{eid}"><mxGeometry x="{end}" relative="1" as="geometry">'
                f'<mxPoint x="{cx - a[0]:.1f}" y="{cy - a[1]:.1f}" as="offset"/></mxGeometry></mxCell>')


def build(name: str, boxes: dict[str, Box], links: list[Link], *, packages: bool) -> tuple[str, float, float]:
    optimize(boxes, links, packages=packages)
    rects = place(boxes, packages=packages)
    routes = route(boxes, links)
    labels = Labels(boxes)
    cells = ['<mxCell id="0"/>', '<mxCell id="1" parent="0"/>']
    if packages:
        for mod, (x, y, w, h) in rects.items():
            tab = text_w(PACKAGES[mod], FS_NAME, True) + 20
            cells.append(f'<mxCell id="pkg_{mod}" value="{esc(PACKAGES[mod])}" style="shape=folder;html=1;'
                         f'tabWidth={tab:.0f};tabHeight={PKG_TAB};tabPosition=left;fillColor=none;strokeColor=#000000;'
                         f'fontColor=#000000;fontFamily=Arial;fontSize={FS_NAME};fontStyle=1;align=left;verticalAlign=top;'
                         f'spacingLeft=8;spacingTop=-1;strokeWidth=1;" vertex="1" parent="1"><mxGeometry x="{x:.1f}" '
                         f'y="{y:.1f}" width="{w:.1f}" height="{h:.1f}" as="geometry"/></mxCell>')
    for i, (ln, pts) in enumerate(zip(links, routes)):
        s, t = boxes[ln.src], boxes[ln.dst]
        ex, ey = (pts[0][0] - s.x) / s.width, (pts[0][1] - s.y) / s.height
        nx, ny = (pts[-1][0] - t.x) / t.width, (pts[-1][1] - t.y) / t.height
        way = "".join(f'<mxPoint x="{x:.1f}" y="{y:.1f}"/>' for x, y in pts[1:-1])
        style = (f"edgeStyle=none;html=1;rounded=0;strokeColor=#000000;strokeWidth=1;fontFamily=Arial;"
                 f"exitX={ex:.4f};exitY={ey:.4f};exitPerimeter=0;entryX={nx:.4f};entryY={ny:.4f};entryPerimeter=0;"
                 f"{ln.style}")
        cells.append(f'<mxCell id="e{i}" value="" style="{style}" edge="1" parent="1" source="n_{ln.src}" '
                     f'target="n_{ln.dst}"><mxGeometry relative="1" as="geometry">'
                     + (f'<Array as="points">{way}</Array>' if way else "") + "</mxGeometry></mxCell>")
        if ln.src_label:
            cells.append(labels.cell(f"e{i}", 0, ln.src_label, -1, pts[0], pts[1]))
        if ln.dst_label:
            cells.append(labels.cell(f"e{i}", 1, ln.dst_label, 1, pts[-1], pts[-2]))
        if ln.role:
            cells.append(labels.cell(f"e{i}", 2, ln.role, 1, pts[-1], pts[-2], prefer_other=True))
    for b in boxes.values():
        cid = f"n_{b.key}"
        cells.append(f'<mxCell id="{cid}" value="{esc(b.label)}" style="{BOX_STYLE.format(head=HEAD, fs=FS_NAME)}" '
                     f'vertex="1" parent="1"><mxGeometry x="{b.x:.1f}" y="{b.y:.1f}" width="{b.width:.1f}" '
                     f'height="{b.height:.1f}" as="geometry"/></mxCell>')
        for j, child in enumerate(b.children):
            cells.append(child.replace("@ID@", f"{cid}_{j}").replace("@PARENT@", cid))
    w = max(r[0] + r[2] for r in rects.values()) + 20
    h = max(r[1] + r[3] for r in rects.values()) + 20
    xml = (f'<mxGraphModel grid="0" page="0" pageScale="1" pageWidth="{w:.0f}" pageHeight="{h:.0f}" math="0" '
           f'shadow="0" background="#ffffff"><root>{"".join(cells)}</root></mxGraphModel>')
    return xml, w, h


def main() -> None:
    db = read_database()
    missing = set(db) - {t for _, rows in LAYOUT.values() for r in rows for t in r}
    if missing:
        raise SystemExit(f"Tablas sin ubicación en LAYOUT: {sorted(missing)}")
    classes = [t for t in db if t in MAPPERS and t not in ASSOCIATION_TABLES]
    pages = []
    for title, detail in (("Diagrama de clases de alto nivel", False), ("Diagrama de clases de bajo nivel", True)):
        links = class_links(detail=detail)
        DEGREE.clear()
        for ln in links:
            DEGREE[ln.src] = DEGREE.get(ln.src, 0) + 1
            DEGREE[ln.dst] = DEGREE.get(ln.dst, 0) + 1
        boxes = {t: class_box(t, detail=detail) for t in classes}
        keep = {m: (pos, [[t for t in r if t in boxes] for r in rows]) for m, (pos, rows) in LAYOUT.items()}
        saved = dict(LAYOUT)
        LAYOUT.clear()
        LAYOUT.update({m: (p, [r for r in rows if r]) for m, (p, rows) in keep.items()})
        xml, w, h = build(title, boxes, links, packages=True)
        LAYOUT.clear()
        LAYOUT.update(saved)
        pages.append((title, xml))
        print(f"{title}: {w:.0f} x {h:.0f}")
    boxes = {t: table_box(db[t]) for t in db}
    xml, w, h = build("fisico", boxes, physical_links(db), packages=False)
    pages.append(("Diagrama físico de la base de datos", xml))
    print(f"Diagrama físico: {len(db)} tablas, {sum(len(t.fks) for t in db.values())} claves foráneas, {w:.0f} x {h:.0f}")
    body = "".join(f'<diagram id="datos{i}" name="{esc(n)}">{x}</diagram>' for i, (n, x) in enumerate(pages))
    DRAWIO.write_text(f'<mxfile host="generar_diagramas_datos.py">{body}</mxfile>', encoding="utf-8")
    print(DRAWIO.relative_to(ROOT))


if __name__ == "__main__":
    main()
