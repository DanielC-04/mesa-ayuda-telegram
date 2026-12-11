"""Entrena la versión 2: igual que la versión 1, más los 80 tickets propios.

La versión 1 quedó congelada en models/v1 (la que se probó el 6/12). La
versión 2 se guarda en models/v2 con sus propios umbrales, calculados con la
misma regla que la versión 1. Se ejecuta con: python -m src.version2
"""

import json

from src import entrenar, umbrales

CARPETA_V2 = entrenar.RAIZ / "models" / "v2"


def main():
    entrenar.entrenar_todo(usar_propios=True, carpeta=CARPETA_V2)
    umbrales.main(usar_propios=True, carpeta_modelos=CARPETA_V2,
                  carpeta_informes=entrenar.RAIZ / "reports" / "v2")
    print("Versión 2 guardada en", CARPETA_V2)
    print(json.loads((CARPETA_V2 / "umbrales.json").read_text(encoding="utf-8")))


if __name__ == "__main__":
    main()
