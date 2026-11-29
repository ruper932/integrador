# Análisis exploratorio de los datos de Titicachi (fase 2 de CRISP-DM)

Generado por `notebooks/titicachi/analisis_exploratorio.py` a partir de NASA POWER (horario, 2015–2025) y
del conjunto diario del modelo `titicachi-0.2.0`. Las tablas completas están en `datos/`.

## Calidad de los datos

- Periodo: 2014-12-31 a 2025-12-31 (hora de Bolivia).
- Horas esperadas: 96.432; presentes: 96.432;
  faltantes: 0; duplicadas: 0. (Los datos están en UTC;
  al pasar a la hora de Bolivia el primer registro cae el 31/12/2014, día que el modelo descarta.)
- Valores faltantes: 0. Valores fuera de rango físico:
  Temperatura: 0, Humedad relativa: 0, Presión atmosférica: 0, Velocidad del viento a 10 m: 0.
- Días usados por el modelo: 4.017 (entrenamiento hasta 2022 y prueba desde 2023-01-01).

## Estadísticas descriptivas (datos horarios)

| Variable | Unidad | n | Faltantes | Media | Desv. estándar | Mínimo | P25 | Mediana | P75 | Máximo |
|---|---|---|---|---|---|---|---|---|---|---|
| Temperatura | °C | 96432 | 0 | 10,57 | 3,53 | −1,16 | 7,99 | 10,13 | 13,23 | 23,46 |
| Humedad relativa | % | 96432 | 0 | 82,92 | 17,55 | 14,04 | 70,99 | 89,47 | 97,97 | 100,00 |
| Punto de rocío | °C | 96432 | 0 | 7,19 | 2,94 | −18,02 | 5,75 | 7,71 | 9,26 | 13,51 |
| Presión atmosférica | hPa | 96432 | 0 | 693,26 | 1,72 | 686,00 | 692,10 | 693,30 | 694,40 | 699,40 |
| Velocidad del viento a 10 m | m/s | 96432 | 0 | 3,13 | 2,01 | 0,00 | 1,37 | 2,83 | 4,70 | 11,38 |
| Nubosidad | % | 96432 | 0 | 71,02 | 25,98 | 0,00 | 51,49 | 76,58 | 95,70 | 100,00 |
| Precipitación | mm/h | 96432 | 0 | 0,12 | 0,30 | 0,00 | 0,00 | 0,01 | 0,10 | 11,12 |
| Volumen estimado (malla de 40 m²) | L/h | 96432 | 0 | 2,94 | 5,94 | 0,00 | 0,00 | 0,00 | 3,09 | 57,60 |

## Climatología mensual

| Mes | Temp. media (°C) | Humedad media (%) | Horas HR ≥ 95 (%) | Nubosidad (%) | Viento (m/s) | Lluvia (mm/mes) | Volumen (L/día) | Volumen (L/m²/día) |
|---|---|---|---|---|---|---|---|---|
| Ene | 11,09 | 86,86 | 43,27 | 85,52 | 3,57 | 154,51 | 107,00 | 2,67 |
| Feb | 10,96 | 88,28 | 45,46 | 87,59 | 3,54 | 151,53 | 118,23 | 2,96 |
| Mar | 10,73 | 88,91 | 47,20 | 82,25 | 3,39 | 134,75 | 111,86 | 2,80 |
| Abr | 10,64 | 86,67 | 43,70 | 73,03 | 2,92 | 75,18 | 81,00 | 2,02 |
| May | 10,23 | 83,22 | 39,17 | 64,50 | 2,55 | 49,83 | 56,89 | 1,42 |
| Jun | 9,42 | 80,90 | 35,77 | 55,67 | 2,43 | 49,12 | 43,48 | 1,09 |
| Jul | 9,05 | 79,04 | 31,88 | 53,06 | 2,50 | 25,61 | 37,72 | 0,94 |
| Ago | 9,46 | 77,34 | 27,60 | 55,51 | 2,73 | 23,17 | 31,08 | 0,78 |
| Sep | 10,54 | 79,35 | 31,87 | 62,36 | 3,27 | 28,76 | 46,18 | 1,16 |
| Oct | 11,47 | 79,30 | 32,48 | 72,25 | 3,59 | 58,19 | 57,36 | 1,43 |
| Nov | 11,75 | 80,90 | 34,61 | 76,00 | 3,56 | 80,87 | 64,49 | 1,61 |
| Dic | 11,59 | 84,63 | 40,20 | 85,44 | 3,59 | 135,09 | 94,53 | 2,36 |

- Mayor captación estimada: Feb (118,2 L/día;
  2,96 L/m²/día).
- Menor captación estimada: Ago (31,1 L/día;
  0,78 L/m²/día).

## Correlación con el volumen del día siguiente (entrenamiento 2015–2022)

| Variable | Pearson | Spearman | n |
|---|---|---|---|
| Volumen del día | 0,53 | 0,58 | 2922 |
| Volumen medio de 7 días | 0,45 | 0,45 | 2919 |
| Humedad media | 0,37 | 0,42 | 2922 |
| Época del año (coseno) | 0,35 | 0,36 | 2922 |
| Horas con humedad ≥ 95 % | 0,35 | 0,39 | 2922 |
| Rango de temperatura | −0,33 | −0,35 | 2922 |
| Volumen del día anterior | 0,30 | 0,33 | 2921 |
| Temperatura media | 0,29 | 0,34 | 2922 |
| Presión media | −0,26 | −0,28 | 2922 |
| Humedad máxima | 0,24 | 0,33 | 2922 |
| Época del año (seno) | 0,24 | 0,26 | 2922 |
| Cambio de presión | −0,01 | −0,03 | 2922 |

La variable más relacionada es «Volumen del día» (Pearson 0,53).

## Importancia de las variables en el modelo (prueba 2023–2025)

Aumento del error medio absoluto (L/día) al desordenar cada variable (20 repeticiones):

| Variable | Aumento del MAE (L/día) | Desv. estándar |
|---|---|---|
| Volumen del día | 14,09 | 0,91 |
| Temperatura media | 1,88 | 0,30 |
| Época del año (seno) | 1,25 | 0,29 |
| Presión media | 0,97 | 0,25 |
| Volumen medio de 7 días | 0,94 | 0,17 |
| Época del año (coseno) | 0,80 | 0,19 |
| Humedad máxima | 0,40 | 0,12 |
| Horas con humedad ≥ 95 % | 0,26 | 0,12 |
| Cambio de presión | 0,21 | 0,06 |
| Rango de temperatura | 0,16 | 0,03 |
| Volumen del día anterior | 0,12 | 0,18 |
| Humedad media | 0,06 | 0,08 |

## Métricas en el periodo de prueba

| Modelo | MAE (L/día) | RMSE (L/día) | R² |
|---|---|---|---|
| HistGradientBoostingRegressor | 36,92 | 50,62 | 0,40 |
| Referencia: persistencia | 43,26 | 62,81 | 0,08 |
| Referencia: media de 7 días | 44,44 | 59,33 | 0,18 |
