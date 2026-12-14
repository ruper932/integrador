"""Esquemático eléctrico de la estación prototipo (Anexo 7 del informe), en draw.io con símbolos IEC.

Los GPIO se leen de `firmware/include/config.h` (mismo lector que el PDF de hardware).

    backend/.venv/bin/python docs/hardware/generar_esquematico.py

Salida: docs/hardware/esquematico_estacion.drawio, docs/hardware/png/esquematico_estacion.png y
docs/hardware/png/conexion_estacion.png (página 2 del PDF de hardware, recortada).
"""

import html
import os
import subprocess
from pathlib import Path

from generar_diagrama_hardware import GPIO
from PIL import Image

HERE = Path(__file__).resolve().parent
OUT = HERE / "esquematico_estacion.drawio"
PNG = HERE / "png" / "esquematico_estacion.png"
FS = 16
BASE = f"html=1;strokeColor=#000000;fontColor=#000000;fontFamily=Arial;fontSize={FS};"
EL = BASE + "fillColor=none;strokeWidth=1.5;pointerEvents=1;"
cells: list[str] = []


def _id() -> str:
    return f"c{len(cells)}"


def vertex(style: str, x: float, y: float, w: float, h: float, value: str = "") -> None:
    cells.append(f'<mxCell id="{_id()}" value="{html.escape(value)}" style="{style}" vertex="1" parent="1">'
                 f'<mxGeometry x="{x:.1f}" y="{y:.1f}" width="{w:.1f}" height="{h:.1f}" as="geometry"/></mxCell>')


def wire(*pts: tuple[float, float]) -> None:
    (x0, y0), (x1, y1) = pts[0], pts[-1]
    mid = "".join(f'<mxPoint x="{x}" y="{y}"/>' for x, y in pts[1:-1])
    cells.append(f'<mxCell id="{_id()}" style="endArrow=none;html=1;rounded=0;strokeWidth=1.5;strokeColor=#000000;" edge="1" parent="1">'
                 f'<mxGeometry relative="1" as="geometry"><mxPoint x="{x0}" y="{y0}" as="sourcePoint"/>'
                 f'<mxPoint x="{x1}" y="{y1}" as="targetPoint"/>' + (f'<Array as="points">{mid}</Array>' if mid else "")
                 + "</mxGeometry></mxCell>")


def text(x: float, y: float, w: float, value: str, align: str = "left", size: int = FS, bold: bool = False) -> None:
    style = BASE + f"text;align={align};verticalAlign=middle;fontSize={size};spacing=0;" + ("fontStyle=1;" if bold else "")
    vertex(style, x, y - size * 0.75, w, size * 1.5, value)


def dot(x: float, y: float) -> None:
    vertex("ellipse;fillColor=#000000;strokeColor=#000000;html=1;", x - 4, y - 4, 8, 8)


def supply(x: float, y: float, name: str) -> None:
    """Símbolo de alimentación con su conexión en (x, y), hacia arriba."""
    vertex(EL + "shape=mxgraph.electrical.signal_sources.vdd;rotation=180;", x - 15, y - 20, 30, 20)
    text(x - 40, y - 30, 80, name, "center")


def ground(x: float, y: float) -> None:
    vertex(EL + "shape=mxgraph.electrical.signal_sources.signal_ground;", x - 15, y, 30, 20)


def part(shape: str, a: tuple[float, float], b: tuple[float, float], length: float, thick: float) -> None:
    """Componente de dos terminales entre a y b (horizontal o vertical), con hilos hasta sus extremos."""
    (xa, ya), (xb, yb) = a, b
    cx, cy = (xa + xb) / 2, (ya + yb) / 2
    vertical = xa == xb
    vertex(EL + shape + ("rotation=90;" if vertical else ""), cx - length / 2, cy - thick / 2, length, thick)
    if vertical:
        wire(a, (xa, cy - length / 2)); wire((xb, cy + length / 2), b)
    else:
        wire(a, (cx - length / 2, ya)); wire((cx + length / 2, yb), b)


