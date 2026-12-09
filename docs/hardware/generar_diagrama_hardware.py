"""Genera el PDF con el diagramado del hardware de la estación IoT (ESP32 de 30 y de 38 pines).

Los pines y la versión del firmware se leen de `firmware/include/config.h`: si cambia una conexión
en el firmware, basta con volver a ejecutar este script para actualizar el PDF.

    backend/.venv/bin/python docs/hardware/generar_diagrama_hardware.py

Salida: frontend/public/documentos/diagrama_hardware_estacion.pdf (se descarga desde el sistema, sin Internet).
"""

import re
from dataclasses import dataclass, field
from datetime import date
from pathlib import Path

from reportlab.lib import colors
from reportlab.lib.enums import TA_LEFT
from reportlab.lib.pagesizes import A4, landscape
from reportlab.lib.styles import ParagraphStyle
from reportlab.pdfbase import pdfmetrics
from reportlab.pdfbase.ttfonts import TTFont
from reportlab.pdfgen import canvas
from reportlab.platypus import Paragraph, Table, TableStyle

ROOT = Path(__file__).resolve().parents[2]
CONFIG_H = ROOT / "firmware" / "include" / "config.h"
OUTPUT = ROOT / "frontend" / "public" / "documentos" / "diagrama_hardware_estacion.pdf"
FONT_DIR = Path("/usr/share/fonts/noto")  # Noto Sans: incluye Ω, ² y −, que Helvetica no tiene (no tiene ≈, → ni ≤)

PAGE_W, PAGE_H = landscape(A4)
MARGIN = 36
INK = colors.HexColor("#1f2a24")
MUTED = colors.HexColor("#5f6f66")
LINE = colors.HexColor("#c9d1cc")
BOARD = colors.HexColor("#1f4d3a")
BOARD_TEXT = colors.HexColor("#e8f1ec")
HIGHLIGHT = colors.HexColor("#f6e05e")
NETS = {"3V3": colors.HexColor("#c53030"), "5V": colors.HexColor("#dd6b20"), "GND": colors.HexColor("#1a202c")}

# --- Pines del firmware ------------------------------------------------------------------------------


def read_config() -> tuple[dict[str, int], str]:
    text = CONFIG_H.read_text(encoding="utf-8")
    pins = {m[1]: int(m[2]) for m in re.finditer(r"constexpr int (PIN_\w+) = (\d+);", text)}
    version = re.search(r'#define FIRMWARE_VERSION "([^"]+)"', text)
    if not version:
        raise SystemExit("No se encontró FIRMWARE_VERSION en config.h")
    return pins, version[1]


PINS, FIRMWARE_VERSION = read_config()
GPIO = {
    "sda": PINS["PIN_I2C_SDA"],
    "scl": PINS["PIN_I2C_SCL"],
    "dht": PINS["PIN_DHT"],
    "rain": PINS["PIN_RAIN_GAUGE"],
    "trig": PINS["PIN_LEVEL_TRIG"],
    "echo": PINS["PIN_LEVEL_ECHO"],
    "fog": PINS["PIN_FOG"],
    "led": 2,  # LED_BUILTIN de esp32dev
}

# --- Placas: orden real de los pines, de arriba (antena) hacia abajo (USB), vista desde los componentes --


@dataclass
class BoardPin:
    label: str  # serigrafía habitual
    gpio: int | None = None
    net: str | None = None  # 3V3, 5V o GND


def gp(n: int, label: str | None = None) -> BoardPin:
    return BoardPin(label or f"D{n}", n)


def net(name: str, label: str | None = None) -> BoardPin:
    return BoardPin(label or name, None, name)


@dataclass
class BoardLayout:
    title: str
    subtitle: str
    left: list[BoardPin]
    right: list[BoardPin]
    notes: list[str] = field(default_factory=list)


