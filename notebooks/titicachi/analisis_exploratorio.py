"""Fase 2 de CRISP-DM — Comprensión de los datos (análisis exploratorio) del modelo de Titicachi.

Calcula las estadísticas descriptivas, la climatología mensual, la calidad de los datos, las correlaciones
con el volumen del día siguiente y la importancia de las variables del modelo entrenado. Escribe tablas
CSV en `docs/figuras/modelo/datos/` y un resumen en `docs/figuras/modelo/estadisticas.md`; los gráficos
del informe se dibujan después con `graficos_informe.py` a partir de esas tablas.

Las correlaciones se calculan solo con el periodo de entrenamiento (2015–2022) para no mirar los datos de
prueba antes de evaluar; la importancia por permutación sí usa la prueba (2023–2025), porque mide el
modelo ya entrenado.

Uso (sin Internet; requiere haber ejecutado antes `ejecutar.py`):
    ../../backend/.venv/bin/python analisis_exploratorio.py
"""

import json
import shutil
from pathlib import Path

import joblib
import numpy as np
import pandas as pd
from sklearn.inspection import permutation_importance

from entrenar_evaluar import MODEL_VERSION, TEST_FROM
from preparar_datos import DATA, STATION_FEATURES, TARGET
from volumen_fisico import MESH_AREA_M2, estimated_liters_per_hour

HERE = Path(__file__).parent
SALIDAS = HERE / "salidas"
OUT = HERE.parents[1] / "docs" / "figuras" / "modelo"
TABLES = OUT / "datos"
TZ = "America/La_Paz"
MONTHS = ["Ene", "Feb", "Mar", "Abr", "May", "Jun", "Jul", "Ago", "Sep", "Oct", "Nov", "Dic"]

# Variables horarias de NASA POWER con su nombre y unidad en el informe.
HOURLY = {
    "temperatura": ("Temperatura", "°C"),
    "humedad": ("Humedad relativa", "%"),
    "punto_rocio": ("Punto de rocío", "°C"),
    "presion": ("Presión atmosférica", "hPa"),
    "viento": ("Velocidad del viento a 10 m", "m/s"),
    "nubosidad": ("Nubosidad", "%"),
    "precipitacion": ("Precipitación", "mm/h"),
    "volumen": ("Volumen estimado (malla de 40 m²)", "L/h"),
}
# Rangos físicos razonables (los mismos criterios de validación del sistema).
RANGES = {"temperatura": (-40, 60), "humedad": (0, 100), "presion": (300, 1100), "viento": (0, 60)}
# Variables del modelo con su nombre en el informe.
FEATURE_LABELS = {
    "volumen_dia": "Volumen del día",
    "volumen_dia_anterior": "Volumen del día anterior",
    "volumen_media_7d": "Volumen medio de 7 días",
    "humedad_media": "Humedad media",
    "humedad_max": "Humedad máxima",
    "horas_humedad_95": "Horas con humedad ≥ 95 %",
    "temperatura_media": "Temperatura media",
    "temperatura_rango": "Rango de temperatura",
    "presion_media": "Presión media",
    "presion_cambio": "Cambio de presión",
    "dia_anio_sen": "Época del año (seno)",
    "dia_anio_cos": "Época del año (coseno)",
    TARGET: "Volumen del día siguiente (objetivo)",
}


def load_hourly() -> pd.DataFrame:
    raw = pd.read_csv(DATA, parse_dates=["measured_at"])
    hourly = pd.DataFrame(
        {
            "temperatura": raw["T2M"],
            "humedad": raw["RH2M"],
            "punto_rocio": raw["T2MDEW"],
            "presion": raw["PS"] * 10,  # kPa → hPa
            "viento": raw["WS10M"],
            "nubosidad": raw["CLOUD_AMT"],
            "precipitacion": raw["PRECTOTCORR"],
            "volumen": estimated_liters_per_hour(raw["RH2M"], raw["CLOUD_AMT"], raw["WS10M"], MESH_AREA_M2),
        }
    )
    hourly.index = raw["measured_at"].dt.tz_convert(TZ)
    return hourly


