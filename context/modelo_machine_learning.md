# Modelo de machine learning para predecir el volumen captado

> Qué predice el único modelo del sistema, qué algoritmo usa y por qué, con qué variables, cómo se
> evalúa y qué falta para usarlo con datos medidos.
>
> **Estado (2026-12-09):** el modelo **`titicachi-0.2.0` está integrado** al sistema
> (`backend/artifacts/modelo_titicachi-0.2.0.joblib`). Se entrenó con el **clima real** de Titicachi
> (NASA POWER, 2015–2025), pero con un **volumen estimado** por la fórmula física de captación, porque
> todavía no hay volumen medido. Sus métricas comparan contra esa estimación, no contra mediciones. Se
> reentrenará con el volumen que registre la estación del C.E.A.
>
> Detalle técnico y cifras: [docs/modelo_titicachi.md](../docs/modelo_titicachi.md). Metodología CRISP-DM:
> [docs/aporte_ingenieril.md](../docs/aporte_ingenieril.md). Reglas obligatorias: sección «Predicción de
> volumen» de [AGENTS.md](../AGENTS.md).

---

## 1. Qué problema resuelve

El C.E.A. necesita saber **cuánta agua aportarán los atrapanieblas** para planificar el riego de
los invernaderos. El modelo responde:

> **¿Cuántos litros captará el atrapanieblas mañana (día D+1), con la información disponible al
> cierre de hoy (día D)?**

| Aspecto | Decisión (confirmada el 2026-11-26) |
|---|---|
| Tipo de problema | **Regresión**: el resultado es un número (litros), no una categoría. |
| Objetivo | Volumen total captado el **día siguiente**, en litros. |
| Granularidad | **Diaria**, en hora de Bolivia. |
| Entradas | Solo datos medidos **hasta el cierre del día D**. Nunca datos del día que se predice. |
| Cantidad de modelos | **Uno solo**, como exigen `AGENTS.md` y el objetivo específico 3. |

El modelo **no controla el riego**: entrega información para que las personas decidan.

---

## 2. El algoritmo: Gradient Boosting con histogramas

Se usa **`HistGradientBoostingRegressor`** de scikit-learn.

### Cómo funciona, en pocas palabras

Construye **muchos árboles de decisión pequeños, uno tras otro**. Cada árbol aprende a corregir el
error de los anteriores, y la predicción final es la suma de todos. Por ejemplo, un árbol puede
aprender que *"si hubo más de 6 horas con humedad ≥ 95 %, el volumen sube"*. El siguiente árbol ajusta
lo que el primero no explicó.

La palabra «histogramas» indica que agrupa los valores de cada variable en intervalos. Así entrena
rápido, incluso en equipos modestos. Es la misma técnica de **LightGBM**, que menciona el documento
de requerimientos.

### Por qué este algoritmo

| Razón | Por qué importa en este proyecto |
|---|---|
| **Capta relaciones no lineales y umbrales** | La captación no crece en línea recta: casi no hay agua hasta que la humedad se acerca a la saturación. Los árboles representan esos umbrales sin fórmulas a mano. |
| **Admite valores faltantes sin rellenarlos** | Si un sensor falla, el dato queda **vacío (`null`), nunca 0**, como exige el proyecto. Rellenarlo con 0 diría falsamente "no hubo humedad". |
| **No necesita normalizar ni escalar** | Los árboles comparan con umbrales y no dependen de la escala. |
| **Funciona bien con pocos datos tabulares** | Hay miles de días, no millones. En datos de tabla, los árboles suelen rendir mejor que las redes neuronales. |
| **Rápido y liviano** | Entrena en segundos en el servidor local, sin GPU ni Internet. Se guarda como un archivo versionado (`joblib`). |
| **Sin dependencias nuevas** | scikit-learn ya está en la pila de `AGENTS.md`. XGBoost y LightGBM agregarían bibliotecas que requieren aprobación. |
| **Explicable** | Se puede medir **cuánto influye cada variable** con importancia por permutación. |

### Alternativas consideradas

| Alternativa | Por qué no es la principal |
|---|---|
| Regresión lineal | No representa los umbrales: la humedad casi no influye hasta el 95 %. Sirve solo como comparación. |
| Bosque aleatorio (Random Forest) | Alternativa válida del mismo tipo; sería la primera opción de reemplazo. |
| XGBoost o LightGBM | Técnica equivalente, pero suman una dependencia que requiere aprobación. |
| Redes neuronales o LSTM | Necesitan muchos más datos; con pocos se sobreajustan y son difíciles de explicar. |
| Series de tiempo puras (ARIMA) | Usan solo el historial del volumen e ignoran el clima, que es lo que el proyecto quiere relacionar. |

