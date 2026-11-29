"""Ejecuta el flujo completo del modelo de Titicachi (sin Internet; los datos ya están descargados).

    ../../backend/.venv/bin/python ejecutar.py           # preparar y entrenar
    ../../backend/.venv/bin/python ejecutar.py --descargar   # además, volver a descargar NASA POWER
"""

import json
import sys
from pathlib import Path

import entrenar_evaluar
import preparar_datos

OUT = Path(__file__).parent / "salidas"

if "--descargar" in sys.argv:
    import descargar_nasa_power

    descargar_nasa_power.main()
report = entrenar_evaluar.main(preparar_datos.main(OUT), OUT)
print(json.dumps({k: report[k] for k in ("version_modelo", "periodo_entrenamiento", "periodo_prueba",
                                          "hiperparametros", "metricas_prueba", "volumen_medio_diario_prueba_litros")},
                 ensure_ascii=False, indent=2))
