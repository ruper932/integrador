# Diagramas del informe final

Todos los diagramas UML del informe siguen el estilo de StarUML: relleno blanco, líneas negras de 1 px,
Arial, compartimentos y estereotipos «». No llevan título dentro de la imagen; el número y la descripción
van en el pie de figura del informe (APA 6). Se basan en el código actual del sistema.

## Archivos y figuras del informe

| Archivo | Páginas | Figuras del informe | Cómo se genera |
|---|---|---|---|
| `datos_uml.drawio` | Clases de alto nivel, clases de bajo nivel, diagrama físico | 29, 30 y 31 | `generar_diagramas_datos.py` (desde los modelos SQLAlchemy) |
| `procesos.drawio` | Casos de uso y secuencia de CU-01 a CU-13 | 3 a 24 | A mano en draw.io |
| `complementos_informe.drawio` | Paquetes, colaboración (4), prototipo, Ishikawa, árbol de problemas | 2, 25 a 28, 39, 47 y 48 | A mano en draw.io |
| `arquitectura.drawio` | Componentes, 4 actividades, despliegue y mapa navegacional | 32 a 38 | `generar_arquitectura.py` |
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
python3 docs/diagramas/estilo_staruml.py docs/diagramas/procesos.drawio   # reaplicar el estilo tras editar a mano
```

Para exportar una página suelta (desde una terminal de VS Code hay que quitar `ELECTRON_RUN_AS_NODE`):

```bash
env -u ELECTRON_RUN_AS_NODE drawio -x -f png -p 3 -s 2 -b 12 -o salida.png docs/diagramas/procesos.drawio
```

## Diagramas de datos (un solo diagrama de cada tipo)

- **Clases de alto nivel:** las 41 clases del dominio agrupadas en nueve paquetes UML, una asociación por par
  de clases con su multiplicidad; las tablas de asociación (`user_roles`, `role_permissions`) se dibujan como
  asociaciones muchos a muchos y se omiten las de trazabilidad con `User` («registrado por»).
- **Clases de bajo nivel:** las mismas clases con sus atributos (visibilidad, tipo, `[0..1]` en los
  opcionales y `{id}`), sus operaciones (propiedades y métodos de los modelos), todas las asociaciones con su
  multiplicidad, el rol cuando el nombre de la clase no basta y la composición (rombo relleno) cuando la
  parte se borra con el todo (`ON DELETE CASCADE` obligatorio o `delete-orphan`).
- **Diagrama físico:** las 43 tablas de PostgreSQL con columnas, tipos, PK, FK, NN y UQ, y relaciones en
  notación de pata de gallo.

Graphviz calcula la ubicación (prueba `rankdir` LR y TB y conserva la que deja la letra más grande en una
página carta); como son diagramas grandes, en el informe la letra queda pequeña: la versión a escala completa
es el `.drawio` o el PNG a 3×.

## Diagramas PERT (`pert.drawio`)

Una página con el PERT general del proyecto (los siete sprints y la adquisición de componentes) y una página por
sprint. Cada nodo muestra ES/te/EF y LS/H/LF; la ruta crítica va en rojo y la tabla de cada página lista las
estimaciones a, m y b con te = (a + 4m + b) / 6. El valor m de las tareas con historia de usuario es la estimación
del Product Backlog; la duración de cada sprint en el PERT general es la ruta crítica de su propia página.
