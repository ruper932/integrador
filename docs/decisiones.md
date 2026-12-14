# Decisiones técnicas

Registro de decisiones tomadas durante la implementación. Cada una puede revisarse.

## Arquitectura

- Monolito modular FastAPI en tres capas: `presentation` (routers y esquemas Pydantic),
  `business` (servicios, reglas), `data` (modelos y repositorios SQLAlchemy).
- Los servicios reciben un `RequestContext` (usuario, IP) para autorizar y auditar.
- Cada operación de escritura es una transacción: si una regla falla, nada se guarda
  (por ejemplo, un mantenimiento sin stock suficiente no deja registros parciales).

## Identificadores

- Enteros autoincrementales para entidades; UUID para `batch_id` y `message_id` de mediciones.

## Seguridad

- **Contraseñas**: `hashlib.scrypt` (biblioteca estándar) con sal aleatoria. No se añadió
  una dependencia externa de hashing.
- **Sesiones**: token aleatorio de 256 bits en cookie `HttpOnly`, `SameSite=Strict`, `path=/api`.
  En la base solo se guarda su HMAC-SHA256 con `SECRET_KEY`, con expiración y revocación.
  El token nunca llega a JavaScript, por lo que no se guarda en `localStorage`.
- **API keys de dispositivos**: mismo esquema (HMAC), se muestran una sola vez y pueden rotarse.
- Bloqueo temporal tras 5 intentos fallidos (15 min); mensaje de error genérico.
- La IP del cliente solo se toma de `X-Real-IP` si `TRUST_PROXY_HEADERS=true` (detrás de Nginx).
- Rol complementario `mantenimiento` para otorgar a un director/docente el permiso de registrar
  mantenimientos sin darle otros permisos.

## Usuarios: modelo normalizado

- `users` guarda solo lo necesario para autenticarse. Los datos personales están en
  `user_profiles` (1:1): nombres, apellido paterno, apellido materno, CI (número, complemento y
  departamento de expedición), correo institucional, correo personal, celular, dirección y cargo.
- La formación académica está en `user_degrees` (1:N: una persona puede tener varios títulos), con
  catálogos de `academic_levels` (bachiller, técnico, maestro/a normalista, licenciatura,
  maestría…), `institutions` (instituciones de egreso) y `positions` (cargo en el CEA).
- El nombre completo no se almacena: se deriva del perfil.
- Reglas: al menos un apellido; CI numérico de 4 a 10 dígitos, único junto con su complemento;
  celular de Bolivia de 8 dígitos que inicia en 6 o 7; correo institucional único. Los nombres se
  guardan con mayúscula inicial y los correos en minúsculas.
- El catálogo inicial de instituciones está orientado a La Paz (UMSA, UPEA, ESFM “Simón Bolívar”,
  “Warisata”, “Santiago de Huata”, entre otras). Conviene que la institución lo revise; el
  administrador puede agregar instituciones desde el formulario de usuario.
- La auditoría registra qué campos del perfil cambiaron, no sus valores (CI o celular).
- **Fecha de nacimiento** obligatoria al guardar un perfil: la persona debe tener al menos 18 años
  (y no más de 100). En la base admite NULL solo para perfiles anteriores al cambio; el perfil se
  considera incompleto sin ella.
- **Año de egreso coherente con la edad**: cada nivel académico tiene una edad mínima de egreso
  (`academic_levels.min_graduation_age`): bachiller 16, técnico auxiliar 17, técnico medio 18,
  técnico superior 19, maestro/a normalista y licenciatura 21, diplomado y especialidad 22,
  maestría 23, doctorado 25. Se compara por año (año de egreso − año de nacimiento). Son valores
  razonables según la duración habitual de los estudios en Bolivia; conviene que la institución
  los revise. Al cambiar la fecha de nacimiento se revalidan los títulos ya registrados.
- La migración copió el nombre existente de cada usuario al perfil antes de eliminar
  `users.full_name`; el usuario `admin` quedó con el perfil incompleto (falta CI, apellido y celular).

## Inventario periódico

- Se combina el **sistema periódico** con el control de stock que exige `AGENTS.md` (no se permite
  una salida mayor al stock disponible):
  1. Se abren periodos (mes, trimestre o gestión) sin superposición de fechas.
  2. Al final del periodo se registra el conteo físico de cada repuesto.
  3. Al cerrar, la diferencia entre lo contado y el saldo según registros genera un ajuste
     (`ajuste_sobrante` o `ajuste_faltante`), fechado al final del periodo y trazable.
  4. Se congelan los saldos (`inventory_period_balances`); el periodo cerrado no admite movimientos
     ni conteos. Los periodos se cierran en orden y solo después de su fecha final.
