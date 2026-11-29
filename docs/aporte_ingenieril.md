# Aporte ingenieril del proyecto

Sistema IoT de monitoreo de agua captada mediante atrapanieblas, con predicción de volumen basada en
machine learning. Caso de estudio: C.E.A. «Ildefonso de las Muñecas», Titicachi, Chuma, La Paz, Bolivia.

## 1. Tipo de aporte

| Aspecto | Descripción |
|---|---|
| Tipo de problema | **Regresión supervisada** sobre una serie de tiempo diaria (pronóstico a un día) |
| Qué predice | Volumen total de agua (litros) que captará un atrapanieblas **el día siguiente (D+1)** |
| Con qué datos | Solo los disponibles al cierre del día D (sin datos futuros) |
| Algoritmo | `HistGradientBoostingRegressor` (scikit-learn): árboles de decisión potenciados por gradiente |
| Cantidad de modelos | **Uno solo** en producción (versión `titicachi-0.2.0`) |
| Naturaleza del objetivo | Volumen **estimado con un modelo físico** (aún no hay litros medidos en la zona) |
| Uso | Apoyo a la planificación del riego; **no** controla el riego automáticamente |

En síntesis, el modelo combina dos enfoques:

1. **Modelo físico** (fórmula de captación de niebla) para obtener el volumen a partir del clima real.
2. **Modelo de aprendizaje automático** que aprende a anticipar ese volumen con las variables que mide
   la estación.

¿Por qué este algoritmo?

- Acepta valores faltantes sin rellenarlos con 0, como exige el sistema: una variable no medida es `null`.
- Capta relaciones no lineales, como el umbral de humedad del 95 % a partir del cual aparece la niebla.
- Funciona bien con pocos miles de registros y no necesita GPU ni Internet.

## 2. Datos de origen

| Elemento | Valor |
|---|---|
| Fuente oficial | NASA POWER (NASA Langley Research Center), reanálisis MERRA-2 / SYN1deg |
| Ubicación | Titicachi (−15,508°, −68,825°), celda a 3245 m s. n. m. |
| Periodo | 2015-01-01 a 2025-12-31 |
| Resolución | Horaria: 96.432 horas, sin faltantes |
| Variables descargadas | Temperatura, humedad relativa, punto de rocío, presión, viento, lluvia y nubosidad |

Clima resultante: la humedad media es 83 %, y el 38 % de las horas tiene humedad ≥ 95 %. La época húmeda
va de diciembre a marzo y la seca de junio a septiembre.

## 3. Fórmula física del volumen captado (variable objetivo)

Se usa la ecuación estándar de captación de niebla (Schemenauer y Cereceda, 1994):

$$
Q\;[\text{L/h}] = \eta \cdot LWC \cdot U \cdot A \cdot 3{,}6
$$

| Símbolo | Significado | Valor usado |
|---|---|---|
| $\eta$ | Eficiencia de captación de la malla | 0,20 (malla raschel de doble capa) |
| $LWC$ | Contenido de agua líquida de la niebla (g/m³) | 0 a 0,2 g/m³ |
| $U$ | Velocidad del viento (m/s) | acotada entre 0,5 y 10 m/s |
| $A$ | Área de malla (m²) | 40 m² (se escala al área real de cada atrapanieblas) |
| 3,6 | Conversión de unidades | g/m³ · m/s · m² · 3600 s ÷ 1000 → L/h |

El contenido de agua líquida depende de la saturación y de la nubosidad:

$$
LWC = LWC_{max} \cdot \text{clip}\!\left(\frac{HR - 95}{100 - 95},\,0,\,1\right) \cdot \text{clip}\!\left(\frac{\text{nubosidad}}{100},\,0,\,1\right)
$$

- Con humedad relativa (HR) por debajo de 95 % no hay niebla, así que $LWC = 0$.
- El volumen diario es la suma de las 24 horas.
- El resultado medio es **≈ 1,8 L/m²/día**: 0,9 en julio y 2,7 en enero. Está dentro de lo medido en
  atrapanieblas andinos (1,5–2,1 L/m²/día en la sierra del Perú y 0,9–8,2 en el desierto de Atacama).

