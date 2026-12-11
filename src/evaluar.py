"""Evalúa modelos con las particiones fijas del corpus español."""

import argparse
from io import BytesIO
from pathlib import Path
import sys
import time

import joblib
import numpy as np
import pandas as pd
from sklearn.metrics import accuracy_score, confusion_matrix, f1_score, recall_score

from src import entrenar


RAIZ = Path(__file__).resolve().parent.parent


def _validar_folds(tarea, nombre, representacion, usar_traducciones, usar_faq,
                   probabilidades=False, usar_propios=False):
    """Ajusta los cinco folds y conserva predicciones de los tickets originales."""
    datos = pd.read_csv(RAIZ / "data" / "processed" / "tickets_es.csv", encoding="utf-8")
    particiones = pd.read_csv(RAIZ / "data" / "processed" / "particiones.csv", encoding="utf-8")
    datos = datos.merge(particiones[["id", "particion"]], on="id", validate="one_to_one")
    extras = entrenar.datos_extra(tarea, usar_traducciones, usar_faq, usar_propios)
    y = datos[tarea].astype(str).to_numpy()
    textos = datos["texto_limpio"].astype(str).to_numpy()
    predicciones = np.empty(len(datos), dtype=object)
    clases = sorted(set(y))
    probabilidades_oof = np.zeros((len(datos), len(clases))) if probabilidades else None
    f1_folds = []
    tiempos = []
    for k in range(5):
        entrenamiento = datos["particion"].to_numpy() != k
        validacion = ~entrenamiento
        modelo = entrenar.crear_modelo(nombre, representacion, tarea)
        x_train = textos[entrenamiento].tolist() + extras["texto_limpio"].astype(str).tolist()
        y_train = y[entrenamiento].tolist() + extras["etiqueta"].astype(str).tolist()
        inicio = time.perf_counter()
        modelo.fit(x_train, y_train)
        ultimo_modelo = modelo
        tiempos.append(time.perf_counter() - inicio)
        predicciones[validacion] = modelo.predict(textos[validacion].tolist())
        if probabilidades:
            probabilidades_fold = modelo.predict_proba(textos[validacion].tolist())
            for indice, clase in enumerate(modelo.classes_):
                probabilidades_oof[validacion, clases.index(clase)] = probabilidades_fold[:, indice]
        f1_folds.append(f1_score(y[validacion], predicciones[validacion], average="macro", zero_division=0))
    matriz = confusion_matrix(y, predicciones, labels=clases)
    # Se mide el tamaño del modelo ajustado en el último fold.
    buffer = BytesIO()
    joblib.dump(ultimo_modelo, buffer)
    por_clase = f1_score(y, predicciones, labels=clases, average=None, zero_division=0)
    resultado = {
        "f1_macro": float(np.mean(f1_folds)), "f1_macro_std": float(np.std(f1_folds)),
        "exactitud": float(accuracy_score(y, predicciones)),
        "f1_por_clase": dict(zip(clases, map(float, por_clase))),
        "recall_critica": float(recall_score(y, predicciones, labels=["crítica"], average="macro", zero_division=0)) if tarea == "urgencia" else np.nan,
        "matriz_confusion": matriz, "clases": clases,
        "tiempo_entrenamiento_s": float(np.mean(tiempos)),
        "tamano_modelo_kb": len(buffer.getvalue()) / 1024,
        "predicciones": predicciones,
    }
    return resultado, datos, probabilidades_oof


def probabilidades_oof(tarea, nombre, representacion="palabras",
                       usar_traducciones=False, usar_faq=False, usar_propios=False):
    """Devuelve probabilidades fuera de muestra solo para tickets españoles."""
    _, datos, probabilidades = _validar_folds(
        tarea, nombre, representacion, usar_traducciones, usar_faq, True, usar_propios
    )
    salida = pd.DataFrame({"id": datos["id"].to_numpy(), "real": datos[tarea].astype(str).to_numpy()})
    for indice, clase in enumerate(sorted(salida["real"].unique())):
        salida[clase] = probabilidades[:, indice]
    return salida


def validacion_cruzada(tarea, nombre, representacion="palabras",
                       usar_traducciones=False, usar_faq=False):
    """Evalúa los tickets originales y agrega extras solo al entrenamiento."""
    resultado, _, _ = _validar_folds(
        tarea, nombre, representacion, usar_traducciones, usar_faq
    )
    return resultado


def comparar():
    """Ejecuta la grilla, guarda CSV y muestra resultados y metas."""
    filas = []
    for tarea in ("area", "urgencia"):
        variantes = [("solo_es", False, False), ("es+traducciones", True, False)]
        if tarea == "area":
            variantes.append(("es+traducciones+faq", True, True))
        for nombre in ("reglas", "naive_bayes", "regresion_logistica", "svm_lineal"):
            representaciones = ["palabras"] if nombre == "reglas" else ["palabras", "trozos"]
            for representacion in representaciones:
                for config, traducciones, faq in variantes:
                    salida = validacion_cruzada(tarea, nombre, representacion, traducciones, faq)
                    fila = {k: v for k, v in salida.items() if k not in {"matriz_confusion", "predicciones", "clases"}}
                    fila.update(tarea=tarea, modelo=nombre, representacion=representacion, configuracion=config)
                    filas.append(fila)
                    matriz = pd.DataFrame(salida["matriz_confusion"], index=salida["clases"], columns=salida["clases"])
                    carpeta = RAIZ / "reports" / "matrices"
                    carpeta.mkdir(parents=True, exist_ok=True)
                    matriz.to_csv(carpeta / f"{tarea}_{nombre}_{representacion}_{config}.csv", encoding="utf-8")
    tabla = pd.DataFrame(filas).sort_values(["tarea", "f1_macro"], ascending=[True, False])
    tabla["f1_por_clase"] = tabla["f1_por_clase"].map(str)
    carpeta = RAIZ / "reports"
    carpeta.mkdir(parents=True, exist_ok=True)
    tabla.to_csv(carpeta / "resultados_cv.csv", index=False, encoding="utf-8")
    print(tabla[["tarea", "modelo", "representacion", "configuracion", "f1_macro", "f1_macro_std", "exactitud", "recall_critica"]].to_string(index=False))
    reglas = {t: max((r["f1_macro"] for r in filas if r["tarea"] == t and r["modelo"] == "reglas"), default=0) for t in ("area", "urgencia")}
    area = max((r for r in filas if r["tarea"] == "area"), key=lambda r: r["f1_macro"])
    urgencia = max((r for r in filas if r["tarea"] == "urgencia"), key=lambda r: r["f1_macro"])
    print(f"Área ({area['modelo']}, {area['configuracion']}): F1 >= 0,6={area['f1_macro'] >= .6}; ninguna clase < 0,4={min(area['f1_por_clase'].values()) >= .4}; supera reglas={area['f1_macro'] > reglas['area']}")
    print(f"Urgencia ({urgencia['modelo']}, {urgencia['configuracion']}): recall crítica >= 0,8={urgencia['recall_critica'] >= .8}; supera reglas={urgencia['f1_macro'] > reglas['urgencia']}")
    return tabla


def main():
    """Permite ejecutar toda la comparación desde la terminal."""
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8")
    argparse.ArgumentParser(description="Evalúa clasificadores con cinco particiones").parse_args()
    comparar()


if __name__ == "__main__":
    main()