DEVKIT_V1_30 = BoardLayout(
    "ESP32 DevKit V1 · 30 pines",
    "Módulo ESP32-WROOM-32 · placa DOIT y compatibles",
    [
        BoardPin("EN"),
        gp(36, "VP"),
        gp(39, "VN"),
        gp(34),
        gp(35),
        gp(32),
        gp(33),
        gp(25),
        gp(26),
        gp(27),
        gp(14),
        gp(12),
        gp(13),
        net("GND"),
        net("5V", "VIN"),
    ],
    [
        gp(23),
        gp(22),
        gp(1, "TX0"),
        gp(3, "RX0"),
        gp(21),
        gp(19),
        gp(18),
        gp(5),
        gp(17, "TX2"),
        gp(16, "RX2"),
        gp(4),
        gp(2),
        gp(15),
        net("GND"),
        net("3V3"),
    ],
    ["El LED azul integrado está en GPIO 2: indica el estado de la estación."],
)
DEVKITC_38 = BoardLayout(
    "ESP32 DevKitC · 38 pines",
    "Módulo ESP32-WROOM-32 / 32D / 32E · placa DevKitC V4 y compatibles",
    [
        net("3V3"),
        BoardPin("EN"),
        gp(36, "VP"),
        gp(39, "VN"),
        gp(34, "34"),
        gp(35, "35"),
        gp(32, "32"),
        gp(33, "33"),
        gp(25, "25"),
        gp(26, "26"),
        gp(27, "27"),
        gp(14, "14"),
        gp(12, "12"),
        net("GND"),
        gp(13, "13"),
        gp(9, "SD2"),
        gp(10, "SD3"),
        gp(11, "CMD"),
        net("5V"),
    ],
    [
        net("GND"),
        gp(23, "23"),
        gp(22, "22"),
        gp(1, "TX"),
        gp(3, "RX"),
        gp(21, "21"),
        net("GND"),
        gp(19, "19"),
        gp(18, "18"),
        gp(5, "5"),
        gp(17, "17"),
        gp(16, "16"),
        gp(4, "4"),
        gp(0, "0"),
        gp(2, "2"),
        gp(15, "15"),
        gp(8, "SD1"),
        gp(7, "SD0"),
        gp(6, "CLK"),
    ],
    [
        "Muchas placas de 38 pines no tienen LED en GPIO 2: si se quiere ver el estado, conecte un LED",
        "con una resistencia de 220–330 Ω entre GPIO 2 y GND.",
    ],
)


def self_check() -> None:
    """Cada pin que usa el firmware debe existir, en el mismo lado, en las dos placas."""
    for layout in (DEVKIT_V1_30, DEVKITC_38):
        for name, n in GPIO.items():
            side = (
                "left"
                if n in {p.gpio for p in layout.left}
                else "right"
                if n in {p.gpio for p in layout.right}
                else None
            )
            if side is None:
                raise SystemExit(f"{layout.title}: no tiene GPIO {n} ({name})")
            expected = "left" if name in {"sda", "scl", "dht", "rain", "fog"} else "right"
            if side != expected:
                raise SystemExit(
                    f"{layout.title}: GPIO {n} ({name}) está en el lado {side}; el diagrama espera {expected}"
                )
        forbidden = {0, 5, 12, 15, 6, 7, 8, 9, 10, 11}
        if forbidden & set(GPIO.values()):
            raise SystemExit(f"El firmware usa un pin de arranque o de memoria flash: {forbidden & set(GPIO.values())}")


# --- Fuentes y estilos --------------------------------------------------------------------------------

pdfmetrics.registerFont(TTFont("Sans", str(FONT_DIR / "NotoSans-Regular.ttf")))
pdfmetrics.registerFont(TTFont("Sans-Bold", str(FONT_DIR / "NotoSans-Bold.ttf")))
pdfmetrics.registerFont(TTFont("Mono", str(FONT_DIR / "NotoSansMono-Regular.ttf")))
pdfmetrics.registerFontFamily("Sans", normal="Sans", bold="Sans-Bold", italic="Sans", boldItalic="Sans-Bold")

BODY = ParagraphStyle("body", fontName="Sans", fontSize=9, leading=12.5, textColor=INK, alignment=TA_LEFT)
SMALL = ParagraphStyle("small", parent=BODY, fontSize=8, leading=10.5, textColor=MUTED)
H2 = ParagraphStyle("h2", parent=BODY, fontName="Sans-Bold", fontSize=11.5, leading=15, spaceAfter=4)
CELL = ParagraphStyle("cell", parent=BODY, fontSize=8, leading=10)
CELL_HEAD = ParagraphStyle("cellhead", parent=CELL, fontName="Sans-Bold")


def para(c: canvas.Canvas, text: str, x: float, y_top: float, width: float, style: ParagraphStyle = BODY) -> float:
    """Dibuja un párrafo con su borde superior en y_top; devuelve el y inferior."""
    p = Paragraph(text, style)
    _, h = p.wrap(width, 1000)
    p.drawOn(c, x, y_top - h)
    return y_top - h


def table(c: canvas.Canvas, rows: list[list[str]], x: float, y_top: float, widths: list[float]) -> float:
    data = [[Paragraph(v, CELL_HEAD if i == 0 else CELL) for v in row] for i, row in enumerate(rows)]
    t = Table(data, colWidths=widths)
    t.setStyle(
        TableStyle(
            [
                ("BACKGROUND", (0, 0), (-1, 0), colors.HexColor("#e7efe9")),
                ("LINEABOVE", (0, 0), (-1, 0), 0.8, INK),
                ("LINEBELOW", (0, 0), (-1, 0), 0.5, INK),
                ("LINEBELOW", (0, -1), (-1, -1), 0.8, INK),
                ("LINEBELOW", (0, 1), (-1, -2), 0.25, LINE),
                ("VALIGN", (0, 0), (-1, -1), "TOP"),
                ("TOPPADDING", (0, 0), (-1, -1), 2.5),
                ("BOTTOMPADDING", (0, 0), (-1, -1), 2.5),
            ]
        )
    )
    _, h = t.wrap(sum(widths), 1000)
    t.drawOn(c, x, y_top - h)
    return y_top - h


