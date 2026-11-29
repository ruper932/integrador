# Modelo de volumen con el clima real de Titicachi (`titicachi-0.2.0`)

> **Provisional.** Las entradas son clima **real** de Titicachi, pero el volumen captado es una
> **estimación física**, porque ninguna fuente oficial mide los litros de un atrapanieblas en la zona.
> Las métricas comparan el modelo contra esa estimación, no contra mediciones. Se reentrena con el
> volumen que registre la estación del C.E.A.

## Decisiones confirmadas (2026-11-26)

| Aspecto | Decisión |
|---|---|
| Horizonte | Volumen total del **día siguiente (D+1)** con los datos disponibles al cierre del día D |
| Variables de entrada | Las que mide la estación en vivo: temperatura, humedad, presión y volumen (del día, del anterior y media de 7 días), más la estacionalidad. Viento y niebla quedan fuera: la estación no tiene esos sensores |
| Objetivo | Volumen estimado con la fórmula física de captación de niebla |
| Modelo | El único modelo del sistema: `HistGradientBoostingRegressor` (admite valores faltantes sin rellenarlos con 0) |

## Datos

- **Fuente:** [NASA POWER](https://power.larc.nasa.gov/), API horaria por punto (MERRA-2 y SYN1deg),
  sin registro. Cita: NASA Langley Research Center (LaRC) POWER Project.
- **Lugar:** Titicachi, municipio de Chuma, provincia Muñecas, La Paz (−15,508°, −68,825°; celda a 3245 m).
- **Periodo:** 2015-01-01 a 2025-12-31, 96.432 horas, sin faltantes.
- **Variables:** temperatura, humedad relativa, punto de rocío, presión, viento, lluvia y nubosidad.
- Archivos en `notebooks/titicachi/datos/` (datos crudos y `fuente.json` con la cita). Se descargan una
  sola vez; el entrenamiento y la API funcionan sin Internet.

Clima de Titicachi según estos datos: humedad media 83 % y 38 % de las horas con humedad ≥ 95 %;
estación húmeda de diciembre a marzo (más nubes y niebla) y seca de junio a septiembre.

## Volumen estimado (objetivo)

`litros/hora = η · LWC · viento · área · 3,6` (Schemenauer y Cereceda, 1994)

| Parámetro | Valor | Criterio |
|---|---|---|
| η (eficiencia de la malla) | 0.2 | Malla raschel de doble capa |
| LWC (agua líquida de la niebla) | 0 a 0.2 g/m³ | Solo con humedad ≥ 95 %; crece con la saturación y la nubosidad |
| Viento | 0,5 a 10 m/s | Fuera de ese rango la captación no crece |
| Área | 40 m² | La API escala la estimación al área real de cada atrapanieblas |

Resultado: **~1,8 L/m²/día** en promedio (0,9 en julio y 2,7 en enero), dentro de lo medido en
atrapanieblas andinos (1,5–2,1 L/m²/día en la sierra de Perú; 0,9–8,2 en el Atacama).

## Validación temporal

- Entrenamiento: 2015-01-01 a 2022-12-31 (2922 días); hiperparámetros con
  `TimeSeriesSplit` (5 cortes) dentro de ese periodo: `{'learning_rate': 0.03, 'max_depth': 3, 'max_iter': 200, 'min_samples_leaf': 30}`.
- Prueba: 2023-01-01 a 2025-12-30 (1095 días nunca vistos).

| | Error medio (L/día) | RMSE (L/día) | R² |
|---|---:|---:|---:|
| **Modelo** | **36,9** | **50,6** | **0,40** |
| Referencia: persistencia (mañana = hoy) | 43,3 | 62,8 | 0,08 |
| Referencia: media de 7 días | 44,4 | 59,3 | 0,18 |

Volumen medio diario en la prueba: 72,2 L (malla de 40 m²).

**Lectura:** el modelo mejora a las dos referencias (≈ 15 % menos error), pero explica solo el 40 % de la
variación diaria: sin sensor de viento, y con la niebla de mañana dependiendo del clima de mañana, buena
parte del volumen no se puede anticipar con los datos de hoy. No se debe prometer más precisión que esta.

## Limitaciones

- El objetivo es una estimación física, no una medición; sus parámetros (η, LWC) son supuestos razonables
  de la bibliografía.
- NASA POWER es una celda de reanálisis (~50 km), no un sensor en el sitio: la humedad local de la
  estación puede diferir.
- Si la estación no midió una variable (sin sensor, desconectada o sin historial), se completa con la
  **climatología de Titicachi**: la media de NASA POWER 2015–2025 para el mismo día del año, guardada dentro
  del artefacto (`climatologia`), sin Internet. La predicción registra cuáles se completaron (`filled` /
  `completadas`) y la pantalla lo avisa: esa estimación refleja el clima típico de la fecha, no lo medido.
- El volumen completado corresponde a la malla del entrenamiento (40 m²); una estación sin atrapanieblas
  asociado se estima para esa área.

## Historial de predicciones

- Cada predicción se guarda en `predictions` (fecha base y predicha, variables usadas, resultado, versión del
  modelo en `ml_models`, estado y origen). Una por estación, día y versión: nunca se reescribe.
- El sistema registra la del día cada 30 min (sin duplicar) para cada estación activa; lo que no midió se
  completa con la climatología.
- `python -m app.cli record-predictions --dias N` calcula además las de los N días anteriores
  (**retrospectivas**), cada una solo con los datos disponibles al cierre de su día base.
- La pantalla **Estimación de volumen** muestra el historial, el gráfico real vs. estimado y el error medio
  (`GET /api/v1/predictions`, `GET /api/v1/predictions/comparison`; `POST /api/v1/predictions` para registrar
  la de hoy). Consultan administración, dirección y docentes; registran administración y dirección.
- Reporte **Predicciones y volumen real** (`report=predicciones`, filtros periodo y estación) en Excel, PDF o
  CSV: detalle por día y estación (estimado, real, error, estado, origen, variables completadas, modelo),
  resumen (días comparados, error medio absoluto, sesgo, totales) y gráficos (estimado vs. real por día,
  predicciones por estación y por estado). Exige `reportes.generar` y `predicciones.consultar`.

## Reentrenar

```bash
cd notebooks/titicachi
../../backend/.venv/bin/python ejecutar.py              # preparar y entrenar (sin Internet)
../../backend/.venv/bin/python ejecutar.py --descargar  # volver a descargar NASA POWER
cp salidas/modelo_titicachi-0.2.0.joblib ../../backend/artifacts/
```

Cuando la estación acumule volumen medido (idealmente un año), el objetivo debe pasar a ser ese volumen
real y la versión del modelo debe cambiar. El reentrenamiento es manual y documentado, nunca automático.
