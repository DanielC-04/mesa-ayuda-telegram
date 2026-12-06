"""Lógica del bot sin red: qué responder, qué avisar y qué registrar."""

import csv
import hashlib
import json
import logging
import os
from datetime import date, datetime
from pathlib import Path

AREA_A_VARIABLE = {
    "soporte técnico": "CHAT_ID_SOPORTE",
    "facturación y pagos": "CHAT_ID_FACTURACION",
    "ventas": "CHAT_ID_VENTAS",
    "devoluciones": "CHAT_ID_DEVOLUCIONES",
    "atención general": "CHAT_ID_GENERAL",
}

_contador = 0
_fecha_contador = None
logger = logging.getLogger(__name__)

def nombre_tema(emoji, caso_id, texto_anonimo):
    palabras = (texto_anonimo or "").split()[:5]
    nombre = f"{emoji} {caso_id} · {' '.join(palabras)}".rstrip()
    return nombre[:128]


def cargar_casos(ruta):
    archivo = Path(ruta)
    if not archivo.exists():
        return {}
    with archivo.open(encoding="utf-8") as entrada:
        return json.load(entrada)


def guardar_casos(ruta, casos):
    archivo = Path(ruta)
    archivo.parent.mkdir(parents=True, exist_ok=True)
    temporal = archivo.with_name(archivo.name + ".tmp")
    with temporal.open("w", encoding="utf-8") as salida:
        json.dump(casos, salida, ensure_ascii=False, indent=2)
    os.replace(temporal, archivo)


def eliminar_caso(ruta, casos, caso_id):
    casos.pop(caso_id, None)
    guardar_casos(ruta, casos)  # Se borra el original al cerrar para limitar su retención.


def nuevo_caso_id(fecha=None, contador=None):
    """Crea un identificador consecutivo para un caso."""
    global _contador, _fecha_contador
    dia = fecha or date.today()
    if isinstance(dia, str):
        dia = date.fromisoformat(dia)
    if contador is None:
        if _fecha_contador != dia:
            _fecha_contador = dia
            _contador = 0
        _contador += 1
        numero = _contador
    else:
        numero = contador
    return f"C-{dia:%Y%m%d}-{numero:04d}"


def aviso_grupo(resultado, caso_id, prefijo, extra=None):
    """Prepara un aviso con el texto anonimizado que devuelve la API."""
    lineas = [f"{prefijo} | Caso {caso_id}"]
    if resultado.get("area") is not None:
        lineas.append(f"Área: {resultado['area']} ({resultado.get('prob_area', 0):.0%})")
    if resultado.get("urgencia") is not None:
        lineas.append(
            f"Urgencia: {resultado['urgencia']} "
            f"(probabilidad crítica: {resultado.get('prob_critica', 0):.0%})"
        )
    lineas.extend([
        f"Motivo: {resultado.get('motivo', '')}",
        f"Mensaje (anonimizado): {resultado.get('texto_anonimo', '')}",
    ])
    if extra:
        lineas.append(extra)
    return "\n".join(lineas)


def planificar(resultado, caso_id):
    """Convierte la decisión de la API en acciones para el bot."""
    accion = resultado.get("accion")
    motivo = resultado.get("motivo") or ""
    area = resultado.get("area")
    if accion == "responder_faq":
        respuesta = resultado.get("respuesta") or ""
        if resultado.get("confirmar"):
            return {"mensaje_cliente": respuesta + "\n\n¿Te sirvió esta respuesta?",
                    "botones": True, "aviso_grupo": None, "area_grupo": None,
                    "derivado": False}
        return {"mensaje_cliente": respuesta, "botones": False,
                "aviso_grupo": None, "area_grupo": None, "derivado": False}
    if accion == "derivar_persona":
        if motivo == "mensaje sin contenido":
            return {"mensaje_cliente": "Por favor, describe brevemente tu problema para poder ayudarte.",
                    "botones": False, "aviso_grupo": None, "area_grupo": None,
                    "derivado": False}
        if motivo.startswith("urgencia crítica"):
            prefijo = "🔴 CRÍTICO"
        elif "duda" in motivo.lower() and "área" in motivo.lower():
            prefijo = "🟡 REVISAR ÁREA"
        else:
            prefijo = "🔴 CRÍTICO" if resultado.get("urgencia") == "crítica" else "📩 DERIVACIÓN"
        texto = f"Tu caso {caso_id} fue derivado. Una persona del área se pondrá en contacto contigo."
        return {"mensaje_cliente": texto, "botones": False,
                "aviso_grupo": aviso_grupo(resultado, caso_id, prefijo),
                "area_grupo": area, "derivado": True}
    if accion == "crear_ticket":
        texto = f"Creamos el ticket {caso_id} para el área de {area or 'atención general'}."
        return {"mensaje_cliente": texto, "botones": False,
                "aviso_grupo": aviso_grupo(resultado, caso_id, "🎫 TICKET"),
                "area_grupo": area, "derivado": False}
    raise ValueError(f"Acción desconocida: {accion}")


