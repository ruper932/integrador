"""Genera, a partir del código, el diagrama de clases de alto nivel, el de bajo nivel y el diagrama físico.

Los tres se construyen leyendo los modelos SQLAlchemy del backend (los mismos que crean las migraciones de
Alembic), así que siempre coinciden con la base de datos actual. Cada uno es un único diagrama con todas las
clases o tablas, dibujado en estilo StarUML (relleno blanco, líneas negras de 1 px, Arial, compartimentos UML y
estereotipos «»). Graphviz (dot) calcula la ubicación y las rutas ortogonales; el resultado se escribe como
archivo draw.io editable y se exporta a PNG con draw.io Desktop.

Uso (desde la raíz del repositorio):
    backend/.venv/bin/python docs/diagramas/generar_diagramas_datos.py
Salida: docs/diagramas/datos_uml.drawio (tres páginas) y docs/diagramas/png/datos/*.png
"""

from __future__ import annotations

import html
import inspect
import json
import os
import subprocess
import sys
import typing
from dataclasses import dataclass, field, replace
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "backend"))
# Pillow solo se usa para medir el texto en Arial; si el entorno del backend no lo trae, se toma el del sistema.
sys.path.append(f"/usr/lib/python{sys.version_info.major}.{sys.version_info.minor}/site-packages")

# Solo se leen los metadatos de los modelos: no se conecta a ninguna base de datos.
os.environ.setdefault("DATABASE_URL", "postgresql+psycopg://diagramas@localhost/diagramas")
os.environ.setdefault("SECRET_KEY", "solo-para-generar-diagramas-" + "x" * 32)

from PIL import ImageFont  # noqa: E402
from sqlalchemy.dialects import postgresql  # noqa: E402

import app.data.models  # noqa: E402,F401  (registra todos los modelos)
from app.data.database import Base  # noqa: E402

OUT = ROOT / "docs" / "diagramas"
OUT_PNG = OUT / "png" / "datos"
DRAWIO = OUT / "datos_uml.drawio"

FONT_FILE = "/usr/share/fonts/TTF/Arial.TTF"
FONT_BOLD = "/usr/share/fonts/TTF/Arialbd.TTF"
FS = 10  # tamaño de letra de atributos y columnas (px)
FS_NAME = 11
ROW = 13  # fila de una tabla en el diagrama físico
LINE = 12  # interlineado del texto HTML de draw.io (1,2 × 10 px)
HEAD = 24
PAD = 6

PG = postgresql.dialect()
MAPPERS = {m.local_table.name: m for m in Base.registry.mappers}
TABLES = Base.metadata.tables
ASSOCIATION_TABLES = {"user_roles", "role_permissions"}  # tablas puras de muchos a muchos

# Paquete UML de cada módulo de modelos (app/data/models/<módulo>.py).
PACKAGES = {
    "security": "Seguridad",
    "people": "Datos personales",
    "infrastructure": "Infraestructura física",
    "iot": "IoT",
    "ml": "Machine learning",
    "inventory": "Inventario y mantenimiento",
    "incidents": "Incidencias",
    "relocations": "Reubicaciones",
    "backups": "Respaldos",
}

_fonts: dict[tuple[bool, int], ImageFont.FreeTypeFont] = {}


def text_w(text: str, size: int = FS, bold: bool = False) -> float:
    key = (bold, size)
    if key not in _fonts:
        _fonts[key] = ImageFont.truetype(FONT_BOLD if bold else FONT_FILE, size)
    return _fonts[key].getlength(text)


def esc(text: object) -> str:
    return html.escape(str(text), quote=True)


def pg_type(column) -> str:  # noqa: ANN001
    text = column.type.compile(dialect=PG).lower()
    return (
        text.replace("timestamp with time zone", "timestamptz")
        .replace("timestamp without time zone", "timestamp")
        .replace("character varying", "varchar")
        .replace("double precision", "float8")
    )


def py_type(column) -> str:  # noqa: ANN001
    type_name = column.type.__class__.__name__.lower()
    if type_name in ("inet", "cidr"):
        return "inet"
    if "json" in type_name:
        return "json"
    try:
        name = column.type.python_type.__name__
    except NotImplementedError:
        name = "json"
    return {"Decimal": "decimal", "datetime": "datetime", "date": "date", "UUID": "uuid", "dict": "json"}.get(name, name)