Ejemplo con HR = 100 %, nubosidad = 100 %, U = 5 m/s y A = 1 m²:
$Q = 0{,}2 \cdot 0{,}2 \cdot 5 \cdot 1 \cdot 3{,}6 = 0{,}72$ L/h.

## 4. Variables de entrada del modelo

Son las que mide la estación ESP32 en campo. Todas se calculan por día y en hora de Bolivia.

| Variable | Cálculo | Sensor |
|---|---|---|
| `volumen_dia` | Suma del volumen captado en el día D | Sensor de volumen |
| `volumen_dia_anterior` | Volumen del día D−1 | Sensor de volumen |
| `volumen_media_7d` | Media móvil de 7 días (mínimo 4 con dato) | Sensor de volumen |
| `humedad_media` | Promedio diario de la humedad relativa | DHT11/DHT22 o BME280 |
| `humedad_max` | Máximo diario de la humedad | DHT11/DHT22 o BME280 |
| `horas_humedad_95` | Horas con humedad ≥ 95 % (indicador de niebla) | DHT11/DHT22 o BME280 |
| `temperatura_media` | Promedio diario | DHT11/DHT22 o BME280 |
| `temperatura_rango` | Máxima − mínima del día | DHT11/DHT22 o BME280 |
| `presion_media` | Promedio diario | BME280 |
| `presion_cambio` | Diferencia con la presión media del día anterior | BME280 |
| `dia_anio_sen` | $\sin(2\pi \cdot d / 365{,}25)$ | Calendario (estacionalidad) |
| `dia_anio_cos` | $\cos(2\pi \cdot d / 365{,}25)$ | Calendario (estacionalidad) |

En estas fórmulas, $d$ es el día del año. Las dos variables de calendario representan la estacionalidad
de forma circular, de modo que el 31 de diciembre queda junto al 1 de enero.

- **No se usan** viento ni niebla como entradas, porque la estación todavía no tiene esos sensores. El
  viento sí interviene en la fórmula física del objetivo.
- **Objetivo:** `volumen_dia_siguiente`, el volumen del día D+1. Nunca se usa como entrada.
- **Calidad de los datos:** un día con menos del 75 % de horas con dato de volumen no se usa como total
  diario.

## 5. Entrenamiento y validación

La validación respeta el **orden temporal** de los datos: no se mezclan días al azar.

| Etapa | Periodo | Días |
|---|---|---|
| Entrenamiento | 2015-01-01 a 2022-12-31 | 2922 |
| Prueba (nunca vista) | 2023-01-01 a 2025-12-30 | 1095 |

- Los hiperparámetros se ajustan con `TimeSeriesSplit` (5 cortes) solo dentro del periodo de
  entrenamiento.
- Los valores elegidos son `learning_rate = 0,03`, `max_depth = 3`, `max_iter = 200` y
  `min_samples_leaf = 30`.

### Métricas en el periodo de prueba (malla de 40 m²)

| Modelo | MAE (L/día) | RMSE (L/día) | R² |
|---|---:|---:|---:|
| **Modelo propuesto** | **36,9** | **50,6** | **0,40** |
| Referencia: persistencia (mañana = hoy) | 43,3 | 62,8 | 0,08 |
| Referencia: media de 7 días | 44,4 | 59,3 | 0,18 |

El volumen medio diario en la prueba fue de 72,2 L.

$$
MAE = \frac{1}{n}\sum |\hat{y}_i - y_i| \qquad RMSE = \sqrt{\frac{1}{n}\sum (\hat{y}_i - y_i)^2} \qquad R^2 = 1 - \frac{\sum (y_i - \hat{y}_i)^2}{\sum (y_i - \bar{y})^2}
$$

**Interpretación:**

- El modelo reduce el error en un **≈ 15 %** frente a las referencias simples.
- Explica el **40 %** de la variación diaria. El resto depende del clima del día siguiente y del viento,
  que no se conocen al cierre del día D.
- Por eso no se promete más precisión que la demostrada.

## 6. Funcionamiento en el sistema

1. **Escalado al área real.** El modelo se entrena para 40 m². En cada estación los volúmenes de entrada
   y el resultado se escalan con $f = 40 / A_{real}$:

   $$
   \hat{Q}_{real} = \frac{\hat{Q}_{40}}{f} = \hat{Q}_{40} \cdot \frac{A_{real}}{40}
   $$

