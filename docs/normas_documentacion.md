# Normas de la documentación del proyecto

Reúne las reglas que se han seguido hasta ahora en la documentación: el formato del informe final
(`docs/Documentos/informe final.docx`, revisado el 2026-11-26), las normas APA 7 para citas y referencias,
las convenciones de redacción y las reglas de negocio que el informe y los `.md` deben respetar. Sirve para
que todo texto, tabla o figura nueva sea coherente con lo ya escrito.

La fuente de verdad de las reglas del sistema es [AGENTS.md](../AGENTS.md). Si una regla cambia allí,
este documento debe actualizarse.

## 1. Formato del informe (Word)

### Página

| Elemento | Valor |
|---|---|
| Tamaño | Carta (21,59 × 27,94 cm); las secciones con tablas o diagramas anchos pueden ir en horizontal |
| Márgenes | 2,5 cm en los cuatro lados (encabezado y pie a 1,25 cm) |
| Numeración | Arriba a la derecha (campo `PAGE` en el encabezado) |
| Páginas preliminares | Números romanos en minúscula (i, ii, iii…) |
| Desde I. INTRODUCCIÓN | Números arábigos, comenzando en 1 |
| Idioma | Español (Bolivia), `es-BO` |

### Texto

| Elemento | Valor |
|---|---|
| Letra | Arial 12 pt, color negro |
| Interlineado | Doble (2,0), sin espacio antes ni después del párrafo |
| Sangría | Primera línea a 1,27 cm |
| Alineación | Justificada |
| Listas | Estilo «Párrafo de lista», sangría izquierda de 1,27 cm |

### Títulos (niveles APA 7, todos Arial 12 pt, negrita, negro, doble espacio)

| Nivel (estilo de Word) | Uso en el informe | Formato |
|---|---|---|
| Título 1 | Partes: `I. INTRODUCCIÓN`, `II. DESARROLLO`, `III. CONCLUSIONES`… | Centrado, negrita, mayúsculas |
| Título 2 | Capítulos: `CAPÍTULO 1 MARCO TEÓRICO` | Centrado, negrita, mayúsculas |
| Título 3 | `1.1. Presentación del problema de investigación` | Alineado a la izquierda, negrita |
| Título 4 | `1.2.1. Antecedentes de la institución` | Izquierda, negrita y cursiva |
| Título 5 | `1.2.1.1. …` | Con sangría de 1,27 cm, negrita |
| Título 6 | `1.2.1.1.1. …` | Con sangría de 1,27 cm, negrita y cursiva |

- Numeración decimal con punto final en cada nivel (`1.1.`, `1.2.1.`).
- Los títulos 1 a 5 entran en el índice general (estilos TDC 1 a 5, Arial 12, interlineado 1,5).

### Estructura del documento

1. Portada: universidad, facultad, carrera, título, caso de estudio, estudiante, docente, «LA PAZ –
   BOLIVIA» y año.
2. ÍNDICE, ÍNDICE DE FIGURAS e ÍNDICE DE TABLAS, generados automáticamente.
3. I. INTRODUCCIÓN — II. DESARROLLO (capítulos 1 a 5) — III. CONCLUSIONES — IV. RECOMENDACIONES —
   V. GLOSARIO — VI. BIBLIOGRAFÍA — VII. WEBGRAFÍA — VIII. ANEXOS.
4. Los capítulos y su numeración siguen el índice oficial del proyecto. Lo que aún falta está en
   [Documentos/pendientes.md](Documentos/pendientes.md).
