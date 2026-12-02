"""Valida los datos reservados para la prueba final y el banco de FAQ."""

from pathlib import Path
import re
import unicodedata

import pandas as pd

from src import preprocesar


AREAS = sorted(set(preprocesar.MAPA_AREAS.values()))
URGENCIAS = ["baja", "media", "crítica"]
_COLUMNAS_TICKETS = ["id", "texto", "area", "urgencia", "notas"]
_COLUMNAS_FAQ = ["id", "area", "pregunta", "variantes", "respuesta", "revisada"]


def _sugerir(valor, permitidos):
    """Sugiere una etiqueta solo si coincide al ignorar mayúsculas y tildes."""
    def comparable(texto):
        separado = unicodedata.normalize("NFD", texto.casefold())
        return "".join(c for c in separado if unicodedata.category(c) != "Mn")

    coincidencias = [opcion for opcion in permitidos if comparable(opcion) == comparable(valor)]
    return coincidencias[0] if len(coincidencias) == 1 else None


def _leer(ruta, columnas):
    errores = []
    try:
        datos = pd.read_csv(ruta, dtype=str, keep_default_na=False, encoding="utf-8-sig")
    except FileNotFoundError:
        return [f"No se encontró el archivo: {ruta}"], None
    except (UnicodeDecodeError, pd.errors.ParserError, OSError) as exc:
        return [f"No se pudo leer {ruta}: {exc}"], None
    faltan = [col for col in columnas if col not in datos.columns]
    sobran = [col for col in datos.columns if col not in columnas]
    if faltan or sobran:
        detalle = []
        if faltan:
            detalle.append("faltan: " + ", ".join(faltan))
        if sobran:
            detalle.append("sobran: " + ", ".join(sobran))
        errores.append("Las columnas no coinciden exactamente (" + "; ".join(detalle) + ").")
        return errores, None
    return errores, datos


def _validar_ids(datos, errores):
    vistos = set()
    ids_validos = True
    for indice, valor in enumerate(datos["id"], start=2):
        valor = valor.strip()
        if not valor:
            ids_validos = False
            errores.append(f"Fila {indice}: id vacío.")
        elif not re.fullmatch(r"[+-]?\d+", valor):
            ids_validos = False
            errores.append(f"Fila {indice}: id no entero: {valor!r}.")
        elif int(valor) in vistos:
            ids_validos = False
            errores.append(f"Fila {indice}: id duplicado: {valor!r}.")
        else:
            vistos.add(int(valor))
    # La conversión se hace solo si todos los identificadores pasaron la validación.
    if ids_validos:
        datos["id"] = datos["id"].astype(int)


def _validar_areas(datos, errores):
    for indice, valor in enumerate(datos["area"], start=2):
        if valor not in AREAS:
            sugerencia = _sugerir(valor, AREAS)
            sufijo = f" ¿Quiso decir {sugerencia!r}?" if sugerencia else ""
            errores.append(f"Fila {indice}: área inválida {valor!r}.{sufijo}")


def _aviso_privacidad(texto, identificador):
    if preprocesar.anonimizar(texto) != texto:
        return f"Posibles datos personales en id {identificador}; revise el texto."
    return None


def validar_tickets_propios(ruta):
    """Revisa estructura, etiquetas y señales de riesgo sin alterar los textos."""
    errores, datos = _leer(ruta, _COLUMNAS_TICKETS)
    avisos = []
    if datos is None:
        return errores, avisos, None
    _validar_ids(datos, errores)
    _validar_areas(datos, errores)
    for indice, fila in datos.iterrows():
        num_fila = indice + 2
        texto = fila["texto"]
        if not texto.strip():
            errores.append(f"Fila {num_fila}: texto vacío.")
        urgencia = fila["urgencia"]
        if urgencia not in URGENCIAS:
            sugerencia = _sugerir(urgencia, URGENCIAS)
            sufijo = f" ¿Quiso decir {sugerencia!r}?" if sugerencia else ""
            errores.append(f"Fila {num_fila}: urgencia inválida {urgencia!r}.{sufijo}")
        aviso = _aviso_privacidad(texto, fila["id"])
        if aviso:
            avisos.append(aviso)
        if len(texto) > 600:
            avisos.append(f"El texto del id {fila['id']} supera 600 caracteres; no parece un chat breve.")
    if len(datos) == 0:
        # Con la plantilla vacía, un aviso por cada área solo agregaría ruido.
        avisos.append("Todavía no hay tickets.")
        return errores, avisos, datos
    if len(datos) < 60:
        avisos.append(f"Hay {len(datos)} tickets; se sugieren al menos 60.")
    conteos_area = datos["area"].value_counts()
    conteos_criticos = datos.loc[datos["urgencia"] == "crítica", "area"].value_counts()
    for area in AREAS:
        # Con menos de 10 tickets, un solo error cambia el resultado del área en más de 10 puntos.
        if conteos_area.get(area, 0) < 10:
            avisos.append(f"El área {area!r} tiene menos de 10 tickets.")
        if area != "soporte técnico" and conteos_criticos.get(area, 0) == 0:
            avisos.append(f"El área {area!r} no tiene tickets de urgencia crítica.")
    normalizados = datos["texto"].str.strip().str.lower()
    for identificador in datos.loc[normalizados.duplicated(keep=False), "id"]:
        avisos.append(f"Texto duplicado después de quitar espacios y pasar a minúsculas (id {identificador}).")
    # Evita listar el contenido; solo informa el identificador que debe revisarse.
    return errores, avisos, datos