def page_frame(c: canvas.Canvas, title: str, number: int) -> None:
    c.setFillColor(INK)
    c.setFont("Sans-Bold", 15)
    c.drawString(MARGIN, PAGE_H - MARGIN - 6, title)
    c.setFont("Sans", 8)
    c.setFillColor(MUTED)
    c.drawRightString(
        PAGE_W - MARGIN, PAGE_H - MARGIN - 4, f"Firmware {FIRMWARE_VERSION} · pines de firmware/include/config.h"
    )
    c.setStrokeColor(LINE)
    c.setLineWidth(0.6)
    c.line(MARGIN, PAGE_H - MARGIN - 14, PAGE_W - MARGIN, PAGE_H - MARGIN - 14)
    c.line(MARGIN, MARGIN + 6, PAGE_W - MARGIN, MARGIN + 6)
    c.drawString(
        MARGIN, MARGIN - 6, "Sistema de monitoreo de agua de atrapanieblas · Diagramado del hardware de la estación IoT"
    )
    c.drawRightString(PAGE_W - MARGIN, MARGIN - 6, f"Página {number}")


# --- Símbolos -----------------------------------------------------------------------------------------


def net_flag(c: canvas.Canvas, name: str, x: float, y: float, direction: int) -> None:
    """Etiqueta de red (3V3, 5V, GND) unida por un tramo corto; direction −1 a la izquierda, +1 a la derecha."""
    color = NETS[name]
    stub, w, h = 7, 26, 11
    c.setStrokeColor(color)
    c.setLineWidth(1.1)
    c.line(x, y, x + direction * stub, y)
    bx = x + direction * stub if direction > 0 else x - stub - w
    c.setFillColor(color)
    c.roundRect(bx, y - h / 2, w, h, 2, stroke=0, fill=1)
    c.setFillColor(colors.white)
    c.setFont("Sans-Bold", 6.8)
    c.drawCentredString(bx + w / 2, y - 2.4, name)


def resistor(  # noqa: PLR0913 - geometría del símbolo
    c: canvas.Canvas,
    x1: float,
    y1: float,
    x2: float,
    y2: float,
    label: str,
    color: colors.Color,
    label_left: bool = False,
) -> None:
    """Resistencia (símbolo IEC) en un tramo recto horizontal o vertical."""
    c.setStrokeColor(color)
    c.setLineWidth(1.1)
    mx, my = (x1 + x2) / 2, (y1 + y2) / 2
    horizontal = abs(y2 - y1) < 0.1
    bw, bh = (16, 6) if horizontal else (6, 16)
    if horizontal:
        c.line(x1, y1, mx - bw / 2, my)
        c.line(mx + bw / 2, my, x2, y2)
    else:
        c.line(x1, y1, mx, my - bh / 2)
        c.line(mx, my + bh / 2, x2, y2)
    c.setFillColor(colors.white)
    c.rect(mx - bw / 2, my - bh / 2, bw, bh, stroke=1, fill=1)
    c.setFillColor(INK)
    c.setFont("Sans", 6.8)
    if horizontal:
        c.drawCentredString(mx, my + 5.5, label)
    elif label_left:
        c.drawRightString(mx - 5, my - 2.4, label)
    else:
        c.drawString(mx + 5, my - 2.4, label)


def dot(c: canvas.Canvas, x: float, y: float, color: colors.Color) -> None:
    c.setFillColor(color)
    c.circle(x, y, 1.9, stroke=0, fill=1)


# --- Sensores -----------------------------------------------------------------------------------------


@dataclass
class SensorPin:
    name: str
    target: str  # clave de GPIO o nombre de red (3V3, 5V, GND)
    color: colors.Color | None = None
    note: str = ""


@dataclass
class Sensor:
    title: str
    subtitle: str
    pins: list[SensorPin]
    optional: bool = False


SDA_C, SCL_C = colors.HexColor("#2b6cb0"), colors.HexColor("#b7791f")
DHT_C, RAIN_C = colors.HexColor("#2f855a"), colors.HexColor("#6b46c1")
FOG_C, TRIG_C, ECHO_C = colors.HexColor("#4a5568"), colors.HexColor("#c05621"), colors.HexColor("#b83280")

