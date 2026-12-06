"""Preparación y anonimización del corpus de soporte."""

from functools import lru_cache
from pathlib import Path
import re
import sys
import unicodedata

import pandas as pd
import spacy


# Mapeo de colas a áreas, aprobado por el profesor el 4/12/2026.
MAPA_AREAS = {
    "Technical Support": "soporte técnico",
    "Product Support": "soporte técnico",
    "IT Support": "soporte técnico",
    "Service Outages and Maintenance": "soporte técnico",
    "Billing and Payments": "facturación y pagos",
    "Sales and Pre-Sales": "ventas",
    "Returns and Exchanges": "devoluciones",
    "Customer Service": "atención general",
    "General Inquiry": "atención general",
    "Human Resources": "atención general",
}

# high = crítica, aprobado por el profesor el 4/12/2026.
MAPA_URGENCIA = {"low": "baja", "medium": "media", "high": "crítica"}

_MARCADORES = {
    "email": "<CORREO>", "email_address": "<CORREO>",
    "tel_num": "<FONO>", "name": "<NOMBRE>", "nombre": "<NOMBRE>",
    "acc_num": "<CUENTA>", "order_num": "<PEDIDO>",
    "order_id": "<PEDIDO>", "ord_num": "<PEDIDO>",
    "company": "<EMPRESA>", "company_name": "<EMPRESA>", "company name": "<EMPRESA>",
}
# RUT con guion: acepta puntos, espacios junto al guion y guion largo.
_RUT = re.compile(r"(?<![\w.])\d{1,2}(?:\.?\d{3}){2}\s?[-–]\s?[\dkK](?!\w)")
# Sin guion solo se oculta si antes dice "rut"; si no, podría ser un pedido.
_RUT_SIN_GUION = re.compile(
    r"(?i)\b(rut(?:\s+es)?(?:\s+n[°º])?\s*[:#]?\s*)\d{1,2}(?:\.?\d{3}){2}[\dk]\b"
)

# En Chile, después del código +56 o 0056 vienen 9 dígitos, con o sin separadores.
_FONO_PREFIJO = re.compile(r"(?<![\w+])\(?(?:\+|00)56\)?[\s().-]*(?:\d[\s().-]*){8}\d(?!\d)")
# Otros números internacionales: entre 8 y 15 dígitos después del signo +.
_FONO_INTERNACIONAL = re.compile(r"(?<![\w+])\+(?:\d[\s().-]*){7,14}\d(?![\w+])")
_FONO_56 = re.compile(r"(?<!\d)56[\s-]?[2-9]\d{8}(?!\d)")
# Un pedido de nueve cifras que empieza por 9 puede parecer móvil; se prioriza privacidad.
_FONO_MOVIL = re.compile(r"(?<!\d)(?:56[\s-]*)?9[\s.-]*\d{4}[\s.-]*\d{4}(?!\d)")
# Un fijo sin prefijo necesita separadores; si va todo junto, podría ser un pedido.
_FONO_FIJO_SEPARADO = re.compile(
    r"(?<!\d)(?:\([2-9]\d?\)|[2-9]\d?)[\s-]+\d{3,4}[\s-]+\d{4}(?!\d)"
)
# Si el cliente dice que es un teléfono, también se acepta el número todo junto.
_FONO_CON_ETIQUETA = re.compile(
    r"(?i)\b((?:fono|tel[eé]fono|celular)(?:\s+es)?\s*:?\s*)\d{8,9}(?!\d)"
)
_EMAIL = re.compile(r"(?i)\b[A-Z0-9._%+-]+@[A-Z0-9.-]+\.[A-Z]{2,}\b")
_ABREVIATURAS = {
    "xq": "porque", "pq": "porque", "porq": "porque", "q": "que", "k": "que",
    "tb": "también", "tmb": "también", "xfa": "por favor", "porfa": "por favor",
    "x": "por", "nose": "no sé", "toy": "estoy", "msj": "mensaje",
    "qsiera": "quisiera", "kisiera": "quisiera", "qiero": "quiero", "kiero": "quiero",
    "poq": "porque", "ns": "no sé", "bn": "bien", "dsp": "después",
    "dps": "después", "nd": "nada",
}