def package_of(table: str) -> str:
    mapper = MAPPERS.get(table)
    module = mapper.class_.__module__ if mapper else "app.data.models.security"
    return module.rsplit(".", 1)[-1]


def unique_column(table, col) -> bool:  # noqa: ANN001
    if col.unique:
        return True
    if col.primary_key and len(table.primary_key.columns) == 1:
        return True
    return any(
        cons.__class__.__name__ == "UniqueConstraint" and list(cons.columns) == [col] for cons in table.constraints
    )


# --- Modelo intermedio: cajas, relaciones y diagrama --------------------------------------------------------


@dataclass
class Box:
    key: str
    width: float
    height: float
    cells: list[str] = field(default_factory=list)  # mxCell hijos (texto y separadores), con {id} y {x}/{y} relativos
    style: str = ""
    label: str = ""
    package: str | None = None


@dataclass
class Link:
    src: str
    dst: str
    src_label: str = ""
    dst_label: str = ""
    role: str = ""
    style: str = ""


@dataclass
class Diagram:
    name: str
    title: str
    boxes: list[Box]
    links: list[Link]
    packages: bool = True
    rankdir: str = "LR"
    nodesep: float = 0.35
    ranksep: float = 0.6
    engine: str = "dot"


BOX_STYLE = (
    "swimlane;html=1;fontStyle=1;align=center;verticalAlign=top;horizontal=1;startSize={head};collapsible=0;"
    "fillColor=#FFFFFF;swimlaneFillColor=#FFFFFF;strokeColor=#000000;fontColor=#000000;fontFamily=Arial;"
    "fontSize={fs};strokeWidth=1;swimlaneLine=1;rounded=0;shadow=0;"
)
TEXT_STYLE = (
    "text;html=1;align=left;verticalAlign=top;spacingLeft={pad};spacingRight=4;spacingTop=0;overflow=visible;"
    "rotatable=0;fontFamily=Arial;fontSize={fs};fontColor=#000000;whiteSpace=nowrap;"
)
LINE_STYLE = "line;strokeWidth=1;strokeColor=#000000;fillColor=none;html=1;rotatable=0;"


def child_text(value: str, y: float, width: float, height: float, *, pad: int = PAD, x: float = 0,
               fs: int = FS, extra: str = "") -> str:
    style = TEXT_STYLE.format(pad=pad, fs=fs) + extra
    return (f'<mxCell id="@ID@" value="{esc(value)}" style="{style}" vertex="1" parent="@PARENT@">'
            f'<mxGeometry x="{x:.1f}" y="{y:.1f}" width="{width:.1f}" height="{height:.1f}" as="geometry"/></mxCell>')


def child_line(y: float, width: float) -> str:
    return (f'<mxCell id="@ID@" value="" style="{LINE_STYLE}" vertex="1" parent="@PARENT@">'
            f'<mxGeometry y="{y:.1f}" width="{width:.1f}" height="1" as="geometry"/></mxCell>')


def class_box(table: str, *, attributes: bool) -> Box:
    mapper = MAPPERS[table]
    cls = mapper.class_
    name = cls.__name__
    attrs: list[str] = []
    ops: list[str] = []
    if attributes:
        for c in mapper.columns:
            mult = "[0..1]" if c.nullable and not c.primary_key else ""
            tag = " {id}" if c.primary_key else ""
            attrs.append(f"+ {c.key}: {py_type(c)}{mult}{tag}")
        ops = entity_operations(cls)
    lines_attr = attrs or []
    width = max([text_w(name, FS_NAME, True) + 24, 96] + [text_w(a) + 2 * PAD + 4 for a in attrs + ops])
    comp_a = len(lines_attr) * LINE + 12 if lines_attr else 10
    comp_o = len(ops) * LINE + 12 if ops else 10
    height = HEAD + comp_a + comp_o
    cells = []
    if lines_attr:
        cells.append(child_text("<br>".join(esc(a) for a in lines_attr), HEAD + 3, width, comp_a - 6,
))
    cells.append(child_line(HEAD + comp_a, width))
    if ops:
        cells.append(child_text("<br>".join(esc(o) for o in ops), HEAD + comp_a + 3, width, comp_o - 6))
    return Box(table, width, height, cells, BOX_STYLE.format(head=HEAD, fs=FS_NAME), name, package_of(table))


