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

HERE = Path(__file__).resolve().parent
OUT = HERE / "arquitectura.drawio"
PNG = HERE / "png" / "arquitectura"

FONT = "fontFamily=Arial;fontColor=#000000;"
LINE = "strokeColor=#000000;strokeWidth=1;"
BOX = f"html=1;whiteSpace=wrap;fillColor=#FFFFFF;{LINE}{FONT}fontSize=11;"


class Page:
    def __init__(self, name: str) -> None:
        self.name = name
        self.cells: list[str] = []
        self.n = 0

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
            f'fontSize=10;labelBackgroundColor=#FFFFFF;endSize=10;{style}" edge="1" parent="1" source="{src}" '
            f'target="{dst}"><mxGeometry relative="1" as="geometry"><Array as="points">{pts}</Array></mxGeometry>'
            "</mxCell>")
        return cid

    # --- Elementos UML ---------------------------------------------------------------------------------------

    def package(self, name: str, x: float, y: float, w: float, h: float) -> str:
        tab = len(name) * 7 + 24
        return self.vertex(name, x, y, w, h, f"shape=folder;tabWidth={tab};tabHeight=20;tabPosition=left;{BOX}"
                           "align=left;verticalAlign=top;spacingLeft=8;spacingTop=-1;fontStyle=1;")

    def component(self, name: str, detail: str, x: float, y: float, w: float = 230, h: float = 62,
                  stereotype: str = "component") -> str:
        label = f"«{stereotype}»<br><b>{html.escape(name)}</b>" + (f"<br><font style=\"font-size:10px\">"
                                                                    f"{html.escape(detail)}</font>" if detail else "")
        cid = self.vertex(label, x, y, w, h, f"{BOX}verticalAlign=top;spacingTop=2;spacingRight=18;")
        # Icono de componente de UML 2 en la esquina superior derecha, como en StarUML.
        self.vertex("", x + w - 22, y + 6, 14, 16, f"shape=module;jettyWidth=6;jettyHeight=3;{BOX}")
        return cid

    def actor(self, name: str, x: float, y: float) -> str:
        return self.vertex(name, x, y, 30, 56, f"shape=umlActor;verticalLabelPosition=bottom;verticalAlign=top;{BOX}"
                           "outlineConnect=0;")

    def node(self, name: str, x: float, y: float, w: float, h: float, stereotype: str = "device") -> str:
        label = f"«{stereotype}»<br><b>{html.escape(name)}</b>"
        return self.vertex(label, x, y, w, h, f"shape=cube;size=12;direction=south;{BOX}verticalAlign=top;"
                           "spacingTop=14;spacingLeft=-12;")

    def artifact(self, name: str, detail: str, x: float, y: float, w: float = 200, h: float = 50) -> str:
        label = f"«artifact»<br><b>{html.escape(name)}</b>" + (f"<br><font style=\"font-size:10px\">"
                                                               f"{html.escape(detail)}</font>" if detail else "")
        return self.vertex(label, x, y, w, h, f"shape=note;size=12;{BOX}verticalAlign=top;spacingTop=2;")

    def database(self, name: str, detail: str, x: float, y: float, w: float = 150, h: float = 80) -> str:
        label = f"«database»<br><b>{html.escape(name)}</b><br><font style=\"font-size:10px\">{html.escape(detail)}</font>"
        return self.vertex(label, x, y, w, h, f"shape=cylinder3;size=10;boundedLbl=1;{BOX}verticalAlign=middle;")

    def note(self, text: str, x: float, y: float, w: float, h: float) -> str:
        return self.vertex(text, x, y, w, h, f"shape=note;size=12;{BOX}align=left;verticalAlign=top;spacingLeft=6;spacingRight=16;"
                           "fontSize=10;")

    def action(self, text: str, x: float, y: float, w: float = 250, h: float = 46) -> str:
        return self.vertex(text, x, y, w, h, f"rounded=1;arcSize=30;{BOX}fontSize=10;")

    def decision(self, text: str, x: float, y: float, w: float = 150, h: float = 64) -> str:
        return self.vertex(text, x, y, w, h, f"rhombus;{BOX}fontSize=10;")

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
    p = Page("Componentes")
    col = [180, 430, 680, 930]
    pres = p.package("Presentación", 160, 20, 1010, 250)
    spa = p.component("Frontend React (SPA)", "consume la API REST y el WebSocket", col[0], 55, 230, 62)
    apis = [
        ("API de seguridad", "auth · users · admin · catalogs", col[1], 55),
        ("API de infraestructura e IoT", "infrastructure · measurements · firmware", col[2], 55),
        ("Tiempo real (WebSocket)", "live: /ws/estaciones", col[3], 55),
        ("API de procesos", "incidents · relocations", col[1], 135),
        ("API de inventario y mantenimiento", "inventory · maintenance", col[2], 135),
        ("API de análisis y reportes", "reports · analysis · ml", col[3], 135),
    ]
    api_ids = {name: p.component(name, detail, x, y) for name, detail, x, y in apis}
    p.component("Esquemas y dependencias", "Pydantic · sesión · RBAC · clave del dispositivo", col[0], 135)
    p.component("API técnica", "backups · health", col[0], 200, 230, 56)
    logic = p.package("Lógica de negocio", 160, 300, 1010, 250)
    services = [
        ("Seguridad", "Auth · User · Role · Recovery · Audit", col[0], 335),
        ("IoT y mediciones", "Device · Sensor · Ingestion · Measurement · LiveState", col[1], 335),
        ("Infraestructura y firmware", "Catalog · FogCollectorOverview · Firmware", col[2], 335),
        ("Procesos", "Incident · AutoIncident · Relocation · Notification", col[3], 335),
        ("Inventario y mantenimiento", "Inventory · InventoryPeriod · Maintenance", col[0], 415),
        ("Reportes y análisis", "Report (catálogo, gráficos, renderers) · Analysis", col[1], 415),
        ("Reglas de negocio", "conexión · mediciones · contraseñas · firmware · personas · estadística",
         col[2], 415),
        ("Predicción ML", "ProvisionalPrediction · PredictionHistory · features · inference", col[3], 415),
    ]
    svc = {name: p.component(name, detail, x, y, 230, 62) for name, detail, x, y in services}
    p.component("Respaldos y salud", "Backup · Health", col[0], 485, 230, 56)
    data = p.package("Acceso a datos", 160, 580, 1010, 120)
    alembic = p.component("Migraciones Alembic", "esquema versionado", col[0], 620)
    models = p.component("Modelos ORM", "43 tablas · 9 módulos", col[1], 620)
    repos = p.component("Repositorios SQLAlchemy", "una clase por agregado", col[2], 620)
    database = p.component("Sesión y motor", "database.py · bloqueos asesores", col[3], 620)
    pg = p.database("PostgreSQL 16", "red interna", 1230, 615)
    art = p.artifact("modelo_titicachi-0.2.0.joblib", "backend/artifacts (solo lectura)", 1200, 417, 240, 58)
    user = p.actor("Usuario", 60, 60)
    esp = p.actor("Estación ESP32", 1290, 60)
    # Dependencias entre capas y con el exterior.
    p.use(user, spa, "HTTPS")
    p.edge(esp, api_ids["API de infraestructura e IoT"], "HTTP/JSON + clave del dispositivo",
           "endArrow=open;endFill=0;dashed=1;entryX=0.5;entryY=0;", [(1305, 32), (795, 32)])
    # Dependencias entre capas: cada capa solo usa la de abajo.
    p.edge(pres, logic, "«use»", "endArrow=open;endFill=0;dashed=1;exitX=0.5;exitY=1;entryX=0.5;entryY=0;")
    p.edge(logic, data, "«use»", "endArrow=open;endFill=0;dashed=1;exitX=0.5;exitY=1;entryX=0.5;entryY=0;")
    p.use(svc["Predicción ML"], art, "«carga»")
    p.use(repos, models)
    p.use(repos, database)
    p.use(alembic, models)
    p.use(database, pg, "SQL (psycopg)")
    p.use(alembic, pg, "«migra»", [(295, 712), (1305, 712)])
    p.note("Reglas de arquitectura:<br>• Los routers no contienen lógica de negocio ni consultas SQL.<br>"
           "• Los servicios aplican las reglas y registran la auditoría.<br>• Solo la API accede a PostgreSQL; "
           "el frontend solo consume la API REST.", 160, 735, 520, 66)
    return p


