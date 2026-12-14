"""Genera arquitectura.drawio: componentes, actividades, despliegue y mapa navegacional en estilo StarUML.

Componentes, despliegue y la actividad de predicción se dibujan aquí desde cero según el código actual
(routers, servicios, compose.yaml, firmware y servicio de predicción). Las actividades de inicio de sesión,
firmware y cierre de periodo se copian de uml_atina.drawio sin su título interno (el título va en el pie de
figura, APA) y con los textos al día. Después exporta cada página a png/arquitectura/.

Uso (desde la raíz del repositorio):
    python3 docs/diagramas/generar_arquitectura.py
"""

from __future__ import annotations

import copy
import html
import os
import subprocess
import xml.etree.ElementTree as ET
from pathlib import Path

from ajustar_letra import ajustar

HERE = Path(__file__).resolve().parent
OUT = HERE / "arquitectura.drawio"
PNG = HERE / "png" / "arquitectura"

FONT = "fontFamily=Arial;fontColor=#000000;"
LINE = "strokeColor=#000000;strokeWidth=1;"
BOX = f"html=1;whiteSpace=wrap;fillColor=#FFFFFF;{LINE}{FONT}fontSize=11;"


class Page:
    def __init__(self, name: str, fs: int = 11, fd: int = 10) -> None:
        self.name = name
        self.cells: list[str] = []
        self.n = 0
        # Letra de los nombres (fs) y de los detalles y rótulos de las líneas (fd).
        self.fs, self.fd = fs, fd
        self.box = f"{BOX}fontSize={fs};"

    def _id(self) -> str:
        self.n += 1
        return f"c{self.n}"

    def vertex(self, value: str, x: float, y: float, w: float, h: float, style: str, parent: str = "1") -> str:
        cid = self._id()
        self.cells.append(f'<mxCell id="{cid}" value="{html.escape(value, quote=True)}" style="{style}" vertex="1" '
                          f'parent="{parent}"><mxGeometry x="{x}" y="{y}" width="{w}" height="{h}" as="geometry"/>'
                          "</mxCell>")
        return cid

    def edge(self, src: str, dst: str, label: str = "", style: str = "", points: list[tuple[float, float]] = ()) -> str:
        cid = self._id()
        pts = "".join(f'<mxPoint x="{x}" y="{y}"/>' for x, y in points)
        self.cells.append(
            f'<mxCell id="{cid}" value="{html.escape(label, quote=True)}" style="html=1;rounded=0;{LINE}{FONT}'
            f'fontSize={self.fd};labelBackgroundColor=#FFFFFF;endSize=10;{style}" edge="1" parent="1" source="{src}" '
            f'target="{dst}"><mxGeometry relative="1" as="geometry"><Array as="points">{pts}</Array></mxGeometry>'
            "</mxCell>")
        return cid

    # --- Elementos UML ---------------------------------------------------------------------------------------

    def package(self, name: str, x: float, y: float, w: float, h: float) -> str:
        tab = len(name) * self.fs * 0.62 + 24
        return self.vertex(name, x, y, w, h, f"shape=folder;tabWidth={tab};tabHeight={round(self.fs * 1.8)};tabPosition=left;{self.box}"
                           "align=left;verticalAlign=top;spacingLeft=8;spacingTop=-1;fontStyle=1;")

    def component(self, name: str, detail: str, x: float, y: float, w: float = 230, h: float = 62,
                  stereotype: str = "component") -> str:
        # Sin estereotipo queda solo el icono de componente (UML 2 admite cualquiera de los dos).
        label = (f"«{stereotype}»<br>" if stereotype else "") + f"<b>{html.escape(name)}</b>" + (
            f"<br><font style=\"font-size:{self.fd}px\">{html.escape(detail)}</font>" if detail else "")
        cid = self.vertex(label, x, y, w, h, f"{self.box}verticalAlign=top;spacingTop=2;spacingRight=18;")
        # Icono de componente de UML 2 en la esquina superior derecha, como en StarUML.
        self.vertex("", x + w - 22, y + 6, 14, 16, f"shape=module;jettyWidth=6;jettyHeight=3;{self.box}")
        return cid

    def actor(self, name: str, x: float, y: float) -> str:
        return self.vertex(name, x, y, 30, 56, f"shape=umlActor;verticalLabelPosition=bottom;verticalAlign=top;{self.box}"
                           "outlineConnect=0;labelBackgroundColor=#FFFFFF;")

    def node(self, name: str, x: float, y: float, w: float, h: float, stereotype: str = "device",
             align: str = "center") -> str:
        label = f"«{stereotype}»<br><b>{html.escape(name)}</b>"
        return self.vertex(label, x, y, w, h, f"shape=cube;size=12;direction=south;{self.box}verticalAlign=top;"
                           f"spacingTop=14;spacingLeft=-12;align={align};spacingRight=24;")

    def artifact(self, name: str, detail: str, x: float, y: float, w: float = 200, h: float = 50) -> str:
        label = f"«artifact»<br><b>{html.escape(name)}</b>" + (f"<br><font style=\"font-size:{self.fd}px\">"
                                                               f"{html.escape(detail)}</font>" if detail else "")
        return self.vertex(label, x, y, w, h, f"shape=note;size=12;{self.box}verticalAlign=top;spacingTop=2;")

    def database(self, name: str, detail: str, x: float, y: float, w: float = 150, h: float = 80) -> str:
        label = f"«database»<br><b>{html.escape(name)}</b><br><font style=\"font-size:{self.fd}px\">{html.escape(detail)}</font>"
        return self.vertex(label, x, y, w, h, f"shape=cylinder3;size=10;boundedLbl=1;{self.box}verticalAlign=middle;")

    def note(self, text: str, x: float, y: float, w: float, h: float) -> str:
        return self.vertex(text, x, y, w, h, f"shape=note;size=12;{self.box}align=left;verticalAlign=top;spacingLeft=6;spacingRight=16;"
                           f"fontSize={self.fd};")

    def action(self, text: str, x: float, y: float, w: float = 250, h: float = 46) -> str:
        return self.vertex(text, x, y, w, h, f"rounded=1;arcSize=30;{self.box}fontSize={self.fd};")

    def decision(self, text: str, x: float, y: float, w: float = 150, h: float = 64) -> str:
        return self.vertex(text, x, y, w, h, f"rhombus;{self.box}fontSize={self.fd};")

    def initial(self, x: float, y: float) -> str:
        return self.vertex("", x, y, 26, 26, f"ellipse;fillColor=#000000;{LINE}")

    def final(self, x: float, y: float) -> str:
        return self.vertex("", x, y, 26, 26, f"ellipse;shape=doubleEllipse;fillColor=#000000;{LINE}margin=4;")

    def flow(self, src: str, dst: str, guard: str = "", points: list[tuple[float, float]] = ()) -> str:
        return self.edge(src, dst, guard, "endArrow=open;endFill=0;edgeStyle=orthogonalEdgeStyle;", points)

    def use(self, src: str, dst: str, label: str = "«use»", points: list[tuple[float, float]] = ()) -> str:
        return self.edge(src, dst, label, "endArrow=open;endFill=0;dashed=1;", points)

    def link(self, src: str, dst: str, label: str = "", points: list[tuple[float, float]] = ()) -> str:
        return self.edge(src, dst, label, "endArrow=none;", points)

    def xml(self) -> str:
        body = '<mxCell id="0"/><mxCell id="1" parent="0"/>' + "".join(self.cells)
        return (f'<diagram id="{self.name}" name="{html.escape(self.name)}"><mxGraphModel grid="0" page="0" '
                f'math="0" shadow="0"><root>{body}</root></mxGraphModel></diagram>')


