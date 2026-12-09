"""Gráficos del informe para el modelo de Titicachi (CRISP-DM: comprensión de datos, modelado y evaluación).

Lee las tablas que deja `analisis_exploratorio.py` en `docs/figuras/modelo/datos/` y dibuja cada figura en
PNG a 300 ppp, con el ancho útil de la página del informe (16 cm) y la tipografía Arial. Las figuras no
llevan título: el título y la fuente van en la leyenda de Word (ver `docs/figuras/README.md`).

Solo usa la biblioteca estándar, NumPy y matplotlib. matplotlib se usa únicamente aquí, para las figuras
del documento: no forma parte del sistema ni de la API.

Uso:
    python3 graficos_informe.py        # Python del sistema con matplotlib instalado
"""

import csv
from pathlib import Path

import matplotlib

matplotlib.use("Agg")
import matplotlib.dates
import matplotlib.patches
import matplotlib.pyplot as plt
import matplotlib.ticker
import numpy as np
from matplotlib.patches import FancyArrowPatch

OUT = Path(__file__).resolve().parents[2] / "docs" / "figuras" / "modelo"
DATA = OUT / "datos"
CM = 1 / 2.54
WIDTH = 16 * CM
MONTHS = ["Ene", "Feb", "Mar", "Abr", "May", "Jun", "Jul", "Ago", "Sep", "Oct", "Nov", "Dic"]

# Paleta Okabe–Ito (legible con daltonismo); además, cada serie se distingue por el tipo de línea.
BLUE, VERMILLION, GREEN, ORANGE = "#0072B2", "#D55E00", "#009E73", "#E69F00"
INK, MUTED, GRID = "#1A1A1A", "#5C5C5C", "#D9D9D9"

plt.rcParams.update(
    {
        "font.family": "Arial",
        "font.size": 9,
        "axes.edgecolor": MUTED,
        "axes.labelcolor": INK,
        "axes.spines.top": False,
        "axes.spines.right": False,
        "axes.grid": True,
        "axes.grid.axis": "y",
        "grid.color": GRID,
        "grid.linewidth": 0.6,
        "xtick.color": MUTED,
        "ytick.color": MUTED,
        "legend.frameon": False,
        "savefig.dpi": 300,
        "savefig.bbox": "tight",
        "axes.formatter.use_locale": False,
    }
)


def read(name: str) -> list[dict[str, str]]:
    with (DATA / name).open(encoding="utf-8") as f:
        return list(csv.DictReader(f))


def col(rows: list[dict[str, str]], key: str) -> np.ndarray:
    return np.array([float(r[key]) if r[key] != "" else np.nan for r in rows])


def es(value: float, decimals: int = 1) -> str:
    value = round(float(value), decimals) + 0.0  # evita «−0,00»
    return f"{value:.{decimals}f}".replace(".", ",").replace("-", "−")


def month_axis(ax: plt.Axes) -> None:
    """Fechas del eje como «Ene 2024», cada seis meses."""
    ax.xaxis.set_major_locator(matplotlib.dates.MonthLocator(bymonth=(1, 7)))
    ax.xaxis.set_major_formatter(
        matplotlib.ticker.FuncFormatter(
            lambda v, _: f"{MONTHS[matplotlib.dates.num2date(v).month - 1]} {matplotlib.dates.num2date(v).year}"
        )
    )


def comma_axis(ax: plt.Axes, axis: str = "y", decimals: int = 0) -> None:
    formatter = matplotlib.ticker.FuncFormatter(lambda v, _: es(v, decimals))
    (ax.yaxis if axis == "y" else ax.xaxis).set_major_formatter(formatter)


def rolling_mean(values: np.ndarray, window: int) -> np.ndarray:
    """Media móvil que ignora los días sin dato (cada punto exige al menos la mitad de la ventana)."""
    valid = ~np.isnan(values)
    sums = np.convolve(np.where(valid, values, 0), np.ones(window), mode="valid")
    counts = np.convolve(valid.astype(float), np.ones(window), mode="valid")
    return np.where(counts >= window / 2, sums / np.maximum(counts, 1), np.nan)


def save(fig: plt.Figure, name: str) -> None:
    fig.savefig(OUT / name, metadata={"Software": None})  # sin la marca de la herramienta en el PNG
    plt.close(fig)
    print(OUT / name)