2. **Variables faltantes (climatología).** Si la estación no midió una variable, se toma la media de
   NASA POWER 2015–2025 para el mismo día del año. Esa media se guarda dentro del artefacto del modelo,
   así que funciona sin Internet. La predicción registra qué variables se completaron y la pantalla lo
   advierte.
3. **Sin datos suficientes.** Si aun así faltan variables clave, el sistema responde «datos
   insuficientes» en lugar de inventar un número.
4. **Historial.** Cada predicción se guarda con:
   - fecha base y fecha predicha;
   - variables usadas y variables completadas;
   - resultado;
   - versión del modelo;
   - estado y origen (automática, solicitada o retrospectiva).

   Se registra una por estación y día, sin duplicados.
5. **Comparación real vs. estimado.** Al cerrar el día se calculan:
   - error: estimado − real;
   - error medio absoluto;
   - sesgo: media de (estimado − real).

   Todo se exporta en Excel, PDF o CSV con gráficos.
6. **Reentrenamiento controlado.** Es un proceso manual y documentado, nunca automático. Cuando la
   estación acumule volumen medido (idealmente un año), el objetivo pasará a ser ese volumen real.

## 7. Aporte ingenieril en el sistema completo

| Área | Aporte |
|---|---|
| IoT | Estación ESP32 con lector DHT propio y límite de tiempo por pulso. Un sensor ausente envía `null` sin reiniciar la placa. Guarda las mediciones sin conexión y las reenvía, con un identificador de lote para evitar duplicados |
| Comunicación | API local HTTP/JSON. Regla única de conexión: intervalo de envío + 10 s, luego 3 reintentos de 15 s y después «Sin conexión», con una incidencia automática de prioridad alta. Estado en tiempo real por WebSocket |
| Datos | Validación de unidades, rangos y fechas antes de almacenar. El volumen es incremental, así que nunca se suman acumulados |
| Software | Arquitectura de tres capas (FastAPI + React), RBAC, auditoría y recuperación de cuenta presencial (sin servicios externos) |
| Mantenimiento | Inventario de repuestos vinculado a los mantenimientos: cada reemplazo genera una salida de stock |
| Operación offline | Todo funciona en la red local: HTTPS con certificado propio y tres respaldos automáticos con frecuencias configurables y compresión de los antiguos |

## 8. Metodología CRISP-DM

El modelo se desarrolló siguiendo las seis fases de CRISP-DM (Chapman et al., 2000), la misma metodología
que el informe describe en el marco teórico (1.10.3). El ciclo es iterativo: primero se construyó una
versión con datos simulados (`notebooks/simulacion`) para probar el flujo y luego la versión con el clima
real de Titicachi (`titicachi-0.2.0`). El reentrenamiento con el volumen medido abrirá el siguiente ciclo.

![Ciclo CRISP-DM aplicado al modelo](figuras/modelo/fig01_ciclo_crisp_dm.png)

| Fase | Qué se hizo en el proyecto | Evidencia |
|---|---|---|
| **1. Comprensión del negocio** | Objetivo: estimar el volumen que se captará mañana para planificar el riego, sin controlarlo. Se confirmaron el horizonte (D+1), las variables (las que mide la estación) y un único modelo. | `AGENTS.md`, `docs/modelo_titicachi.md` |
| **2. Comprensión de los datos** | Descarga de NASA POWER horario 2015–2025. Verificación de calidad: 96.432 horas sin faltantes, duplicados ni valores fuera de rango. Estadísticas descriptivas, climatología mensual, distribución de la humedad y correlaciones. | `descargar_nasa_power.py`, `analisis_exploratorio.py`, `figuras/modelo/estadisticas.md`, figuras 2, 3, 6 y 7 |
| **3. Preparación de los datos** | Volumen estimado con la fórmula física (objetivo). Agregación diaria en hora de Bolivia con el mismo código que usa la API. Se descartan días con menos del 75 % de horas con dato; lo no medido queda vacío, nunca en 0. | `volumen_fisico.py`, `preparar_datos.py`, `backend/app/business/ml/features.py`, figuras 4 y 5 |
| **4. Modelado** | `HistGradientBoostingRegressor` con búsqueda de hiperparámetros por validación cruzada temporal (`TimeSeriesSplit`, 5 cortes) solo en 2015–2022. | `entrenar_evaluar.py` |
| **5. Evaluación** | Prueba con 2023–2025 sin mezclar fechas, contra dos referencias simples; MAE, RMSE y R²; importancia de las variables por permutación. | `salidas/metricas.json`, figuras 8 a 11 |
| **6. Despliegue** | Artefacto versionado cargado por el servicio de predicción, historial de predicciones, comparación real vs. estimado, reportes y plan de reentrenamiento controlado. | `prediction_service.py`, módulo «Estimación de volumen» |

