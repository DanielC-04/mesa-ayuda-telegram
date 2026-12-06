"""Traduce tickets de entrenamiento con MarianMT y controla posibles duplicados."""

from collections import Counter
from functools import lru_cache
from pathlib import Path
import re
import sys
import time

import pandas as pd
from sklearn.feature_extraction.text import TfidfVectorizer
from sklearn.metrics.pairwise import cosine_similarity

from src.preprocesar import MAPA_AREAS, MAPA_URGENCIA, anonimizar, preprocesar_lote


MODELOS = {
    "en": "Helsinki-NLP/opus-mt-en-es",
    "de": "Helsinki-NLP/opus-mt-de-es",
    "fr": "Helsinki-NLP/opus-mt-fr-es",
}
COLAS = {"Sales and Pre-Sales", "Returns and Exchanges"}
MAX_PALABRAS_FRAGMENTO = 300
_PATRON_MARCADOR = re.compile(r"<[A-ZÁÉÍÓÚÜÑ_]+>")
_PATRON_ORACION = re.compile(r"(?<=[.!?])\s+|\n+")


def _combinar(asunto, cuerpo):
    asunto = "" if pd.isna(asunto) else str(asunto).strip()
    cuerpo = "" if pd.isna(cuerpo) else str(cuerpo).strip()
    return f"{asunto}\n{cuerpo}" if asunto else cuerpo


def _fragmentar(texto, max_palabras=MAX_PALABRAS_FRAGMENTO):
    """Corta por oraciones y limita el tamaño para quedar bajo 512 tokens."""
    oraciones = [p.strip() for p in _PATRON_ORACION.split(texto) if p.strip()]
    fragmentos, actual = [], []
    cantidad = 0
    for oracion in oraciones:
        palabras = oracion.split()
        while len(palabras) > max_palabras:
            if actual:
                fragmentos.append(" ".join(actual))
                actual, cantidad = [], 0
            fragmentos.append(" ".join(palabras[:max_palabras]))
            palabras = palabras[max_palabras:]
        if cantidad + len(palabras) > max_palabras and actual:
            fragmentos.append(" ".join(actual))
            actual, cantidad = [], 0
        actual.extend(palabras)
        cantidad += len(palabras)
    if actual:
        fragmentos.append(" ".join(actual))
    return fragmentos or ([""] if not texto else [texto])


def _proteger_marcadores(texto):
    marcadores = _PATRON_MARCADOR.findall(texto)
    protegidos = []
    for i, marcador in enumerate(marcadores):
        token = f"ZXQMARCADOR{i}QXZ"
        texto = texto.replace(marcador, token, 1)
        protegidos.append((token, marcador))
    return texto, protegidos


# El traductor a veces deforma el token protector ("ZXMARCADOR2QZ",
# "ZXQMARCADOR1QZZZZ1"); se reconoce por "MARCADOR" + su número.
_PATRON_TOKEN_DEFORMADO = re.compile(r"[ZXQ]*MARCADOR(\d+)[QXZ]*\d*", re.IGNORECASE)


def _restaurar_marcadores(texto, protegidos):
    """Devuelve cada marcador a su lugar; los tokens irreconocibles se borran."""
    marcadores = {str(i): marcador for i, (_, marcador) in enumerate(protegidos)}
    restaurados = set()

    def reemplazar(coincidencia):
        numero = coincidencia.group(1)
        if numero in marcadores:
            restaurados.add(numero)
            return marcadores[numero]
        return ""  # Un número que no existe es basura del traductor.

    texto = _PATRON_TOKEN_DEFORMADO.sub(reemplazar, texto)
    # "<<CORREO>>" aparece cuando el original traía el marcador entre < >.
    texto = re.sub(r"<(<[A-ZÁÉÍÓÚÜÑ_]+>)>", r"\1", texto)
    return texto, len(restaurados)