def uml_type(hint: object) -> str:
    """`str | None` → `str[0..1]`; `list[str]` → `str[*]`."""
    args = typing.get_args(hint)
    if type(None) in args:
        rest = [a for a in args if a is not type(None)]
        return uml_type(rest[0]) + "[0..1]" if len(rest) == 1 else " | ".join(uml_type(a) for a in rest)
    if typing.get_origin(hint) in (list, set, frozenset, tuple) and args:
        return f"{uml_type(args[0])}[*]"
    return getattr(hint, "__name__", str(hint))


def entity_operations(cls: type) -> list[str]:
    out = []
    for attr, value in cls.__dict__.items():
        if attr.startswith("_"):
            continue
        if isinstance(value, property) and value.fget:
            out.append(f"+ {attr}(): {uml_type(typing.get_type_hints(value.fget).get('return'))}")
        elif inspect.isfunction(value):
            params = [p for p in inspect.signature(value).parameters if p != "self"]
            out.append(f"+ {attr}({', '.join(params)})")
    return out


def table_box(table_name: str) -> Box:
    table = TABLES[table_name]
    fk_cols = {c.name for c in table.columns if c.foreign_keys}
    rows = []
    for c in table.columns:
        keys = "/".join(k for k in ("PK" if c.primary_key else "", "FK" if c.name in fk_cols else "") if k)
        flags = " ".join(f for f in ("NN" if not c.nullable and not c.primary_key else "",
                                     "UQ" if unique_column(table, c) and not c.primary_key else "") if f)
        rows.append((keys, c.name, pg_type(c) + (f"  {flags}" if flags else ""), c.primary_key))
    w_key = max(text_w(r[0], FS, True) for r in rows) + PAD + 8
    w_name = max(text_w(r[1], FS, r[3]) for r in rows) + 12
    w_type = max(text_w(r[2]) for r in rows) + 10
    width = max(w_key + w_name + w_type, text_w(table_name, FS_NAME, True) + 24)
    w_type = width - w_key - w_name
    cells = []
    y = HEAD + 3
    for keys, name, typ, pk in rows:
        cells.append(child_text(keys, y, w_key, ROW, pad=PAD, extra="fontStyle=1;"))
        cells.append(child_text(name, y, w_name, ROW, pad=0, x=w_key, extra="fontStyle=1;" if pk else ""))
        cells.append(child_text(typ, y, w_type, ROW, pad=0, x=w_key + w_name, extra="fontColor=#333333;"))
        y += ROW
    height = y + 9
    return Box(table_name, width, height, cells, BOX_STYLE.format(head=HEAD, fs=FS_NAME), table_name,
               package_of(table_name))


# --- Relaciones según las claves foráneas reales ---------------------------------------------------------


def is_composition(table, col) -> bool:  # noqa: ANN001
    """Composición: la parte no existe sin el todo (borrado en cascada obligatorio o delete-orphan)."""
    fk = next(iter(col.foreign_keys))
    if fk.ondelete == "CASCADE" and not col.nullable:
        return True
    parent = MAPPERS.get(fk.column.table.name)
    if parent is None:
        return False
    return any(r.cascade.delete_orphan and r.mapper.local_table is table for r in parent.relationships)


COMPOSITION = "endArrow=diamondThin;endFill=1;endSize=14;"
ASSOCIATION = "endArrow=none;"


def class_links(*, merge_pairs: bool, roles: bool, traceability: bool = True) -> list[Link]:
    links: list[Link] = []
    seen: dict[frozenset[str], Link] = {}
    for name, table in TABLES.items():
        fks = [(c, fk) for c in table.columns for fk in c.foreign_keys]
        if name in ASSOCIATION_TABLES:
            a, b = (fk.column.table.name for _, fk in fks)
            links.append(Link(a, b, "*", "*", "", ASSOCIATION))
            continue
        for col, fk in fks:
            target = fk.column.table.name
            if not traceability and target == "users" and package_of(name) not in ("security", "people"):
                continue  # «registrado por»: se ve en el diagrama de bajo nivel
            m_src = "0..1" if unique_column(table, col) else "*"
            m_dst = "1" if not col.nullable else "0..1"
            role = col.name.removesuffix("_id")
            singular = target.removesuffix("s").removesuffix("ie") if target.endswith("ies") else target.removesuffix("s")
            if not roles or singular.endswith(role) or role.endswith(singular):
                role = ""  # el nombre de la clase destino ya dice el rol
            style = COMPOSITION if is_composition(table, col) else ASSOCIATION
            link = Link(name, target, m_src, m_dst, role, style)
            pair = frozenset((name, target))
            if merge_pairs and pair in seen:
                continue  # en el alto nivel basta una asociación por par de clases
            seen[pair] = link
            links.append(link)
    return links