def load_daily() -> pd.DataFrame:
    daily = pd.read_csv(SALIDAS / "dataset_diario_titicachi.csv", index_col="fecha", parse_dates=True)
    return daily[daily.index >= "2015-01-01"].dropna(subset=[TARGET]).sort_index()


def describe(frame: pd.DataFrame, labels: dict[str, tuple[str, str]]) -> pd.DataFrame:
    rows = []
    for column, (name, unit) in labels.items():
        s = frame[column]
        rows.append(
            {
                "variable": name,
                "unidad": unit,
                "n": int(s.notna().sum()),
                "faltantes": int(s.isna().sum()),
                "media": s.mean(),
                "desv_estandar": s.std(),
                "minimo": s.min(),
                "p25": s.quantile(0.25),
                "mediana": s.median(),
                "p75": s.quantile(0.75),
                "maximo": s.max(),
            }
        )
    return pd.DataFrame(rows).round(2)


def quality(hourly: pd.DataFrame) -> dict[str, object]:
    expected = pd.date_range(hourly.index.min(), hourly.index.max(), freq="h")
    out_of_range = {HOURLY[c][0]: int(((hourly[c] < lo) | (hourly[c] > hi)).sum()) for c, (lo, hi) in RANGES.items()}
    return {
        "desde": hourly.index.min().isoformat(),
        "hasta": hourly.index.max().isoformat(),
        "horas_esperadas": len(expected),
        "horas_presentes": len(hourly),
        "horas_duplicadas": int(hourly.index.duplicated().sum()),
        "horas_faltantes": len(expected.difference(hourly.index)),
        "valores_faltantes": int(hourly.isna().sum().sum()),
        "fuera_de_rango": out_of_range,
    }


def monthly_climate(hourly: pd.DataFrame, daily: pd.DataFrame) -> pd.DataFrame:
    by_month = hourly.groupby(hourly.index.month)
    years = hourly.index.year.nunique()
    volume = daily["volumen_dia"].groupby(daily.index.month)
    table = pd.DataFrame(
        {
            "mes": MONTHS,
            "temperatura_media_c": by_month["temperatura"].mean().values,
            "humedad_media_pct": by_month["humedad"].mean().values,
            "horas_humedad_95_pct": (by_month["humedad"].apply(lambda s: (s >= 95).mean()) * 100).values,
            "nubosidad_media_pct": by_month["nubosidad"].mean().values,
            "viento_medio_ms": by_month["viento"].mean().values,
            "precipitacion_mm_mes": (by_month["precipitacion"].sum() / years).values,
            "volumen_medio_l_dia": volume.mean().values,
            "volumen_p25_l_dia": volume.quantile(0.25).values,
            "volumen_p75_l_dia": volume.quantile(0.75).values,
        }
    )
    table["volumen_l_m2_dia"] = table["volumen_medio_l_dia"] / MESH_AREA_M2
    return table.round(3)


def humidity_histogram(hourly: pd.DataFrame) -> pd.DataFrame:
    edges = np.arange(0, 102.5, 2.5)
    counts, _ = np.histogram(hourly["humedad"].clip(upper=100), bins=edges)
    return pd.DataFrame({"desde": edges[:-1], "hasta": edges[1:], "horas": counts})


def correlations(daily: pd.DataFrame) -> pd.DataFrame:
    train = daily[daily.index < TEST_FROM]
    rows = []
    for feature in STATION_FEATURES:
        pair = train[[feature, TARGET]].dropna()
        rows.append(
            {
                "variable": FEATURE_LABELS[feature],
                "codigo": feature,
                "pearson": pair[feature].corr(pair[TARGET]),
                "spearman": pair[feature].corr(pair[TARGET], method="spearman"),
                "n": len(pair),
            }
        )
    return pd.DataFrame(rows).sort_values("pearson", key=abs, ascending=False).round(3)


def correlation_matrix(daily: pd.DataFrame) -> pd.DataFrame:
    train = daily[daily.index < TEST_FROM]
    columns = [*STATION_FEATURES, TARGET]
    return train[columns].corr().round(3)


