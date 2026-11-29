"""Paso 3 — Conjunto diario de entrenamiento con el mismo código de variables que usa la API.

El clima de NASA POWER se lleva al formato de las lecturas de la estación (mismas columnas y unidades
que `sensor_readings`) y se agrega por día con `build_daily` del backend. Así el modelo ve, al
entrenar, exactamente las variables que la API calcula en vivo.

La estación del CEA no mide viento ni niebla: esas columnas quedan vacías (`null`, nunca 0) y el modelo
no las usa. El viento sí entra en el volumen estimado (objetivo), que es lo que la estación medirá.
"""

import sys
from pathlib import Path

import numpy as np
import pandas as pd
from volumen_fisico import MESH_AREA_M2, estimated_liters_per_hour

sys.path.insert(0, str(Path(__file__).resolve().parents[2] / "backend"))
from app.business.ml.features import FEATURES, TARGET, build_daily  # noqa: E402

# Variables que la estación mide en vivo (sin viento ni niebla) + volumen y estacionalidad.
NOT_MEASURED = {"viento_medio", "niebla_media", "horas_niebla_40", "niebla_ultimas_6h"}
STATION_FEATURES = [f for f in FEATURES if f not in NOT_MEASURED]

DATA = Path(__file__).parent / "datos" / "nasa_power_titicachi_horario.csv"


def hourly_like_station(path: Path = DATA) -> pd.DataFrame:
    climate = pd.read_csv(path, parse_dates=["measured_at"])
    return pd.DataFrame(
        {
            "measured_at": climate["measured_at"],
            "temperatura": climate["T2M"],
            "humedad_relativa": climate["RH2M"],
            "presion_atmosferica": climate["PS"] * 10,  # kPa → hPa, la unidad del sensor
            "velocidad_viento": np.nan,
            "niebla": np.nan,
            "volumen_captado": estimated_liters_per_hour(
                climate["RH2M"], climate["CLOUD_AMT"], climate["WS10M"], MESH_AREA_M2
            ),
        }
    )


def main(output_dir: Path) -> Path:
    output_dir.mkdir(parents=True, exist_ok=True)
    daily = build_daily(hourly_like_station())
    path = output_dir / "dataset_diario_titicachi.csv"
    daily.to_csv(path, index_label="fecha")
    return path


__all__ = ["STATION_FEATURES", "TARGET", "main"]

if __name__ == "__main__":
    print(main(Path(__file__).parent / "salidas"))