# --- Metodología -------------------------------------------------------------------------------


def crisp_dm() -> None:
    """Ciclo CRISP-DM con lo que se hizo en cada fase del proyecto (Chapman et al., 2000)."""
    phases = [
        ("1. Comprensión del negocio", "Volumen de mañana (D+1)\npara planificar el riego"),
        ("2. Comprensión de los datos", "NASA POWER horario,\nTiticachi 2015–2025"),
        ("3. Preparación de los datos", "Volumen con la fórmula física\ny 12 variables diarias"),
        ("4. Modelado", "HistGradientBoostingRegressor\nTimeSeriesSplit (5 cortes)"),
        ("5. Evaluación", "Prueba 2023–2025\nMAE 36,9 L/día; R² 0,40"),
        ("6. Despliegue", "API, historial, reportes\ny reentrenamiento controlado"),
    ]
    fig, ax = plt.subplots(figsize=(WIDTH, WIDTH * 0.85))
    ax.set_xlim(-2.15, 2.15)
    ax.set_ylim(-2.05, 1.85)
    ax.axis("off")
    ax.grid(False)
    angles = np.deg2rad(90 - np.arange(6) * 60)
    centers = [(1.42 * np.cos(a), 1.5 * np.sin(a)) for a in angles]
    box_w, box_h = 1.46, 0.62
    boxes = []
    for i, ((title, detail), (x, y)) in enumerate(zip(phases, centers, strict=True)):
        color = BLUE if i == 1 else MUTED
        box = matplotlib.patches.FancyBboxPatch(
            (x - box_w / 2, y - box_h / 2),
            box_w,
            box_h,
            boxstyle="round,pad=0.02,rounding_size=0.08",
            facecolor="white",
            edgecolor=color,
            linewidth=1.5 if i == 1 else 1.0,
            zorder=2,
        )
        ax.add_patch(box)
        boxes.append(box)
        ax.text(x, y + 0.15, title, ha="center", va="center", fontsize=8.2, fontweight="bold", color=INK, zorder=3)
        ax.text(x, y - 0.1, detail, ha="center", va="center", fontsize=6.8, color=MUTED, zorder=3, linespacing=1.25)

    def arrow(a: int, b: int, **style: object) -> None:
        ax.add_patch(
            FancyArrowPatch(
                centers[a],
                centers[b],
                patchA=boxes[a],
                patchB=boxes[b],
                shrinkA=3,
                shrinkB=3,
                arrowstyle="-|>",
                mutation_scale=11,
                zorder=1,
                **style,
            )
        )

    for i in range(6):
        arrow(i, (i + 1) % 6, connectionstyle="arc3,rad=-0.15", color=MUTED, linewidth=1.0)
    # Retorno propio de CRISP-DM: la evaluación puede devolver el proyecto a la comprensión del negocio.
    arrow(4, 0, connectionstyle="arc3,rad=0.4", color=VERMILLION, linewidth=1.0, linestyle=(0, (4, 3)))
    ax.text(
        0.2,
        0.12,
        "Reentrenar con\nel volumen medido\npor la estación",
        ha="left",
        va="center",
        fontsize=7,
        color=VERMILLION,
        linespacing=1.3,
    )
    ax.plot([-2.1, -1.85], [-1.95, -1.95], color=MUTED, linewidth=1)
    ax.text(-1.8, -1.95, "Flujo del ciclo", fontsize=7, va="center", color=MUTED)
    ax.plot([-0.75, -0.5], [-1.95, -1.95], color=VERMILLION, linewidth=1, linestyle=(0, (4, 3)))
    ax.text(-0.45, -1.95, "Retorno a una fase anterior", fontsize=7, va="center", color=MUTED)
    save(fig, "fig01_ciclo_crisp_dm.png")


# --- Comprensión de los datos ------------------------------------------------------------------