# --- Diagrama de componentes ----------------------------------------------------------------------------------


def components() -> Page:
    # Cinco columnas y letra de 15 px: entra en una página horizontal con letra de ~7,6 pt.
    p = Page("Componentes", fs=15, fd=15)
    pad, cw, gap, rh = 12, 240, 12, 86
    col = [pad + i * (cw + gap) for i in range(5)]
    full = 2 * pad + 5 * cw + 4 * gap
    top = 0
    user = p.actor("Usuario", col[0] + cw / 2 - 15, top)
    esp = p.actor("Estación ESP32", col[2] + cw / 2 - 15, top)
    p.note("Reglas de arquitectura: los routers no tienen lógica de negocio ni SQL; los servicios aplican las "
           "reglas y la auditoría; solo la API accede a PostgreSQL y el frontend solo usa la API REST.", col[3], top,
           2 * cw + gap, 84)
    py = 112
    pres = p.package("Presentación", 0, py, full, 34 + 2 * rh + gap + pad)
    r1, r2 = py + 34, py + 34 + rh + gap
    spa = p.component("Frontend React (SPA)", "consume la API REST y el WebSocket", col[0], r1, cw, rh, "")
    p.component("API de seguridad", "auth · users · admin · catalogs", col[1], r1, cw, rh, "")
    infra = p.component("API de infraestructura e IoT", "infrastructure · measurements · firmware", col[2], r1, cw, rh, "")
    p.component("Tiempo real (WebSocket)", "live: /ws/estaciones", col[3], r1, cw, rh, "")
    p.component("API de análisis y reportes", "reports · analysis · ml", col[4], r1, cw, rh, "")
    p.component("Esquemas y dependencias", "Pydantic · sesión · RBAC · clave del dispositivo", col[0], r2, cw, rh, "")
    p.component("API de procesos", "incidents · relocations", col[1], r2, cw, rh, "")
    p.component("API de inventario y mantenimiento", "inventory · maintenance", col[2], r2, cw, rh, "")
    p.component("API técnica", "backups · health", col[3], r2, cw, rh, "")
    ly = py + 34 + 2 * rh + gap + pad + 30
    logic = p.package("Lógica de negocio", 0, ly, full, 34 + 2 * rh + gap + pad)
    r1, r2 = ly + 34, ly + 34 + rh + gap
    p.component("Seguridad", "Auth · User · Role · Recovery · Audit", col[0], r1, cw, rh, "")
    p.component("IoT y mediciones", "Device · Sensor · Ingestion · Measurement · LiveState", col[1], r1, cw, rh, "")
    p.component("Infraestructura y firmware", "Catalog · FogCollectorOverview · Firmware", col[2], r1, cw, rh, "")
    p.component("Procesos", "Incident · AutoIncident · Relocation · Notification", col[3], r1, cw, rh, "")
    ml = p.component("Predicción ML", "ProvisionalPrediction · PredictionHistory · features · inference", col[4],
                     r1, cw, rh, "")
    p.component("Inventario y mantenimiento", "Inventory · InventoryPeriod · Maintenance", col[0], r2, cw, rh, "")
    p.component("Reportes y análisis", "Report (catálogo, gráficos, renderers) · Analysis", col[1], r2, cw, rh, "")
    p.component("Reglas de negocio", "conexión · mediciones · contraseñas · firmware · personas · estadística",
                col[2], r2, cw, rh, "")
    p.component("Respaldos y salud", "Backup · Health", col[3], r2, cw, rh, "")
    dy = ly + 34 + 2 * rh + gap + pad + 30
    data = p.package("Acceso a datos", 0, dy, 2 * pad + 4 * cw + 3 * gap, 34 + 66 + pad)
    alembic = p.component("Migraciones Alembic", "esquema versionado", col[0], dy + 34, cw, 66, "")
    models = p.component("Modelos ORM", "44 tablas · 9 módulos", col[1], dy + 34, cw, 66, "")
    repos = p.component("Repositorios SQLAlchemy", "una clase por agregado", col[2], dy + 34, cw, 66, "")
    database = p.component("Sesión y motor", "database.py · bloqueos asesores", col[3], dy + 34, cw, 66, "")
    art = p.artifact("modelo_titicachi-0.2.0.joblib", "backend/artifacts (solo lectura)", col[4] - 6, dy - 22,
                     cw + 18, 62)
    pg = p.database("PostgreSQL 16", "red interna", col[4] + 44, dy + 46, cw - 64, 76)
    # Los rótulos de las dos llegadas van al costado de la línea para no tapar el nombre del actor.
    p.use(user, spa, "")
    p.edge(esp, infra, "", "endArrow=open;endFill=0;dashed=1;")
    lab = f"{p.box}text;align=left;verticalAlign=middle;strokeColor=none;fillColor=none;"
    p.vertex("HTTPS", col[0] + cw / 2 + 36, 84, 120, 22, lab)
    p.vertex("HTTP/JSON + clave del dispositivo", col[2] + cw / 2 + 36, 84, 270, 22, lab)
    p.edge(pres, logic, "«use»", f"endArrow=open;endFill=0;dashed=1;exitX={(col[4] + cw / 2) / full};exitY=1;"
           f"entryX={(col[4] + cw / 2) / full};entryY=0;")
    p.edge(logic, data, "«use»", "endArrow=open;endFill=0;dashed=1;exitX=0.4;exitY=1;entryX=0.5;entryY=0;")
    p.edge(ml, art, "«carga»", "endArrow=open;endFill=0;dashed=1;exitX=0.5;exitY=1;entryX=0.5;entryY=0;")
    p.use(repos, models, "")
    p.use(repos, database, "")
    p.use(alembic, models, "")
    p.edge(database, pg, "SQL", "endArrow=open;endFill=0;dashed=1;exitX=1;exitY=0.85;entryX=0;entryY=0.5;"
           "exitPerimeter=0;entryPerimeter=0;")
    bottom = dy + 34 + 66 + pad + 22
    p.use(alembic, pg, "«migra»", [(col[0] + cw / 2, bottom), (col[4] + cw / 2, bottom)])
    return p


