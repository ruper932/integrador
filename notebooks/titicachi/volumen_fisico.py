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

import sys
from pathlib import Path

# La fórmula vive en el backend: la comparten este entrenamiento, la simulación y los datos de demostración.
sys.path.insert(0, str(Path(__file__).resolve().parents[2] / "backend"))
from app.business.ml.physical_volume import (  # noqa: E402, F401 - se reexportan
    EFFICIENCY,
    FOG_HUMIDITY,
    LWC_MAX_G_M3,
    MESH_AREA_M2,
    WIND_MAX,
    WIND_MIN,
    estimated_liters_per_hour,
)
