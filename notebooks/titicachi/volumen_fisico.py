"""Paso 2 — Volumen captado ESTIMADO a partir del clima (objetivo de entrenamiento provisional).

Ninguna fuente oficial mide los litros que capta un atrapanieblas en Titicachi, así que el objetivo se
calcula con la fórmula estándar de captación de niebla (Schemenauer y Cereceda, 1994):

    litros por hora = η · LWC · U · A · 3,6

- η = 0,20: eficiencia típica de una malla raschel de doble capa.
- LWC (g/m³): contenido de agua líquida de la niebla. Solo hay niebla cuando la humedad relativa
  llega al 95 %; crece hasta LWC_MAX = 0,2 g/m³ con la saturación y con la nubosidad (la estación está
  a ~3250 m, dentro de las nubes del valle).
- U (m/s): velocidad del viento, acotada entre 0,5 y 10 m/s (sin viento la niebla no atraviesa la malla;
  con viento muy fuerte la eficiencia cae).
- A = 40 m²: el área de malla con que trabaja la API (la estimación se escala al área real).

Con estos valores el promedio es ~1,8 L/m²/día (0,9 en julio y 2,7 en enero), dentro de lo medido en
atrapanieblas andinos (1,5–2,1 L/m²/día en la sierra de Perú; 0,9–8,2 en el Atacama). Es una
estimación física, no una medición: el modelo debe reentrenarse con el volumen real de la estación.
"""

import pandas as pd

EFFICIENCY = 0.20
LWC_MAX_G_M3 = 0.2
FOG_HUMIDITY = 95.0
WIND_MIN, WIND_MAX = 0.5, 10.0
MESH_AREA_M2 = 40.0


def estimated_liters_per_hour(humidity: pd.Series, cloud: pd.Series, wind: pd.Series, area_m2: float) -> pd.Series:
    fog = ((humidity - FOG_HUMIDITY) / (100 - FOG_HUMIDITY)).clip(0, 1) * (cloud / 100).clip(0, 1)
    lwc = LWC_MAX_G_M3 * fog
    # g/m³ × m/s × m² × 3600 s = g/h = mL/h → / 1000 = L/h
    return EFFICIENCY * lwc * wind.clip(WIND_MIN, WIND_MAX) * area_m2 * 3.6


# Comprobaciones mínimas de la fórmula.
_one = pd.Series([100.0])
assert estimated_liters_per_hour(pd.Series([94.0]), _one, pd.Series([5.0]), 40)[0] == 0  # sin niebla
assert abs(estimated_liters_per_hour(_one, _one, pd.Series([5.0]), 1)[0] - 0.72) < 1e-9  # 0,2·0,2·5·3,6
