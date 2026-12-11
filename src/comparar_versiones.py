"""Compara la versión 1 y la versión 2 con el examen nuevo (data/prueba2).

Se corre UNA sola vez: el examen no se usó para entrenar ni ajustar ninguna
de las dos versiones. Ambas se miden con los mismos 60 tickets.
"""

import json
import sys
from pathlib import Path

import pandas as pd

from src.decidir import Asistente
from src.prueba_final import evaluar

RAIZ = Path(__file__).resolve().parent.parent
RUTA_EXAMEN = RAIZ / "data" / "prueba2" / "tickets_prueba2.csv"
CARPETA = RAIZ / "reports" / "prueba2"


def main():
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8")
    examen = pd.read_csv(RUTA_EXAMEN, encoding="utf-8-sig")
    CARPETA.mkdir(parents=True, exist_ok=True)
    resumenes = {}
    for version in ("v1", "v2"):
        detalle, resumen = evaluar(Asistente(models_dir=RAIZ / "models" / version), examen)
        detalle["autor"] = examen["autor"].to_numpy()
        detalle.to_csv(CARPETA / f"detalle_{version}.csv", index=False, encoding="utf-8")
        resumenes[version] = resumen
    (CARPETA / "resumen.json").write_text(json.dumps(resumenes, ensure_ascii=False, indent=2),
                                          encoding="utf-8")
    print(json.dumps(resumenes, ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main()
