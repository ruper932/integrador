"""Láminas para plotear las figuras grandes del informe (29, 30 y 31) con su numeración y nota APA.

Toma las páginas de datos_uml.drawio, las escala para llenar una hoja A1/A0 y les agrega el pie de figura igual al
del informe («Figura N.» en cursiva, título y «Nota. Elaboración propia.»). Escribe ploteo/laminas_ploteo.drawio y
exporta ploteo/laminas_ploteo.pdf con una hoja por figura.

Uso (desde la raíz del repositorio): python3 docs/diagramas/generar_laminas_ploteo.py
"""
import copy
import html
import os
import re
import subprocess
import xml.etree.ElementTree as ET
from pathlib import Path

HERE = Path(__file__).resolve().parent
OUT = HERE / "ploteo" / "laminas_ploteo.drawio"
# En draw.io una unidad es 1/100 de pulgada (0,72 pt) al exportar a PDF.
SHEETS = {"A1 vertical": (2339, 3311), "A1 horizontal": (3311, 2339), "A0 horizontal": (4681, 3311)}
FIGURES = [  # (página de datos_uml.drawio, número, título, hoja)
    ("Diagrama de clases de alto nivel", 29, "Diagrama de clases de alto nivel.", "A1 horizontal"),
    ("Diagrama de clases de bajo nivel", 30, "Diagrama de clases de bajo nivel.", "A1 vertical"),
    ("Diagrama físico de la base de datos", 31, "Diagrama físico de la base de datos.", "A0 horizontal"),
]
MARGIN, CAPTION = 80, 34  # márgenes y letra del pie (34 unidades ≈ 24 pt)


def extent(root):
    cells = {c.get("id"): c for c in root.iter("mxCell")}
    xs, ys = [], []
    for c in cells.values():
        g = c.find("mxGeometry")
        if g is None:
            continue
        if c.get("vertex") and c.get("parent") == "1" and g.get("relative") != "1":
            x, y = float(g.get("x", 0)), float(g.get("y", 0))
            xs += [x, x + float(g.get("width", 0))]
            ys += [y, y + float(g.get("height", 0))]
        if c.get("edge"):
            for p in g.iter("mxPoint"):
                if p.get("as") != "offset":
                    xs.append(float(p.get("x", 0)))
                    ys.append(float(p.get("y", 0)))
    return min(xs), min(ys), max(xs), max(ys)


def transform(root, s, dx, dy):
    """Escala geometría, puntos, letra y separaciones; desplaza solo lo que cuelga de la raíz."""
    for c in root.iter("mxCell"):
        st = c.get("style") or ""
        st = re.sub(r"(fontSize|spacing\w*|tabWidth|tabHeight|size|endSize|startSize|arcSize)=([\d.]+)",
                     lambda m: f"{m.group(1)}={float(m.group(2)) * s:.2f}", st)
        c.set("style", st)
        if c.get("value"):
            c.set("value", re.sub(r"font-size:\s*([\d.]+)px", lambda m: f"font-size:{float(m.group(1)) * s:.1f}px",
                                  c.get("value")))
        g = c.find("mxGeometry")
        if g is None:
            continue
        top = c.get("parent") == "1"
        if g.get("relative") != "1":
            for k, off in (("x", dx), ("y", dy)):
                g.set(k, f"{float(g.get(k, 0)) * s + (off if top else 0):.2f}")
            for k in ("width", "height"):
                if g.get(k):
                    g.set(k, f"{float(g.get(k)) * s:.2f}")
        for p in g.iter("mxPoint"):
            shift = p.get("as") != "offset" and c.get("edge")
            p.set("x", f"{float(p.get('x', 0)) * s + (dx if shift else 0):.2f}")
            p.set("y", f"{float(p.get('y', 0)) * s + (dy if shift else 0):.2f}")


def text_cell(cid, value, x, y, w, h):
    return ET.fromstring(
        f'<mxCell id="{cid}" value="{html.escape(value, quote=True)}" style="text;html=1;fontFamily=Arial;'
        f'fontSize={CAPTION};fontColor=#000000;align=center;verticalAlign=middle;whiteSpace=wrap;" vertex="1" '
        f'parent="1"><mxGeometry x="{x}" y="{y}" width="{w}" height="{h}" as="geometry"/></mxCell>')


def main():
    source = {d.get("name"): d for d in ET.parse(HERE / "datos_uml.drawio").getroot().iter("diagram")}
    mxfile = ET.Element("mxfile", host="generar_laminas_ploteo.py")
    for page, number, title, sheet in FIGURES:
        W, H = SHEETS[sheet]
        model = copy.deepcopy(source[page].find("mxGraphModel"))
        root = model.find("root")
        x0, y0, x1, y1 = extent(root)
        cap_h = CAPTION * 1.4 * 2 + 30
        s = min((W - 2 * MARGIN) / (x1 - x0), (H - 2 * MARGIN - cap_h) / (y1 - y0))
        dx = (W - (x1 - x0) * s) / 2 - x0 * s
        dy = MARGIN + (H - 2 * MARGIN - cap_h - (y1 - y0) * s) / 2 - y0 * s
        transform(root, s, dx, dy)
        bottom = MARGIN + (H - 2 * MARGIN - cap_h + (y1 - y0) * s) / 2 + 20
        root.append(text_cell("pie1", f"<i>Figura {number}. </i>{title}", MARGIN, bottom, W - 2 * MARGIN,
                              CAPTION * 1.4))
        root.append(text_cell("pie2", "<i>Nota.</i> Elaboración propia.", MARGIN, bottom + CAPTION * 1.4,
                              W - 2 * MARGIN, CAPTION * 1.4))
        for k, val in (("page", "1"), ("pageWidth", str(W)), ("pageHeight", str(H)), ("pageScale", "1")):
            model.set(k, val)
        d = ET.SubElement(mxfile, "diagram", id=f"figura{number}", name=f"Figura {number} ({sheet})")
        d.append(model)
        font = min(float(v) for v in re.findall(r"fontSize=([\d.]+)", ET.tostring(model, encoding="unicode")))
        print(f"Figura {number}: {sheet}, escala {s:.2f}, letra mínima {font * 0.72:.1f} pt")
    OUT.parent.mkdir(exist_ok=True)
    ET.ElementTree(mxfile).write(OUT, encoding="utf-8")
    env = {k: v for k, v in os.environ.items() if k != "ELECTRON_RUN_AS_NODE"}
    subprocess.run(["drawio", "-x", "-f", "pdf", "-a", "-o", str(OUT.with_suffix(".pdf")), str(OUT)], check=True,
                   env=env, capture_output=True)
    print(OUT.with_suffix(".pdf"))


if __name__ == "__main__":
    main()