def traducir_tickets(datos, traductor, incluir_facturacion=False):
    """Traduce filas seleccionadas; traductor recibe (textos, idioma)."""
    requeridas = {"subject", "body", "queue", "priority", "language"}
    faltantes = requeridas - set(datos.columns)
    if faltantes:
        raise ValueError("Faltan columnas: " + ", ".join(sorted(faltantes)))
    colas = COLAS | ({"Billing and Payments"} if incluir_facturacion else set())
    filas = datos.copy()
    filas["language"] = filas["language"].fillna("").astype(str).str.strip().str.lower()
    filas = filas.loc[filas["language"].ne("es") & filas["queue"].isin(colas)].copy()
    filas = filas.loc[filas["language"].isin(MODELOS)].copy()
    if filas["queue"].isna().any() or filas["priority"].isna().any():
        raise ValueError("Hay tickets seleccionados con cola o prioridad vacía")
    if set(filas["queue"]) - set(MAPA_AREAS) or set(filas["priority"]) - set(MAPA_URGENCIA):
        raise ValueError("Hay colas o prioridades sin mapeo en preprocesar.py")

    salida, marcadores_total, marcadores_intactos = [], 0, 0
    for idioma, grupo in filas.groupby("language", sort=True):
        entradas, estructuras = [], []
        for fila in grupo.itertuples():
            campos = []
            for valor in (fila.subject, fila.body):
                original = "" if pd.isna(valor) else str(valor).strip()
                if not original:
                    campos.append((0, []))
                    continue
                protegido, marcas = _proteger_marcadores(anonimizar(original))
                partes = _fragmentar(protegido)
                entradas.extend(partes)
                marcadores_total += len(marcas)
                campos.append((len(partes), marcas))
            estructuras.append(campos)
        traducidos_fragmento = iter(traductor(entradas, idioma))
        for fila, campos in zip(grupo.itertuples(), estructuras):
            textos_traducidos = []
            for cantidad_partes, marcas in campos:
                if not cantidad_partes:
                    textos_traducidos.append("")
                    continue
                combinado = " ".join(next(traducidos_fragmento) for _ in range(cantidad_partes)).strip()
                restaurado, intactos = _restaurar_marcadores(combinado, marcas)
                marcadores_intactos += intactos
                textos_traducidos.append(anonimizar(restaurado))
            texto_traducido = (textos_traducidos[0] + "\n" + textos_traducidos[1]
                               if textos_traducidos[0] else textos_traducidos[1])
            salida.append({
                "id_original": fila.Index, "idioma_origen": idioma,
                "texto_anonimo": texto_traducido,
                "texto_limpio": "", "area": MAPA_AREAS[fila.queue],
                "urgencia": MAPA_URGENCIA[fila.priority], "queue": fila.queue,
                "priority": fila.priority, "origen": "traducido",
            })
    resultado = pd.DataFrame(salida, columns=[
        "id_original", "idioma_origen", "texto_anonimo", "texto_limpio", "area",
        "urgencia", "queue", "priority", "origen",
    ])
    if len(resultado):
        resultado["texto_limpio"] = preprocesar_lote(resultado["texto_anonimo"].tolist())
    resultado.attrs["marcadores_total"] = marcadores_total
    resultado.attrs["marcadores_intactos"] = marcadores_intactos
    return resultado


@lru_cache(maxsize=3)
def _cargar_modelo(idioma):
    import torch
    from transformers import MarianMTModel, MarianTokenizer

    modelo_id = MODELOS[idioma]
    tokenizer = MarianTokenizer.from_pretrained(modelo_id)
    modelo = MarianMTModel.from_pretrained(modelo_id)
    modelo.eval()
    return tokenizer, modelo, torch


def traductor_marian():
    """Devuelve el traductor determinista; un texto siempre da la misma salida."""
    def traducir(textos, idioma):
        tokenizer, modelo, torch = _cargar_modelo(idioma)
        torch.manual_seed(42)
        salidas = []
        for texto in textos:
            def generar_fragmento(fragmento):
                entradas = tokenizer(fragmento, return_tensors="pt", truncation=False)
                if entradas["input_ids"].shape[1] > 500:
                    palabras = fragmento.split()
                    if len(palabras) < 2:
                        raise ValueError("Una palabra excede el límite de tokens del modelo")
                    mitad = len(palabras) // 2
                    return (generar_fragmento(" ".join(palabras[:mitad])) + " "
                            + generar_fragmento(" ".join(palabras[mitad:])))
                with torch.inference_mode():
                    ids = modelo.generate(**entradas, do_sample=False, num_beams=4, max_length=512)
                return tokenizer.decode(ids[0], skip_special_tokens=True)

            salidas.append(generar_fragmento(texto))
        return salidas
    return traducir


def _normalizar_similitud(texto):
    return re.sub(r"[^\w\s]", " ", str(texto).lower(), flags=re.UNICODE)


