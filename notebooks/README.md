# Notebooks y scripts de machine learning

Entorno separado de la API (el entrenamiento no se ejecuta dentro del backend).

```bash
python -m venv .venv && .venv/bin/pip install -r requirements.txt
```

## `titicachi/` — modelo vigente con el clima real de Titicachi

Clima horario oficial de NASA POWER (2015–2025) para Titicachi y volumen estimado con la fórmula física
de captación de niebla. Es el modelo que carga la API (`backend/artifacts/modelo_titicachi-0.2.0.joblib`).
Decisiones, datos, métricas y limitaciones: [../docs/modelo_titicachi.md](../docs/modelo_titicachi.md).

| Paso | Script |
|---|---|
| 1. Descarga de NASA POWER (una sola vez, con Internet) | `descargar_nasa_power.py` |
| 2. Volumen estimado (objetivo) | `volumen_fisico.py` |
| 3. Conjunto diario con el código de variables de la API | `preparar_datos.py` |
| 4. Entrenamiento y evaluación temporal | `entrenar_evaluar.py` |
| Todo | `ejecutar.py` (usa el entorno del backend: misma versión de scikit-learn que la API) |
| 5. Análisis exploratorio (fase 2 de CRISP-DM): tablas y `estadisticas.md` en `docs/figuras/modelo/` | `analisis_exploratorio.py` (entorno del backend) |
| 6. Figuras del informe (PNG 300 ppp) a partir de esas tablas | `graficos_informe.py` (Python del sistema con matplotlib; solo para el documento) |

Leyendas, fuentes y ubicación sugerida de cada figura: [../docs/figuras/README.md](../docs/figuras/README.md).

## `simulacion/` — simulación con el clima de NASA POWER de Titicachi

Prueba el flujo del único modelo de predicción de volumen con una estación completa (incluye viento y
niebla) a partir del clima real de Titicachi; el volumen sale de la fórmula física. **No es el modelo de
producción** (pendiente). Resultados y supuestos: [../docs/simulacion_ml.md](../docs/simulacion_ml.md).

| Paso | Script |
|---|---|
| 1. Datos horarios de estación a partir de NASA POWER | `generar_datos.py` |
| 2. Conjunto diario (sin datos futuros) | `preparar_datos.py` |
| 3. Entrenamiento y evaluación temporal | `entrenar_evaluar.py` |
| 4. Inferencia de ejemplo | `inferir.py` |
| Todo | `ejecutar.py` |