def module(x: float, y: float, w: float, h: float, title: str, pins: dict[str, tuple[str, float]], dashed: bool = False) -> None:
    """Módulo con sus pines: nombre -> (lado 'L' o 'R', y)."""
    vertex(BASE + "rounded=0;fillColor=#FFFFFF;" + ("dashed=1;" if dashed else ""), x, y, w, h)
    text(x, y - 16, 420, title, bold=True)
    for name, (side, py) in pins.items():
        if side == "L":
            text(x + 8, py, w - 16, name)
        else:
            text(x + 8, py, w - 16, name, "right")


# --- U1: placa ESP32 --------------------------------------------------------------------------------
EX0, EX1 = 560, 860
L = {"3V3": 100, "GND": 140, "sda": 200, "scl": 240, "dht": 395, "rain": 520, "fog": 700}
R = {"VIN": 100, "GND": 140, "trig": 240, "echo": 300, "led": 520}
vertex(BASE + "rounded=0;fillColor=#FFFFFF;", EX0, 60, EX1 - EX0, 700)
text(EX0, 40, 420, "U1 · ESP32 DevKit V1 (30 pines)", bold=True)
text(EX0, 400, EX1 - EX0, "ESP32-WROOM-32<br>lógica de 3,3 V", "center")
for name, y in [("3V3", L["3V3"]), ("GND", L["GND"]), (f"GPIO {GPIO['sda']} · SDA", L["sda"]), (f"GPIO {GPIO['scl']} · SCL", L["scl"]),
                (f"GPIO {GPIO['dht']}", L["dht"]), (f"GPIO {GPIO['rain']}", L["rain"]), (f"GPIO {GPIO['fog']} (ADC)", L["fog"])]:
    text(EX0 + 8, y, 200, name)
for name, y in [("VIN (5 V)", R["VIN"]), ("GND", R["GND"]), (f"GPIO {GPIO['trig']}", R["trig"]), (f"GPIO {GPIO['echo']}", R["echo"]),
                (f"GPIO {GPIO['led']}", R["led"])]:
    text(EX1 - 208, y, 200, name, "right")
wire((EX0, L["3V3"]), (520, L["3V3"])); supply(520, L["3V3"], "+3V3")
wire((EX0, L["GND"]), (520, L["GND"])); ground(520, L["GND"])
wire((EX1, R["VIN"]), (900, R["VIN"])); supply(900, R["VIN"], "+5V")
wire((EX1, R["GND"]), (900, R["GND"])); ground(900, R["GND"])
text(930, R["VIN"] - 2, 260, "VIN: 5 V del USB de la placa", size=14)

# --- U2: sensor de presión y temperatura (I²C) --------------------------------------------------------
module(150, 170, 130, 170, "U2 · BMP280 (I²C, 0x76)", {"VCC": ("L", 200), "CSB": ("L", 240), "GND": ("L", 280), "SDO": ("L", 320),
                                                        "SDA": ("R", 200), "SCL": ("R", 240)})
wire((150, 200), (110, 200)); supply(110, 200, "+3V3")
wire((150, 240), (70, 240)); supply(70, 240, "+3V3")
wire((150, 280), (110, 280)); ground(110, 280)
wire((150, 320), (70, 320)); ground(70, 320)
wire((280, L["sda"]), (EX0, L["sda"])); text(470, L["sda"] - 12, 60, "SDA", "center", 14)
wire((280, L["scl"]), (EX0, L["scl"])); text(470, L["scl"] - 12, 60, "SCL", "center", 14)

# --- U3: DHT con resistencia de pull-up --------------------------------------------------------------
module(150, 375, 130, 95, "U3 · DHT11 (formato DHT22)", {"VCC": ("L", 395), "GND": ("L", 445), "DATA": ("R", 395)})
wire((150, 395), (110, 395)); supply(110, 395, "+3V3")
wire((150, 445), (110, 445)); ground(110, 445)
wire((280, L["dht"]), (EX0, L["dht"]))
part("shape=mxgraph.electrical.resistors.resistor_1;", (420, 315), (420, L["dht"]), 54, 18)
supply(420, 315, "+3V3"); dot(420, L["dht"]); text(436, 355, 110, "R3<br>10 kΩ")