def physical_links() -> list[Link]:
    links = []
    for name, table in TABLES.items():
        for col in table.columns:
            for fk in col.foreign_keys:
                child = "startArrow=ERzeroToOne;" if unique_column(table, col) else "startArrow=ERzeroToMany;"
                parent = "endArrow=ERzeroToOne;" if col.nullable else "endArrow=ERmandOne;"
                links.append(Link(name, fk.column.table.name, style=child + parent + "startFill=0;endFill=0;"
                                  "startSize=10;endSize=10;"))
    return links


# --- Ubicación con Graphviz y escritura en draw.io --------------------------------------------------------


def layout(diagram: Diagram) -> dict:
    lines = [
        "digraph G {",
        f'  graph [rankdir={diagram.rankdir}, splines=ortho, nodesep={diagram.nodesep}, ranksep={diagram.ranksep}, '
        'pad=0.2, newrank=true, fontname="Arial", fontsize=12];',
        '  node [shape=box, fixedsize=true, label=""];',
        "  edge [dir=none];",
    ]
    by_package: dict[str, list[Box]] = {}
    for box in diagram.boxes:
        by_package.setdefault(box.package or "", []).append(box)
    for pkg, boxes in by_package.items():
        # El diagrama físico agrupa las tablas por módulo sin dibujar paquetes (style=invis).
        style = 'label="' + PACKAGES[pkg] + '"; labeljust=l; margin=14;' if diagram.packages else \
            'style=invis; margin=6;'
        lines.append(f'  subgraph "cluster_{pkg}" {{ {style}')
        for b in boxes:
            lines.append(f'    "{b.key}" [width={b.width / 72:.3f}, height={b.height / 72:.3f}];')
        lines.append("  }")
    for i, link in enumerate(diagram.links):
        lines.append(f'  "{link.src}" -> "{link.dst}" [id="e{i}"];')
    lines.append("}")
    dot = "\n".join(lines)
    if diagram.engine != "dot":
        dot = dot.replace("splines=ortho,", "splines=ortho, overlap=false, sep=\"+14\", K=0.6,")
    result = subprocess.run([diagram.engine, "-Tjson"], input=dot, capture_output=True, text=True, check=True)
    return json.loads(result.stdout)


# Área útil de una página carta (cm), horizontal o vertical, descontando márgenes y pie de figura.
PAGES_CM = ((23.0, 15.0), (16.0, 21.5))


def page_fit(data: dict) -> float:
    _, _, w, h = (float(v) for v in data["bb"].split(","))
    return max(min(pw / w, ph / h) for pw, ph in PAGES_CM)


def best_layout(diagram: Diagram) -> tuple[Diagram, dict]:
    """Prueba varias disposiciones y conserva la que deja la letra más grande al caber en una página."""
    variants = [replace(diagram, engine="dot", rankdir=r) for r in ("LR", "TB")] 
    results = []
    for variant in variants:
        try:
            results.append((variant, layout(variant)))
        except subprocess.CalledProcessError:
            continue
    for variant, data in results:
        print(f"  {diagram.name} {variant.engine} {variant.rankdir}: bb={data['bb']} ajuste={page_fit(data) * 1000:.2f}")
    return max(results, key=lambda r: page_fit(r[1]))