def monthly_climate() -> None:
    rows = read("clima_mensual.csv")
    x = np.arange(12)
    panels = [
        ("humedad_media_pct", "Humedad media (%)", BLUE, 0),
        ("horas_humedad_95_pct", "Horas con HR ≥ 95 %\n(% del mes)", BLUE, 0),
        ("temperatura_media_c", "Temperatura media (°C)", ORANGE, 1),
        ("precipitacion_mm_mes", "Lluvia (mm/mes)", GREEN, 0),
    ]
    fig, axes = plt.subplots(2, 2, figsize=(WIDTH, WIDTH * 0.62), sharex=True)
    for ax, (key, label, color, decimals) in zip(axes.flat, panels, strict=True):
        values = col(rows, key)
        ax.bar(x, values, color=color, width=0.68)
        ax.set_ylabel(label)
        ax.set_xticks(x, [m[0] for m in MONTHS], fontsize=7.5)
        comma_axis(ax, decimals=decimals)
        if key == "temperatura_media_c":
            ax.set_ylim(0, max(values) * 1.15)
        for i in (int(np.argmax(values)), int(np.argmin(values))):
            ax.text(
                i,
                values[i],
                es(values[i], decimals if key != "temperatura_media_c" else 1),
                ha="center",
                va="bottom",
                fontsize=7,
                color=INK,
            )
    fig.tight_layout(h_pad=1.2, w_pad=2)
    save(fig, "fig02_climatologia_mensual.png")


def humidity_histogram() -> None:
    rows = read("histograma_humedad.csv")
    start, hours = col(rows, "desde"), col(rows, "horas")
    total = hours.sum()
    fig, ax = plt.subplots(figsize=(WIDTH, WIDTH * 0.45))
    colors = [VERMILLION if s >= 95 else BLUE for s in start]
    ax.bar(start, hours / total * 100, width=2.5, align="edge", color=colors, edgecolor="white", linewidth=0.5)
    ax.axvline(95, color=INK, linewidth=0.9, linestyle=(0, (4, 3)))
    share = hours[start >= 95].sum() / total * 100
    ax.text(
        94,
        ax.get_ylim()[1] * 0.92,
        f"HR ≥ 95 %: {es(share)} % de las horas\n(umbral de niebla)",
        ha="right",
        va="top",
        fontsize=7.5,
        color=INK,
    )
    ax.set_xlabel("Humedad relativa (%)")
    ax.set_ylabel("Horas (% del total)")
    ax.set_xlim(10, 100)
    comma_axis(ax)
    save(fig, "fig03_histograma_humedad.png")


def volume_boxplot() -> None:
    rows = read("volumen_diario.csv")
    volume, month = col(rows, "volumen_dia"), col(rows, "mes").astype(int)
    groups = [volume[(month == m) & ~np.isnan(volume)] for m in range(1, 13)]
    fig, ax = plt.subplots(figsize=(WIDTH, WIDTH * 0.45))
    box = ax.boxplot(
        groups,
        tick_labels=MONTHS,
        widths=0.55,
        patch_artist=True,
        showfliers=True,
        medianprops={"color": INK, "linewidth": 1.2},
        flierprops={"marker": "o", "markersize": 2, "markerfacecolor": MUTED, "markeredgecolor": "none", "alpha": 0.5},
        whiskerprops={"color": MUTED},
        capprops={"color": MUTED},
    )
    for patch in box["boxes"]:
        patch.set(facecolor="#CFE3F1", edgecolor=BLUE, linewidth=0.9)
    means = [g.mean() for g in groups]
    ax.plot(range(1, 13), means, marker="D", markersize=3.5, linestyle="none", color=VERMILLION, label="Media")
    ax.set_ylabel("Volumen estimado (L/día, malla de 40 m²)")
    ax.legend(loc="upper right", fontsize=7.5)
    save(fig, "fig04_volumen_por_mes.png")


