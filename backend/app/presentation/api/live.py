"""Avisos en tiempo real del estado de estaciones, sensores y mediciones (WebSocket).

Cada proceso de la API revisa el estado cada pocos segundos mientras tenga navegadores conectados y
les avisa qué cambió (`{"tipo": "cambio", "temas": [...]}`); el navegador vuelve a pedir esos datos por la
API REST. Así funciona con varios procesos (uvicorn --workers) sin intermediarios como Redis.
"""

import asyncio
import contextlib
import logging
from collections.abc import Callable, Iterator
from typing import Any
from urllib.parse import urlsplit

from fastapi import APIRouter, WebSocket, WebSocketDisconnect
from fastapi.concurrency import run_in_threadpool
from sqlalchemy.orm import Session

from app.business.services.live_service import LiveStateService, StationState, changed_topics
from app.core.config import get_settings
from app.data.database import get_session

router = APIRouter(tags=["Tiempo real"])
logger = logging.getLogger(__name__)

CHECK_SECONDS = 2.0
PING_SECONDS = 25.0  # mantiene viva la conexión a través de Nginx (proxy_read_timeout 60 s)
# Cada cuánto se vuelve a validar la sesión de cada navegador conectado: si se cerró, expiró, se desactivó el
# usuario o se restableció su contraseña, deja de recibir avisos.
REVALIDATE_SECONDS = 30.0
POLICY_VIOLATION = 1008


class LiveHub:
    def __init__(self) -> None:
        self.clients: dict[WebSocket, str] = {}  # navegador → token de su sesión
        self.task: asyncio.Task[None] | None = None

    async def join(self, websocket: WebSocket, token: str, sessions: Callable[[], Iterator[Session]]) -> None:
        self.clients[websocket] = token
        if self.task is None or self.task.done():
            self.task = asyncio.create_task(self._watch(sessions))

    def leave(self, websocket: WebSocket) -> None:
        self.clients.pop(websocket, None)

    async def _send(self, message: dict[str, Any]) -> None:
        for websocket in list(self.clients):
            try:
                await websocket.send_json(message)
            except Exception:  # noqa: BLE001 - un navegador que se fue no debe afectar al resto
                self.clients.pop(websocket, None)

    async def _revalidate(self, sessions: Callable[[], Iterator[Session]]) -> None:
        """Cierra (1008) las conexiones cuya sesión ya no es válida o perdió el permiso."""
        for websocket, token in list(self.clients.items()):
            try:
                allowed = await run_in_threadpool(
                    _with_session, sessions, lambda service, token=token: service.can_watch(token)
                )
            except Exception:  # noqa: BLE001 - p. ej. la base reiniciándose: se revisa en la próxima vuelta
                logger.exception("No se pudo revalidar una sesión del WebSocket")
                continue
            if not allowed:
                self.clients.pop(websocket, None)
                with contextlib.suppress(Exception):
                    await websocket.close(code=POLICY_VIOLATION)

    async def _watch(self, sessions: Callable[[], Iterator[Session]]) -> None:
        previous: StationState | None = None
        idle = 0.0
        since_validation = 0.0
        while self.clients:
            if since_validation >= REVALIDATE_SECONDS:
                since_validation = 0.0
                await self._revalidate(sessions)
                if not self.clients:
                    break
            try:
                current = await run_in_threadpool(_snapshot, sessions)
            except Exception:  # noqa: BLE001 - p. ej. la base reiniciándose: se reintenta
                logger.exception("No se pudo revisar el estado de las estaciones")
                current = previous
            topics = changed_topics(previous, current) if previous and current else []
            previous = current
            if topics:
                idle = 0.0
                await self._send({"tipo": "cambio", "temas": topics})
            elif idle >= PING_SECONDS:
                idle = 0.0
                await self._send({"tipo": "ping"})
            await asyncio.sleep(CHECK_SECONDS)
            idle += CHECK_SECONDS
            since_validation += CHECK_SECONDS


hub = LiveHub()


def _with_session[T](sessions: Callable[[], Iterator[Session]], use: Callable[[LiveStateService], T]) -> T:
    generator = sessions()
    db = next(generator)
    try:
        return use(LiveStateService(db))
    finally:
        generator.close()


def _snapshot(sessions: Callable[[], Iterator[Session]]) -> StationState:
    return _with_session(sessions, lambda service: service.snapshot())


def same_origin(websocket: WebSocket) -> bool:
    """El WebSocket no está sujeto a CORS: se acepta solo desde páginas del propio sistema (mismo equipo).

    Se compara el nombre del equipo, no el puerto: detrás de Nginx la cabecera Host llega sin él.
    Un cliente sin cabecera Origin (no es un navegador) igual necesita una sesión válida.
    """
    origin = websocket.headers.get("origin")
    if not origin:
        return True
    host = websocket.headers.get("host", "")
    return urlsplit(origin).hostname == urlsplit(f"//{host}").hostname


@router.websocket("/ws/estaciones")
async def stations_live(websocket: WebSocket) -> None:
    # Misma fuente de sesiones que el resto de la API (en las pruebas, la base de pruebas).
    sessions = websocket.app.dependency_overrides.get(get_session, get_session)
    token = websocket.cookies.get(get_settings().session_cookie_name)
    if (
        not token
        or not same_origin(websocket)
        or not await run_in_threadpool(_with_session, sessions, lambda service: service.can_watch(token))
    ):
        await websocket.close(code=POLICY_VIOLATION)
        return
    await websocket.accept()
    await hub.join(websocket, token, sessions)
    try:
        while True:  # el navegador no envía nada; esto detecta el cierre
            await websocket.receive_text()
    except WebSocketDisconnect:
        pass
    finally:
        hub.leave(websocket)
        with contextlib.suppress(Exception):
            await websocket.close()