# --- Diagrama de despliegue -----------------------------------------------------------------------------------


def deployment() -> Page:
    # Vertical para la página carta: equipos de los usuarios y estación arriba, servidor abajo.
    p = Page("Despliegue", fs=15, fd=14)
    cw, gap, rh, vgap = 270, 30, 84, 50
    ox = 20 + 12                        # borde izquierdo del entorno Docker
    a, b = ox + 16, ox + 16 + cw + gap  # columnas dentro de Docker
    server_w = 16 * 2 + 2 * cw + gap + 12 + 40
    p.node("PC o celular de la institución", 0, 0, 300, 170)
    nav = p.component("Navegador web", "SPA React (sin Internet)", a, 60, cw - 30, rh, "executionEnvironment")
    p.node("Estación ESP32", 330, 0, server_w - 330, 312)
    p.note("Sensores: BME280 (temperatura, humedad y presión), DHT11/DHT22 de respaldo, pluviómetro de balancín o "
           "caudalímetro (volumen, por pulsos), JSN-SR04T (nivel del tanque) y sensor de niebla.", 350, 66,
           server_w - 380, 120)
    fw = p.component("Firmware (PlatformIO)", "configuración en NVS · cola LittleFS · OTA", 350, 202,
                     server_w - 380, rh, "executionEnvironment")
    sy = 360
    # Títulos a la derecha: las dos conexiones entran por la izquierda sin cruzar el texto.
    p.node("Servidor local institucional (IP fija)", 0, sy, server_w, 82 + 4 * rh + 3 * vgap + 40,
           align="right")
    p.vertex("«executionEnvironment»<br><b>Docker Compose</b> (restart: unless-stopped)", ox, sy + 62,
             2 * 16 + 2 * cw + gap, 46 + 4 * rh + 3 * vgap + 16,
             f"{p.box}verticalAlign=top;spacingTop=4;align=right;spacingRight=10;")
    rows = [sy + 62 + 46 + i * (rh + vgap) for i in range(4)]
    web = p.component("web: Nginx", "443 HTTPS (navegadores) · 80 solo /api/v1/iot (estaciones)", a, rows[0], cw, rh)
    cert = p.artifact("Certificado de la institución", "deployment/certs", b, rows[0] + 10, cw, 64)
    api = p.component("api: FastAPI + Uvicorn", "2 procesos · migra al iniciar · revisiones periódicas", a, rows[1],
                      cw, rh)
    model = p.artifact("modelo_titicachi-0.2.0.joblib", "artifacts (solo lectura)", b, rows[1] + 10, cw, 64)
    db = p.database("db: PostgreSQL 16", "solo red interna", a + 35, rows[2] - 4, cw - 70, rh + 8)
    vol = p.artifact("volumen pgdata", "datos de PostgreSQL", b, rows[2] + 10, cw, 64)
    bkp = p.component("backup: pg_dump 16", "backup-loop.sh · 3 políticas", a, rows[3], cw, rh)
    backups = p.artifact("./backups", "usuarios · lecturas · sistema (gzip)", b, rows[3] + 10, cw, 64)
    p.edge(nav, web, "HTTPS 443 (LAN)", "endArrow=none;exitX=0.3;exitY=1;entryX=0.25;entryY=0;")
    turn = sy - 25
    p.edge(fw, web, "HTTP 80 · JSON (Wi-Fi LAN)", "endArrow=none;exitX=0.5;exitY=1;entryX=0.85;entryY=0;",
           [(350 + (server_w - 380) / 2, turn), (a + cw * 0.85, turn)])
    # (la entrada a 0.85 del ancho de Nginx queda a la izquierda de los títulos alineados a la derecha)
    p.edge(web, api, "HTTP 8000 (red interna)", "endArrow=none;exitX=0.5;exitY=1;entryX=0.5;entryY=0;")
    p.edge(api, db, "SQL 5432", "endArrow=none;exitX=0.5;exitY=1;entryX=0.5;entryY=0;")
    p.edge(bkp, db, "pg_dump", "endArrow=none;exitX=0.5;exitY=0;entryX=0.5;entryY=1;")
    for src, dst in ((web, cert), (api, model), (db, vol), (bkp, backups)):
        p.edge(src, dst, "", "endArrow=open;endFill=0;dashed=1;exitX=1;exitY=0.5;entryX=0;entryY=0.5;")
    p.note("Solo Nginx publica puertos. La API y PostgreSQL no son accesibles desde los equipos de los usuarios; "
           "las estaciones envían a la IP fija del servidor.", 0, sy + 82 + 4 * rh + 3 * vgap + 60, server_w, 56)
    return p


