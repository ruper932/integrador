# Figuras para el informe

Esta carpeta guarda los gráficos listos para el informe de Word: PNG a 300 ppp, 16 cm de ancho útil y
letra Arial, el formato del documento. Las figuras no llevan título dentro de la imagen: el título y la
fuente se escriben en Word, como el resto de las figuras del informe (ver
[normas_documentacion.md](../normas_documentacion.md)).

## Organización

| Carpeta | Contenido | Cómo se genera |
|---|---|---|
| `modelo/` | Modelo de predicción: ciclo CRISP-DM, análisis exploratorio, evaluación | Scripts de `notebooks/titicachi/` (abajo) |
| `modelo/datos/` | Tablas CSV de las que salen los gráficos (para tablas del informe o anexos) | `analisis_exploratorio.py` |
| `modelo/estadisticas.md` | Resumen con las cifras del análisis exploratorio, listo para redactar | `analisis_exploratorio.py` |

Para otros módulos (por ejemplo, capturas del sistema o gráficos de pruebas), crear una subcarpeta con el
mismo criterio: `figuras/<tema>/figNN_<descripcion>.png`. Los diagramas UML y de despliegue siguen en
`docs/diagramas/` (draw.io).

**Nombres de archivo:** `figNN_<descripcion>.png`. `NN` es el orden sugerido dentro del tema, no el número
de la figura en el informe: Word numera las leyendas automáticamente (campo `SEQ Figura`).

## Regenerar

```bash
cd notebooks/titicachi
../../backend/.venv/bin/python ejecutar.py               # 1. modelo y salidas (si cambió algo)
../../backend/.venv/bin/python analisis_exploratorio.py  # 2. tablas y estadisticas.md
python3 graficos_informe.py                              # 3. figuras PNG (Python con matplotlib)
```

matplotlib solo se usa en el paso 3 para producir figuras del documento; no forma parte del sistema.

## Figuras del modelo y dónde van en el informe

La leyenda va **debajo** de la figura, centrada: `Figura N. Título.`, y en la línea siguiente la fuente.

| Archivo | Leyenda sugerida | Fuente | Sección sugerida |
|---|---|---|---|
| `fig01_ciclo_crisp_dm.png` | Ciclo CRISP-DM aplicado al modelo de predicción del volumen. | Elaboración propia con base en Chapman et al. (2000). | 5.4.3 (inicio) |
| `fig02_climatologia_mensual.png` | Humedad, horas con humedad ≥ 95 %, temperatura y lluvia mensuales en Titicachi (2015–2025). | Elaboración propia con datos de NASA POWER (NASA Langley Research Center, 2026). | 5.4.3, comprensión de los datos |
| `fig03_histograma_humedad.png` | Distribución horaria de la humedad relativa en Titicachi (2015–2025). | Ídem | 5.4.3, comprensión de los datos |
| `fig04_volumen_por_mes.png` | Distribución del volumen diario estimado por mes (malla de 40 m²). | Elaboración propia con datos de NASA POWER y la ecuación de Schemenauer y Cereceda (1994). | 5.4.3, preparación de los datos |
| `fig05_serie_volumen.png` | Volumen diario estimado 2015–2025 y división entre entrenamiento y prueba. | Ídem | 5.4.3, preparación / validación temporal |
| `fig06_correlaciones.png` | Correlación de cada variable con el volumen del día siguiente (2015–2022). | Elaboración propia. | 5.4.3, comprensión de los datos |
| `fig07_matriz_correlacion.png` | Matriz de correlación entre las variables del modelo (2015–2022). | Elaboración propia. | Anexo (o 5.4.3 si hay espacio) |
| `fig08_real_vs_estimado.png` | Volumen estimado físicamente y predicción del modelo en el periodo de prueba (2023–2025). | Elaboración propia. | 5.4.3, evaluación |
| `fig09_dispersion_real_estimado.png` | Volumen real frente a volumen predicho por día (2023–2025). | Elaboración propia. | 5.4.3, evaluación |
| `fig10_metricas_modelo.png` | Error del modelo y de las referencias en el periodo de prueba. | Elaboración propia. | 5.4.3, evaluación (junto a la tabla de métricas) |
| `fig11_importancia_variables.png` | Importancia de las variables del modelo por permutación (2023–2025). | Elaboración propia. | 5.4.3, evaluación |

Cada figura se cita en el texto antes de aparecer («como muestra la Figura N…») y se acompaña de un
párrafo que la interprete: las cifras están en `modelo/estadisticas.md`.

## Tablas sugeridas (desde `modelo/datos/`)

| Archivo | Leyenda sugerida |
|---|---|
| `descriptivas_horarias.csv` | Estadísticas descriptivas de las variables horarias de NASA POWER (2015–2025). |
| `clima_mensual.csv` | Climatología mensual de Titicachi y volumen diario estimado. |
| `correlaciones_objetivo.csv` | Correlación de Pearson y Spearman con el volumen del día siguiente. |
| `metricas_prueba.csv` | Métricas del modelo y de las referencias en el periodo de prueba. |
| `importancia_permutacion.csv` | Importancia de las variables por permutación. |