- Cada movimiento tiene **fecha efectiva** (`occurred_at`) y fecha de registro (`created_at`).
- **Valorización por costo promedio ponderado** del periodo:
  (valor inicial + valor de las entradas) / (cantidad inicial + cantidad de las entradas). El
  costo unitario (Bs) se registra en las entradas; si alguna entrada no tiene costo (p. ej. una
  donación), el valor de ese repuesto queda como "sin costo" en lugar de inventarse.
- Reportes de inventario (CSV, Excel y PDF): resumen valorizado del periodo, planilla y acta de
  conteo físico con líneas de firma, kardex por repuesto, movimientos, consumo por mantenimiento y
  stock actual.

## Reportes de incidencia y flujo de mantenimiento

- Roles: `observador` se renombró a `docente` y `director_docente` a `director` (cambio pedido por el
  usuario; `AGENTS.md` describe aún los roles originales). La migración renombra, por lo que los
  usuarios conservan sus asignaciones. El docente obtuvo `infraestructura.consultar` para indicar
  qué estación falla, y `mantenimiento` dejó de ser un rol solo complementario.
- El **estado del reporte no se guarda**: se deriva del mantenimiento que lo atiende (`abierto` si no
  tiene; si no, `aceptado`, `en_progreso` o `finalizado`). Así no puede haber dos estados
  contradictorios.
- Aceptar un reporte crea el mantenimiento (`maintenance_records`) con el técnico como responsable.
  Los detalles del trabajo (dispositivo, tipo, descripción, estado final) se completan al finalizar;
  una restricción CHECK impide un mantenimiento `finalizado` incompleto. Los registros directos
  (sin reporte) se crean ya finalizados y los existentes quedaron así en la migración.
- Las etapas se recorren en orden (aceptado → en progreso → finalizado) y solo las avanza el
  personal asignado. La fecha de realización es la del momento de finalizar.
- Los repuestos se descuentan al finalizar, en la misma transacción: si falta stock, el
  mantenimiento sigue en progreso y no queda nada a medias.
- Un docente solo ve sus propios reportes; un reporte ajeno responde 404 (no revela que existe).
- **Avisos internos** (`notifications`): sin correo, SMS ni servicios externos. El frontend consulta
  al servidor local cada 30 s. Se avisa al personal con `incidencias.atender` cuando se abre un
  reporte y a quien lo reportó en cada etapa. Los avisos se marcan como leídos; no se eliminan.
- El reporte de exportación «Mantenimientos» incluye solo los finalizados y el número de reporte.

## Módulo de atrapanieblas

- Pantalla «Atrapanieblas» (permiso `infraestructura.consultar`), inspirada en la versión anterior del
  sistema (Proyecto Integrador I), que no se modificó: código, nombre, ubicación (latitud, longitud y
  altitud), malla (área y tipo), **orientación** (nueva columna opcional) y fecha de instalación.
- Integración con IoT mediante `GET /api/v1/fog-collectors/overview`: estaciones asociadas y su última
  comunicación, captación de los últimos 7 días, rendimiento (L/m²·día), nivel del tanque, reportes de
  incidencia abiertos y último mantenimiento.
- El **estado no se guarda**: se deriva de las estaciones: inactivo, sin estación IoT, en mantenimiento
  (estación en mantenimiento o incidencia en atención), sin datos recientes (todas las estaciones
  activas desactualizadas) u operativo.
- Ubicación en un **plano esquemático** (SVG) a partir de las coordenadas, con norte y escala
  aproximada; no usa mapas en línea, porque el sistema debe funcionar sin Internet.
- La edición (administrador) usa los endpoints existentes de atrapanieblas y ubicaciones.

## Reportes por módulo

- No hay una pantalla de reportes aparte: cada módulo tiene su botón «Exportar reporte» con los
  reportes y filtros que le corresponden (histórico de lecturas y resumen general, dispositivos,
  inventario, mantenimiento, reportes de incidencia, usuarios y auditoría). El botón solo aparece si
  el rol puede generar alguno de esos reportes.
- **Análisis estadístico** (`GET /api/v1/analysis`, pantalla «Análisis estadístico»): reúne para un
  periodo (y, opcionalmente, un atrapanieblas o dispositivo) la captación total y diaria (promedio,
  mediana, desviación estándar), la captación por atrapanieblas, la estadística de cada variable
  ambiental, la correlación de Pearson entre el volumen diario y cada variable, la calidad de las
  lecturas, los tiempos de atención de los reportes de incidencia, los mantenimientos y los
  repuestos más usados. Los días sin datos no se cuentan como cero. Lo consulta quien puede generar
  reportes (director y administrador) y cada sección exige además el permiso de su módulo.