# --- Actividad: predicción del volumen ------------------------------------------------------------------------


def prediction_activity() -> Page:
    p = Page("Actividad - Predicción")
    cx = 300
    start = p.initial(cx - 13, 10)
    a1 = p.action("Cada 30 min (o a pedido de un usuario con permiso): elegir el día D+1 (hoy)", cx - 125, 60)
    d0 = p.decision("¿Existe el modelo vigente?", cx - 75, 135)
    no_model = p.action("Responder «modelo no disponible»", cx + 160, 144, 220, 46)
    f0 = p.final(cx + 420, 154)
    a2 = p.action("Bloquear el registro (bloqueo asesor de PostgreSQL) y registrar la versión del modelo", cx - 125,
                  225)
    a3 = p.action("Por cada estación activa: ¿ya hay predicción de esa estación, día y versión?", cx - 125, 300)
    d1 = p.decision("¿Ya existe?", cx - 75, 375)
    reuse = p.action("Conservarla (nunca se reescribe)", cx + 160, 384, 220, 46)
    a4 = p.action("Armar el día base D (ayer, hora de Bolivia) solo con lecturas hasta el cierre de D", cx - 125, 465)
    a5 = p.action("Completar lo no medido con la climatología del artefacto y marcarlo como «completado»", cx - 125,
                  540)
    a6 = p.action("Estimar el volumen de D+1 con el único modelo (litros por m² × área de malla)", cx - 125, 615)
    a7 = p.action("Guardar la predicción: fecha, variables, faltantes, resultado, versión y estado", cx - 125, 690)
    d2 = p.decision("¿Quedan estaciones?", cx - 75, 765)
    a8 = p.action("Registrar en auditoría (si la pidió un usuario) y confirmar", cx - 125, 855)
    end = p.final(cx - 13, 935)
    a9 = p.action("Comparar real vs. estimado cuando exista el volumen medido del día", cx + 160, 855, 220, 46)
    p.flow(start, a1)
    p.flow(a1, d0)
    p.flow(d0, no_model, "[no]")
    p.flow(no_model, f0)
    p.flow(d0, a2, "[sí]")
    p.flow(a2, a3)
    p.flow(a3, d1)
    p.flow(d1, reuse, "[sí]")
    p.flow(d1, a4, "[no]")
    p.flow(a4, a5)
    p.flow(a5, a6)
    p.flow(a6, a7)
    p.flow(a7, d2)
    p.flow(reuse, d2, "", [(cx + 270, 797)])
    p.flow(d2, a3, "[sí]", [(cx - 160, 797), (cx - 160, 323)])
    p.flow(d2, a8, "[no]")
    p.flow(a8, end)
    p.use(a8, a9, "")
    p.note("Modelo provisional titicachi-0.2.0: clima real de Titicachi (NASA POWER) y volumen estimado con la "
           "fórmula física de captación; se reentrena con el volumen medido por la estación.", cx + 320, 500, 230,
           96)
    return p