5. El desarrollo del proyecto (capítulo 5) sigue las fases de Scrum: Pre Game, Game y Post Game. El modelo
   de predicción se documenta con las fases de CRISP-DM (ver
   [aporte_ingenieril.md](aporte_ingenieril.md#8-metodología-crisp-dm)).

### Figuras y tablas

Así está aplicado en el informe (70 figuras y 55 tablas a la fecha):

```text
            [ figura o tabla ]
   Figura 12. Diagrama de despliegue del sistema.        ← leyenda, centrada, debajo
          Fuente: Elaboración propia.                     ← fuente, centrada, línea siguiente
```

- **Leyenda:** estilo «Descripción», Arial 11 pt, centrada, interlineado sencillo, debajo del objeto.
  Formato `Figura N. Título.` o `Tabla N. Título.`, con punto final.
- **Numeración:** automática con el campo de Word `SEQ Figura` / `SEQ Tabla` (Referencias → Insertar
  título). Nunca escribir el número a mano: así se actualizan los índices.
- **Fuente** (línea siguiente, centrada):
  - `Fuente: Elaboración propia.`
  - `Fuente: Elaboración propia con base en Autor (año).` cuando se adapta otra obra.
  - `Fuente: Elaboración propia con datos de NASA POWER (NASA Langley Research Center, 2026).` cuando el
    gráfico usa datos de terceros.
- Toda figura o tabla se menciona en el texto antes de aparecer («la Figura 12 muestra…») y va seguida de
  un párrafo que la interprete.
- Las figuras no llevan título dentro de la imagen (lo da la leyenda). Los gráficos del modelo están en
  [figuras/](figuras/README.md) con su leyenda y fuente sugeridas.
- Imágenes a 300 ppp como mínimo, ancho máximo de 16 cm (ancho útil de la página).

> APA 7 coloca el número y el título **encima** de la figura o tabla. El informe usa la leyenda
> **debajo**, criterio ya aplicado en todo el documento; se mantiene así por coherencia salvo que el
> docente indique lo contrario.

### Ecuaciones

```text
   Ecuación 2. Error absoluto medio                      ← título, antes de la ecuación
            MAE = (1/n) Σ |ŷᵢ − yᵢ|                       ← editor de ecuaciones de Word, centrada
   Nota. Fuente: Hodson (2022).                           ← fuente
   En esta expresión, n representa…                       ← párrafo que define cada símbolo
```

- Numeración correlativa: `Ecuación N. Nombre`.
- La fuente se escribe como `Nota. Fuente: Autor (año).` o `Nota. Fuente: adaptado de Autor (año).`
- Cada símbolo se explica en el párrafo siguiente («En esta expresión, … representa …»).

### Anexos

`Anexo N. Título`, numerados en el orden en que se citan: 1 Encuesta, 2 Cronograma de actividades,
3 Diccionario de datos, 4 Diagrama de Ishikawa y árbol de problemas, 5 Capturas de pantalla del sistema.

## 2. Citas y referencias (APA 7.ª edición)

### Citas en el texto

| Caso | Entre paréntesis | Narrativa |
|---|---|---|
| Un autor | (Sommerville, 2016) | Sommerville (2016) |
| Dos autores | (Schwaber & Sutherland, 2020) | Pressman y Maxim (2021) |
| Tres o más | (Booch et al., 2006) | Laudon et al. (2025) |
| Autor institucional | (ISO, 2023); (WMO, 2023) | Cabildo de Gran Canaria y LIFE Programme de la Unión Europea (2020) |
| Varias obras | (Chapman et al., 2000; IBM, 2026) | — |
| Mismo autor y año | (Espressif Systems, 2026a, 2026b) | scikit-learn (2026a) |
| Cita textual | (Autor, año, p. 25) y entre comillas | Autor (año, p. 25) |

- Entre paréntesis se usa «&»; en la cita narrativa, «y».
- «et al.» desde la primera cita cuando hay tres o más autores.
- Toda cita debe tener su entrada en la bibliografía o la webgrafía, y viceversa.

### Lista de referencias

- **Dos listas separadas** (requisito institucional): **VI. BIBLIOGRAFÍA** (libros, artículos, normas,
  tesis, RFC) y **VII. WEBGRAFÍA** (documentación técnica, hojas de datos y páginas web).
- Orden alfabético por el apellido del primer autor; sangría francesa de 1,27 cm; alineada a la
  izquierda; mismo interlineado que el texto.
- Hasta 20 autores se escriben todos, con «&» antes del último.
- DOI siempre como enlace: `https://doi.org/…`.

Formatos usados en el informe:

```text
Libro:      Baca Urbina, G. (2022). Evaluación de proyectos (9.ª ed.). McGraw-Hill/Interamericana Editores.
Artículo:   Atzori, L., Iera, A., & Morabito, G. (2010). The Internet of Things: A survey. Computer
            Networks, 54(15), 2787–2805. https://doi.org/10.1016/j.comnet.2010.05.010
Capítulo:   Bierman, G., Abadi, M., & Torgersen, M. (2014). Understanding TypeScript. En ECOOP 2014:
            Object-Oriented Programming (pp. 257–281). Springer. https://doi.org/…
Traducción: Bertalanffy, L. von. (2006). Teoría general de los sistemas (J. Almela, Trad.; ed.
            conmemorativa). Fondo de Cultura Económica. (Trabajo original publicado en 1968)
Norma/RFC:  Bray, T. (Ed.). (2017). The JavaScript Object Notation (JSON) data interchange format
            (RFC 8259). Internet Engineering Task Force. https://doi.org/10.17487/RFC8259
Web:        Alembic. (2026). Alembic documentation. Recuperado el 5 de noviembre de 2026, de
            https://alembic.sqlalchemy.org/en/latest/
Datos:      NASA Langley Research Center. (2026). NASA POWER: Prediction of Worldwide Energy
            Resources [Conjunto de datos]. Recuperado el 26 de noviembre de 2026, de
            https://power.larc.nasa.gov/
```

En Word, el título de los libros y el nombre y volumen de las revistas van en *cursiva*.

## 3. Convenciones de redacción

| Tema | Convención |
|---|---|
| Decimales | Coma decimal: 36,9 L/día; 0,40 |
| Miles | Punto: 3.800; 96.432 horas |
| Unidades | Espacio entre número y unidad: 40 m², 95 %, 12 pt, 15 s (también con %) |
| Rangos | Raya corta sin espacios: 2015–2025, pp. 257–281 |
| Fechas | En el texto, «26 de noviembre de 2026»; en tablas técnicas y `.md`, ISO 8601 (2026-11-26) |
| Términos del sistema | atrapanieblas (invariable), estación IoT, ESP32, volumen captado, malla, «machine learning» (forma usada en el título y en la mayor parte del informe) |
| Extranjerismos | Nombres de tecnologías sin cursiva (FastAPI, React, PostgreSQL); términos generales en inglés en cursiva la primera vez cuando no tienen uso común en español |
| Siglas | Desarrolladas la primera vez: «Internet de las cosas (IoT)»; después, solo la sigla |
| Voz | Impersonal o tercera persona («se diseñó», «el sistema registra»), sin primera persona |
| Cifras del modelo | Siempre con su periodo y condición: «MAE de 36,9 L/día en la prueba 2023–2025, malla de 40 m²». No prometer precisión sin evidencia |

### Documentación técnica del repositorio (`.md`)

- En español; identificadores técnicos (`sample_interval_s`, `PREDICTIONS_READ`) en inglés y entre
  comillas invertidas, tal como están en el código.
- [decisiones.md](decisiones.md): cada decisión con su fecha en el título de la sección.
- [../tareas.md](../tareas.md): tareas con casillas `- [x]` / `- [ ]`.
- Nunca escribir contraseñas, claves de los dispositivos (`dk_…`), la contraseña Wi-Fi ni datos del
  `.env`: solo los nombres de las variables (`.env.example`).
- Las fórmulas en `.md` se escriben en LaTeX (`$$ … $$`); en Word, con el editor de ecuaciones.

## 4. Reglas de negocio que la documentación debe respetar

Resumen de [AGENTS.md](../AGENTS.md). Un texto del informe que contradiga estas reglas está desactualizado.

### Alcance

- Sistema web **local**: funciona en la red de la institución sin depender de Internet ni de servicios
  externos.
- **Un único modelo** de machine learning, que estima el volumen captado. **No** controla el riego, no
  simula escenarios y no existen ML1, ML2 ni ML3.
- Fuera de alcance: actuadores o válvulas, aplicación móvil, MQTT/Redis/Celery, nube, 2FA por SMS o
  correo, tratamiento o venta del agua, cámaras o biometría.

### Arquitectura

- Monolito modular de **tres capas**: presentación (React + routers FastAPI), lógica de negocio
  (servicios, reglas y servicio de predicción) y acceso a datos (repositorios SQLAlchemy + PostgreSQL).
  No hay una cuarta capa.
- El frontend solo consume la API REST; nunca accede a la base de datos.
- Cambios de esquema solo con migraciones Alembic; los registros históricos no se eliminan físicamente.

### Mediciones IoT

- Cada medición incluye dispositivo, fecha de medición y valor; el servidor registra la fecha de
  recepción.
- Se validan estructura, unidades, rangos físicos, fechas (no futuras) y estado del dispositivo. Una
  medición inválida no se guarda como válida.
- Lo no medido es `null`, nunca `0`. Los duplicados se evitan con un identificador único de lote.
- El ESP32 guarda las mediciones sin conexión y las reenvía; un sensor ausente no lo detiene (envía
  `null`).
- **Regla única de conexión:** si una estación no envía en su intervalo más 10 s pasa a «Reconectando»
  (3 intentos de 15 s) y luego a «Sin conexión», con una incidencia automática de prioridad alta.
- El volumen recibido es **incremental**: el total de un periodo es la suma de las lecturas; nunca se
  suman valores acumulados.

### Predicción

- Horizonte: volumen total del **día siguiente (D+1)** con los datos al cierre del día D. Ninguna
  variable usa datos futuros.
- Evaluación con validación temporal (sin mezclar fechas) y métricas registradas.
- Cada predicción guarda fecha, variables usadas, resultado, versión del modelo y estado; se informa
  «datos insuficientes» en lugar de inventar una cifra.
- Las variables que la estación no midió se completan con la climatología de Titicachi (NASA POWER), y
  la predicción lo registra.
- El reentrenamiento es manual, controlado y documentado.

### Inventario y mantenimiento

- Una entrada aumenta el stock y una salida lo disminuye; no se permite retirar más de lo disponible.
- Cada movimiento registra fecha, usuario, tipo, cantidad y motivo.
- Un mantenimiento con reemplazo genera la salida de inventario correspondiente.
- Los repuestos se desactivan, no se eliminan.

### Seguridad

- Usuario y contraseña; contraseñas solo como hash; sesiones firmadas con expiración.
- Permisos (RBAC) validados en el backend: sin sesión, `401`; sin permiso, `403`.
- Recuperación de cuenta solo por solicitud presencial al administrador (pendiente → aprobada o
  rechazada), con contraseña temporal y auditoría.
- Cada ESP32 tiene su propia API key, que nunca se muestra ni se escribe en el código.
- Las operaciones relevantes quedan en la auditoría.

### Roles

| Rol | Puede |
|---|---|
| Administrador | Todo: usuarios y roles, dispositivos, inventario, recuperaciones, auditoría, respaldos y configuración técnica |
| Director o docente | Consultar dashboard, históricos, predicciones y comparativas; generar reportes; consultar inventario; registrar mantenimientos si tiene el permiso |
| Observador | Consultar dashboard, históricos y reportes autorizados; no administra ni modifica nada |

## 5. Inconsistencias detectadas en el informe (2026-11-26)

Además de las que lista [Documentos/pendientes.md](Documentos/pendientes.md):

- [ ] **5.4.3 Modelo de predicción del volumen** describe todavía la simulación con datos sintéticos
  (Tabla 36 y Figura 62). Debe actualizarse con el modelo `titicachi-0.2.0`, sus métricas (MAE 36,9 L/día;
  R² 0,40) y las figuras de [figuras/](figuras/README.md).
- [ ] **Schemenauer y Cereceda (1994)** se cita en 1.6 pero no está en la bibliografía.
- [ ] **NASA POWER** (fuente de los datos del modelo) no está en la webgrafía.
- [ ] El texto de 5.4.3 dice que el sistema usa solo las estaciones conectadas y que sin volumen no
  estima; ahora usa todas las estaciones activas y completa lo que falta con la climatología.