- La correlación se presenta como asociación, no como causa; se informa el número de días usados.
- Gráficos del análisis (Recharts, ya instalado): captación diaria en barras, línea o acumulado con
  media móvil de 7 días y línea de la media; histograma de la captación diaria (regla de Sturges);
  barras divergentes de correlación (clic para elegir la variable) vinculadas a un diagrama de
  dispersión con recta de tendencia; barras horizontales para atrapanieblas, calidad, incidencias y
  mantenimientos. Todos tienen información al pasar el cursor y la opción «Ver tabla».
- Polos de la correlación: terracota (positiva) y glicina oscurecida (negativa), validados para
  daltonismo y contraste en claro y oscuro; la dirección de la barra y el valor rotulado también
  indican el signo, así que el color no es la única señal.

- El catálogo de reportes (`app/business/services/report_catalog.py`) es la única fuente de
  verdad: para cada reporte define su módulo, el permiso que exige (además de
  `reportes.generar`) y los filtros que admite, marcando los obligatorios. El backend lo usa para
  autorizar y describir los filtros; el frontend arma el formulario con `GET /api/v1/reports/catalog`
  y solo envía los filtros del reporte elegido.
- Módulos: monitoreo IoT y volumen (volumen, variable, mediciones, estado de las estaciones),
  inventario (stock, movimientos, resumen del periodo, conteo, kardex, consumo), mantenimiento,
  reportes de incidencia, y usuarios y auditoría.
- Los reportes de usuarios (datos personales) y de auditoría exigen `usuarios.gestionar` y
  `auditoria.consultar`, por lo que solo el administrador los genera; el director genera el resto.
- Cada archivo lista en su encabezado los filtros aplicados con nombres legibles (no
  identificadores), y la auditoría de `reporte.exportar` guarda los filtros usados.
- Las listas de personas para filtrar (responsables, quienes reportaron, usuarios de auditoría) se
  obtienen de `GET /api/v1/reports/filter-options`, sin dar acceso a la gestión de usuarios.
  Incluyen cuentas desactivadas, porque los reportes son históricos.
- Los códigos de error de filtros obligatorios ya publicados se conservan (`variable_requerida`,
  `periodo_requerido`, `repuesto_requerido`).
- PDF: ancho de columnas según el contenido (sin cortar palabras del encabezado) y letra menor en
  reportes con muchas columnas.

## Módulo provisional de estimación (ML)

- A pedido del usuario, un módulo **provisional** usa el único modelo (`sim-0.1.0`, entrenado con datos
  simulados) con las lecturas reales de las estaciones conectadas. Está marcado en el código
  (`PROVISIONAL` en `app/business/ml/prediction_service.py`) y en la interfaz; no sustituye las fases
  9–11 ni ocupa sus rutas (`/predictions`).
- Horizonte, el mismo de la simulación: volumen del día D+1 con el día D completo. Con datos en vivo,
  D es ayer y se estima hoy; se muestra junto a lo captado hoy hasta el momento y a la media de 7 días,
  que en la simulación fue igual o mejor que el modelo.
- Las estimaciones se calculan al consultar y **no se guardan**: registrar predicciones (tablas
  `ml_models`/`predictions`) y compararlas con el volumen real queda para el modelo de producción.
- El volumen se normaliza al área de malla de entrenamiento (40 m²): en los datos sintéticos el volumen
  es proporcional al área.
- scikit-learn se fija en la misma versión del entrenamiento: un artefacto de joblib de otra versión
  se rechaza en lugar de dar resultados silenciosamente distintos.

## Carga de firmware (OTA)

- Las estaciones se actualizan **por la red local, por pedido del propio ESP32** (HTTPUpdate de
  Arduino): consultan `GET /api/v1/iot/firmware` con su credencial; el servidor no "empuja" nada.
  Se eligió frente a programar por USB desde el navegador porque las estaciones están en el campo y
  porque no requiere tecnologías nuevas (sin Web Serial ni esptool-js).
- La versión se **lee del archivo** (marca `ATINA-FW:<versión>;`) para que coincida siempre con la
  que informa el ESP32 y no haya bucles de reinstalación.
- La imagen se guarda en PostgreSQL y entra en los respaldos. Se verifica que sea una imagen de
  ESP32 y que quepa en una ranura OTA de la tabla de particiones por defecto (1,25 MB).
