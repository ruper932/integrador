# Diagramas del informe final

Todos los diagramas UML del informe siguen el estilo de StarUML: relleno blanco, líneas negras de 1 px,
Arial, compartimentos y estereotipos «». No llevan título dentro de la imagen; el número y la descripción
van en el pie de figura del informe (APA 6). Se basan en el código actual del sistema.

## Archivos y figuras del informe

| Archivo | Páginas | Figuras del informe | Cómo se genera |
|---|---|---|---|
| `datos_uml.drawio` | Clases de alto nivel, clases de bajo nivel, diagrama físico | 29, 30 y 31 | `generar_diagramas_datos.py` (clases desde los modelos SQLAlchemy; físico leído de la base de datos en funcionamiento) |
| `procesos.drawio` | Casos de uso y secuencia de CU-01 a CU-13 | 3 a 24 | Editado en draw.io (es la fuente) |
| `complementos_informe.drawio` | Paquetes, colaboración (4), prototipo, Ishikawa, árbol de problemas | 2, 25 a 28, 39, 53 y 54 | Editado en draw.io (es la fuente; `generar_complementos.py` quedó desactualizado y no se debe volver a ejecutar) |
| `arquitectura.drawio` | Componentes, 4 actividades, despliegue y mapa navegacional | 32 a 38 | `generar_arquitectura.py` (agranda la letra de las actividades con `ajustar_letra.py`) |
| `ploteo/laminas_ploteo.drawio` y `.pdf` | Figuras 29 y 30 en A1 y Figura 31 en A0, con su pie APA | 29, 30 y 31 | `generar_laminas_ploteo.py` |
| `pert.drawio` | PERT general y por sprint | — | A mano en draw.io |
| `pert_cpm_sprints.drawio` | PERT-CPM de los 5 sprints del informe final (Tablas 12 a 16), insertados en `Diagramas PERT.pdf` | — | `generar_pert_cpm.py` (PNG en `png/pert_cpm_sprintN.png`, SVG en `svg_pert_cpm/`) |
| `pert_cpm_informe.drawio` | Los mismos PERT-CPM sin la tabla de tiempos (va como tabla de Word) | Anexo 2: Figuras 47 a 51 | `generar_pert_cpm.py` (PNG en `png/pert_informe/`) |

`png/` contiene las imágenes que se insertan en el informe: `png/datos/` (clases y físico),
`png/procesos/diagrama_NN.png` (página NN de `procesos.drawio`), `png/complementos/pN.png` (página N de
`complementos_informe.drawio`) y `png/arquitectura/`.

`uml_atina.drawio`, `uml_atina_copia.drawio` y `uml_entrega.drawio` son versiones anteriores por módulo; ya
no se usan en el informe (las actividades vigentes se copian a `arquitectura.drawio`).

## Regenerar

Desde la raíz del repositorio (draw.io Desktop y Graphviz instalados):

```bash
backend/.venv/bin/python docs/diagramas/generar_diagramas_datos.py   # clases y físico
python3 docs/diagramas/generar_arquitectura.py                      # componentes, actividades, despliegue, mapa
python3 docs/diagramas/generar_laminas_ploteo.py                    # láminas A1/A0 de las figuras 29 a 31
python3 docs/diagramas/estilo_staruml.py docs/diagramas/procesos.drawio   # reaplicar el estilo tras editar a mano
```

Para exportar una página suelta (desde una terminal de VS Code hay que quitar `ELECTRON_RUN_AS_NODE`):

```bash
env -u ELECTRON_RUN_AS_NODE drawio -x -f png -p 3 -s 2 -b 12 -o salida.png docs/diagramas/procesos.drawio
```

## Diagramas de datos (un solo diagrama de cada tipo)

- **Clases de alto nivel:** las 42 clases del dominio agrupadas en nueve paquetes UML, una asociación por par
  de clases con su multiplicidad; las tablas de asociación (`user_roles`, `role_permissions`) se dibujan como
  asociaciones muchos a muchos y se omiten las de trazabilidad con `User` («registrado por»).
- **Clases de bajo nivel:** las mismas clases con sus atributos (visibilidad, tipo, `[0..1]` en los
  opcionales y `{id}`), sus operaciones (propiedades y métodos de los modelos), todas las asociaciones con su
  multiplicidad, el rol cuando el nombre de la clase no basta y la composición (rombo relleno) cuando la
  parte se borra con el todo (`ON DELETE CASCADE` obligatorio o `delete-orphan`).
- **Diagrama físico:** las 44 tablas tal como están en PostgreSQL (se leen del catálogo de la base indicada en
  `backend/.env`, que debe estar en marcha) con columnas, tipos, PK, FK, NN y UQ, y relaciones en notación de
  pata de gallo.

Cada módulo (seguridad, IoT, inventario, etc.) ocupa una celda de una grilla; el script prueba las ubicaciones
de los módulos y de las clases dentro de cada uno para acortar las líneas, y las líneas las traza el motor
libavoid del MCP de draw.io (`enrutar_libavoid.mjs`, necesita Node y el paquete `@drawio/mcp` instalado) con
tramos solo horizontales y verticales. Son diagramas grandes: en el informe la letra queda pequeña, por eso se
entregan también como láminas para plotear (`ploteo/laminas_ploteo.pdf`: Figuras 29 y 30 en A1, Figura 31
en A0), con la misma numeración y nota.

## Legibilidad en la hoja carta

Los demás diagramas están pensados para verse en el informe con letra de unos 7,5 a 10 pt: casos de uso y
actividades en página vertical (16,4 cm de ancho) y secuencia, colaboración, paquetes, componentes, mapa,
prototipo, Ishikawa y árbol en página horizontal (22,9 × 13,8 cm). En los casos de uso los actores humanos van a
la izquierda y los sistemas a la derecha; las líneas son rectas (en diagonal cuando hace falta), sin
curvas, sin cruces y sin pasar por encima de otro caso de uso.
`ajustar_letra.py` agranda la letra de una página y hace crecer las cajas hasta que el texto quepa; avisa si
alguna caja queda encima de otra:

```bash
python3 docs/diagramas/ajustar_letra.py docs/diagramas/complementos_informe.drawio "Ishikawa" 1.2
```

## Diagramas PERT (`pert.drawio`)

Una página con el PERT general del proyecto (los siete sprints y la adquisición de componentes) y una página por
sprint. Cada nodo muestra ES/te/EF y LS/H/LF; la ruta crítica va en rojo y la tabla de cada página lista las
estimaciones a, m y b con te = (a + 4m + b) / 6. El valor m de las tareas con historia de usuario es la estimación
del Product Backlog; la duración de cada sprint en el PERT general es la ruta crítica de su propia página.