### Resultados de la comprensión de los datos (fase 2)

- **Calidad:** 96.432 horas esperadas y presentes, sin faltantes ni duplicados, y ningún valor fuera de
  los rangos físicos que valida el sistema.
- **Estacionalidad:** la captación estimada es máxima en febrero (118,2 L/día; 2,96 L/m²/día) y mínima en
  agosto (31,1 L/día; 0,78 L/m²/día). Coincide con la época húmeda (diciembre a marzo: más lluvia,
  nubosidad y horas con humedad ≥ 95 %) y la seca (junio a septiembre).
- **Humedad:** el 37,7 % de las horas supera el 95 % de humedad relativa, el umbral a partir del cual la
  fórmula considera que hay niebla.
- **Relación con el objetivo** (2015–2022): las variables más correlacionadas con el volumen del día
  siguiente son el volumen del día (Pearson 0,53), la media de 7 días (0,45) y la humedad media (0,37).
  El rango de temperatura se relaciona en sentido inverso (−0,33): los días con poca diferencia entre
  máxima y mínima son nublados y húmedos.

### Resultados de la evaluación (fase 5)

- El modelo mejora a las dos referencias en MAE y RMSE (figura 10).
- Por permutación, la variable más importante es el volumen del día (desordenarla aumenta el error en
  14,1 L/día), seguida de la temperatura media (1,9 L/día) y la época del año (1,3 L/día).
- El modelo **subestima los días de captación muy alta** (figura 9): con los datos del cierre de hoy no
  puede anticipar un episodio de niebla intenso de mañana. Es una limitación esperable del horizonte D+1.

### Pendiente para cerrar el ciclo

- La evaluación compara contra el volumen **calculado** con la fórmula física. CRISP-DM pide evaluar
  contra el objetivo del negocio, lo que será posible cuando la estación registre litros reales: el
  módulo de historial ya compara cada predicción con el volumen medido.

Figuras y tablas para el informe: [figuras/README.md](figuras/README.md).

## 9. Limitaciones

- El objetivo es una **estimación física**, no una medición. Los parámetros η y LWC son supuestos de la
  bibliografía.
- NASA POWER representa una celda de unos 50 km, no el punto exacto del atrapanieblas.
- Las predicciones completadas con la climatología reflejan el clima típico de la fecha, no lo medido
  ese día.

## Referencias

Chapman, P., Clinton, J., Kerber, R., Khabaza, T., Reinartz, T., Shearer, C., & Wirth, R. (2000).
*CRISP-DM 1.0: Step-by-step data mining guide*. SPSS Inc.

NASA Langley Research Center. (2026). *NASA POWER: Prediction of Worldwide Energy Resources*
[Conjunto de datos]. Recuperado el 26 de noviembre de 2026, de https://power.larc.nasa.gov/

Pedregosa, F., Varoquaux, G., Gramfort, A., Michel, V., Thirion, B., Grisel, O., Blondel, M.,
Prettenhofer, P., Weiss, R., Dubourg, V., Vanderplas, J., Passos, A., Cournapeau, D., Brucher, M.,
Perrot, M., & Duchesnay, É. (2011). Scikit-learn: Machine learning in Python. *Journal of Machine
Learning Research, 12*, 2825–2830.

Schemenauer, R. S., & Cereceda, P. (1994). A proposed standard fog collector for use in high-elevation
regions. *Journal of Applied Meteorology, 33*(11), 1313–1322.
https://doi.org/10.1175/1520-0450(1994)033<1313:APSFCF>2.0.CO;2

Detalle técnico y reentrenamiento: [modelo_titicachi.md](modelo_titicachi.md). Formato y normas:
[normas_documentacion.md](normas_documentacion.md).