def to_drawio(diagram: Diagram) -> str:
    diagram, data = best_layout(diagram)
    _, _, bb_w, bb_h = (float(v) for v in data["bb"].split(","))
    boxes = {b.key: b for b in diagram.boxes}
    pos: dict[str, tuple[float, float, float, float]] = {}
    clusters = []
    for obj in data.get("objects", []):
        if obj["name"].startswith("cluster_"):
            x0, y0, x1, y1 = (float(v) for v in obj["bb"].split(","))
            clusters.append((obj["name"].removeprefix("cluster_"), x0, bb_h - y1, x1 - x0, y1 - y0))
        elif obj["name"] in boxes:
            cx, cy = (float(v) for v in obj["pos"].split(","))
            b = boxes[obj["name"]]
            pos[b.key] = (cx - b.width / 2, bb_h - cy - b.height / 2, b.width, b.height)
    gvid = {obj["_gvid"]: obj["name"] for obj in data.get("objects", [])}
    cells = ['<mxCell id="0"/>', '<mxCell id="1" parent="0"/>']
    if diagram.packages:
        for pkg, x, y, w, h in clusters:
            tab = text_w(PACKAGES[pkg], 11, True) + 18
            cells.append(
                f'<mxCell id="pkg_{pkg}" value="{esc(PACKAGES[pkg])}" style="shape=folder;html=1;tabWidth={tab:.0f};'
                'tabHeight=20;tabPosition=left;fillColor=#FFFFFF;strokeColor=#000000;fontColor=#000000;'
                'fontFamily=Arial;fontSize=11;fontStyle=1;align=left;verticalAlign=top;spacingLeft=6;spacingTop=-2;'
                f'strokeWidth=1;" vertex="1" parent="1"><mxGeometry x="{x:.1f}" y="{y:.1f}" width="{w:.1f}" '
                f'height="{h:.1f}" as="geometry"/></mxCell>'
            )
    for b in diagram.boxes:
        x, y, w, h = pos[b.key]
        cid = f"n_{b.key}"
        cells.append(f'<mxCell id="{cid}" value="{esc(b.label)}" style="{b.style}" vertex="1" parent="1">'
                     f'<mxGeometry x="{x:.1f}" y="{y:.1f}" width="{w:.1f}" height="{h:.1f}" as="geometry"/></mxCell>')
        for i, child in enumerate(b.cells):
            cells.append(child.replace("@ID@", f"{cid}_{i}").replace("@PARENT@", cid))
    for edge in data.get("edges", []):
        i = int(edge["id"].removeprefix("e"))
        link = diagram.links[i]
        src, dst = gvid[edge["tail"]], gvid[edge["head"]]
        pts = [tuple(float(v) for v in p.split(",")) for p in edge["pos"].split()]
        pts = [(px, bb_h - py) for px, py in pts[::3]]
        cells.append(edge_xml(f"e{i}", link, src, dst, pos, pts))
    xml = "".join(cells)
    return (f'<diagram id="{diagram.name}" name="{esc(diagram.title)}"><mxGraphModel dx="{bb_w:.0f}" '
            f'dy="{bb_h:.0f}" grid="0" gridSize="10" guides="1" tooltips="1" connect="1" arrows="1" fold="1" '
            f'page="0" pageScale="1" pageWidth="{bb_w:.0f}" pageHeight="{bb_h:.0f}" math="0" shadow="0">'
            f"<root>{xml}</root></mxGraphModel></diagram>")


def _anchor(point: tuple[float, float], box: tuple[float, float, float, float]) -> tuple[float, float]:
    x, y, w, h = box
    return min(1, max(0, (point[0] - x) / w)), min(1, max(0, (point[1] - y) / h))


def _end_label(value: str, end: int, a: tuple[float, float], b: tuple[float, float], parent: str, n: int,
               *, opposite: bool = False) -> str:
    """Multiplicidad (o rol, al otro lado de la línea) junto al extremo `a` del segmento a→b."""
    dx, dy = b[0] - a[0], b[1] - a[1]
    horizontal = abs(dx) >= abs(dy)
    ox = (6 if dx > 0 else -6) if horizontal else (-6 if opposite else 6)
    oy = (8 if opposite else -8) if horizontal else (11 if dy > 0 else -11)
    align = ("left" if dx > 0 else "right") if horizontal else ("right" if opposite else "left")
    return (f'<mxCell id="{parent}_l{n}" value="{esc(value)}" style="edgeLabel;html=1;resizable=0;fontFamily=Arial;'
            f'fontSize=10;fontColor=#000000;labelBackgroundColor=none;align={align};verticalAlign=middle;" vertex="1" '
            f'connectable="0" parent="{parent}"><mxGeometry x="{end}" relative="1" as="geometry">'
            f'<mxPoint x="{ox}" y="{oy}" as="offset"/></mxGeometry></mxCell>')