- Integridad: el ESP32 verifica el MD5 de la imagen. **Limitación:** la descarga va por HTTP sin
  firma, igual que el resto de la comunicación IoT del proyecto. Alguien con acceso a la red local
  podría interceptarla; para evitarlo haría falta firmar las imágenes (Secure Boot u OTA firmada).
- No hay retroceso automático si una versión arranca pero funciona mal: por eso conviene asignarla
  primero a una estación de prueba. Se puede volver atrás asignando la versión anterior.

## Mediciones

- **Volumen captado: incremental.** Cada lectura son los litros captados desde la anterior. Las
  series y totales suman lecturas válidas; nunca se suman valores acumulados.
- Variables instantáneas (temperatura, humedad, nivel…) se promedian por intervalo.
- Calidad de lectura: `valida`, `sin_dato` (`null`), `fuera_de_rango`, `unidad_invalida`, `invalida`.
  Las lecturas con observación se guardan para trazabilidad, pero nunca como válidas
  (restricciones CHECK en PostgreSQL). Las lecturas de sensores no asociados o con fecha futura
  se rechazan sin guardarse.
- Fechas en UTC con zona horaria obligatoria; las agrupaciones por día/semana/mes usan
  `America/La_Paz`.
- Un dispositivo pierde la conexión cuando pasan 3 intervalos de envío más 60 s sin comunicarse (con envío
  cada 30 s, 2,5 min), con `DEVICE_STALE_MINUTES` (30 min) como tope. Antes era un plazo fijo de 30 min y
  solo Monitoreo lo notaba antes; desde el 2026-11-24 la regla es única
  (`backend/app/business/rules/connection.py`) y la usan todos los módulos.

## Inventario

- El stock actual se mantiene en `inventory_items.current_stock` y se modifica solo mediante
  movimientos, con bloqueo de fila (`SELECT … FOR UPDATE`). Cada movimiento guarda stock antes/después.
- `salida_mantenimiento` solo la genera el módulo de mantenimiento.

## Frontend: sistema visual (DESIGN.md)

- La estética la dicta `DESIGN.md` (estilo «Visual», editorial): fondo crema `#f6f6f4`, tarjetas
  blancas con bordes finos `#d0d0c8`, tinta negra, neutros oliva-salvia, superficie carbón `#2c2c26`
  para el único botón relleno y el amarillo resaltador `#fff347` solo como marca decorativa (trazos de
  2–4 px: barra del ítem activo del menú y marca del encabezado de cada página).
- Tipografía: Fraunces (sustituto libre de la serif editorial, peso 300) solo para titulares grandes
  y cifras de los indicadores; IBM Plex Mono para toda la interfaz. Ambas instaladas como paquetes
  locales (sin CDN). Pesos máximos 500.
- Diseño plano: sin sombras ni degradados; radio de 3 px en botones, campos, etiquetas y navegación y
  de 8 px en tarjetas y diálogos. Botón secundario con borde negro de 1 px.
- Desviaciones deliberadas por legibilidad (WCAG AA): el texto de las etiquetas usa Olive Char
  (`#57584b`) y no Lichen (4,2:1 sobre Bone); los bordes de los campos usan `#8e8f7d` (≥ 3:1) en vez
  de Ash; el tracking del texto es -0,04 em en lugar de -0,067 em, porque más cerrado dificultaba la
  lectura de la monoespaciada; advertencias y errores usan ocre y terracota apagados, siempre con
  icono y texto.
- Gráficos: oliva `#5d6c14` para una serie; oliva / ocre (`#b98a3e`) para los polos de la
  correlación. Validados para daltonismo y contraste en claro y oscuro (los tonos salvia del
  documento se leen como gris y no distinguen series).
- `DESIGN.md` solo define el tema claro; el modo oscuro aplica la misma paleta sobre carbón.
- El menú lateral se ensanchó a 280 px: la monoespaciada es más ancha.
- A pedido del usuario: los botones de la barra superior y del menú lateral no tienen borde; al pasar
  el cursor se sombrean suavemente en los bordes (`--hover-shadow`, única sombra del sistema). La
  hamburguesa está dentro del menú lateral, en lugar del logo.
- Sin barra superior: arriba a la izquierda del menú lateral están la hamburguesa y los avisos; el
  bloque de perfil abajo a la izquierda abre el menú de usuario (mi perfil, cambiar contraseña, modo
  claro u oscuro, cerrar sesión). El estado del servidor queda en el recuadro del menú lateral. En el
  celular, donde el menú está oculto, un botón flotante arriba a la izquierda lo abre.