def importance(daily: pd.DataFrame) -> pd.DataFrame:
    artifact = joblib.load(SALIDAS / f"modelo_{MODEL_VERSION}.joblib")
    test = daily[daily.index >= TEST_FROM]
    result = permutation_importance(
        artifact["model"],
        test[artifact["features"]],
        test[TARGET],
        scoring="neg_mean_absolute_error",
        n_repeats=20,
        random_state=0,
        n_jobs=-1,
    )
    return (
        pd.DataFrame(
            {
                "variable": [FEATURE_LABELS[f] for f in artifact["features"]],
                "codigo": artifact["features"],
                "aumento_mae_l_dia": result.importances_mean,
                "desv_estandar": result.importances_std,
            }
        )
        .sort_values("aumento_mae_l_dia", ascending=False)
        .round(3)
    )


def metrics_table() -> pd.DataFrame:
    metrics = json.loads((SALIDAS / "metricas.json").read_text(encoding="utf-8"))["metricas_prueba"]
    names = {
        "modelo": "HistGradientBoostingRegressor",
        "referencia_persistencia": "Referencia: persistencia",
        "referencia_media_7d": "Referencia: media de 7 días",
    }
    return pd.DataFrame(
        [
            {"modelo": names[k], "mae_l_dia": v["mae_litros"], "rmse_l_dia": v["rmse_litros"], "r2": v["r2"]}
            for k, v in metrics.items()
        ]
    )


HEADERS = {
    "variable": "Variable",
    "unidad": "Unidad",
    "n": "n",
    "faltantes": "Faltantes",
    "media": "Media",
    "desv_estandar": "Desv. estándar",
    "minimo": "Mínimo",
    "p25": "P25",
    "mediana": "Mediana",
    "p75": "P75",
    "maximo": "Máximo",
    "mes": "Mes",
    "temperatura_media_c": "Temp. media (°C)",
    "humedad_media_pct": "Humedad media (%)",
    "horas_humedad_95_pct": "Horas HR ≥ 95 (%)",
    "nubosidad_media_pct": "Nubosidad (%)",
    "viento_medio_ms": "Viento (m/s)",
    "precipitacion_mm_mes": "Lluvia (mm/mes)",
    "volumen_medio_l_dia": "Volumen (L/día)",
    "volumen_l_m2_dia": "Volumen (L/m²/día)",
    "pearson": "Pearson",
    "spearman": "Spearman",
    "aumento_mae_l_dia": "Aumento del MAE (L/día)",
    "modelo": "Modelo",
    "mae_l_dia": "MAE (L/día)",
    "rmse_l_dia": "RMSE (L/día)",
    "r2": "R²",
}


def es(value: float, decimals: int = 2) -> str:
    """Número con el formato del informe: punto de miles y coma decimal."""
    return f"{value:,.{decimals}f}".replace(",", "\x00").replace(".", ",").replace("\x00", ".")


def markdown_table(frame: pd.DataFrame) -> str:
    def cell(value: object) -> str:
        if isinstance(value, float):
            return es(value).replace("-", "−")
        return str(value)

    lines = ["| " + " | ".join(HEADERS.get(c, c) for c in frame.columns) + " |", "|" + "---|" * len(frame.columns)]
    lines += ["| " + " | ".join(cell(v) for v in row) + " |" for row in frame.itertuples(index=False)]
    return "\n".join(lines)


