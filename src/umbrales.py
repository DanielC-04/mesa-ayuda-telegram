"""Calcula umbrales con validación cruzada y preguntas frecuentes aprobadas."""

import json
from pathlib import Path
from datetime import date

import numpy as np
import pandas as pd
from sklearn.feature_extraction.text import TfidfVectorizer
from sklearn.metrics.pairwise import cosine_similarity

from src import entrenar, evaluar, preprocesar


RAIZ = entrenar.RAIZ


def elegir_umbral_critica(real, probabilidad, clases):
    """Elige el mayor umbral que conserva recall crítica de al menos 0,80."""
    indice = list(clases).index("crítica")
    real = np.asarray(real) == "crítica"
    filas = []
    for t in np.round(np.arange(.05, .951, .01), 2):
        pred = np.asarray(probabilidad)[:, indice] >= t
        aciertos = int(np.sum(pred & real))
        filas.append({"t": t, "recall_critica": aciertos / max(1, real.sum()),
                      "precision_critica": aciertos / max(1, pred.sum()),
                      "porcentaje_derivado": float(pred.mean()) * 100})
    curva = pd.DataFrame(filas)
    elegibles = curva[curva.recall_critica >= .80]
    return float(elegibles.iloc[-1].t), curva


def elegir_umbral_area(real, probabilidad, clases):
    """Elige el menor umbral que logra 0,85 de exactitud entre aceptados."""
    real = np.asarray(real)
    pred = np.asarray(clases)[np.asarray(probabilidad).argmax(axis=1)]
    confianza = np.asarray(probabilidad).max(axis=1)
    filas = []
    for t in np.round(np.arange(.20, .951, .01), 2):
        aceptados = confianza >= t
        filas.append({"t": t, "cobertura": float(aceptados.mean()),
                      "exactitud_aceptados": float(np.mean(pred[aceptados] == real[aceptados])) if aceptados.any() else np.nan,
                      "f1_macro_aceptados": _f1_macro(real[aceptados], pred[aceptados])})
    curva = pd.DataFrame(filas)
    elegibles = curva[curva.exactitud_aceptados >= .85]
    if not elegibles.empty:
        umbral = float(elegibles.iloc[0].t)
    else:
        print("AVISO: ningún umbral logra exactitud 0,85; se elige el de mayor exactitud.")
        umbral = float(curva.loc[curva.exactitud_aceptados.idxmax(), "t"])
    return umbral, curva


def _f1_macro(real, pred):
    if len(real) == 0:
        return np.nan
    from sklearn.metrics import f1_score
    return float(f1_score(real, pred, average="macro", zero_division=0))


def curva_faq(faq, textos_kaggle):
    """Calcula vecinos FAQ dejando fuera cada pregunta y consulta negativa."""
    textos = [preprocesar.preprocesar(p) for f in faq for p in f["preguntas"]]
    ids = [f["id"] for f in faq for _ in f["preguntas"]]
    vectorizador = TfidfVectorizer(ngram_range=(1, 2), sublinear_tf=True, min_df=1)
    matriz = vectorizador.fit_transform(textos)
    similitudes = cosine_similarity(matriz)
    mejores = []
    correctos = []
    for i, faq_id in enumerate(ids):
        sims = similitudes[i].copy()
        sims[i] = -1
        j = int(sims.argmax())
        mejores.append(max(0.0, float(sims[j])))
        correctos.append(ids[j] == faq_id)
    negativos = vectorizador.transform(textos_kaggle)
    sims_kaggle = cosine_similarity(negativos, matriz).max(axis=1)
    filas = []
    for t in np.round(np.arange(.10, .951, .01), 2):
        mask = np.asarray(mejores) >= t
        aciertos = int(np.sum(mask & np.asarray(correctos)))
        falsos = int(np.sum(sims_kaggle >= t))
        total = aciertos + int(mask.sum() - aciertos) + falsos
        filas.append({"t": t, "aciertos_faq": aciertos, "falsos_kaggle": falsos,
                      "precision": aciertos / max(1, total),
                      "cobertura_faq": float(mask.mean())})
    curva = pd.DataFrame(filas)
    valida = curva[curva.precision >= .90]
    return (float(valida.iloc[0].t) if not valida.empty else float(curva.iloc[-1].t)), curva


def main(usar_propios=False, carpeta_modelos=None, carpeta_informes=None):
    """Calcula y guarda curvas y valores, evaluando únicamente con Kaggle.

    En la versión 2 los tickets propios se agregan solo al entrenamiento de
    cada fold; los umbrales se siguen midiendo con Kaggle y las FAQ."""
    # Los cortes se fijaron antes de mirar las curvas: recall crítica 0,80,
    # exactitud de área 0,85 y precisión FAQ 0,90.
    oof_u = evaluar.probabilidades_oof("urgencia", "regresion_logistica", "palabras", True, False,
                                       usar_propios)
    clases_u = [c for c in oof_u.columns if c not in {"id", "real"}]
    umbral_c, curva_c = elegir_umbral_critica(oof_u.real, oof_u[clases_u].to_numpy(), clases_u)
    oof_a = evaluar.probabilidades_oof("area", "regresion_logistica", "palabras", True, True,
                                       usar_propios)
    clases_a = [c for c in oof_a.columns if c not in {"id", "real"}]
    umbral_a, curva_a = elegir_umbral_area(oof_a.real, oof_a[clases_a].to_numpy(), clases_a)
    faq = entrenar.cargar_faq()
    kaggle = pd.read_csv(RAIZ / "data" / "processed" / "tickets_es.csv", encoding="utf-8")
    negativos = kaggle.sample(n=min(200, len(kaggle)), random_state=42)["texto_limpio"].astype(str).tolist()
    umbral_f, curva_f = curva_faq(faq, negativos)
    informes = Path(carpeta_informes or RAIZ / "reports")
    modelos = Path(carpeta_modelos or RAIZ / "models")
    informes.mkdir(parents=True, exist_ok=True)
    modelos.mkdir(parents=True, exist_ok=True)
    curva_a.to_csv(informes / "curva_cobertura_area.csv", index=False, encoding="utf-8")
    curva_c.to_csv(informes / "curva_critica.csv", index=False, encoding="utf-8")
    curva_f.to_csv(informes / "curva_faq.csv", index=False, encoding="utf-8")
    datos = {"umbral_critica": umbral_c, "umbral_duda_area": umbral_a, "umbral_faq": umbral_f,
             "fecha": date.today().isoformat(), "criterios": {
                 "critica": "Mayor t entre 0,05 y 0,95 con recall de crítica >= 0,80.",
                 "area": "Menor t entre 0,20 y 0,95 con exactitud aceptada >= 0,85; si no, máximo de exactitud.",
                 "faq": "Menor t entre 0,10 y 0,95 con precisión FAQ >= 0,90, contando tickets Kaggle como falsos positivos."}}
    with (modelos / "umbrales.json").open("w", encoding="utf-8") as archivo:
        json.dump(datos, archivo, ensure_ascii=False, indent=2)
    print(json.dumps(datos, ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main()
