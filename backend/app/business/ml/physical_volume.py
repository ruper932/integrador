"""Volumen captado ESTIMADO a partir del clima y lecturas de estación a partir de NASA POWER.

Mientras no haya volumen medido, el objetivo del modelo se calcula con la fórmula estándar de captación de
niebla (Schemenauer y Cereceda, 1994):

    litros por hora = η · LWC · U · A · 3,6

- η = 0,20: eficiencia típica de una malla raschel de doble capa.
- LWC (g/m³): agua líquida de la niebla. Solo hay niebla cuando la humedad relativa llega al 95 %; crece
  hasta LWC_MAX = 0,2 g/m³ con la saturación y con la nubosidad.
- U (m/s): viento, acotado entre 0,5 y 10 m/s (sin viento la niebla no atraviesa la malla; con viento muy
  fuerte la eficiencia cae).
- A (m²): área de malla.

Un único código para el entrenamiento (notebooks/titicachi), la simulación (notebooks/simulacion) y los datos
de demostración (`seed-demo`): así el volumen «real» de la demo y el que aprendió el modelo salen de la misma
fórmula y del mismo clima.
"""

from pathlib import Path

import pandas as pd

EFFICIENCY = 0.20
LWC_MAX_G_M3 = 0.2
FOG_HUMIDITY = 95.0
WIND_MIN, WIND_MAX = 0.5, 10.0
MESH_AREA_M2 = 40.0

# Clima horario oficial de Titicachi (NASA POWER, 2015–2025), descargado una vez con Internet.
NASA_POWER_CSV = (
    Path(__file__).resolve().parents[4] / "notebooks" / "titicachi" / "datos" / "nasa_power_titicachi_horario.csv"
)


def fog_fraction(humidity: pd.Series, cloud: pd.Series) -> pd.Series:
    """Intensidad de la niebla entre 0 y 1: saturación (HR sobre 95 %) por nubosidad."""
    return ((humidity - FOG_HUMIDITY) / (100 - FOG_HUMIDITY)).clip(0, 1) * (cloud / 100).clip(0, 1)


def estimated_liters_per_hour(humidity: pd.Series, cloud: pd.Series, wind: pd.Series, area_m2: float) -> pd.Series:
    lwc = LWC_MAX_G_M3 * fog_fraction(humidity, cloud)
    # g/m³ × m/s × m² × 3600 s = g/h = mL/h → / 1000 = L/h
    return EFFICIENCY * lwc * wind.clip(WIND_MIN, WIND_MAX) * area_m2 * 3.6


def load_nasa_power(path: Path = NASA_POWER_CSV) -> pd.DataFrame:
    """Clima horario de NASA POWER (UTC) indexado por hora."""
    climate = pd.read_csv(path, parse_dates=["measured_at"])
    return climate.set_index("measured_at").sort_index()


def station_hours(climate: pd.DataFrame, area_m2: float = MESH_AREA_M2) -> pd.DataFrame:
    """Lo que mediría una estación con el clima de NASA POWER (mismas columnas y unidades que las lecturas).

    La niebla es la intensidad de la fórmula en porcentaje, y el volumen, el de la fórmula para el área dada.
    """
    return pd.DataFrame(
        {
            "temperatura": climate["T2M"],
            "humedad_relativa": climate["RH2M"].clip(upper=100),
            "presion_atmosferica": climate["PS"] * 10,  # kPa → hPa, la unidad del sensor
            "velocidad_viento": climate["WS10M"],
            "direccion_viento": climate["WD10M"],
            "niebla": 100 * fog_fraction(climate["RH2M"], climate["CLOUD_AMT"]),
            "volumen_captado": estimated_liters_per_hour(
                climate["RH2M"], climate["CLOUD_AMT"], climate["WS10M"], area_m2
            ),
        },
        index=climate.index,
    )