- El menú lateral desplegado se superpone al contenido: en escritorio se reserva solo el riel
  contraído (84 px), así el ancho de la página no cambia. Se cierra al navegar, con Escape o al hacer
  clic fuera (capa invisible: la página no se oscurece ni aclara), y ya no recuerda si quedó desplegado.
- Los reportes Excel y PDF usan los mismos tonos.

## Frontend

- Gráficos sin animación (equipos modestos; además evita un fallo de renderizado observado).
- Una serie por gráfico y un único eje Y.

## Estado del componente después de un mantenimiento

- El estado final de un mantenimiento (registro directo o al finalizar una incidencia) se aplica al sensor
  atendido, o al dispositivo si no se indicó sensor: «fuera de servicio» → `mantenimiento`, «reemplazado» →
  `inactivo`, «operativo» (con o sin observaciones) → `activo` solo si estaba en `mantenimiento`. Un componente
  `inactivo` lo reactiva el administrador, porque la unidad nueva conserva el código del sensor. Cada cambio se
  audita (`sensor.estado_por_mantenimiento` / `dispositivo.estado_por_mantenimiento`).
- La estimación provisional de ML sigue visible para cualquier usuario autenticado, por decisión del usuario.

## Primera instalación del ESP32 desde el navegador (2026-11-19, aprobado por el usuario)

- Se agrega `esptool-js` 0.7.0 (biblioteca oficial de Espressif, versión fija) para escribir el ESP32 por USB con
  Web Serial, sin instalar herramientas en la PC. Se descarga solo al usarla (no pesa en el resto del sistema) y
  funciona sin Internet (incluye sus propios cargadores).
- Web Serial exige página segura: Nginx sirve el sistema por **HTTPS (443)** con un certificado propio de la
  institución (`deployment/scripts/generar-certificado.sh`). El puerto **80** queda solo para las estaciones,
  que siguen enviando por HTTP; los navegadores se redirigen a HTTPS. `COOKIE_SECURE` pasa a `true`.
- Al instalar se emite una API key nueva (la anterior queda revocada) y el navegador la envía directo al ESP32 por
  el puerto serie: no se muestra ni se registra. La contraseña Wi-Fi tampoco se guarda en el servidor. La versión
  instalada queda asignada para que la actualización por red no la repita. Se audita
  `firmware.primera_instalacion` y `dispositivo.rotar_credencial`.
- Bootloader, particiones y boot_app0 se versionan en `backend/firmware_base/` (fijos para `espressif32@6.9.0`,
  `esp32dev`, particiones por defecto con dos ranuras OTA).

## Respaldos automáticos por política (2026-11-24)

- Tres respaldos en archivos distintos y con frecuencias propias, porque cambian a ritmos distintos:
  lecturas (las más voluminosas y frecuentes, cada 6 h), sistema (cada 12 h) y usuarios y administración
  (cada 24 h). Las tablas de cada uno están en `backup_policies.tables`; «sistema» (`*`) toma todas las
  demás, así una tabla nueva queda respaldada sin cambiar nada.
- El administrador ajusta frecuencia, «comprimir después de» y «eliminar después de» (o conservar siempre)
  desde el panel; los cambios se auditan. La configuración vive en la base y no en variables de entorno,
  para poder cambiarla sin reiniciar el servidor.
- Los archivos los genera el servicio `backup` (imagen `postgres:16`, mismo `pg_dump` que la base) y no la
  API, que no tiene cliente de PostgreSQL. Los recientes quedan sin comprimir (restauración rápida); los
  antiguos se comprimen con gzip (≈ 65–75 % menos espacio en las pruebas).
- Como las tablas de un respaldo referencian a las de otro, los tres se restauran juntos y por etapas
  (`restore-sets.sh`): estructura, datos, claves primarias e índices, y al final las claves foráneas.
- Ningún respaldo incluye `.env` ni claves: solo datos de la base.

## Firmware: lector propio del DHT (2026-11-19)

- La biblioteca de Adafruit lee el DHT con las interrupciones desactivadas y sin límite de tiempo real:
  con el sensor ausente o mal conectado, el vigilante del ESP32 lo reiniciaba en bucle. Se reemplazó por
  un lector propio (`firmware/src/dht_sensor.cpp`) con límite por pulso; un fallo solo deja `null`.
- El formato DHT11 o DHT22 se reconoce por el contenido: el sensor instalado, vendido como DHT11,
  responde en formato DHT22.

## Avisos en tiempo real por WebSocket (2026-11-25)