LEFT_SENSORS = [
    Sensor(
        "Sensor de niebla",
        "opcional · analógico, máx. 3,3 V",
        [SensorPin("VCC", "3V3"), SensorPin("OUT", "fog", FOG_C), SensorPin("GND", "GND")],
        optional=True,
    ),
    Sensor(
        "Pluviómetro de balancín",
        "volumen captado · interruptor reed",
        [SensorPin("T1", "rain", RAIN_C), SensorPin("T2", "GND")],
    ),
    Sensor(
        "DHT11 / DHT22",
        "temperatura y humedad (respaldo)",
        [SensorPin("VCC", "3V3"), SensorPin("DATA", "dht", DHT_C), SensorPin("GND", "GND")],
    ),
    Sensor(
        "BME280 (I²C, 0x76)",
        "temperatura, humedad y presión",
        [
            SensorPin("VIN", "3V3"),
            SensorPin("GND", "GND"),
            SensorPin("SCL", "scl", SCL_C),
            SensorPin("SDA", "sda", SDA_C),
            SensorPin("CSB*", "3V3"),
            SensorPin("SDO*", "GND"),
        ],
    ),
]
JSN = Sensor(
    "JSN-SR04T",
    "nivel del tanque · se alimenta con 5 V",
    [
        SensorPin("ECHO", "echo", ECHO_C),
        SensorPin("TRIG", "trig", TRIG_C),
        SensorPin("5V", "5V"),
        SensorPin("GND", "GND"),
    ],
)

PIN_PITCH = 20
SENSOR_PITCH = 15
SENSOR_HEAD = 27
SENSOR_W = 150


def sensor_height(s: Sensor) -> float:
    return SENSOR_HEAD + len(s.pins) * SENSOR_PITCH + 4


def draw_sensor(c: canvas.Canvas, s: Sensor, x: float, y_top: float, pads_right: bool) -> dict[str, float]:
    """Dibuja el módulo; devuelve la altura y de cada terminal (los terminales miran hacia la placa)."""
    h = sensor_height(s)
    c.setStrokeColor(INK)
    c.setLineWidth(0.9)
    if s.optional:
        c.setDash(3, 2)
    c.setFillColor(colors.HexColor("#f7faf8"))
    c.roundRect(x, y_top - h, SENSOR_W, h, 4, stroke=1, fill=1)
    c.setDash()
    c.setFillColor(INK)
    c.setFont("Sans-Bold", 8.6)
    c.drawString(x + 7, y_top - 11, s.title)
    c.setFont("Sans", 6.8)
    c.setFillColor(MUTED)
    c.drawString(x + 7, y_top - 20, s.subtitle)
    ys: dict[str, float] = {}
    for i, pin in enumerate(s.pins):
        y = y_top - SENSOR_HEAD - i * SENSOR_PITCH - 4
        ys[pin.name] = y
        px = x + SENSOR_W if pads_right else x
        c.setFillColor(colors.HexColor("#d9a441"))
        c.setStrokeColor(INK)
        c.rect(px - 3, y - 3, 6, 6, stroke=1, fill=1)
        c.setFillColor(INK)
        c.setFont("Sans-Bold", 7.4)
        if pads_right:
            c.drawRightString(px - 7, y - 2.6, pin.name)
        else:
            c.drawString(px + 7, y - 2.6, pin.name)
    return ys


# --- Placa --------------------------------------------------------------------------------------------


def draw_board(
    c: canvas.Canvas, layout: BoardLayout, x: float, y_top: float, width: float
) -> dict[str, tuple[float, float]]:
    """Dibuja la placa; devuelve la posición (x, y) del pad de cada GPIO usado y de cada red."""
    rows = max(len(layout.left), len(layout.right))
    first = y_top - 44
    height = 44 + (rows - 1) * PIN_PITCH + 40
    c.setFillColor(BOARD)
    c.setStrokeColor(INK)
    c.setLineWidth(1)
    c.roundRect(x, y_top - height, width, height, 6, stroke=1, fill=1)
    # Módulo con la antena arriba y conector USB abajo: orientación de referencia.
    c.setFillColor(colors.HexColor("#c8ccd0"))
    c.roundRect(x + width * 0.22, y_top - 34, width * 0.56, 30, 2, stroke=0, fill=1)
    c.setFillColor(INK)
    c.setFont("Sans-Bold", 6.6)
    c.drawCentredString(x + width / 2, y_top - 17, "ESP32-WROOM-32")
    c.setFont("Sans", 5.8)
    c.drawCentredString(x + width / 2, y_top - 26, "antena hacia arriba")
    c.setFillColor(colors.HexColor("#a0a7ad"))
    c.rect(x + width / 2 - 14, y_top - height - 6, 28, 12, stroke=0, fill=1)
    c.setFillColor(BOARD_TEXT)
    c.setFont("Sans", 6.2)
    c.drawCentredString(x + width / 2, y_top - height + 10, "USB")

    used = set(GPIO.values())
    pads: dict[str, tuple[float, float]] = {}
    for side, pins in (("left", layout.left), ("right", layout.right)):
        px = x if side == "left" else x + width
        for i, pin in enumerate(pins):
            y = first - i * PIN_PITCH
            hot = pin.gpio in used or pin.net is not None
            if pin.gpio in used:
                c.setFillColor(colors.HexColor("#3a6d55"))
                bw = width / 2 - 8
                c.rect(px + 4 if side == "left" else px - 4 - bw, y - 7, bw, 14, stroke=0, fill=1)
            c.setFillColor(HIGHLIGHT if hot else colors.HexColor("#d9a441"))
            c.setStrokeColor(INK)
            c.circle(px, y, 3.6, stroke=1, fill=1)
            label = pin.label
            gpio_note = f" · GPIO {pin.gpio}" if pin.gpio is not None and not pin.label.endswith(str(pin.gpio)) else ""
            c.setFillColor(BOARD_TEXT if not hot else colors.white)
            c.setFont("Sans-Bold" if hot else "Sans", 7.2)
            if side == "left":
                c.drawString(px + 8, y - 2.6, label + gpio_note)
            else:
                c.drawRightString(px - 8, y - 2.6, gpio_note.removeprefix(" · ") + (" · " if gpio_note else "") + label)
            if pin.gpio is not None:
                pads.setdefault(f"gpio{pin.gpio}", (px, y))
            if pin.net:
                pads[f"{pin.net}:{side}:{i}"] = (px, y)
    return pads