# --- Actividades copiadas de uml_atina.drawio -----------------------------------------------------------------

COPIED = {
    "M1 Inicio de sesión — Actividad": ("Actividad - Inicio de sesión", {}),
    "M2 Firmware ESP32 — Actividad": ("Actividad - Firmware", {
        "Iniciar sensores, WiFi y hora NTP local":
            "Iniciar sensores (BME280, DHT), Wi-Fi (reintento cada 15 s) y hora NTP del servidor local",
        "Eliminar de la cola lo confirmado":
            "Eliminar de la cola lo confirmado y aplicar el intervalo que indica el servidor",
        "Esperar el siguiente ciclo (200 ms)":
            "Tras muestrear, consultar actualización OTA; esperar el siguiente ciclo (200 ms)",
    }),
    "M6 Cierre de periodo — Actividad": ("Actividad - Cierre de periodo", {}),
}


def copied_pages() -> list[ET.Element]:
    source = ET.parse(HERE / "uml_atina.drawio").getroot()
    pages = []
    for diagram in source.iter("diagram"):
        if diagram.get("name") not in COPIED:
            continue
        name, replacements = COPIED[diagram.get("name")]
        page = copy.deepcopy(diagram)
        page.set("name", name)
        page.set("id", name)
        root = page.find("./mxGraphModel/root")
        for cell in list(root):
            geo = cell.find("mxGeometry")
            value = cell.get("value") or ""
            # El título y el subtítulo internos son los textos sueltos de la parte superior de la página.
            if geo is not None and float(geo.get("y", "0")) < 60 and "text" in (cell.get("style") or ""):
                root.remove(cell)
                continue
            for old, new in replacements.items():
                if old in value:
                    cell.set("value", value.replace(old, new))
        pages.append(page)
    return pages


