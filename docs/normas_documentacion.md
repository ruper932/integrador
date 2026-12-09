# Normas de la documentación del proyecto

Reúne las reglas que se han seguido hasta ahora en la documentación: el formato del informe final
(`docs/Documentos/informe final.docx`, revisado el 2026-11-29), las normas APA 6 para citas, referencias,
figuras y tablas,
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

### Títulos (todos Arial 12 pt, negrita, negro, doble espacio)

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

### Figuras y tablas (APA 6)

Así está aplicado en el informe (48 figuras y 55 tablas a la fecha):

```text
   Tabla 12                                              ← número, sin cursiva, ENCIMA de la tabla
   Requerimientos funcionales                            ← título en cursiva (salto de línea, sin punto)
            [ tabla ]
   Nota. Elaboración propia.                             ← nota debajo; «Nota.» en cursiva

            [ figura ]
   Figura 12. Diagrama de despliegue del sistema.        ← «Figura 12.» en cursiva y descripción, DEBAJO
   Nota. Elaboración propia.                             ← nota; «Nota.» en cursiva
```

- **Leyendas:** estilo «Caption», Arial 11 pt, centradas, interlineado sencillo.
- **Numeración:** automática con el campo de Word `SEQ Figura` / `SEQ Tabla` (Referencias → Insertar
  título; en tablas, posición «encima»). Nunca escribir el número a mano: así se actualizan los índices.
- **Nota** (párrafo siguiente, centrado, 12 pt después):
  - `Nota. Elaboración propia.`
  - `Nota. Elaboración propia con base en Autor (año).` cuando se adapta otra obra.
  - `Nota. Elaboración propia con datos de NASA POWER.` cuando el gráfico usa datos de terceros.
- Toda figura o tabla se menciona en el texto antes de aparecer («la Figura 12 muestra…») y va seguida de
  un párrafo que la interprete.
- Las figuras no llevan título dentro de la imagen (lo da la leyenda). Los gráficos del modelo están en
  [figuras/](figuras/README.md); los diagramas UML, en [diagramas/](diagramas/README.md) (estilo StarUML:
  relleno blanco, líneas negras, Arial).
- Imágenes a 300 ppp como mínimo, ancho máximo de 16 cm (ancho útil de la página).
- Los diagramas de clases (alto y bajo nivel) y el diagrama físico son **un solo diagrama cada uno**; la
  versión a escala completa queda en `docs/diagramas/datos_uml.drawio`.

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

## 2. Citas y referencias (APA 6.ª edición)

### Citas en el texto

| Caso | Entre paréntesis | Narrativa |
|---|---|---|
| Un autor | (Sommerville, 2016) | Sommerville (2016) |
| Dos autores | (Schwaber & Sutherland, 2020) | Pressman y Maxim (2021) |
| Tres a cinco autores, primera cita | (Sandhu, Coyne, Feinstein, & Youman, 1996) | Booch, Rumbaugh y Jacobson (2006) |
| Tres a cinco autores, citas siguientes | (Sandhu et al., 1996) | Booch et al. (2006) |
| Seis o más autores | (Chapman et al., 2000) desde la primera cita | Roostaei et al. (2023) |
| Autor institucional | (ISO, 2023); (WMO, 2023) | Cabildo de Gran Canaria y LIFE Programme de la Unión Europea (2020) |
| Varias obras | (Chapman et al., 2000; IBM, 2026) | — |
| Mismo autor y año | (Espressif Systems, 2026a, 2026b) | scikit-learn (2026a) |
| Cita textual | (Autor, año, p. 25) y entre comillas | Autor (año, p. 25) |

- Entre paréntesis se usa «&» (con coma antes cuando hay tres o más autores); en la cita narrativa, «y».
- Toda cita debe tener su entrada en la bibliografía o la webgrafía, y viceversa.

### Lista de referencias

- **Dos listas separadas** (requisito institucional): **VI. BIBLIOGRAFÍA** (libros, artículos, normas,
  tesis, RFC) y **VII. WEBGRAFÍA** (documentación técnica, hojas de datos, bases de datos y páginas web).
