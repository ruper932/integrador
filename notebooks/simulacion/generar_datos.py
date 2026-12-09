"""Paso 1 — Datos horarios de una estación de atrapanieblas a partir del clima REAL de Titicachi.

Antes este paso inventaba el clima con un generador sintético. Ahora toma el clima horario oficial de NASA
POWER para Titicachi (2015–2025) y lo lleva a lo que mediría una estación completa: temperatura, humedad,
presión, viento, dirección, niebla y volumen captado. Es el mismo código que usan el modelo de Titicachi y los
datos de demostración (`backend/app/business/ml/physical_volume.py`).

Lo que sigue siendo simulado:
- La niebla y el volumen salen de la fórmula física de captación, no de un sensor: no hay mediciones de
  volumen en Titicachi.
- El ruido de los sensores y las fallas (lecturas sin dato, que quedan vacías, nunca en 0).

A diferencia del modelo de Titicachi (que no usa viento ni niebla porque la estación del CEA no los mide),
la simulación supone una estación completa y usa las 16 variables.
"""

import sys
from pathlib import Path

import numpy as np
import pandas as pd

sys.path.insert(0, str(Path(__file__).resolve().parents[2] / "backend"))
from app.business.ml.physical_volume import MESH_AREA_M2, load_nasa_power, station_hours  # noqa: E402

SEED = 2026
SENSOR_GAP_RATE = 0.02  # fracción de lecturas faltantes (se representan como NaN/null, nunca 0)
# Ruido de cada sensor (desviación típica, en su unidad): el clima de NASA es un promedio de celda.
NOISE = {"temperatura": 0.3, "humedad_relativa": 1.0, "presion_atmosferica": 0.2, "velocidad_viento": 0.2}


def generate(seed: int = SEED) -> pd.DataFrame:
    rng = np.random.default_rng(seed)
    hours = station_hours(load_nasa_power(), MESH_AREA_M2)
    n = len(hours)
    for column, sigma in NOISE.items():
        hours[column] = hours[column] + rng.normal(0, sigma, n)
    hours["humedad_relativa"] = hours["humedad_relativa"].clip(0, 100)
    hours["velocidad_viento"] = hours["velocidad_viento"].clip(lower=0)
    # El volumen del pluviómetro varía alrededor del de la fórmula (salpicaduras, viento lateral).
    hours["volumen_captado"] = hours["volumen_captado"] * rng.lognormal(0, 0.15, n)

    df = hours.round(
        {
            "temperatura": 1,
            "humedad_relativa": 1,
            "presion_atmosferica": 1,
            "velocidad_viento": 2,
            "direccion_viento": 0,
            "niebla": 1,
            "volumen_captado": 3,
        }
    )
    df = df.rename_axis("measured_at").reset_index()
    # Fallas de sensor: la variable queda sin dato (NaN), no en cero.
    for column in df.columns[1:]:
        df.loc[rng.random(n) < SENSOR_GAP_RATE, column] = np.nan
    return df


def main(output_dir: Path) -> Path:
    output_dir.mkdir(parents=True, exist_ok=True)
    path = output_dir / "lecturas_horarias_nasa.csv"
    generate().to_csv(path, index=False)
    return path


if __name__ == "__main__":
    print(main(Path(__file__).parent / "salidas"))