# --- Diagrama de despliegue -----------------------------------------------------------------------------------


def deployment() -> Page:
    p = Page("Despliegue")
    p.node("PC o celular de la institución", 20, 140, 230, 170)
    nav = p.component("Navegador web", "SPA React (sin Internet)", 40, 210, 190, 62, "executionEnvironment")
    p.node("Servidor local institucional (IP fija)", 320, 20, 830, 560)
    p.vertex("«executionEnvironment»<br><b>Docker Compose</b> (restart: unless-stopped)", 345, 70, 780, 490,
             f"{BOX}verticalAlign=top;spacingTop=4;")
    web = p.component("web: Nginx", "443 HTTPS (navegadores) · 80 solo /api/v1/iot (estaciones)", 370, 150, 300, 62)
    api = p.component("api: FastAPI + Uvicorn", "2 procesos · migra al iniciar · revisiones periódicas", 760,
                      150, 300, 62)
    cert = p.artifact("Certificado de la institución", "deployment/certs", 370, 250, 300, 50)
    db = p.database("db: PostgreSQL 16", "solo red interna", 760, 280, 160, 84)
    model = p.artifact("modelo_titicachi-0.2.0.joblib", "artifacts (solo lectura)", 940, 250, 175, 56)
    bkp = p.component("backup: pg_dump 16", "backup-loop.sh · 3 políticas", 370, 330, 300, 62)
    backups = p.artifact("./backups", "usuarios · lecturas · sistema (gzip)", 370, 440, 300, 50)
    vol = p.artifact("volumen pgdata", "datos de PostgreSQL", 760, 440, 160, 50)
    p.node("Estación ESP32", 1200, 140, 260, 300)
    fw = p.component("Firmware (PlatformIO)", "configuración en NVS · cola LittleFS · OTA", 1215, 210, 230, 62,
                     "executionEnvironment")
    p.note("Sensores: BME280 (temperatura, humedad y presión), DHT11/DHT22 de respaldo, pluviómetro de "
           "balancín o caudalímetro (volumen, por pulsos), JSN-SR04T (nivel del tanque) y sensor de niebla.", 1215, 300, 230, 110)
    p.link(nav, web, "HTTPS 443 (LAN)")
    p.edge(fw, web, "HTTP 80 · JSON (Wi-Fi LAN)", "endArrow=none;entryX=0.5;entryY=0;",
           [(1180, 241), (1180, 125), (520, 125)])
    p.link(web, api, "HTTP 8000 (red interna)")
    p.edge(api, db, "SQL 5432", "endArrow=none;exitX=0.3;exitY=1;entryX=0.5;entryY=0;")
    p.link(bkp, db, "pg_dump")
    p.use(web, cert, "")
    p.edge(api, model, "", "endArrow=open;endFill=0;dashed=1;exitX=0.85;exitY=1;entryX=0.5;entryY=0;")
    p.use(bkp, backups, "")
    p.use(db, vol, "")
    p.note("Solo Nginx publica puertos. La API y PostgreSQL no son accesibles desde los equipos de los usuarios; "
           "las estaciones envían a la IP fija del servidor.", 20, 600, 520, 50)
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
    p = Page("Mapa navegacional")
    w, gap = 210, 20
    total = len(NAV_GROUPS) * w + (len(NAV_GROUPS) - 1) * gap
    screen = f"{BOX}rounded=0;fontSize=11;"
    login = p.vertex("<b>Inicio de sesión</b><br><font style=\"font-size:10px\">/login</font>", total / 2 - 105, 20,
                     w, 46, screen)
    rec = p.vertex("<b>Recuperación de cuenta</b><br><font style=\"font-size:10px\">/recuperar-cuenta</font>", 0, 20,
                   w, 46, screen)
    chg = p.vertex("<b>Cambiar contraseña temporal</b><br><font style=\"font-size:10px\">/cambiar-contrasena"
                   "</font>", total - w, 20, w, 46, screen)
    p.flow(login, rec, "olvidó su contraseña")
    p.flow(login, chg, "contraseña temporal")
    main = p.vertex("<b>Estructura principal</b> (autenticado)<br>menú lateral por categorías según el rol · "
                    "campana de avisos · menú de usuario", 0, 110, total, 50, screen)
    p.flow(login, main, "credenciales válidas")
    for i, (group, items) in enumerate(NAV_GROUPS):
        x = i * (w + gap)
        head = p.vertex(f"<b>{group}</b>", x, 200, w, 30, screen)
        p.flow(main, head, "", [(x + w / 2, 180)])
        prev = head
        for j, (title, route, detail, roles) in enumerate(items):
            box = p.vertex(f"<b>{title}</b> <font style=\"font-size:10px\">{route}</font><br>"
                           f"<font style=\"font-size:10px\">{detail}<br>Roles: {roles}</font>", x, 250 + j * 76,
                           w, 62, f"{screen}align=left;spacingLeft=6;verticalAlign=top;spacingTop=4;")
            p.link(prev, box)
            prev = box
    account = p.vertex("<b>Cuenta de usuario</b> (menú de usuario, todos los roles)<br>Mi perfil /perfil · Cambiar "
                       "contraseña · Cerrar sesión → /login", 0, 580, 450, 46, f"{screen}align=left;spacingLeft=6;")
    p.flow(main, account, "", [(-25, 135), (-25, 603)])
    p.note("A: administrador · Dir: director · Doc: docente · M: mantenimiento. El menú solo oculta lo que el rol no "
           "puede usar; el backend vuelve a verificar cada permiso. La ficha del atrapanieblas abre su solicitud de "
           "reubicación e incidencias abiertas; la campana de avisos abre el reporte o la solicitud que lo originó.",
           480, 580, total - 480, 60)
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