# --- Mapa navegacional (frontend/src/app/navigation.ts y router.tsx) -----------------------------------------

NAV_GROUPS = [
    ("Monitoreo", [
        ("Resumen general", "/", "indicadores, series y exportación", "A · Dir · Doc · M"),
        ("Monitoreo en vivo", "/monitoreo", "estado de estaciones en tiempo real", "A · Dir · Doc · M"),
        ("Histórico de lecturas", "/historicos", "filtros por fecha, variable y estación", "A · Dir · Doc"),
    ]),
    ("Análisis y predicción", [
        ("Análisis estadístico", "/analisis", "descriptivos, correlación y tendencias", "A · Dir"),
        ("Estimación de volumen", "/estimacion", "predicción D+1 e historial real vs. estimado", "todos"),
    ]),
    ("Infraestructura IoT", [
        ("Atrapanieblas", "/atrapanieblas", "plano, ficha y edición (A)", "A · Dir · Doc · M"),
        ("Dispositivos y sensores", "/dispositivos", "estaciones, sensores y asignación (A)", "A · Dir · Doc · M"),
        ("Firmware de estaciones", "/firmware", "versiones, OTA y primera instalación USB", "A · M"),
    ]),
    ("Operación en campo", [
        ("Reportes de incidencia", "/incidencias", "reportar, atender y supervisar", "A · Dir · Doc · M"),
        ("Mantenimiento", "/mantenimiento", "historial y registro de trabajos", "A · Dir · M"),
        ("Reubicaciones", "/reubicaciones", "solicitar, atender y supervisar", "A · Dir · Doc · M"),
        ("Inventario IoT", "/inventario", "repuestos, periodos y movimientos (A)", "A · Dir · M"),
    ]),
    ("Administración", [
        ("Usuarios y permisos", "/usuarios", "alta, edición, roles y desactivación", "A"),
        ("Recuperaciones", "/recuperaciones", "aprobar o rechazar solicitudes", "A"),
        ("Auditoría", "/auditoria", "operaciones relevantes con filtros", "A"),
        ("Respaldos", "/respaldos", "frecuencia, retención y ejecución manual", "A"),
    ]),
]