# --- Página de diagrama -------------------------------------------------------------------------------


def route(
    c: canvas.Canvas,
    pad: tuple[float, float],
    sensor: tuple[float, float],
    channel_x: float,
    color: colors.Color,
    dashed: bool = False,
) -> None:
    """Cable ortogonal: sale del pad de la placa, baja o sube por su canal y entra al terminal del sensor."""
    (bx, by), (sx, sy) = pad, sensor
    c.setStrokeColor(color)
    c.setLineWidth(1.5)
    if dashed:
        c.setDash(4, 2)
    path = c.beginPath()
    path.moveTo(bx, by)
    path.lineTo(channel_x, by)
    path.lineTo(channel_x, sy)
    path.lineTo(sx, sy)
    c.drawPath(path, stroke=1, fill=0)
    c.setDash()


def channels(wires: list[tuple[str, float, float]], near: float, step: float) -> dict[str, float]:
    """Asigna un canal vertical a cada cable sin cruces: los que suben, el de más arriba más cerca de la placa;
    los que bajan, el de más abajo más cerca."""
    up = sorted((w for w in wires if w[2] >= w[1]), key=lambda w: -w[1])
    down = sorted((w for w in wires if w[2] < w[1]), key=lambda w: w[1])
    out: dict[str, float] = {}
    for group in (up, down):
        for i, (key, _, _) in enumerate(group):
            out[key] = near + i * step
    return out


