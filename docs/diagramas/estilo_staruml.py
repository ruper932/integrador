"""Aplica a diagramas draw.io el aspecto de StarUML: relleno blanco, líneas y texto negros, Arial, sin sombras.

Solo cambia la apariencia (colores, fuente, sombras y degradados): las formas UML, las líneas discontinuas y el
contenido quedan igual. Lo oscuro (nodo inicial, barras de bifurcación) pasa a negro y lo demás a blanco.

Uso (desde docs/diagramas):
    python3 estilo_staruml.py procesos.drawio complementos_informe.drawio mapa_navegacional.drawio uml_atina.drawio
"""

from __future__ import annotations

import re
import sys
import xml.etree.ElementTree as ET

# Páginas cuyos colores tienen significado propio (colores de los cables del prototipo).
KEEP_PAGES = {"Prototipo - Conexiones"}

HEX = re.compile(r"^#?([0-9a-fA-F]{6})$")


def dark(color: str) -> bool:
    m = HEX.match(color.strip())
    if not m:
        return False
    r, g, b = (int(m.group(1)[i:i + 2], 16) / 255 for i in (0, 2, 4))
    return 0.2126 * r + 0.7152 * g + 0.0722 * b < 0.35


def restyle(style: str) -> str:
    parts = [p for p in style.split(";") if p]
    flags = [p for p in parts if "=" not in p]
    props = dict(p.split("=", 1) for p in parts if "=" in p)
    for key in ("fillColor", "swimlaneFillColor"):
        if key in props and props[key] not in ("none", "default", "inherit", ""):
            props[key] = "#000000" if dark(props[key]) else "#FFFFFF"
    if props.get("strokeColor") not in (None, "none", "default", "inherit"):
        light_white = props["strokeColor"].upper() in ("#FFFFFF", "#FFF")
        props["strokeColor"] = "#FFFFFF" if light_white else "#000000"
    filled_black = props.get("fillColor") == "#000000"
    props["fontColor"] = "#FFFFFF" if filled_black and "edgeLabel" not in flags else "#000000"
    if props.get("labelBackgroundColor") not in (None, "none", "default"):
        props["labelBackgroundColor"] = "#FFFFFF"
    for key in ("gradientColor", "gradientDirection", "glass", "sketch"):
        props.pop(key, None)
    props["shadow"] = "0"
    props["fontFamily"] = "Arial"
    return ";".join(flags + [f"{k}={v}" for k, v in props.items()]) + ";"


def clean_html(value: str) -> str:
    value = re.sub(r'color="#[0-9a-fA-F]{3,6}"', 'color="#000000"', value)
    value = re.sub(r"(?<![-\w])color:\s*(#[0-9a-fA-F]{3,6}|rgb\([^)]*\))", "color:#000000", value)
    value = re.sub(r"background-color:\s*[^;\"]+;?", "", value)
    return re.sub(r'face="[^"]*"', 'face="Arial"', value)


def main(paths: list[str]) -> None:
    for path in paths:
        tree = ET.parse(path)
        changed = 0
        for diagram in tree.getroot().iter("diagram"):
            if diagram.get("name") in KEEP_PAGES:
                continue
            for cell in diagram.iter():
                if cell.tag not in ("mxCell", "UserObject", "object"):
                    continue
                if cell.get("style") is not None:
                    cell.set("style", restyle(cell.get("style")))
                    changed += 1
                if cell.get("value"):
                    cell.set("value", clean_html(cell.get("value")))
        tree.write(path, encoding="utf-8", xml_declaration=False)
        print(f"{path}: {changed} celdas")


if __name__ == "__main__":
    main(sys.argv[1:])