def navigation_map() -> Page:
    p = Page("Mapa navegacional", fs=14, fd=14)
    w, gap, bh, pitch = 222, 16, 92, 104
    total = len(NAV_GROUPS) * w + (len(NAV_GROUPS) - 1) * gap
    screen = f"{p.box}rounded=0;"
    small = lambda t: f"<font style=\"font-size:{p.fd}px\">{t}</font>"
    login = p.vertex(f"<b>Inicio de sesión</b><br>{small('/login')}", total / 2 - w / 2, 0, w, 50, screen)
    rec = p.vertex(f"<b>Recuperación de cuenta</b><br>{small('/recuperar-cuenta')}", 0, 0, w, 50, screen)
    chg = p.vertex(f"<b>Cambiar contraseña temporal</b><br>{small('/cambiar-contrasena')}", total - w, 0, w, 50,
                   screen)
    p.flow(login, rec, "olvidó su contraseña")
    p.flow(login, chg, "contraseña temporal")
    main = p.vertex("<b>Estructura principal</b> (autenticado)<br>menú lateral por categorías según el rol · "
                    "campana de avisos · menú de usuario", 0, 100, total, 52, screen)
    p.flow(login, main, "credenciales válidas")
    for i, (group, items) in enumerate(NAV_GROUPS):
        x = i * (w + gap)
        head = p.vertex(f"<b>{group}</b>", x, 190, w, 34, screen)
        p.flow(main, head, "", [(x + w / 2, 171)])
        prev = head
        for j, (title, route, detail, roles) in enumerate(items):
            box = p.vertex(f"<b>{title}</b> {small(route)}<br>{small(f'{detail}<br>Roles: {roles}')}", x,
                           240 + j * pitch, w, bh, f"{screen}align=left;spacingLeft=6;verticalAlign=top;spacingTop=2;")
            p.link(prev, box)
            prev = box
    low = 240 + 4 * pitch + 10
    account = p.vertex("<b>Cuenta de usuario</b> (menú de usuario, todos los roles)<br>Mi perfil /perfil · Cambiar "
                       "contraseña · Cerrar sesión → /login", 0, low, 2 * w + gap, 64, f"{screen}align=left;spacingLeft=6;")
    p.flow(main, account, "", [(-25, 126), (-25, low + 32)])
    p.note("A: administrador · Dir: director · Doc: docente · M: mantenimiento. El menú solo oculta lo que el rol no "
           "puede usar; el backend vuelve a verificar cada permiso. La ficha del atrapanieblas abre su solicitud de "
           "reubicación e incidencias abiertas; la campana de avisos abre el reporte o la solicitud que lo originó.",
           2 * (w + gap), low, total - 2 * (w + gap), 64)
    return p


def main() -> None:
    generated = [components(), prediction_activity(), deployment(), navigation_map()]
    mxfile = ET.Element("mxfile", host="generar_arquitectura.py")
    by_name = {p.get("name"): p for p in copied_pages()}
    order = [generated[0], by_name["Actividad - Inicio de sesión"], by_name["Actividad - Firmware"], generated[1],
             by_name["Actividad - Cierre de periodo"], generated[2], generated[3]]
    for page in order:
        mxfile.append(ET.fromstring(page.xml()) if isinstance(page, Page) else page)
    ET.ElementTree(mxfile).write(OUT, encoding="utf-8")
    subprocess.run(["python3", str(HERE / "estilo_staruml.py"), str(OUT)], check=True)
    # Las actividades son altas: se agranda la letra y se separan en vertical para la página carta.
    ajustar(str(OUT), {"Actividad - Inicio de sesión": (1.45, 1, 1.15), "Actividad - Firmware": (1.6, 1, 1.3),
                       "Actividad - Predicción": (1.3, 1, 1), "Actividad - Cierre de periodo": (1.5, 1, 1.2)})
    PNG.mkdir(parents=True, exist_ok=True)
    env = {k: v for k, v in os.environ.items() if k != "ELECTRON_RUN_AS_NODE"}
    names = ["componentes", "actividad_inicio_sesion", "actividad_firmware", "actividad_prediccion",
             "actividad_cierre_periodo", "despliegue", "mapa_navegacional"]
    for i, name in enumerate(names, start=1):
        subprocess.run(["drawio", "-x", "-f", "png", "-p", str(i), "-s", "2", "-b", "12", "-o",
                        str(PNG / f"{name}.png"), str(OUT)], check=True, env=env, capture_output=True)
        print(PNG / f"{name}.png")


if __name__ == "__main__":
    main()
