"""Demo en vivo: muestra cómo se anonimiza y preprocesa un mensaje.

Uso (desde la carpeta del proyecto, con el venv activo):
    python -m src.demo_anonimizar              ejemplos + modo interactivo
    python -m src.demo_anonimizar "mi texto"   procesa solo ese texto
"""

import sys

from src.preprocesar import anonimizar, preprocesar

# Ejemplos con datos inventados: nunca usar datos personales reales.
EJEMPLOS = [
    "hola xq no me funciona el internet?? mi celu es +56 9 1234 5678",
    "no me llego la boleta a mi correo cliente.prueba@ejemplo.cl, me la reenvian xfa",
    "quiero dar de baja el servicio, mi rut es 12.345.678-5",
]


def mostrar(texto: str) -> None:
    """Imprime las tres etapas: original, anonimizado y texto para el modelo."""
    print(f"  Original      : {texto}")
    print(f"  Anonimizado   : {anonimizar(texto)}")
    print(f"  Para el modelo: {preprocesar(texto)}")
    print()


def main() -> None:
    # La consola de Windows a veces no usa UTF-8; así se ven bien tildes y ñ.
    sys.stdout.reconfigure(encoding="utf-8")

    if len(sys.argv) > 1:
        mostrar(" ".join(sys.argv[1:]))
        return

    print("=== Ejemplos ===\n")
    for ejemplo in EJEMPLOS:
        mostrar(ejemplo)

    print("=== Escribe un mensaje (Enter vacío para salir) ===\n")
    while True:
        texto = input("> ").strip()
        if not texto:
            break
        mostrar(texto)


if __name__ == "__main__":
    main()
