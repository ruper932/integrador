# Simulación del modelo de predicción de volumen

> **Simulación con el clima real de Titicachi (NASA POWER).** El volumen y la niebla salen de la fórmula
> física de captación, no de un sensor: todavía no hay volumen medido. Las métricas de este documento
> **no** indican el desempeño que tendrá el sistema con las mediciones de la estación.

## Objetivo

Probar de punta a punta el flujo que exige `AGENTS.md` para el único modelo de ML: preparación de datos,
entrenamiento, validación temporal, métricas, artefacto versionado, inferencia que informa cuando no hay
datos suficientes, y comparación real vs. estimado.

El entrenamiento vive en `notebooks/simulacion/`, separado de la API.

## Datos (versión `sim-0.2.0`)

Hasta la versión `sim-0.1.0` el clima se inventaba con un generador sintético. Desde `sim-0.2.0` se usa el
clima horario oficial de NASA POWER para Titicachi (2015–2025), el mismo con que se entrenó el modelo
vigente de la API (`titicachi-0.2.0`), llevado a lo que mediría una estación completa:

| Aspecto | Supuesto |
|---|---|
| Horizonte | Volumen total del día D+1, con los datos disponibles al cierre del día D |
| Clima | NASA POWER horario (MERRA-2): temperatura, humedad, presión, viento y dirección, con ruido de sensor |
| Niebla | Intensidad de la fórmula física: saturación (HR sobre 95 %) por nubosidad, en porcentaje |
| Volumen | Fórmula de captación (Schemenauer y Cereceda, 1994) para 40 m² de malla, con variación del pluviómetro |
| Fallas | 2 % de lecturas faltantes por variable (`null`, nunca 0) |
| Variables de entrada | Las 16 de `features.py`, incluidos viento y niebla (la simulación supone una estación completa) |
| Modelo | `HistGradientBoostingRegressor` de scikit-learn (admite valores faltantes sin rellenarlos con 0) |

La fórmula y la conversión del clima están en `backend/app/business/ml/physical_volume.py`, y las comparten
el modelo de Titicachi, esta simulación y los datos de demostración (`python -m app.cli seed-demo`). Ninguna
variable de entrada usa información posterior al día D.

## Validación

- Partición temporal: entrenamiento de 2015 a septiembre de 2022 (2812 días) y prueba de septiembre de 2022 a
  diciembre de 2025 (1206 días, nunca vistos al entrenar).
- Hiperparámetros elegidos con `TimeSeriesSplit` (5 cortes) dentro del entrenamiento: `max_depth=3`,
  `learning_rate=0.03`, `max_iter=200`, `min_samples_leaf=10`.
- Referencias simples (no son modelos de producción): persistencia (mañana = hoy) y media móvil de 7 días.

## Resultados (periodo de prueba)

| | MAE (L/día) | RMSE (L/día) | R² |
|---|---:|---:|---:|
| **Modelo** | **35,3** | **48,6** | **0,42** |
| Referencia: persistencia | 42,4 | 61,8 | 0,07 |
| Referencia: media de 7 días | 43,1 | 57,7 | 0,19 |

Volumen medio diario en la prueba: 68,7 L (malla de 40 m²).

| Época | Real medio | Estimado medio | MAE diario | Días |
|---|---:|---:|---:|---:|
| Húmeda (dic–mar) | 104,8 | 104,4 | 43,2 | 395 |
| Transición (abr, sep–nov) | 59,6 | 60,8 | 36,4 | 442 |
| Seca (may–ago) | 41,1 | 45,2 | 25,6 | 369 |

## Lectura de los resultados

1. **El flujo funciona** de punta a punta: validación temporal, sin datos futuros, artefacto versionado con
   metadatos y estado `datos_insuficientes` cuando falta el volumen del día, la humedad o más del 30 % de las
   variables.
2. **El modelo supera a las dos referencias** en todo el periodo de prueba y no tiene sesgo estacional
   apreciable (lo estimado y lo real coinciden en promedio en cada época).
3. **Explica el 42 % de la variación diaria.** El resto depende del clima del día siguiente, que no se conoce
   al cierre del día D. En ventanas cortas (un mes) puede quedar por detrás de la media de 7 días.
4. Con el sintético anterior (`sim-0.1.0`) el modelo no superaba a la media de 7 días; con el clima real de
   Titicachi sí lo hace, porque el clima tiene persistencia y estacionalidad reales.

## Implicaciones para el modelo real

- El objetivo sigue siendo un volumen calculado: se debe reentrenar con el volumen que mida la estación.
- La evaluación con datos reales debe incluir siempre las referencias de persistencia y media de 7 días; si el
  modelo no las supera, se informa así y no se promete precisión.
- Se necesita al menos un año de mediciones (idealmente dos) para cubrir las dos épocas.

## Cómo reproducir

```bash
cd notebooks/simulacion
../../backend/.venv/bin/python ejecutar.py   # mismo scikit-learn que la API
```

Salidas en `notebooks/simulacion/salidas/` (no versionadas, se regeneran con semilla fija):
`lecturas_horarias_nasa.csv`, `dataset_diario.csv`, `metricas.json`, `comparacion_real_vs_estimado.csv`,
`modelo_sim-0.2.0.joblib`.