def edge_xml(eid: str, link: Link, src: str, dst: str, pos: dict, pts: list[tuple[float, float]]) -> str:
    # Graphviz puede invertir el sentido de la arista; se dibuja siempre desde la clase/tabla que tiene la FK.
    if src != link.src:
        pts = pts[::-1]
    sx, sy = _anchor(pts[0], pos[link.src])
    tx, ty = _anchor(pts[-1], pos[link.dst])
    waypoints = "".join(f'<mxPoint x="{x:.1f}" y="{y:.1f}"/>' for x, y in pts[1:-1])
    style = (f"edgeStyle=none;html=1;rounded=0;strokeColor=#000000;strokeWidth=1;fontFamily=Arial;fontSize=10;"
             f"exitX={sx:.3f};exitY={sy:.3f};exitDx=0;exitDy=0;exitPerimeter=0;entryX={tx:.3f};entryY={ty:.3f};"
             f"entryDx=0;entryDy=0;entryPerimeter=0;{link.style}")
    out = [f'<mxCell id="{eid}" value="" style="{style}" edge="1" parent="1" source="n_{link.src}" '
           f'target="n_{link.dst}"><mxGeometry relative="1" as="geometry"><Array as="points">{waypoints}</Array>'
           "</mxGeometry></mxCell>"]
    length = sum(abs(a[0] - b[0]) + abs(a[1] - b[1]) for a, b in zip(pts, pts[1:]))
    if link.src_label:
        out.append(_end_label(link.src_label, -1, pts[0], pts[1], eid, 0))
    if link.dst_label:
        # En una línea corta las dos multiplicidades irían juntas: la del destino pasa al otro lado.
        out.append(_end_label(link.dst_label, 1, pts[-1], pts[-2], eid, 1, opposite=length < 70))
    if link.role and length > text_w(link.role) + 60:
        # Sin espacio, el rol se omite: la clase ya lo muestra como atributo (<rol>_id). El rol va al centro de la línea, donde no compite con las multiplicidades de otras asociaciones.
        out.append(f'<mxCell id="{eid}_l2" value="{esc(link.role)}" style="edgeLabel;html=1;resizable=0;'
                   'fontFamily=Arial;fontSize=10;fontColor=#000000;labelBackgroundColor=#FFFFFF;" vertex="1" '
                   f'connectable="0" parent="{eid}"><mxGeometry relative="1" as="geometry"/></mxCell>')
    return "".join(out)


# --- Diagramas -------------------------------------------------------------------------------------------


def mapped_tables() -> list[str]:
    return [n for n in TABLES if n in MAPPERS]


def high_level() -> Diagram:
    boxes = [class_box(t, attributes=False) for t in mapped_tables()]
    return Diagram("clases_alto_nivel", "Diagrama de clases de alto nivel", boxes,
                   class_links(merge_pairs=True, roles=False, traceability=False), rankdir="LR", nodesep=0.25, ranksep=0.55)


def low_level() -> Diagram:
    boxes = [class_box(t, attributes=True) for t in mapped_tables()]
    return Diagram("clases_bajo_nivel", "Diagrama de clases de bajo nivel", boxes,
                   class_links(merge_pairs=False, roles=True), packages=False, nodesep=0.2, ranksep=0.45)


def physical() -> Diagram:
    boxes = [table_box(t) for t in TABLES]
    return Diagram("fisico", "Diagrama físico de la base de datos", boxes, physical_links(), packages=False,
                   nodesep=0.2, ranksep=0.45)


def export(page: int, name: str, scale: float) -> Path:
    OUT_PNG.mkdir(parents=True, exist_ok=True)
    png = OUT_PNG / f"{name}.png"
    env = {k: v for k, v in os.environ.items() if k != "ELECTRON_RUN_AS_NODE"}
    subprocess.run(["drawio", "-x", "-f", "png", "-p", str(page), "-s", str(scale), "-b", "12", "-o", str(png),
                    str(DRAWIO)], check=True, env=env, capture_output=True)
    return png


def main(selected: list[str]) -> None:
    builders = {"alto": high_level, "bajo": low_level, "fisico": physical}
    diagrams = [builders[k]() for k in builders]
    pages = "".join(to_drawio(d) for d in diagrams)
    DRAWIO.write_text(f'<mxfile host="generar_diagramas_datos.py">{pages}</mxfile>', encoding="utf-8")
    for page, d in enumerate(diagrams, start=1):
        if not selected or any(k in d.name for k in selected):
            png = export(page, d.name, 3)
            print(png.relative_to(ROOT))


if __name__ == "__main__":
    main(sys.argv[1:])