def hash_chat(chat_id):
    """Devuelve un identificador corto que no expone el chat original."""
    return hashlib.sha256(str(chat_id).encode("utf-8")).hexdigest()[:12]


def fila_registro(resultado, caso_id, chat_hash, evento="clasificacion",
                  resultado_confirmacion="", derivado=False, fecha_hora=None,
                  agente_hash="", nota=""):
    """Prepara una fila con las columnas acordadas para el CSV."""
    return {
        "fecha_hora": fecha_hora or datetime.now().astimezone().isoformat(timespec="seconds"),
        "caso_id": caso_id,
        "chat_hash": chat_hash,
        "evento": evento,
        "texto_anonimo": resultado.get("texto_anonimo", ""),
        "area": resultado.get("area", ""),
        "prob_area": resultado.get("prob_area", ""),
        "urgencia": resultado.get("urgencia", ""),
        "prob_critica": resultado.get("prob_critica", ""),
        "accion": resultado.get("accion", ""),
        "motivo": resultado.get("motivo", ""),
        "faq_id": resultado.get("faq_id", ""),
        "similitud_faq": resultado.get("similitud_faq", ""),
        "confirmar": resultado.get("confirmar", False),
        "resultado_confirmacion": resultado_confirmacion,
        "derivado": derivado,
        "agente_hash": agente_hash,
        "nota": nota,
    }


def guardar_registro(ruta, fila):
    """Agrega una fila al CSV y escribe el encabezado si hace falta."""
    columnas = ["fecha_hora", "caso_id", "chat_hash", "evento", "texto_anonimo",
                "area", "prob_area", "urgencia", "prob_critica", "accion", "motivo",
                "faq_id", "similitud_faq", "confirmar", "resultado_confirmacion", "derivado",
                "agente_hash", "nota"]
    archivo = Path(ruta)
    archivo.parent.mkdir(parents=True, exist_ok=True)
    nuevo = not archivo.exists() or archivo.stat().st_size == 0
    if not nuevo:
        with archivo.open(encoding="utf-8", newline="") as entrada:
            encabezado = next(csv.reader(entrada), [])
        if encabezado != columnas:
            respaldo = archivo.with_name(f"decisiones_anterior_{datetime.now():%Y%m%d_%H%M%S}.csv")
            archivo.replace(respaldo)
            logger.warning("Encabezado CSV cambió; registro anterior guardado en %s", respaldo.name)
            nuevo = True
    with archivo.open("a", newline="", encoding="utf-8") as salida:
        escritor = csv.DictWriter(salida, fieldnames=columnas, extrasaction="ignore")
        if nuevo:
            escritor.writeheader()
        escritor.writerow(fila)


# Mismo límite que la API (api/main.py); se revisa antes para avisar con claridad.
LARGO_MAXIMO = 2000

MENSAJE_SOLO_TEXTO = ("Por ahora solo entiendo mensajes de texto. "
                      "Escríbeme tu consulta en pocas palabras, por favor.")
MENSAJE_MUY_LARGO = (f"Tu mensaje es muy largo (más de {LARGO_MAXIMO} caracteres). "
                     "Resúmelo en pocas líneas, por favor.")


def es_muy_largo(texto):
    """Indica si el mensaje supera el largo que acepta la API."""
    return len(texto) > LARGO_MAXIMO


def _leer_registro(ruta):
    """Lee el registro como lista de filas; vacío si aún no existe."""
    archivo = Path(ruta)
    if not archivo.exists() or archivo.stat().st_size == 0:
        return []
    with archivo.open(encoding="utf-8", newline="") as entrada:
        return list(csv.DictReader(entrada))


def iniciar_contador(ruta, fecha=None):
    """Continúa la numeración de casos del día leyendo el registro.

    Sin esto, al reiniciar el bot el contador volvía a 0001 y se repetían
    números de caso el mismo día.
    """
    global _contador, _fecha_contador
    dia = fecha or date.today()
    prefijo = f"C-{dia:%Y%m%d}-"
    numeros = [int(fila["caso_id"][len(prefijo):]) for fila in _leer_registro(ruta)
               if fila.get("caso_id", "").startswith(prefijo)
               and fila["caso_id"][len(prefijo):].isdigit()]
    _fecha_contador = dia
    _contador = max(numeros, default=0)
    return _contador


def pendientes_sin_cerrar(ruta):
    """Casos que pidieron confirmación y no tienen respuesta en el registro.

    Pasa cuando el bot se reinicia mientras esperaba los botones: la espera
    vivía en memoria y se perdió. Devuelve la fila de clasificación de cada uno.
    """
    filas = _leer_registro(ruta)
    cerrados = {f["caso_id"] for f in filas if f.get("evento") == "confirmacion"}
    return [f for f in filas
            if f.get("evento") == "clasificacion" and f.get("confirmar") == "True"
            and f["caso_id"] not in cerrados]
