"""Paso 1 — Descarga del clima horario oficial de NASA POWER para Titicachi (Chuma, La Paz).

Fuente: NASA Prediction Of Worldwide Energy Resources (POWER), API horaria por punto
(https://power.larc.nasa.gov/docs/services/api/temporal/hourly/). Variables meteorológicas de MERRA-2.
Se ejecuta una sola vez con Internet; el entrenamiento y la API trabajan luego sin conexión.
"""

import json
import sys
import time
import urllib.request
from datetime import UTC, datetime
from pathlib import Path

import pandas as pd

# Titicachi, municipio de Chuma, provincia Muñecas (OpenStreetMap): celda de NASA POWER a 3245 m.
LATITUDE, LONGITUDE = -15.5082, -68.8251
YEARS = range(2015, 2026)
PARAMETERS = ["T2M", "RH2M", "T2MDEW", "PS", "WS10M", "WD10M", "PRECTOTCORR", "CLOUD_AMT"]
URL = (
    "https://power.larc.nasa.gov/api/temporal/hourly/point?parameters={params}&community=AG"
    "&longitude={lon}&latitude={lat}&start={year}0101&end={year}1231&format=JSON&time-standard=UTC"
)
DATA_DIR = Path(__file__).parent / "datos"
OUTPUT = DATA_DIR / "nasa_power_titicachi_horario.csv"


def fetch_year(year: int) -> pd.DataFrame:
    url = URL.format(params=",".join(PARAMETERS), lon=LONGITUDE, lat=LATITUDE, year=year)
    for attempt in range(3):
        try:
            with urllib.request.urlopen(url, timeout=120) as response:  # noqa: S310 - URL fija de la NASA
                payload = json.load(response)
            break
        except OSError:
            if attempt == 2:
                raise
            time.sleep(10)
    values = payload["properties"]["parameter"]
    frame = pd.DataFrame({p: pd.Series(values[p]) for p in PARAMETERS})
    frame.index = pd.to_datetime(frame.index, format="%Y%m%d%H", utc=True)
    return frame.replace(-999.0, float("nan"))  # -999: dato faltante en POWER, nunca un valor real


def main() -> Path:
    DATA_DIR.mkdir(parents=True, exist_ok=True)
    frames = []
    for year in YEARS:
        frames.append(fetch_year(year))
        print(f"{year}: {len(frames[-1])} horas", file=sys.stderr)
    data = pd.concat(frames).rename_axis("measured_at")
    data.to_csv(OUTPUT)
    (DATA_DIR / "fuente.json").write_text(
        json.dumps(
            {
                "fuente": "NASA POWER (Prediction Of Worldwide Energy Resources), API horaria por punto",
                "url": "https://power.larc.nasa.gov/",
                "datos_base": "MERRA-2 (meteorología) y SYN1deg (nubosidad)",
                "cita": "NASA Langley Research Center (LaRC) POWER Project, funded through the NASA Earth Science "
                "Directorate Applied Science Program.",
                "lugar": "Titicachi, municipio de Chuma, provincia Muñecas, La Paz, Bolivia",
                "latitud": LATITUDE,
                "longitud": LONGITUDE,
                "elevacion_celda_m": 3245,
                "periodo": [f"{min(YEARS)}-01-01", f"{max(YEARS)}-12-31"],
                "zona_horaria": "UTC",
                "variables": {
                    "T2M": "temperatura a 2 m (°C)",
                    "RH2M": "humedad relativa a 2 m (%)",
                    "T2MDEW": "punto de rocío a 2 m (°C)",
                    "PS": "presión en superficie (kPa)",
                    "WS10M": "velocidad del viento a 10 m (m/s)",
                    "WD10M": "dirección del viento a 10 m (°)",
                    "PRECTOTCORR": "precipitación corregida (mm/h)",
                    "CLOUD_AMT": "nubosidad total (%)",
                },
                "descargado": datetime.now(UTC).isoformat(timespec="seconds"),
            },
            ensure_ascii=False,
            indent=2,
        ),
        encoding="utf-8",
    )
    return OUTPUT


if __name__ == "__main__":
    print(main())