- Solo para el estado de estaciones, sensores y mediciones (`/api/v1/ws/estaciones`). Usa el soporte de
  WebSocket de FastAPI/Uvicorn (`websockets`, ya incluido en `uvicorn[standard]`): ninguna dependencia nueva.
- Sin intermediarios (Redis, MQTT…): cada proceso de la API compara cada 2 s, mientras tenga navegadores
  conectados, una huella del estado (estado y conexión de cada estación, estado de cada sensor y última
  lectura). Funciona igual con varios procesos (`--workers 2`) y detecta la pérdida de conexión, que no
  tiene ningún evento: es el paso del tiempo sin mediciones.
- El mensaje solo dice qué cambió (`{"tipo": "cambio", "temas": [...]}`); el navegador vuelve a pedir esos
  datos por la API REST. Así no se duplican permisos ni se envían datos por el WebSocket. Requiere sesión
  válida y permiso de ver estaciones o mediciones.
- Respaldo: si el WebSocket se corta, el navegador se reconecta (1 s → 30 s) y las pantallas siguen con su
  refresco de 30 s.

## Reconexión en 3 intentos y alarma automática (2026-11-25)

- La regla de conexión pasó de «3 intervalos + 60 s» (con envío cada 60 s, 4 min viéndose «en línea») a:
  intervalo + 10 s → «Reconectando» en 3 intentos de 15 s → «Sin conexión». Con envío cada 5/30/60 s se
  declara sin conexión a los 60/85/115 s.
- Al quedar sin conexión se abre una incidencia de prioridad alta (muestra la alarma) con todos los datos
  de la estación. Antes se abría recién a las 6 h; esa ventana se mantiene solo para estaciones que nunca
  se comunicaron (recién instaladas) y para reabrir un reporte finalizado si la estación sigue caída.
- La revisión de estaciones sin conexión corre cada 15 s (aparte de la de lecturas anómalas, cada 15 min).
- Las pantallas ya no calculan la conexión: muestran `connection` y `reconnect_attempt` del servidor.
- Firmware 0.3.5: el ESP32 reintenta el Wi-Fi cada 15 s (antes 30 s) y muestra el número de intento.

## Modelo de volumen con el clima real de Titicachi (2026-11-26)

- Confirmado por el usuario: horizonte D+1 (volumen de mañana con los datos al cierre de hoy) y variables
  de la estación (temperatura, humedad, presión, volumen y estacionalidad; sin viento ni niebla).
- Datos: NASA POWER horario 2015–2025 para Titicachi (−15,508°, −68,825°), fuente oficial y sin registro.
  ERA5-Land (Copernicus) queda como alternativa de mejor resolución, pero exige una cuenta.
- Como no hay volumen medido, el objetivo es la estimación física η · LWC · viento · área (≈ 1,8 L/m²/día,
  dentro de lo medido en atrapanieblas andinos). El modelo es provisional y se reentrena con el volumen real.
- Detalle y métricas: [modelo_titicachi.md](modelo_titicachi.md).

## Historial de predicciones (2026-11-26)

- Las predicciones se guardan (`ml_models`, `predictions`) con lo que exige AGENTS.md: fecha, variables usadas,
  resultado, versión del modelo y estado; además el origen (automática, solicitada o retrospectiva).
- Una por estación, día y versión: pedirla de nuevo devuelve la misma. Se registran todas las estaciones activas.
- Las retrospectivas usan solo lecturas anteriores al día predicho, para que el historial no tenga datos futuros.
- El error se calcula al terminar el día predicho (estimado − real); el resumen da error medio y tendencia.
- El rol docente recibe `predicciones.consultar` (AGENTS.md: director o docente consultan predicciones).

## Variables faltantes con la climatología y reporte de predicciones (2026-11-26)

- Pedido del usuario: mostrar la predicción ya, completando con el dataset elegido lo que falte.
- Lo que una estación no midió se toma de la climatología de Titicachi (media de NASA POWER 2015–2025 por día
  del año), guardada en el artefacto del modelo: funciona sin Internet y no usa datos futuros. Cada predicción
  guarda qué variables se completaron (`predictions.filled`, migración `9e4f6a3b7c25`) y la pantalla lo indica.
- La estimación en vivo lista todas las estaciones activas (antes, solo las conectadas en los últimos minutos):
  usa los datos hasta el cierre de ayer, así que no depende de la conexión de este momento.
- Nuevo reporte `predicciones` (módulo «Estimación de volumen»), exportable desde el historial con el periodo
  y la estación elegidos.