- Orden alfabético por el apellido del primer autor; sangría francesa de 1,27 cm; alineada a la
  izquierda; mismo interlineado que el texto.
- Hasta siete autores se escriben todos, con «&» antes del último; con ocho o más, los seis primeros,
  «. . .» y el último.
- Libros: lugar de edición antes de la editorial («Ciudad, País: Editorial» o «Ciudad, Estado:
  Editorial»); si el autor es la editorial, «Autor».
- DOI como enlace `https://doi.org/…`; los demás enlaces, con «Recuperado de URL» (o «Recuperado el
  [fecha], de URL» si el contenido cambia, como la documentación técnica).
- Tesis: `(Proyecto de grado). Universidad, Ciudad, País. Recuperado de URL`.

Formatos usados en el informe:

```text
Libro:      Baca Urbina, G. (2022). Evaluación de proyectos (9.ª ed.). Ciudad de México, México:
            McGraw-Hill/Interamericana Editores.
Artículo:   Atzori, L., Iera, A., & Morabito, G. (2010). The Internet of Things: A survey. Computer
            Networks, 54(15), 2787–2805. https://doi.org/10.1016/j.comnet.2010.05.010
Capítulo:   Bierman, G., Abadi, M., & Torgersen, M. (2014). Understanding TypeScript. En ECOOP 2014:
            Object-Oriented Programming (pp. 257–281). Berlín, Alemania: Springer. https://doi.org/…
8+ autores: Gultepe, I., Tardif, R., Michaelides, S. C., Cermak, J., Bott, A., Bendix, J., . . .
            Cober, S. G. (2007). Fog research: …
Tesis:      Calzada Vega, M. Á. (2015). Sistema web de gestión documental… (Proyecto de grado).
            Universidad Mayor de San Andrés, La Paz, Bolivia. Recuperado de https://repositorio.umsa.bo/…
Norma:      International Organization for Standardization. (2023). Systems and software engineering —
            … (Norma ISO/IEC 25010:2023). Ginebra, Suiza: Autor.
Web:        Alembic. (2026). Alembic documentation. Recuperado el 5 de noviembre de 2026, de
            https://alembic.sqlalchemy.org/en/latest/
Datos:      NASA Langley Research Center. (2026). POWER: Prediction of worldwide energy resources
            [Base de datos: datos horarios de Titicachi, 2015 a 2025]. Recuperado el 26 de noviembre de
            2026, de https://power.larc.nasa.gov/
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
| Director | Consultar dashboard, históricos, análisis, predicciones, inventario y mantenimientos; generar reportes y predicciones; reportar incidencias; supervisar incidencias y reubicaciones; recibir los informes de mantenimiento |
| Docente (observador) | Solo consulta: dashboard, históricos, predicciones, dispositivos y reportes autorizados; reporta incidencias y solicita reubicaciones propias; no administra ni modifica nada |
| Mantenimiento | Atender incidencias y reubicaciones, registrar mantenimientos, enviar informes de mantenimiento al director, consultar inventario y gestionar firmware |

## 5. Inconsistencias detectadas en el informe (2026-11-26)

Además de las que lista [Documentos/pendientes.md](Documentos/pendientes.md):

- [ ] **5.4.3 Modelo de predicción del volumen** describe todavía la simulación con datos sintéticos
  (Tabla 36 y Figura 62). Debe actualizarse con el modelo `titicachi-0.2.0`, sus métricas (MAE 36,9 L/día;
  R² 0,40) y las figuras de [figuras/](figuras/README.md).
- [ ] **Schemenauer y Cereceda (1994)** se cita en 1.6 pero no está en la bibliografía.
- [ ] **NASA POWER** (fuente de los datos del modelo) no está en la webgrafía.
- [ ] El texto de 5.4.3 dice que el sistema usa solo las estaciones conectadas y que sin volumen no
  estima; ahora usa todas las estaciones activas y completa lo que falta con la climatología.