def diagram_page(c: canvas.Canvas, layout: BoardLayout, number: int) -> None:
    page_frame(c, f"Diagrama de conexiones · {layout.title}", number)
    top = PAGE_H - MARGIN - 34
    para(
        c,
        layout.subtitle + ". Vista desde el lado de los componentes, antena arriba y USB abajo.",
        MARGIN,
        top + 12,
        520,
        SMALL,
    )

    board_w, board_x = 150, PAGE_W / 2 - 75
    board_top = top - 8
    pads = draw_board(c, layout, board_x, board_top, board_w)

    # Sensores de la izquierda, apilados en el mismo orden que sus pines en la placa (sin cruces).
    left_x = MARGIN + 6
    y = board_top
    left_wires: list[tuple[str, float, float]] = []
    left_ends: dict[str, tuple[float, float, SensorPin, bool]] = {}
    for s in LEFT_SENSORS:
        ys = draw_sensor(c, s, left_x, y, pads_right=True)
        for pin in s.pins:
            sx, sy = left_x + SENSOR_W, ys[pin.name]
            if pin.target in NETS:
                if pin.name == "DATA":
                    continue
                net_flag(c, pin.target, sx + 3, sy, +1)
            else:
                bx, by = pads[f"gpio{GPIO[pin.target]}"]
                left_wires.append((pin.target, by, sy))
                left_ends[pin.target] = (sx, sy, pin, s.optional)
        y -= sensor_height(s) + 12
    near_left = board_x - 56
    chans = channels(left_wires, near_left, -11)
    for key, (sx, sy, pin, optional) in left_ends.items():
        route(c, pads[f"gpio{GPIO[key]}"], (sx + 3, sy), chans[key], pin.color or INK, dashed=optional)
        if key == "dht":
            # Resistencia de 10 kΩ entre DATA y 3V3 (si el módulo no la trae).
            nx = sx + 52
            dot(c, nx, sy, DHT_C)
            resistor(c, nx, sy, nx, sy + 26, "10 kΩ", DHT_C)
            net_flag(c, "3V3", nx, sy + 26, +1)

    # Lado derecho: JSN-SR04T con el divisor de tensión del ECHO.
    jsn_x = PAGE_W - MARGIN - SENSOR_W - 6
    echo_by = pads[f"gpio{GPIO['echo']}"][1]
    jsn_top = echo_by + SENSOR_HEAD + 4 + 40
    ys = draw_sensor(c, JSN, jsn_x, jsn_top, pads_right=False)
    for pin in JSN.pins:
        if pin.target in NETS:
            net_flag(c, pin.target, jsn_x - 3, ys[pin.name], -1)
    right_wires = [(k, pads[f"gpio{GPIO[k]}"][1], ys[k.upper()]) for k in ("echo", "trig")]
    chans = channels(right_wires, board_x + board_w + 60, 12)
    ey = ys["ECHO"]
    r1_end, node = jsn_x - 56, jsn_x - 70
    resistor(c, jsn_x - 3, ey, r1_end, ey, "R1 = 1 kΩ", ECHO_C)
    c.setStrokeColor(ECHO_C)
    c.line(r1_end, ey, node, ey)
    dot(c, node, ey, ECHO_C)
    resistor(c, node, ey, node, ey + 34, "R2 = 2 kΩ", ECHO_C, label_left=True)
    net_flag(c, "GND", node, ey + 34, +1)
    route(c, pads[f"gpio{GPIO['echo']}"], (node, ey), chans["echo"], ECHO_C)
    route(c, pads[f"gpio{GPIO['trig']}"], (jsn_x - 3, ys["TRIG"]), chans["trig"], TRIG_C)

    # Redes de alimentación en la placa.
    for key, (px, py) in pads.items():
        if ":" in key:
            name, side, _ = key.split(":")
            net_flag(c, name, px - 4 if side == "left" else px + 4, py, -1 if side == "left" else +1)

    # LED de estado.
    lx, ly = pads[f"gpio{GPIO['led']}"]
    c.setStrokeColor(MUTED)
    c.setLineWidth(0.8)
    c.setDash(2, 2)
    c.line(lx + 4, ly, lx + 46, ly)
    c.setDash()
    c.setFillColor(INK)
    c.setFont("Sans-Bold", 7.4)
    c.drawString(lx + 50, ly + 1, "LED de estado")
    c.setFont("Sans", 6.8)
    c.setFillColor(MUTED)
    c.drawString(lx + 50, ly - 8, "integrado (V1) o externo + 330 Ω a GND")

    # Notas al pie del diagrama.
    notes = [
        "<b>Conecte por el número de GPIO impreso en la placa, no por la posición:</b> "
        "el orden de los pines cambia entre modelos y clones.",
        "Las etiquetas <font color='#c53030'><b>3V3</b></font>, <font color='#dd6b20'><b>5V</b></font> y <b>GND</b> "
        "son la misma red en todo el diagrama: todas las tierras se unen. "
        "* CSB y SDO solo existen en algunos módulos BME280 (CSB a 3V3 fuerza I²C; SDO a GND fija la dirección 0x76).",
        *layout.notes,
    ]
    para(c, " ".join(notes), PAGE_W / 2 + 95, MARGIN + 92, PAGE_W / 2 - 95 - MARGIN, SMALL)


# --- Páginas de texto ---------------------------------------------------------------------------------


