"""Entrena clasificadores deterministas para área o urgencia."""

import argparse
import sys
from pathlib import Path

import joblib
import pandas as pd
from sklearn.feature_extraction.text import TfidfVectorizer
from sklearn.linear_model import LogisticRegression
from sklearn.naive_bayes import MultinomialNB
from sklearn.pipeline import Pipeline
from sklearn.svm import LinearSVC

from src.linea_base import ReglasPalabrasClave
from src import preprocesar, validar_datos


RAIZ = Path(__file__).resolve().parent.parent


def crear_modelo(nombre, representacion="palabras", tarea="area"):
    """Crea la línea base o un pipeline TF-IDF y clasificador."""
    if nombre == "reglas":
        return ReglasPalabrasClave(tarea=tarea)
    clasificadores = {
        "naive_bayes": MultinomialNB(),
        "regresion_logistica": LogisticRegression(
            class_weight="balanced", max_iter=1000, random_state=42
        ),
        "svm_lineal": LinearSVC(class_weight="balanced", random_state=42),
    }
    if nombre not in clasificadores:
        raise ValueError(f"Modelo desconocido: {nombre}")
    if representacion == "palabras":
        vectorizador = TfidfVectorizer(ngram_range=(1, 2), sublinear_tf=True, min_df=1)
    elif representacion == "trozos":
        vectorizador = TfidfVectorizer(
            analyzer="char_wb", ngram_range=(3, 5), sublinear_tf=True
        )
    else:
        raise ValueError(f"Representación desconocida: {representacion}")
    return Pipeline([("tfidf", vectorizador), ("clasificador", clasificadores[nombre])])


def cargar_traducciones():
    """Carga las traducciones marcadas para entrenamiento."""
    ruta = RAIZ / "data" / "processed" / "tickets_traducidos.csv"
    datos = pd.read_csv(ruta, encoding="utf-8")
    usar = datos["usar_para_entrenar"].astype(str).str.lower().isin(["true", "1", "si"])
    return datos.loc[usar].copy()


def cargar_faq():
    """Carga únicamente las FAQ revisadas por el validador del proyecto."""
    ruta = RAIZ / "data" / "faq" / "preguntas_frecuentes.csv"
    datos = pd.read_csv(ruta, dtype=str, keep_default_na=False, encoding="utf-8-sig")
    return validar_datos.preguntas_faq(datos)


def cargar_propios():
    """Carga los 80 tickets propios. Solo para la versión 2: en la versión 1
    eran la prueba final y nunca se usaron para entrenar."""
    ruta = RAIZ / "data" / "propios" / "tickets_propios.csv"
    return pd.read_csv(ruta, encoding="utf-8-sig")


def datos_extra(tarea, usar_traducciones, usar_faq, usar_propios=False):
    """Devuelve ejemplos adicionales; las FAQ solo tienen etiqueta de área."""
    filas = []
    if usar_propios:
        propios = cargar_propios()
        limpios = preprocesar.preprocesar_lote(propios["texto"].tolist())
        filas.extend({"texto_limpio": texto, "etiqueta": etiqueta}
                     for texto, etiqueta in zip(limpios, propios[tarea]))
    if usar_traducciones:
        traducciones = cargar_traducciones()
        filas.extend({"texto_limpio": r.texto_limpio, "etiqueta": getattr(r, tarea)}
                     for r in traducciones.itertuples() if pd.notna(getattr(r, tarea)))
    if usar_faq and tarea == "area":
        preguntas = []
        etiquetas = []
        for faq in cargar_faq():
            preguntas.extend(faq["preguntas"])
            etiquetas.extend([faq["area"]] * len(faq["preguntas"]))
        limpios = preprocesar.preprocesar_lote(preguntas)
        filas.extend({"texto_limpio": texto, "etiqueta": etiqueta}
                     for texto, etiqueta in zip(limpios, etiquetas))
    return pd.DataFrame(filas, columns=["texto_limpio", "etiqueta"])


def entrenar_final(tarea, nombre, representacion="palabras", usar_traducciones=False,
                   usar_faq=False, usar_propios=False, carpeta=None):
    """Entrena con todo el español y los extras elegidos, y guarda el modelo."""
    if tarea not in {"area", "urgencia"}:
        raise ValueError("tarea debe ser 'area' o 'urgencia'")
    datos = pd.read_csv(RAIZ / "data" / "processed" / "tickets_es.csv", encoding="utf-8")
    extras = datos_extra(tarea, usar_traducciones, usar_faq, usar_propios)
    textos = datos["texto_limpio"].astype(str).tolist() + extras["texto_limpio"].astype(str).tolist()
    etiquetas = datos[tarea].astype(str).tolist() + extras["etiqueta"].astype(str).tolist()
    modelo = crear_modelo(nombre, representacion, tarea)
    modelo.fit(textos, etiquetas)
    destino = Path(carpeta or RAIZ / "models") / f"{tarea}.joblib"
    destino.parent.mkdir(parents=True, exist_ok=True)
    joblib.dump(modelo, destino)
    return modelo


def entrenar_todo(usar_propios=False, carpeta=None):
    """Entrena los dos clasificadores y guarda el índice de FAQ aprobado.

    usar_propios=True entrena la versión 2 (agrega los 80 tickets propios).
    """
    carpeta = Path(carpeta or RAIZ / "models")
    area = entrenar_final("area", "regresion_logistica", "palabras", True, True,
                          usar_propios, carpeta)
    urgencia = entrenar_final("urgencia", "regresion_logistica", "palabras", True, False,
                              usar_propios, carpeta)
    filas = []
    preguntas = []
    for faq in cargar_faq():
        for pregunta in faq["preguntas"]:
            limpio = preprocesar.preprocesar(pregunta)
            if limpio:
                filas.append((faq["id"], faq["area"], pregunta, faq["respuesta"]))
                preguntas.append(limpio)
    vectorizador = TfidfVectorizer(ngram_range=(1, 2), sublinear_tf=True, min_df=1)
    matriz = vectorizador.fit_transform(preguntas)
    destino = carpeta / "faq.joblib"
    joblib.dump({"vectorizador": vectorizador, "matriz": matriz, "filas": filas}, destino)
    return area, urgencia


def main():
    """Interfaz para entrenar y guardar un modelo final."""
    parser = argparse.ArgumentParser()
    parser.add_argument("--todo", action="store_true")
    parser.add_argument("--tarea", choices=["area", "urgencia"])
    parser.add_argument("--modelo", choices=["reglas", "naive_bayes", "regresion_logistica", "svm_lineal"], default="regresion_logistica")
    parser.add_argument("--representacion", choices=["palabras", "trozos"], default="palabras")
    parser.add_argument("--traducciones", dest="traducciones", action="store_true")
    parser.add_argument("--sin-traducciones", dest="traducciones", action="store_false")
    parser.add_argument("--faq", dest="faq", action="store_true")
    parser.add_argument("--sin-faq", dest="faq", action="store_false")
    parser.set_defaults(traducciones=False, faq=False)
    args = parser.parse_args()
    if args.todo:
        entrenar_todo()
        return
    if not args.tarea:
        parser.error("indique --tarea o --todo")
    entrenar_final(args.tarea, args.modelo, args.representacion, args.traducciones, args.faq)


if __name__ == "__main__":
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8")
    main()
