"""Comprueba las versiones y recursos básicos del entorno del proyecto."""

import importlib.metadata
import sys


def informar(nombre, correcto, detalle=""):
    """Muestra el resultado de una comprobación con símbolos ASCII."""
    estado = "OK" if correcto else "FALTA"
    sufijo = f": {detalle}" if detalle else ""
    print(f"[{estado}] {nombre}{sufijo}")
    return correcto


def main():
    """Ejecuta las comprobaciones y devuelve un código de salida."""
    resultados = []

    version_correcta = sys.version_info[:2] == (3, 11)
    resultados.append(
        informar("Python 3.11", version_correcta, sys.version.split()[0])
    )

    entorno_virtual = sys.prefix != sys.base_prefix
    resultados.append(informar("Entorno virtual", entorno_virtual))

    paquetes = [
        "pandas",
        "scikit-learn",
        "spacy",
        "joblib",
        "fastapi",
        "uvicorn",
        "python-telegram-bot",
        "python-dotenv",
        "ipykernel",
        "kaggle",
        "six",
    ]
    for paquete in paquetes:
        try:
            version = importlib.metadata.version(paquete)
            resultados.append(informar(paquete, True, version))
        except importlib.metadata.PackageNotFoundError:
            resultados.append(informar(paquete, False, "no instalado"))

    try:
        import spacy

        nlp = spacy.load("es_core_news_sm")
        lemas = [token.lemma_ for token in nlp("Mi internet no funciona")]
        resultados.append(informar("Modelo es_core_news_sm", True))
        print("Lemas: " + ", ".join(lemas))
    except (ImportError, OSError, ValueError) as error:
        resultados.append(
            informar("Modelo es_core_news_sm", False, str(error))
        )

    return 0 if all(resultados) else 1


if __name__ == "__main__":
    raise SystemExit(main())