## CRISP-DM, análisis exploratorio y figuras del informe (2026-11-26)

- El desarrollo del modelo se documenta con las seis fases de CRISP-DM (`docs/aporte_ingenieril.md`,
  sección 8), la metodología que el informe ya presenta en el marco teórico (1.10.3).
- Fase 2 formalizada: `notebooks/titicachi/analisis_exploratorio.py` (calidad, descriptivas, climatología,
  correlaciones con datos de entrenamiento e importancia por permutación con la prueba).
- Figuras del informe en `docs/figuras/` (PNG 300 ppp, Arial, 16 cm), generadas por
  `notebooks/titicachi/graficos_informe.py`. Usa matplotlib, solo para producir figuras del documento: no
  forma parte del sistema ni de `backend/pyproject.toml`; se ejecuta con el Python del sistema.
- Normas de formato, APA 7 y redacción del informe reunidas en `docs/normas_documentacion.md`.

## Revisión del sistema y ML (2026-11-28)

- **Compatibilidad con Python 3.12.** La imagen Docker usa 3.12 y el desarrollo una versión más nueva, que
  evalúa las anotaciones de forma diferida. Un método llamado `list` tapaba `list[...]` en 3.12 y la API no
  arrancaba. Los módulos afectados usan `from __future__ import annotations`; una prueba analiza el código
  para que el patrón no vuelva.
- **WebSocket:** revalida la sesión cada 30 s y compara la cabecera `Origin` con el equipo (sin el puerto,
  porque Nginx reenvía `Host` sin él). Sigue sin transportar datos: solo avisa qué cambió.
- **Fechas de medición:** se rechazan las anteriores a 2024 (reloj sin sincronizar). No hay un límite de
  antigüedad reciente, porque una estación sin red reenvía su cola días después.
- **Exportaciones:** ningún texto se exporta como fórmula (CSV con apóstrofo delante según OWASP; Excel con
  celdas de texto).
- **Tareas periódicas con varios procesos:** el registro de predicciones usa un bloqueo de PostgreSQL
  (`pg_advisory_xact_lock`), igual que las incidencias automáticas.
- **Límites de fecha:** mantenimiento directo hasta 365 días atrás; predicciones retrospectivas hasta
  366 días (más atrás todo saldría de la climatología).


## Informes de mantenimiento al director (2026-12-03)

- El personal de mantenimiento envía un informe por periodo: elige las fechas, el sistema incluye los
  mantenimientos que esa persona finalizó en ese lapso (hora de Bolivia) y agrega sus observaciones.
  Sin mantenimientos finalizados en el periodo no se puede enviar.
- El informe guarda los identificadores de los mantenimientos incluidos (`maintenance_reports.record_ids`):
  un mantenimiento registrado después con fecha anterior no lo modifica.
- Permiso nuevo `mantenimiento.supervisar` (director y administrador): reciben el aviso y ven todos los
  informes. Envía quien tiene `mantenimiento.registrar`; cada técnico ve solo los suyos y un informe ajeno
  responde 404.
- El PDF reutiliza el reporte «Mantenimientos finalizados» (mismo detalle, resumen y gráficos) con el
  periodo, el autor y las observaciones en el encabezado. Enviar y descargar quedan en auditoría.
- La tabla queda en el respaldo «sistema», junto con `maintenance_records`.

## Actualización de firmware por Wi-Fi, inmediata o programada (2026-12-03)

- La pantalla de firmware tiene el botón «Actualizar por Wi-Fi»: versión, una o varias estaciones y cuándo
  (ahora o programada). Reemplaza al selector por estación, que asignaba la versión al cambiarlo sin
  confirmar. Cada fila tiene «Actualizar» y, si hay una pendiente, «Cancelar».
- Fecha programada: de 5 minutos a 90 días desde el momento de programarla, con zona horaria. Más de
  90 días suele ser un error de año y deja actualizaciones olvidadas. Se valida en el backend y en el
  formulario con la misma regla. Una programación sin versión se rechaza.
- El servidor sigue sin empujar nada: antes de la fecha no entrega la imagen. Para que «ahora» no espere
  la revisión horaria, la respuesta del lote lleva `firmware_update` y el firmware 0.3.6 consulta en
  ese mismo ciclo. Las estaciones con versiones anteriores ignoran el campo y se actualizan dentro de
  la hora: el cambio es compatible.