> No hay varios modelos de producción. Las "referencias" de la sección 4 no son modelos
> alternativos: son reglas simples para comprobar que el modelo aporta valor.

---

## 3. Variables de entrada

Son las 12 variables del artefacto (`features` en el `.joblib`; cálculo en
`backend/app/business/ml/features.py`). Se calculan **por día** a partir de las lecturas válidas:

| Grupo | Variables | Por qué |
|---|---|---|
| Volumen reciente | `volumen_dia`, `volumen_dia_anterior`, `volumen_media_7d` | La niebla llega en **episodios de varios días**: lo de hoy anticipa lo de mañana. |
| Humedad | `humedad_media`, `humedad_max`, `horas_humedad_95` | La captación ocurre cerca de la saturación. |
| Temperatura | `temperatura_media`, `temperatura_rango` | Los días con niebla tienen poca amplitud térmica. |
| Presión | `presion_media`, `presion_cambio` | Una presión que baja suele indicar sistemas húmedos. |
| Época del año | `dia_anio_sen`, `dia_anio_cos` | Temporada húmeda (diciembre a marzo) y seca (junio a septiembre). |

- **Viento y niebla quedan fuera** porque la estación no tiene esos sensores. Si se instalan, entran
  con un reentrenamiento (nueva versión).
- **Variables que la estación no midió:** se completan con la **climatología de Titicachi** del mismo
  día del año (guardada en el artefacto). La predicción registra cuáles se completaron y la pantalla lo
  muestra.
- El volumen se lleva a la escala de la malla de entrenamiento (40 m²) y la estimación vuelve al área de
  la malla de cada atrapanieblas.
- **Control de calidad:** un día con menos del **75 % de las horas** con dato de volumen no se usa como
  total del día.

---

## 4. Cómo se evalúa

### Validación temporal (sin "ver el futuro")

Los datos se ordenan por fecha y **nunca se mezclan**:
1. **Entrenamiento:** 2015-01-01 a 2022-12-31. Los ajustes se eligen con validación cruzada temporal
   (`TimeSeriesSplit`, 5 cortes): siempre se entrena con el pasado y se prueba con lo que sigue.
2. **Prueba:** 2023-01-01 a 2025-12-30 (1095 días que el modelo **nunca vio**).

### Métricas

| Métrica | Qué indica |
|---|---|
| **MAE** (error absoluto medio) | Cuántos litros se equivoca en promedio por día. Es la métrica principal. |
| **MSE / RMSE** | Igual que el MAE, pero castiga más los errores grandes. El RMSE queda en litros. |
| **R²** | Qué parte de la variación del volumen explica el modelo (1 es perfecto; 0 equivale a predecir el promedio). |

### Comparación con referencias simples (obligatoria)

El modelo **debe superar a dos reglas simples**; si no las supera, se informa así:

- **Persistencia:** "mañana se captará lo mismo que hoy".
- **Media de 7 días:** "mañana se captará el promedio de la última semana".

### Resultado de `titicachi-0.2.0` (malla de 40 m²)

| Prueba 2023–2025 | MAE (L/día) | RMSE (L/día) | R² |
|---|---:|---:|---:|
| **Modelo** | **36,9** | **50,6** | **0,40** |
| Persistencia | 43,3 | 62,8 | 0,08 |
| Media de 7 días | 44,4 | 59,3 | 0,18 |

El modelo mejora a las dos referencias (≈ 15 % menos error), pero explica solo el 40 % de la variación
diaria. No se debe prometer más precisión que esta, y estas cifras miden el ajuste a un volumen
estimado, no medido.

### Comparación real vs. estimado

Cada predicción se guarda y, cuando llega el volumen real del día, se comparan
(`GET /api/v1/predictions/comparison` y el reporte «Predicciones y volumen real»).

---

## 5. Cuándo **no** se predice

El sistema **no inventa una predicción** (`backend/app/business/ml/inference.py`). Responde
`datos_insuficientes` y lista lo que falta cuando:
- falta el **volumen del día D** o la **humedad media**, o
- falta **más del 30 %** de las variables.

Además, no se predice un día futuro ni uno de hace más de 366 días: más atrás, todo saldría de la
climatología y no sería una predicción de la estación.