def _normalizar(token):
    """Quita tildes y conserva la ñ para comparar vocabulario de forma uniforme."""
    return unicodedata.normalize("NFC", "".join(
        c for c in unicodedata.normalize("NFD", token)
        if unicodedata.category(c) != "Mn" or c == "\u0303"
    )).lower()


_STOPWORDS = {_normalizar(x) for x in "hola el la los las un una uno unos unas de del a al ante bajo con contra desde en entre hacia hasta para por según sin sobre tras y e o u pero que como yo tu tú usted ustedes nosotros nos nuestro nuestra si me te se mi mis su sus lo le les este esta estos estas eso esto ella ellas ellos quien cual cuando donde".split()}
_NEGACIONES = {_normalizar(x) for x in "no ni nunca jamás tampoco sin nada nadie ningún ninguno".split()}
_STOPWORDS.difference_update(_NEGACIONES)


def anonimizar(texto) -> str:
    """Oculta identificadores antes de limpiar; nombres escritos libremente no se detectan."""
    if texto is None or (not isinstance(texto, str) and pd.isna(texto)):
        return ""
    texto = str(texto)
    texto = re.sub(r"(?i)<\s*br\s*/?\s*>", " ", texto)
    for nombre, marcador in _MARCADORES.items():
        texto = re.sub(r"(?i)<\s*" + re.escape(nombre) + r"\s*>", marcador, texto)
    # El correo va primero para que sus cifras no se interpreten como RUT o teléfono.
    texto = _EMAIL.sub("<CORREO>", texto)

    texto = _RUT.sub("<RUT>", texto)
    # \1 conserva la etiqueta que escribió el cliente, por ejemplo "rut: ".
    texto = _RUT_SIN_GUION.sub(r"\1<RUT>", texto)
    for patron in (_FONO_PREFIJO, _FONO_INTERNACIONAL, _FONO_56, _FONO_MOVIL, _FONO_FIJO_SEPARADO):
        texto = patron.sub("<FONO>", texto)
    texto = _FONO_CON_ETIQUETA.sub(r"\1<FONO>", texto)
    return texto


@lru_cache(maxsize=1)
def _cargar_nlp():
    """Carga una sola vez el modelo; parser y NER no hacen falta para lematizar."""
    return spacy.load("es_core_news_sm", disable=["ner", "parser"])


def _texto_para_modelo(texto: str) -> str:
    """Prepara el texto sin enviar marcadores de anonimización al modelo."""
    texto = re.sub(r"<[A-Za-zÁÉÍÓÚÜÑáéíóúüñ_]{1,30}>", " ", texto).lower()
    # Une 'wi-fi' y 'wi fi' para que sean el mismo término que 'wifi'.
    texto = re.sub(r"\bwi[\s-]+fi\b", "wifi", texto)
    patron = re.compile(r"\b(?:" + "|".join(map(re.escape, _ABREVIATURAS)) + r")\b")
    return patron.sub(lambda m: _ABREVIATURAS[m.group(0)], texto)


def preprocesar_lote(textos) -> list[str]:
    """Anonimiza y procesa varios textos en un flujo eficiente de spaCy."""
    anonimizados = [anonimizar(texto) for texto in textos]
    entradas = [_texto_para_modelo(unicodedata.normalize("NFC", texto)) for texto in anonimizados]
    resultados = []
    for doc in _cargar_nlp().pipe(entradas):
        tokens = []
        for token in doc:
            original = _normalizar(token.text)
            # Se normaliza después de lematizar porque spaCy necesita las tildes.
            lema = _normalizar(token.lemma_)
            partes = lema.split()
            # Se conserva la negación original: 'no funciona' no puede quedar como 'funciona'.
            if original in _NEGACIONES:
                tokens.append(original)
                continue
            # La stopword se revisa también en la palabra original: spaCy a veces
            # lematiza mal palabras cortas ('hola' -> 'holar') y se colarían.
            if original in _STOPWORDS:
                continue
            for parte in partes:
                # Se filtra solo lo numérico; cifras con letras son datos útiles (mp3).
                termino = "".join(c for c in parte if c.isalnum())
                if any(c.isalpha() for c in termino) and termino not in _STOPWORDS:
                    tokens.append(termino)
        resultados.append(" ".join(tokens))
    return resultados