# --- S1: pluviómetro de balancín (interruptor reed) y C1 opcional -------------------------------------
wire((EX0, L["rain"]), (330, L["rain"]))
part("shape=mxgraph.electrical.electro-mechanical.reedSwitch2;elSwitchState=off;", (450, L["rain"]), (450, 620), 70, 20)
ground(450, 620); dot(450, L["rain"]); text(466, 570, 90, "S1<br>reed")
part("shape=mxgraph.electrical.capacitors.capacitor_1;", (330, L["rain"]), (330, 620), 44, 34)
ground(330, 620); text(232, 570, 80, "C1<br>100 nF", "right")
text(150, 515, 170, "Pluviómetro de<br>balancín (previsto)", size=14)

# --- U5: sensor de niebla (opcional, no armado en el prototipo) ---------------------------------------
module(150, 675, 130, 85, "U5 · Sensor de niebla (opcional)", {"VCC": ("L", 700), "GND": ("L", 740), "OUT": ("R", L["fog"])}, dashed=True)
wire((150, 700), (110, 700)); supply(110, 700, "+3V3")
wire((150, 740), (110, 740)); ground(110, 740)
wire((280, L["fog"]), (EX0, L["fog"]))

# --- U4: JSN-SR04T con divisor de tensión del ECHO (previsto) -----------------------------------------
module(1150, 180, 140, 180, "U4 · JSN-SR04T (previsto)", {"5V": ("L", 200), "TRIG": ("L", R["trig"]), "ECHO": ("L", R["echo"]), "GND": ("L", 340)}, dashed=True)
wire((1150, 200), (1110, 200)); supply(1110, 200, "+5V")
wire((1150, 340), (1110, 340)); ground(1110, 340)
wire((EX1, R["trig"]), (1150, R["trig"]))
wire((EX1, R["echo"]), (940, R["echo"]))
part("shape=mxgraph.electrical.resistors.resistor_1;", (940, R["echo"]), (1150, R["echo"]), 60, 18)
text(1015, R["echo"] - 24, 70, "R1 1 kΩ", "center", 14)
part("shape=mxgraph.electrical.resistors.resistor_1;", (940, R["echo"]), (940, 420), 54, 18)
ground(940, 420); dot(940, R["echo"]); text(956, 383, 80, "R2<br>2 kΩ")

# --- D1: LED de estado de la placa --------------------------------------------------------------------
wire((EX1, R["led"]), (900, R["led"]))
part("shape=mxgraph.electrical.resistors.resistor_1;", (900, R["led"]), (1040, R["led"]), 60, 18)
text(940, R["led"] - 24, 60, "R4", "center", 14)
part("shape=mxgraph.electrical.opto_electronics.led_2;", (1040, R["led"]), (1040, 640), 60, 42)
ground(1040, 640); text(1080, 580, 220, "D1 · LED de estado<br>(R4 y D1 vienen en la placa)", size=14)

xml = ('<mxfile><diagram id="esq" name="Esquemático"><mxGraphModel grid="0" page="1" pageWidth="1320" pageHeight="800" '
       'background="#ffffff"><root><mxCell id="0"/><mxCell id="1" parent="0"/>' + "".join(cells)
       + "</root></mxGraphModel></diagram></mxfile>")
OUT.write_text(xml, encoding="utf-8")
PNG.parent.mkdir(exist_ok=True)
env = {k: v for k, v in os.environ.items() if k != "ELECTRON_RUN_AS_NODE"}
subprocess.run(["drawio", "-x", "-f", "png", "-s", "2", "-b", "12", "-o", str(PNG), str(OUT)], env=env, check=True, capture_output=True)
# Diagrama de conexión del anexo: página 2 del PDF de hardware sin su título ni la nota del pie.
pdf = HERE.parents[1] / "frontend" / "public" / "documentos" / "diagrama_hardware_estacion.pdf"
CON = PNG.parent / "conexion_estacion.png"
subprocess.run(["pdftoppm", "-png", "-r", "300", "-f", "2", "-l", "2", "-singlefile", str(pdf), str(CON.with_suffix(""))], check=True)
Image.open(CON).convert("RGB").crop((120, 300, 3400, 1880)).save(CON)
print(OUT, PNG, CON)