def volume_series() -> None:
    rows = read("volumen_diario.csv")
    dates = np.array([np.datetime64(r["fecha"][:10]) for r in rows])
    volume = col(rows, "volumen_dia")
    window = 30
    rolling = rolling_mean(volume, window)
    fig, ax = plt.subplots(figsize=(WIDTH, WIDTH * 0.42))
    ax.plot(dates, volume, color="#B7B7B7", linewidth=0.4, label="Diario")
    ax.plot(dates[window - 1 :], rolling, color=BLUE, linewidth=1.6, label="Media móvil de 30 días")
    ax.axvline(np.datetime64("2023-01-01"), color=INK, linewidth=0.8, linestyle=(0, (4, 3)))
    ax.text(np.datetime64("2023-02-15"), ax.get_ylim()[1] * 0.95, "Prueba →", fontsize=7.5, va="top")
    ax.text(np.datetime64("2022-11-15"), ax.get_ylim()[1] * 0.95, "← Entrenamiento", fontsize=7.5, va="top", ha="right")
    ax.set_ylabel("Volumen estimado (L/día)")
    ax.xaxis.set_major_locator(matplotlib.dates.YearLocator())
    ax.xaxis.set_major_formatter(matplotlib.dates.DateFormatter("%Y"))
    ax.legend(loc="upper left", fontsize=7.5, ncol=2, bbox_to_anchor=(0, 1.12))
    save(fig, "fig05_serie_volumen.png")


def correlations() -> None:
    rows = read("correlaciones_objetivo.csv")[::-1]
    names, pearson = [r["variable"] for r in rows], col(rows, "pearson")
    fig, ax = plt.subplots(figsize=(WIDTH, WIDTH * 0.5))
    ax.barh(names, pearson, color=[BLUE if v >= 0 else VERMILLION for v in pearson], height=0.62)
    ax.axvline(0, color=MUTED, linewidth=0.8)
    for y, v in enumerate(pearson):
        ax.text(
            v + (0.012 if v >= 0 else -0.012),
            y,
            es(v, 2),
            va="center",
            ha="left" if v >= 0 else "right",
            fontsize=7,
            color=INK,
        )
    ax.set_xlabel("Correlación de Pearson con el volumen del día siguiente (2015–2022)")
    ax.set_xlim(-0.5, 0.7)
    ax.grid(axis="x")
    ax.grid(axis="y", visible=False)
    comma_axis(ax, "x", 1)
    save(fig, "fig06_correlaciones.png")


def correlation_matrix() -> None:
    with (DATA / "matriz_correlacion.csv").open(encoding="utf-8") as f:
        rows = list(csv.reader(f))
    labels = {
        "volumen_dia": "Vol. día",
        "volumen_dia_anterior": "Vol. día anterior",
        "volumen_media_7d": "Vol. media 7 d",
        "humedad_media": "Hum. media",
        "humedad_max": "Hum. máxima",
        "horas_humedad_95": "Horas HR ≥ 95",
        "temperatura_media": "Temp. media",
        "temperatura_rango": "Rango temp.",
        "presion_media": "Presión media",
        "presion_cambio": "Cambio presión",
        "dia_anio_sen": "Época (sen)",
        "dia_anio_cos": "Época (cos)",
        "volumen_dia_siguiente": "Vol. día siguiente",
    }
    names = [labels[c] for c in rows[0][1:]]
    matrix = np.array([[float(v) for v in r[1:]] for r in rows[1:]])
    fig, ax = plt.subplots(figsize=(WIDTH, WIDTH * 0.82))
    image = ax.imshow(matrix, cmap="RdBu_r", vmin=-1, vmax=1)
    ax.set_xticks(range(len(names)), names, rotation=45, ha="right", fontsize=7)
    ax.set_yticks(range(len(names)), names, fontsize=7)
    ax.grid(False)
    for i in range(len(names)):
        for j in range(len(names)):
            v = matrix[i, j]
            ax.text(j, i, es(v, 2), ha="center", va="center", fontsize=5.6, color="white" if abs(v) > 0.6 else INK)
    bar = fig.colorbar(image, ax=ax, fraction=0.04, pad=0.02)
    bar.set_label("Correlación de Pearson")
    bar.ax.yaxis.set_major_formatter(matplotlib.ticker.FuncFormatter(lambda v, _: es(v, 1)))
    save(fig, "fig07_matriz_correlacion.png")


# --- Modelado y evaluación ---------------------------------------------------------------------


