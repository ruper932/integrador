"""Paso 4 — Entrenamiento y evaluación del ÚNICO modelo de volumen con el clima real de Titicachi.

- Horizonte (confirmado): volumen total del día siguiente (D+1) con los datos disponibles al cierre del día D.
- Variables: las que mide la estación (temperatura, humedad, presión y volumen) y la estacionalidad.
- Objetivo: volumen ESTIMADO con la fórmula física de captación (ver volumen_fisico.py).
- Validación temporal: entrenamiento 2015–2022 (hiperparámetros con TimeSeriesSplit dentro de ese periodo)
  y prueba 2023–2025, nunca vista. Referencias: persistencia (mañana = hoy) y media de 7 días.
"""

import json
from datetime import UTC, datetime
from pathlib import Path

import joblib
import numpy as np
import pandas as pd
from preparar_datos import STATION_FEATURES, TARGET
from sklearn.ensemble import HistGradientBoostingRegressor
from sklearn.metrics import mean_absolute_error, mean_squared_error, r2_score
from sklearn.model_selection import GridSearchCV, TimeSeriesSplit
from volumen_fisico import EFFICIENCY, FOG_HUMIDITY, LWC_MAX_G_M3, MESH_AREA_M2

MODEL_VERSION = "titicachi-0.2.0"
TEST_FROM = "2023-01-01"
PARAM_GRID = {
    "max_depth": [3, 5],
    "learning_rate": [0.03, 0.08],
    "max_iter": [200, 400],
    "min_samples_leaf": [10, 30],
}


def metrics(y_true: pd.Series, y_pred: np.ndarray) -> dict[str, float]:
    return {
        "mae_litros": round(float(mean_absolute_error(y_true, y_pred)), 3),
        "rmse_litros": round(float(np.sqrt(mean_squared_error(y_true, y_pred))), 3),
        "r2": round(float(r2_score(y_true, y_pred)), 3),
    }


def main(dataset_path: Path, output_dir: Path) -> dict:
    data = pd.read_csv(dataset_path, index_col="fecha", parse_dates=True).sort_index()
    # Sin el 31/12/2014: día incompleto que aparece al pasar de UTC a la hora de Bolivia.
    data = data[data.index >= "2015-01-01"].dropna(subset=[TARGET])
    train, test = data[data.index < TEST_FROM], data[data.index >= TEST_FROM]

    search = GridSearchCV(
        HistGradientBoostingRegressor(random_state=0),
        PARAM_GRID,
        cv=TimeSeriesSplit(n_splits=5),
        scoring="neg_mean_absolute_error",
        n_jobs=-1,
    )
    search.fit(train[STATION_FEATURES], train[TARGET])
    model = search.best_estimator_
    predictions = np.clip(model.predict(test[STATION_FEATURES]), 0, None)

    fallback = train[TARGET].mean()
    report = {
        "advertencia": (
            "Clima REAL de Titicachi (NASA POWER) con volumen ESTIMADO por la fórmula física de captación: "
            "no hay mediciones de volumen. Reentrenar con el volumen medido por la estación."
        ),
        "version_modelo": MODEL_VERSION,
        "horizonte": "Volumen total del día siguiente (D+1) con los datos disponibles al cierre del día D",
        "horizonte_supuesto": "Volumen total del día siguiente (D+1) con los datos disponibles al cierre del día D",
        "fuente_datos": "NASA POWER horario (MERRA-2), Titicachi −15,508°, −68,825°, 2015–2025",
        "objetivo": {
            "definicion": "litros/hora = η · LWC · viento · área · 3,6 (Schemenauer y Cereceda, 1994)",
            "eficiencia_malla": EFFICIENCY,
            "lwc_max_g_m3": LWC_MAX_G_M3,
            "humedad_minima_niebla": FOG_HUMIDITY,
        },
        "area_malla_m2": MESH_AREA_M2,
        "entrenado_en": datetime.now(UTC).isoformat(timespec="seconds"),
        "periodo_entrenamiento": [str(train.index.min().date()), str(train.index.max().date())],
        "periodo_prueba": [str(test.index.min().date()), str(test.index.max().date())],
        "dias_entrenamiento": len(train),
        "dias_prueba": len(test),
        "variables": STATION_FEATURES,
        "hiperparametros": search.best_params_,
        "mae_validacion_cruzada_temporal": round(-float(search.best_score_), 3),
        "metricas_prueba": {
            "modelo": metrics(test[TARGET], predictions),
            "referencia_persistencia": metrics(test[TARGET], test["volumen_dia"].fillna(fallback)),
            "referencia_media_7d": metrics(test[TARGET], test["volumen_media_7d"].fillna(fallback)),
        },
        "volumen_medio_diario_prueba_litros": round(float(test[TARGET].mean()), 3),
    }

    # Climatología de Titicachi (media de cada variable por día del año, 2015–2025): la API la usa para
    # completar las variables que la estación no midió, y lo indica en cada predicción.
    climatology = data[STATION_FEATURES].groupby(data.index.day_of_year).mean().round(4)
    report["climatologia"] = "Medias por día del año, NASA POWER 2015–2025 (volumen para 40 m²)"

    output_dir.mkdir(parents=True, exist_ok=True)
    joblib.dump(
        {
            "model": model,
            "features": STATION_FEATURES,
            "metadata": report,
            "climatologia": {int(day): row.dropna().to_dict() for day, row in climatology.iterrows()},
        },
        output_dir / f"modelo_{MODEL_VERSION}.joblib",
    )
    (output_dir / "metricas.json").write_text(json.dumps(report, ensure_ascii=False, indent=2), encoding="utf-8")
    pd.DataFrame(
        {
            "volumen_real": test[TARGET].round(3),
            "volumen_estimado": predictions.round(3),
            "error": (predictions - test[TARGET]).round(3),
        },
        index=test.index.shift(1, freq="D").rename("fecha_predicha"),
    ).to_csv(output_dir / "comparacion_real_vs_estimado.csv")
    return report


if __name__ == "__main__":
    out = Path(__file__).parent / "salidas"
    print(json.dumps(main(out / "dataset_diario_titicachi.csv", out), ensure_ascii=False, indent=2))