def main() -> None:
    TABLES.mkdir(parents=True, exist_ok=True)
    hourly, daily = load_hourly(), load_daily()

    hourly_stats = describe(hourly, HOURLY)
    daily_stats = describe(daily, {f: (FEATURE_LABELS[f], "") for f in [*STATION_FEATURES, TARGET]})
    climate = monthly_climate(hourly, daily)
    corr = correlations(daily)
    imp = importance(daily)
    metrics = metrics_table()
    checks = quality(hourly)

    hourly_stats.to_csv(TABLES / "descriptivas_horarias.csv", index=False)
    daily_stats.drop(columns="unidad").to_csv(TABLES / "descriptivas_diarias.csv", index=False)
    climate.to_csv(TABLES / "clima_mensual.csv", index=False)
    humidity_histogram(hourly).to_csv(TABLES / "histograma_humedad.csv", index=False)
    daily[["volumen_dia"]].assign(mes=daily.index.month).to_csv(TABLES / "volumen_diario.csv", index_label="fecha")
    corr.to_csv(TABLES / "correlaciones_objetivo.csv", index=False)
    correlation_matrix(daily).to_csv(TABLES / "matriz_correlacion.csv")
    imp.to_csv(TABLES / "importancia_permutacion.csv", index=False)
    metrics.to_csv(TABLES / "metricas_prueba.csv", index=False)
    shutil.copy(SALIDAS / "comparacion_real_vs_estimado.csv", TABLES / "comparacion_real_vs_estimado.csv")
    (TABLES / "calidad_datos.json").write_text(json.dumps(checks, ensure_ascii=False, indent=2), encoding="utf-8")

    wet = climate.loc[climate["volumen_medio_l_dia"].idxmax()]
    dry = climate.loc[climate["volumen_medio_l_dia"].idxmin()]
    top = corr.iloc[0]
    summary = f"""# Análisis exploratorio de los datos de Titicachi (fase 2 de CRISP-DM)

Generado por `notebooks/titicachi/analisis_exploratorio.py` a partir de NASA POWER (horario, 2015–2025) y
del conjunto diario del modelo `{MODEL_VERSION}`. Las tablas completas están en `datos/`.

## Calidad de los datos

- Periodo: {checks["desde"][:10]} a {checks["hasta"][:10]} (hora de Bolivia).
- Horas esperadas: {es(checks["horas_esperadas"], 0)}; presentes: {es(checks["horas_presentes"], 0)};
  faltantes: {checks["horas_faltantes"]}; duplicadas: {checks["horas_duplicadas"]}. (Los datos están en UTC;
  al pasar a la hora de Bolivia el primer registro cae el 31/12/2014, día que el modelo descarta.)
- Valores faltantes: {checks["valores_faltantes"]}. Valores fuera de rango físico:
  {", ".join(f"{k}: {v}" for k, v in checks["fuera_de_rango"].items())}.
- Días usados por el modelo: {es(len(daily), 0)} (entrenamiento hasta 2022 y prueba desde {TEST_FROM}).

## Estadísticas descriptivas (datos horarios)

{markdown_table(hourly_stats)}

## Climatología mensual

{
        markdown_table(
            climate[
                [
                    "mes",
                    "temperatura_media_c",
                    "humedad_media_pct",
                    "horas_humedad_95_pct",
                    "nubosidad_media_pct",
                    "viento_medio_ms",
                    "precipitacion_mm_mes",
                    "volumen_medio_l_dia",
                    "volumen_l_m2_dia",
                ]
            ]
        )
    }

- Mayor captación estimada: {wet["mes"]} ({es(wet["volumen_medio_l_dia"], 1)} L/día;
  {es(wet["volumen_l_m2_dia"])} L/m²/día).
- Menor captación estimada: {dry["mes"]} ({es(dry["volumen_medio_l_dia"], 1)} L/día;
  {es(dry["volumen_l_m2_dia"])} L/m²/día).

## Correlación con el volumen del día siguiente (entrenamiento 2015–2022)

{markdown_table(corr[["variable", "pearson", "spearman", "n"]])}

La variable más relacionada es «{top["variable"]}» (Pearson {es(top["pearson"])}).

## Importancia de las variables en el modelo (prueba 2023–2025)

Aumento del error medio absoluto (L/día) al desordenar cada variable (20 repeticiones):

{markdown_table(imp[["variable", "aumento_mae_l_dia", "desv_estandar"]])}

## Métricas en el periodo de prueba

{markdown_table(metrics)}
"""
    (OUT / "estadisticas.md").write_text(summary, encoding="utf-8")
    print(f"Tablas en {TABLES}\nResumen en {OUT / 'estadisticas.md'}")


if __name__ == "__main__":
    main()