def cover_page(c: canvas.Canvas) -> None:
    page_frame(c, "Diagramado del hardware de la estación IoT", 1)
    y = PAGE_H - MARGIN - 34
    col_w = (PAGE_W - 2 * MARGIN - 24) / 2
    y = para(
        c,
        "Guía para instalar una estación nueva o continuar el desarrollo del hardware. La estación se basa en un "
        "<b>ESP32</b> (módulo ESP32-WROOM-32) con lógica de <b>3,3 V</b>; sirve la placa de <b>30 pines</b> "
        "(DevKit V1) o la de <b>38 pines</b> (DevKitC) <b>sin cambiar el firmware</b>: "
        "todos los pines usados existen en "
        f"ambas. Pines tomados de <font face='Mono'>firmware/include/config.h</font> (firmware {FIRMWARE_VERSION}); "
        f"documento generado el {date.today():%d/%m/%Y}.",
        MARGIN,
        y,
        PAGE_W - 2 * MARGIN,
    )
    y -= 12
    para(c, "Resumen de conexiones", MARGIN, y, col_w, H2)
    rows = [
        ["Sensor", "Terminal", "ESP32", "Notas"],
        ["BME280 (I²C)", "VIN / GND", "3V3 / GND", "Dirección 0x76"],
        ["", "SDA / SCL", f"GPIO {GPIO['sda']} / GPIO {GPIO['scl']}", "Cable de menos de ~1 m"],
        ["", "CSB* / SDO*", "3V3 / GND", "*Si el módulo los tiene"],
        ["DHT11 / DHT22", "VCC / GND", "3V3 / GND", ""],
        ["", "DATA", f"GPIO {GPIO['dht']}", "10 kΩ de DATA a 3V3 si no la trae"],
        ["Pluviómetro de balancín", "T1 / T2", f"GPIO {GPIO['rain']} / GND", "Pull-up interno; 100 nF opcional a GND"],
        ["JSN-SR04T (nivel)", "5V / GND", "VIN (5 V) / GND", ""],
        ["", "TRIG", f"GPIO {GPIO['trig']}", ""],
        ["", "ECHO", f"GPIO {GPIO['echo']} por divisor", "R1 = 1 kΩ, R2 = 2 kΩ (baja 5 V a 3,3 V)"],
        ["Sensor de niebla (opcional)", "OUT", f"GPIO {GPIO['fog']}", "Analógico, máx. 3,3 V; -DHAS_FOG_SENSOR=1"],
        ["LED de estado", "—", f"GPIO {GPIO['led']}", "Integrado en la placa de 30 pines"],
    ]
    table(c, rows, MARGIN, y - 20, [96, 62, 82, col_w - 240])

    x2 = MARGIN + col_w + 24
    para(c, "Materiales por estación", x2, y, col_w, H2)
    bom = [
        ["Cant.", "Componente", "Uso"],
        ["1", "ESP32 DevKit V1 (30 pines) o DevKitC (38 pines), ESP32-WROOM-32, 4 MB", "Controlador y Wi-Fi"],
        ["1", "BME280 (no BMP280: no mide humedad)", "Temperatura, humedad y presión"],
        ["1", "DHT11 o DHT22 (el firmware reconoce ambos)", "Respaldo de temperatura y humedad"],
        ["1", "Pluviómetro de balancín con interruptor reed", "Volumen de agua captada"],
        ["1", "JSN-SR04T (sensor ultrasónico impermeable)", "Nivel del tanque"],
        ["1", "Sensor de niebla analógico (opcional)", "Presencia de niebla"],
        ["1 + 1 + 1", "Resistencias de 10 kΩ, 1 kΩ y 2 kΩ (1/4 W)", "Pull-up del DHT y divisor del ECHO"],
        ["1", "Condensador de 100 nF (opcional)", "Filtro del pluviómetro"],
        ["1", "Fuente de 5 V, 1 A mínimo (USB o VIN)", "Alimentación"],
        ["—", "Caja estanca, abrigo meteorológico ventilado, cable y conectores para exterior", "Protección en campo"],
    ]
    table(c, bom, x2, y - 20, [40, col_w - 150, 110])

    para(
        c,
        "<b>Antes de instalar:</b> cargue y asigne la versión del firmware en el sistema "
        "(Firmware de estaciones) y haga la "
        "primera instalación por USB desde el navegador; la clave de la estación se envía directo al ESP32 y nunca se "
        "muestra. Registre en «Dispositivos y sensores» los sensores con los códigos de la página 4.",
        MARGIN,
        MARGIN + 66,
        PAGE_W - 2 * MARGIN,
        SMALL,
    )