Cada predicción registra **fecha, variables usadas, resultado, versión del modelo y estado**.

---

## 6. Antecedente: la simulación con datos sintéticos (`sim-0.1.0`)

Antes de tener el clima real se probó todo el flujo con 2 años de datos sintéticos
([docs/simulacion_ml.md](../docs/simulacion_ml.md)). El modelo superó a la persistencia, pero **no** a
la media de 7 días (MAE 14,7 frente a 14,1 L/día). Sirvió para validar el flujo (validación temporal,
sin datos futuros, aviso de datos insuficientes) y mostró que hacen falta datos de varias estaciones del
año. El artefacto `modelo_sim-0.1.0.joblib` se conserva solo como antecedente.

---

## 7. Cuántos datos medidos hacen falta para reentrenar

| Volumen medido disponible | Qué se puede hacer |
|---|---|
| Un mes | Comparar las predicciones con lo medido. No alcanza para reentrenar. |
| Una temporada (3 a 4 meses) | Reentrenamiento provisional, válido solo para esa época. |
| **Un año o más** | Modelo que cubre las épocas húmeda y seca: lo mínimo para evaluarlo en serio. |

Las lecturas de la base de desarrollo son simuladas: **no** se usan para entrenar.

**Reentrenamiento:** controlado y documentado, con nueva versión, nuevas métricas y aprobación. Nunca
automático. La activación con aprobación del director es una propuesta pendiente (ver
[tareas.md](../tareas.md)).

---

## 8. Integración con el sistema

```text
Clima de Titicachi (NASA POWER) + fórmula física (physical_volume.py)   ← mientras no haya volumen medido
   → preparación diaria y entrenamiento (notebooks/titicachi, fuera de la API)
   → artefacto versionado (backend/artifacts/, ruta ML_ARTIFACT_PATH)
   → servicio de predicción (backend/app/business/ml/prediction_service.py)
   → POST/GET /api/v1/predictions · GET /api/v1/predictions/comparison
     GET /api/v1/ml/provisional (estimación en vivo) · GET /api/v1/ml/outlook (previsión semanal)
   → tablas ml_models y predictions
   → pantallas de estimación e historial, análisis y reportes: real vs. estimado
```

- El **entrenamiento queda separado de la API**; la API solo carga el artefacto.
- `backend/app/business/ml/physical_volume.py` es la única fuente del volumen estimado para el
  entrenamiento, la simulación y los datos de demostración.
- La API registra la predicción de cada estación activa cada 30 min, sin duplicar. Una predicción
  guardada solo se recalcula con `python -m app.cli record-predictions --recalcular` (queda en auditoría).
- La previsión semanal usa el modelo **solo para hoy**; los 6 días siguientes son la climatología de
  Titicachi ajustada por la última semana, y la pantalla lo indica.

---

## 9. Decisiones

| Decisión | Estado |
|---|---|
| Horizonte | **Resuelta:** D+1 (2026-11-26). |
| Variables | **Resuelta:** las de la estación (temperatura, humedad, presión y volumen) más la estacionalidad. Viento y niebla, si se instalan los sensores. |
| Algoritmo | **Resuelta:** scikit-learn (`HistGradientBoostingRegressor`), sin dependencias nuevas. |
| Umbral de datos medidos para reentrenar | **Abierta:** idealmente un año. |
| Periodicidad del reentrenamiento y quién lo aprueba | **Abierta** (propuesta de activación controlada en `tareas.md`). |

---

## Resumen para la defensa

> Se usa **un único modelo de regresión por gradient boosting** (`HistGradientBoostingRegressor`)
> para predecir el **volumen diario captado el día siguiente**.
>
> Se eligió porque representa los **umbrales físicos** de la captación, **admite sensores sin dato**
> sin falsearlos con ceros, rinde bien con **pocos datos**, entrena **rápido y sin Internet** y permite
> **explicar** qué variables influyen.
>
> Se evalúa con **validación temporal** y con MAE, RMSE/MSE y R², y **siempre contra dos referencias
> simples**: "igual que hoy" y "media de la semana". Con el clima real de Titicachi supera a ambas
> (MAE 36,9 L/día frente a 43,3 y 44,4), aunque explica solo el 40 % de la variación.
>
> Hoy aprende un volumen **estimado** con la fórmula física; su confiabilidad real depende de
> reentrenarlo con el **volumen medido** durante varias estaciones del año.