- Una estación sin conexión a la hora programada se actualiza cuando vuelve a comunicarse.
- Indicador del estado de cada estación: en espera, actualizando, sin confirmar (se reintentará) o
  actualizada, con la fecha en que terminó. «Actualizando» empieza cuando el ESP32 descarga la imagen
  (`firmware_download_started_at`) y termina cuando un lote informa la versión asignada
  (`firmware_updated_at`). Pasados 10 minutos sin esa confirmación se considera fallida y se reintenta, y
  durante esos 10 minutos no se le repite el aviso, para que una imagen defectuosa no se descargue en cada
  lote. El estado entra en la comparación del WebSocket, así que la pantalla cambia sola. Una
  actualización ya descargada no se puede cancelar desde la tabla.

## Informes de mantenimiento más descriptivos (2026-12-03)

- Al enviar, el formulario parte de los filtros aplicados en la pantalla de mantenimiento (periodo,
  dispositivo, tipo, estado final y origen). La vista previa muestra los mantenimientos que el técnico
  finalizó con esos filtros; se marcan los que entran, y se avisa cuáles ya se incluyeron en otro informe
  para no repetirlos. Un mantenimiento elegido fuera de los filtros se rechaza.
- Contenido: asunto (obligatorio), resumen del trabajo (obligatorio), problemas encontrados,
  recomendaciones y repuestos a comprar, y pendientes. El aviso al director lleva el asunto y si incluye
  recomendaciones; el PDF y el detalle muestran las secciones y los filtros aplicados.
- Periodo: por día, de hace 365 días a hoy y con «desde» ≤ «hasta», con la misma regla en el backend y el
  formulario (`reportRules.ts`). El formulario indica el rango con mantenimientos del técnico.
- El listado de informes filtra por responsable (solo dirección y administración), por periodo
  (informes cuyo periodo se superpone con el rango) y por texto en el asunto o el contenido.
- Los informes ya enviados conservan su contenido: la migración les da el asunto «Informe de
  mantenimiento» y filtros vacíos.

## Validación de formularios y contrato de errores (2026-12-12)

- **Errores 422 en español y por campo.** El backend traduce los errores de Pydantic (`core/errors.py`,
  `validation_details`): el mensaje dice qué campo y por qué («Revise «mobile phone»: tiene un formato no
  válido.») y `details[].field` trae el nombre del campo. Nunca repite el valor recibido (puede ser una
  contraseña). Una excepción no controlada responde 500 con `error_interno` en el mismo formato JSON y el
  detalle queda solo en el registro del servidor.
- **Errores del servidor junto al campo.** `applyFieldErrors` (`frontend/src/lib/api.ts`) marca en el
  formulario los campos de un 422 y los de reglas de negocio con código conocido (p. ej. `ci_duplicado` →
  CI, `duplicado` → código, `stock_insuficiente` → cantidad, `fecha_muy_antigua` → fecha) y enfoca el
  primero; el aviso general sigue arriba. `errorMessage` da un mensaje por código HTTP (403, 404, 409, 429,
  5xx, sin conexión, tiempo agotado) cuando la respuesta no trae el formato de error.
- **Momento de la validación.** Todos los formularios con React Hook Form usan `mode: 'onTouched'`: el error
  aparece al salir del campo (no con la primera letra) y luego se actualiza mientras se escribe.
- **Caracteres permitidos al escribir.** El `Input` del proyecto admite `allow` (un carácter por expresión,
  conjuntos en `ALLOW` de `lib/validation.ts`): celular, CI y años solo dígitos; nombres solo las letras que
  acepta `NAME_PATTERN`; códigos solo `[A-Za-z0-9_.-]`; cantidades dígitos y coma o punto; coordenadas
  además el signo. Se limpia también lo pegado. Los campos llevan `maxLength` igual al del backend. La
  validación del formulario y la del servidor siguen siendo las que mandan.
- **Cantidades con coma decimal.** Inventario y mantenimiento aceptan «2,5» (como el resto del sistema) con los
  límites de la columna (hasta 9 cifras y 3 decimales; montos 8 y 4) y envían punto a la API.
- **Límites que evitaban errores 500.** Capacidad del tanque ≤ 10 000 000 L, altura ≤ 10 000 cm y área del
  invernadero ≤ 100 000 m² (antes desbordaban la columna NUMERIC); el stock de un repuesto no puede superar
  999 999 999,999 (`stock_excedido`). Además: descripciones de ubicación, dispositivo y repuesto ≤ 500
  caracteres, lote IoT ≤ 500 lecturas (el firmware envía 50) y ≤ 50 repuestos por mantenimiento.
- **Wi-Fi en la primera instalación:** nombre de red ≤ 32 caracteres y contraseña vacía o de 8 a 63 (WPA2).