def preprocesar(texto) -> str:
    """Procesa un texto con la misma ruta que el procesamiento por lotes."""
    return preprocesar_lote([texto])[0]


def cargar_tickets(ruta) -> pd.DataFrame:
    """Lee tickets españoles y conserva el índice original para rastrear cada fila."""
    datos = pd.read_csv(ruta, encoding="utf-8")
    requeridas = {"subject", "body", "queue", "priority", "language"}
    faltantes = requeridas - set(datos.columns)
    if faltantes:
        raise ValueError("Faltan columnas requeridas: " + ", ".join(sorted(faltantes)))
    datos = datos.copy()
    datos["language"] = datos["language"].fillna("").astype(str).str.strip().str.lower()
    datos = datos.loc[datos["language"] == "es"].copy()
    desconocidas_area = sorted(set(datos["queue"].dropna()) - set(MAPA_AREAS))
    desconocidas_urgencia = sorted(set(datos["priority"].dropna()) - set(MAPA_URGENCIA))
    if desconocidas_area:
        raise ValueError(f"Cola sin mapeo: {desconocidas_area}")
    if desconocidas_urgencia:
        raise ValueError(f"Prioridad sin mapeo: {desconocidas_urgencia}")
    datos["id"] = datos.index

    if datos["queue"].isna().any():
        raise ValueError("Hay filas en español con cola vacía o NaN")
    if datos["priority"].isna().any():
        raise ValueError("Hay filas en español con prioridad vacía o NaN")

    def combinar(fila):
        asunto = "" if pd.isna(fila["subject"]) else str(fila["subject"]).strip()
        cuerpo = "" if pd.isna(fila["body"]) else str(fila["body"]).strip()
        return f"{asunto}\n{cuerpo}" if asunto else cuerpo

    salida = pd.DataFrame({
        "id": datos["id"], "texto": datos.apply(combinar, axis=1),
        "area": datos["queue"].map(MAPA_AREAS), "urgencia": datos["priority"].map(MAPA_URGENCIA),
        "queue": datos["queue"], "priority": datos["priority"],
    })
    return salida.reset_index(drop=True)


def main(origen=None, destino=None):
    """Genera el CSV de trabajo junto al proyecto y muestra sus conteos."""
    raiz = Path(__file__).resolve().parent.parent
    origen = Path(origen) if origen is not None else raiz / "data" / "raw" / "dataset-tickets-multi-lang3-4k.csv"
    destino = Path(destino) if destino is not None else raiz / "data" / "processed" / "tickets_es.csv"
    if not origen.exists():
        print(f"No se encontró el archivo de entrada: {origen}")
        raise SystemExit(1)
    tickets = cargar_tickets(origen)
    anonimos = [anonimizar(texto) for texto in tickets["texto"]]
    limpios = preprocesar_lote(tickets["texto"].tolist())
    resultado = pd.DataFrame({
        "id": tickets["id"], "texto_anonimo": anonimos, "texto_limpio": limpios,
        "area": tickets["area"], "urgencia": tickets["urgencia"],
        "queue": tickets["queue"], "priority": tickets["priority"],
    })
    destino.parent.mkdir(parents=True, exist_ok=True)
    resultado.to_csv(destino, index=False, encoding="utf-8")
    print(f"Filas procesadas: {len(resultado)}")
    print("Conteo por área:")
    print(resultado["area"].value_counts().to_string())
    print("Conteo por urgencia:")
    print(resultado["urgencia"].value_counts().to_string())


if __name__ == "__main__":
    main()