def actual_vs_estimated() -> None:
    rows = read("comparacion_real_vs_estimado.csv")
    dates = np.array([np.datetime64(r["fecha_predicha"]) for r in rows])
    real, estimated = col(rows, "volumen_real"), col(rows, "volumen_estimado")
    window = 7

    def smooth(values: np.ndarray) -> np.ndarray:
        return rolling_mean(values, window)

    fig, ax = plt.subplots(figsize=(WIDTH, WIDTH * 0.42))
    ax.plot(dates[window - 1 :], smooth(real), color=BLUE, linewidth=1.3, label="Volumen estimado físicamente (real)")
    ax.plot(
        dates[window - 1 :],
        smooth(estimated),
        color=VERMILLION,
        linewidth=1.3,
        linestyle=(0, (5, 3)),
        label="Predicción del modelo",
    )
    ax.set_ylabel("Volumen (L/día, media de 7 días)")
    month_axis(ax)
    ax.legend(loc="upper left", fontsize=7.5, ncol=2, bbox_to_anchor=(0, 1.12))
    save(fig, "fig08_real_vs_estimado.png")


def scatter() -> None:
    rows = read("comparacion_real_vs_estimado.csv")
    real, estimated = col(rows, "volumen_real"), col(rows, "volumen_estimado")
    top = float(max(np.nanmax(real), np.nanmax(estimated))) * 1.03
    fig, ax = plt.subplots(figsize=(WIDTH * 0.62, WIDTH * 0.58))
    ax.scatter(real, estimated, s=7, color=BLUE, alpha=0.45, edgecolors="none")
    ax.plot([0, top], [0, top], color=INK, linewidth=0.9, linestyle=(0, (4, 3)), label="Predicción perfecta")
    ax.set_xlim(0, top)
    ax.set_ylim(0, top)
    ax.set_xlabel("Volumen real (L/día)")
    ax.set_ylabel("Volumen predicho (L/día)")
    ax.grid(axis="x")
    ax.legend(loc="upper left", fontsize=7.5)
    save(fig, "fig09_dispersion_real_estimado.png")


def metrics() -> None:
    rows = read("metricas_prueba.csv")
    names = ["Modelo\n(HistGradientBoosting)", "Persistencia\n(mañana = hoy)", "Media de 7 días"]
    mae, rmse = col(rows, "mae_l_dia"), col(rows, "rmse_l_dia")
    x = np.arange(len(rows))
    fig, ax = plt.subplots(figsize=(WIDTH, WIDTH * 0.42))
    ax.bar(x - 0.19, mae, width=0.36, color=BLUE, label="MAE")
    ax.bar(x + 0.19, rmse, width=0.36, color="#9CC4E4", edgecolor=BLUE, linewidth=0.8, hatch="////", label="RMSE")
    for xi, a, b in zip(x, mae, rmse, strict=True):
        ax.text(xi - 0.19, a, es(a), ha="center", va="bottom", fontsize=7.5)
        ax.text(xi + 0.19, b, es(b), ha="center", va="bottom", fontsize=7.5)
    ax.set_xticks(x, names, fontsize=8)
    ax.set_ylabel("Error (L/día)")
    ax.legend(loc="upper left", fontsize=7.5, ncol=2)
    ax.set_ylim(0, rmse.max() * 1.2)
    save(fig, "fig10_metricas_modelo.png")


def importance() -> None:
    rows = read("importancia_permutacion.csv")[::-1]
    names, value, std = [r["variable"] for r in rows], col(rows, "aumento_mae_l_dia"), col(rows, "desv_estandar")
    fig, ax = plt.subplots(figsize=(WIDTH, WIDTH * 0.5))
    ax.barh(names, value, xerr=std, color=BLUE, height=0.62, error_kw={"ecolor": MUTED, "elinewidth": 0.8})
    for y, v in enumerate(value):
        ax.text(v + std[y] + 0.15, y, es(v, 2), va="center", fontsize=7)
    ax.set_xlabel("Aumento del error medio absoluto al desordenar la variable (L/día)")
    ax.grid(axis="x")
    ax.grid(axis="y", visible=False)
    comma_axis(ax, "x")
    save(fig, "fig11_importancia_variables.png")


def main() -> None:
    if not (DATA / "calidad_datos.json").exists():
        raise SystemExit("Primero ejecute analisis_exploratorio.py (genera las tablas de docs/figuras/modelo/datos).")
    for draw in (
        crisp_dm,
        monthly_climate,
        humidity_histogram,
        volume_boxplot,
        volume_series,
        correlations,
        correlation_matrix,
        actual_vs_estimated,
        scatter,
        metrics,
        importance,
    ):
        draw()


if __name__ == "__main__":
    main()