def validar_faq(ruta):
    """Valida el banco de respuestas escritas y separa borradores de revisadas."""
    errores, datos = _leer(ruta, _COLUMNAS_FAQ)
    avisos = []
    if datos is None:
        return errores, avisos, None
    _validar_ids(datos, errores)
    _validar_areas(datos, errores)
    for indice, fila in datos.iterrows():
        numero = indice + 2
        if not fila["pregunta"].strip():
            errores.append(f"Fila {numero}: pregunta vacía.")
        if not fila["respuesta"].strip():
            errores.append(f"Fila {numero}: respuesta vacía.")
        if fila["revisada"] not in ("si", "no"):
            errores.append(f"Fila {numero}: revisada inválida {fila['revisada']!r}; use 'si' o 'no'.")
        if len(fila["respuesta"]) > 500:
            avisos.append(f"La respuesta del id {fila['id']} supera 500 caracteres.")
        for campo in ("pregunta", "variantes", "respuesta"):
            aviso = _aviso_privacidad(fila[campo], fila["id"])
            if aviso:
                avisos.append(aviso)
    if len(datos) == 0:
        avisos.append("Todavía no hay preguntas frecuentes.")
    elif len(datos) < 30:
        avisos.append(f"Hay {len(datos)} preguntas frecuentes; se sugieren al menos 30.")
    textos = []
    for _, fila in datos.iterrows():
        textos.append((fila["pregunta"].strip().casefold(), fila["id"]))
        textos.extend((variante.strip().casefold(), fila["id"]) for variante in fila["variantes"].split("|") if variante.strip())
    vistos = set()
    repetidos = set()
    for texto, identificador in textos:
        if texto in vistos:
            repetidos.add(identificador)
        vistos.add(texto)
    for identificador in sorted(repetidos, key=str):
        avisos.append(f"Pregunta o variante duplicada en el banco (id {identificador}).")
    sin_revisar = int((datos["revisada"] == "no").sum())
    if sin_revisar:
        avisos.append(f"Hay {sin_revisar} FAQ con revisada=no; el bot solo usa revisada=si.")
    return errores, avisos, datos


def preguntas_faq(datos):
    """Entrega al bot solo respuestas aprobadas, junto a sus variantes no vacías."""
    salida = []
    if datos is None:
        return salida
    for _, fila in datos.iterrows():
        if fila["revisada"] != "si":
            continue
        preguntas = [fila["pregunta"]]
        preguntas.extend(variante.strip() for variante in fila["variantes"].split("|") if variante.strip())
        salida.append({"id": fila["id"], "area": fila["area"], "preguntas": preguntas, "respuesta": fila["respuesta"]})
    return salida


def _resumen(datos, columna):
    if datos is None:
        return "sin datos"
    conteos = datos[columna].value_counts().to_dict()
    return ", ".join(f"{clave}: {cantidad}" for clave, cantidad in conteos.items()) or "ninguno"


def main(ruta_tickets=None, ruta_faq=None):
    """Valida ambos archivos desde la raíz del proyecto y devuelve código de salida."""
    raiz = Path(__file__).resolve().parent.parent
    ruta_tickets = Path(ruta_tickets) if ruta_tickets is not None else raiz / "data" / "propios" / "tickets_propios.csv"
    ruta_faq = Path(ruta_faq) if ruta_faq is not None else raiz / "data" / "faq" / "preguntas_frecuentes.csv"
    errores_t, avisos_t, tickets = validar_tickets_propios(ruta_tickets)
    if ruta_faq.exists():
        errores_f, avisos_f, faq = validar_faq(ruta_faq)
    else:
        errores_f, faq = [], None
        avisos_f = [f"No se encontró el archivo FAQ: {ruta_faq}"]
    print(f"Tickets: {0 if tickets is None else len(tickets)}; por área: {_resumen(tickets, 'area')}; por urgencia: {_resumen(tickets, 'urgencia')}")
    print(f"FAQ: {0 if faq is None else len(faq)}; por área: {_resumen(faq, 'area')}; por revisada: {_resumen(faq, 'revisada')}")
    for error in errores_t + errores_f:
        print("ERROR: " + error)
    for aviso in avisos_t + avisos_f:
        print("AVISO: " + aviso)
    return 1 if errores_t or errores_f else 0


if __name__ == "__main__":
    raise SystemExit(main())