def details_page(c: canvas.Canvas, number: int) -> None:
    page_frame(c, "Detalles, verificación y registro en el sistema", number)
    top = PAGE_H - MARGIN - 34
    col_w = (PAGE_W - 2 * MARGIN - 24) / 2

    y = para(c, "Divisor de tensión del ECHO (JSN-SR04T)", MARGIN, top, col_w, H2)
    # Esquema del divisor.
    ox, oy = MARGIN + 30, y - 34
    c.setFillColor(INK)
    c.setFont("Sans-Bold", 8)
    c.drawRightString(ox - 6, oy - 3, "ECHO")
    resistor(c, ox, oy, ox + 90, oy, "R1 = 1 kΩ", ECHO_C)
    c.setStrokeColor(ECHO_C)
    c.line(ox + 90, oy, ox + 170, oy)
    dot(c, ox + 120, oy, ECHO_C)
    c.setFillColor(INK)
    c.drawString(ox + 176, oy - 3, f"GPIO {GPIO['echo']}")
    resistor(c, ox + 120, oy, ox + 120, oy - 44, "R2 = 2 kΩ", ECHO_C)
    net_flag(c, "GND", ox + 120, oy - 44, +1)
    y = para(
        c,
        "El JSN-SR04T alimentado con 5 V devuelve un pulso de 5 V y los pines del ESP32 admiten como máximo 3,3 V: "
        "5 V × 2 / (1 + 2) = 3,3 V. Sin el divisor el pin se daña con el tiempo.",
        MARGIN,
        oy - 60,
        col_w,
        SMALL,
    )
    y = para(c, "Pines que no se deben usar", MARGIN, y - 10, col_w, H2)
    y = para(
        c,
        "GPIO 0, 5, 12 y 15 definen el modo de arranque; GPIO 6 a 11 son de la memoria flash interna "
        "(en la placa de 38 "
        "pines aparecen como CLK, SD0–SD3 y CMD). GPIO 34 a 39 son solo de entrada y no tienen pull-up. Si cambia una "
        "conexión, cambie también <font face='Mono'>config.h</font>, cargue una versión nueva del firmware y vuelva a "
        "generar este documento.",
        MARGIN,
        y,
        col_w,
    )
    y = para(c, "Instalación en campo", MARGIN, y - 10, col_w, H2)
    para(
        c,
        "• BME280 y DHT en un abrigo meteorológico ventilado, <b>fuera</b> de la caja del ESP32 y sin sol directo "
        "(dentro de una caja cerrada el prototipo marcó picos de ~46 °C).<br/>"
        "• Cable I²C de menos de ~1 m; para el DHT a más de ~5 m use la resistencia de 10 kΩ (o 4,7 kΩ).<br/>"
        "• Conectores protegidos de la humedad: la niebla condensa en todo.<br/>"
        "• Pluviómetro: el firmware descarta pulsos separados por menos de 50 ms; si hay rebotes, 100 nF entre "
        f"GPIO {GPIO['rain']} y GND.<br/>"
        "• El servidor debe tener IP fija: la estación envía a una dirección fija.",
        MARGIN,
        y,
        col_w,
    )

    x2 = MARGIN + col_w + 24
    y = para(c, "Verificación al encender", x2, top, col_w, H2)
    y = para(
        c,
        "Con el monitor serie a 115200 baudios (<font face='Mono'>pio device monitor</font>) debe verse "
        "<font face='Mono'>BME280: ok, DHT11: ok</font>. El comando <font face='Mono'>sensores</font> muestra qué "
        "direcciones I²C responden y si el DHT contesta. En Titicachi (~3100 m) la presión debe rondar los "
        "<b>690 hPa</b>. Un sensor ausente nunca detiene la estación: su lectura se envía como null.",
        x2,
        y,
        col_w,
    )
    y = table(
        c,
        [
            ["Mensaje", "Qué revisar"],
            ["BME280: no detectado", "SDA y SCL no invertidos, alimentación, SDO a GND (0x76)"],
            ["BME280: ok (BMP280, sin humedad)", "Se compró un BMP280: la humedad sale del DHT"],
            ["DHT11: no detectado", f"Cable de datos en GPIO {GPIO['dht']} y resistencia de 10 kΩ"],
        ],
        x2,
        y - 6,
        [140, col_w - 140],
    )
    y = para(c, "Registro en el sistema", x2, y - 14, col_w, H2)
    y = para(
        c,
        "En «Dispositivos y sensores», la estación debe tener estos sensores; el firmware envía las lecturas con "
        "estos códigos:",
        x2,
        y,
        col_w,
    )
    table(
        c,
        [
            ["Código", "Tipo de sensor", "Modelo"],
            ["temp", "Temperatura del aire", "BME280 (respaldo DHT)"],
            ["hum", "Humedad relativa", "BME280 (respaldo DHT)"],
            ["pres", "Presión atmosférica", "BME280"],
            ["vol", "Volumen de agua captada", "Pluviómetro de balancín"],
            ["nivel", "Nivel de almacenamiento", "JSN-SR04T"],
            ["niebla", "Presencia de niebla (opcional)", "Sensor analógico"],
        ],
        x2,
        y - 6,
        [60, 150, col_w - 210],
    )


def main() -> None:
    self_check()
    OUTPUT.parent.mkdir(parents=True, exist_ok=True)
    c = canvas.Canvas(str(OUTPUT), pagesize=(PAGE_W, PAGE_H), invariant=1)
    c.setTitle("Diagramado del hardware de la estación IoT")
    # Sin metadatos de autor ni de la herramienta (ReportLab escribe «anonymous» y su nombre por defecto).
    c.setAuthor("")
    c.setCreator("")
    c.setProducer("")
    c.setSubject(f"Conexiones del ESP32 (30 y 38 pines), firmware {FIRMWARE_VERSION}")
    cover_page(c)
    c.showPage()
    diagram_page(c, DEVKIT_V1_30, 2)
    c.showPage()
    diagram_page(c, DEVKITC_38, 3)
    c.showPage()
    details_page(c, 4)
    c.showPage()
    c.save()
    print(f"PDF generado: {OUTPUT.relative_to(ROOT)}")


if __name__ == "__main__":
    main()