def agregar_control_fuga(traducidos, tickets_es, umbral=0.8):
    """Agrega el ticket español más parecido usando TF-IDF de unigramas y bigramas."""
    if not len(traducidos):
        traducidos["id_es_similar"] = pd.Series(dtype=object)
        traducidos["sim_max"] = pd.Series(dtype=float)
        return traducidos
    textos_es = tickets_es["texto_anonimo"].fillna("").map(_normalizar_similitud).tolist()
    textos_tr = traducidos["texto_anonimo"].fillna("").map(_normalizar_similitud).tolist()
    matriz = TfidfVectorizer(ngram_range=(1, 2)).fit_transform(textos_es + textos_tr)
    sims = cosine_similarity(matriz[len(textos_es):], matriz[:len(textos_es)])
    indices = sims.argmax(axis=1)
    maximos = sims.max(axis=1)
    ids = tickets_es.iloc[indices]["id"].tolist() if "id" in tickets_es else tickets_es.index[indices].tolist()
    traducidos = traducidos.copy()
    traducidos["sim_max"] = maximos
    traducidos["id_es_similar"] = [id_es if sim >= umbral else "" for id_es, sim in zip(ids, maximos)]
    return traducidos


def marcar_nuevos(traducidos, umbral_es=0.4, umbral_entre=0.5):
    """Marca qué traducciones aportan tickets realmente nuevos.

    Kaggle trae el mismo ticket escrito en varios idiomas: revisando pares a mano,
    una traducción con coseno >= 0,4 contra un ticket español es casi siempre ese
    mismo ticket. Usarla sería duplicar datos y meter fuga en la validación
    cruzada, así que se descarta. Entre las traducciones restantes también hay
    versiones del mismo ticket en alemán, inglés y francés: se deja solo la primera.
    """
    from src.particionar import asignar_grupos

    traducidos = traducidos.copy()
    sin_gemelo = traducidos["sim_max"] < umbral_es
    grupos = pd.Series(-1, index=traducidos.index)
    if sin_gemelo.any():
        grupos[sin_gemelo] = asignar_grupos(
            traducidos.loc[sin_gemelo, "texto_anonimo"].tolist(), umbral=umbral_entre
        )
    primero_del_grupo = ~grupos.duplicated() & sin_gemelo
    traducidos["usar_para_entrenar"] = primero_del_grupo
    return traducidos


def main(incluir_facturacion=False):
    sys.stdout.reconfigure(encoding="utf-8")
    inicio = time.perf_counter()
    raiz = Path(__file__).resolve().parent.parent
    origen = raiz / "data/raw/dataset-tickets-multi-lang3-4k.csv"
    destino = raiz / "data/processed/tickets_traducidos.csv"
    datos = pd.read_csv(origen, encoding="utf-8")
    elegibles = datos["queue"].isin(COLAS | ({"Billing and Payments"} if incluir_facturacion else set()))
    desconocidos = datos.loc[elegibles & datos["language"].ne("es"), "language"].fillna("").value_counts()
    omitidos = {idioma: int(cantidad) for idioma, cantidad in desconocidos.items() if idioma not in MODELOS}
    if omitidos:
        print("Idiomas omitidos por falta de modelo Helsinki-NLP directo y confiable: " + str(omitidos))
    traducciones = traducir_tickets(datos, traductor_marian(), incluir_facturacion)
    tickets_es = pd.read_csv(raiz / "data/processed/tickets_es.csv", encoding="utf-8")
    traducciones = agregar_control_fuga(traducciones, tickets_es)
    traducciones = marcar_nuevos(traducciones)
    destino.parent.mkdir(parents=True, exist_ok=True)
    traducciones.to_csv(destino, index=False, encoding="utf-8")
    conteo = traducciones.groupby(["idioma_origen", "area"]).size()
    print("Conteo por idioma x área:")
    print(conteo.to_string() if len(conteo) else "Sin tickets")
    print(f"Marcadores intactos: {traducciones.attrs.get('marcadores_intactos', 0)}/{traducciones.attrs.get('marcadores_total', 0)}")
    print(f"Similitud >= 0.8: {(traducciones['sim_max'] >= 0.8).sum()}")
    nuevos = traducciones[traducciones["usar_para_entrenar"]]
    print(f"Tickets nuevos para entrenar (sin gemelo en español ni entre sí): {len(nuevos)}")
    print(nuevos.groupby(["area", "urgencia"]).size().to_string())
    print(f"Tiempo total: {time.perf_counter() - inicio:.1f} segundos")


if __name__ == "__main__":
    main()
