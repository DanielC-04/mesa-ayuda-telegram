"""Agrupa tickets parecidos y crea particiones sin fuga de información."""

from pathlib import Path
import re
import sys
import warnings

import numpy as np
import pandas as pd
from sklearn.feature_extraction.text import TfidfVectorizer
from sklearn.model_selection import StratifiedGroupKFold
from sklearn.metrics.pairwise import cosine_similarity


class _UnionFind:
    """Estructura sencilla para unir textos relacionados."""

    def __init__(self, cantidad):
        self.padre = list(range(cantidad))

    def buscar(self, elemento):
        if self.padre[elemento] != elemento:
            self.padre[elemento] = self.buscar(self.padre[elemento])
        return self.padre[elemento]

    def unir(self, primero, segundo):
        raiz_primero = self.buscar(primero)
        raiz_segundo = self.buscar(segundo)
        if raiz_primero != raiz_segundo:
            self.padre[raiz_segundo] = raiz_primero

    def grupos(self):
        """Asigna números según la primera aparición de cada componente."""
        numeros = {}
        resultado = []
        for elemento in range(len(self.padre)):
            raiz = self.buscar(elemento)
            if raiz not in numeros:
                numeros[raiz] = len(numeros)
            resultado.append(numeros[raiz])
        return resultado


def _como_texto(valor):
    """Convierte valores ausentes en texto vacío."""
    return "" if pd.isna(valor) else str(valor)


def _normalizar(texto):
    """Aplica la normalización usada antes del TF-IDF."""
    return "".join(caracter if caracter.isalnum() else " " for caracter in texto.lower()).strip()


def _agrupar_por_similitud(textos, umbral):
    """Devuelve componentes conexas de similitud TF-IDF."""
    textos = [_como_texto(texto) for texto in textos]
    union = _UnionFind(len(textos))

    # La igualdad exacta se conserva incluso si el texto no tiene vocabulario.
    vistos = {}
    for indice, texto in enumerate(textos):
        if texto in vistos:
            union.unir(indice, vistos[texto])
        else:
            vistos[texto] = indice

    normalizados = [_normalizar(texto) for texto in textos]
    try:
        matriz = TfidfVectorizer(ngram_range=(1, 2)).fit_transform(normalizados)
    except ValueError:
        return union.grupos()

    similitudes = cosine_similarity(matriz, dense_output=True)
    for primero in range(len(textos)):
        for segundo in range(primero + 1, len(textos)):
            if similitudes[primero, segundo] >= umbral:
                union.unir(primero, segundo)
    return union.grupos()


def asignar_grupos(textos, umbral=0.8) -> list[int]:
    """Agrupa textos similares; los grupos siguen el orden de primera aparición."""
    return _agrupar_por_similitud(textos, umbral)


def crear_particiones(datos, n_particiones=5, semilla=42) -> pd.DataFrame:
    """Asigna cada ticket a una partición sin separar textos relacionados."""
    requeridas = {"id", "texto_anonimo", "texto_limpio", "area"}
    faltantes = requeridas - set(datos.columns)
    if faltantes:
        raise ValueError("Faltan columnas requeridas: " + ", ".join(sorted(faltantes)))
    if n_particiones < 2:
        raise ValueError("Se necesitan al menos dos particiones")

    anonimos = datos["texto_anonimo"].tolist()
    grupos = _UnionFind(len(datos))
    primeros_similares = {}
    for indice, grupo in enumerate(_agrupar_por_similitud(anonimos, 0.8)):
        # Vincula cada fila con la primera fila de su grupo de similitud.
        if grupo in primeros_similares:
            grupos.unir(indice, primeros_similares[grupo])
        else:
            primeros_similares[grupo] = indice

    # También se unen coincidencias exactas después de la limpieza.
    primeros_limpios = {}
    for indice, valor in enumerate(datos["texto_limpio"].tolist()):
        texto = _como_texto(valor)
        if texto in primeros_limpios:
            grupos.unir(indice, primeros_limpios[texto])
        else:
            primeros_limpios[texto] = indice

    ids_grupo = grupos.grupos()
    separador = StratifiedGroupKFold(
        n_splits=n_particiones, shuffle=True, random_state=semilla
    )
    particiones = np.full(len(datos), -1, dtype=int)
    # Se estratifica por área y urgencia juntas ("ventas|baja", ...): así ambas
    # tareas quedan parejas entre particiones. Solo por área, "crítica" variaba
    # entre 59 y 78 tickets por partición; con la combinación, entre 67 y 69.
    if "urgencia" in datos.columns:
        etiquetas = (datos["area"].astype(str) + "|" + datos["urgencia"].astype(str)).to_numpy()
    else:
        etiquetas = datos["area"].to_numpy()
    with warnings.catch_warnings():
        # Algunas combinaciones tienen menos de 5 tickets (ventas|crítica tiene 1);
        # sklearn avisa que no puede repartirlas en todas las particiones. Es esperable.
        warnings.filterwarnings("ignore", message="The least populated class")
        divisiones = list(separador.split(np.zeros(len(datos)), etiquetas, groups=ids_grupo))
    for numero, (_, validacion) in enumerate(divisiones):
        particiones[validacion] = numero

    return pd.DataFrame({
        "id": datos["id"].to_numpy(),
        "grupo": ids_grupo,
        "particion": particiones,
    })


def main():
    """Crea el CSV de particiones e imprime sus conteos."""
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8")
    raiz = Path(__file__).resolve().parent.parent
    origen = raiz / "data" / "processed" / "tickets_es.csv"
    destino = raiz / "data" / "processed" / "particiones.csv"
    datos = pd.read_csv(origen, encoding="utf-8")
    resultado = crear_particiones(datos)
    destino.parent.mkdir(parents=True, exist_ok=True)
    resultado.to_csv(destino, index=False, encoding="utf-8")

    tamanos = resultado.groupby("grupo").size()
    grupos_repetidos = tamanos[tamanos > 1]
    print(f"Grupos con más de un ticket: {len(grupos_repetidos)}")
    print(f"Tickets involucrados: {int(grupos_repetidos.sum())}")
    informe = datos[["id", "area", "urgencia"]].merge(resultado, on="id")
    print("Conteo por partición y área:")
    print(informe.pivot_table(index="particion", columns="area", values="id", aggfunc="count", fill_value=0).to_string())
    print("Conteo por partición y urgencia:")
    print(informe.pivot_table(index="particion", columns="urgencia", values="id", aggfunc="count", fill_value=0).to_string())


if __name__ == "__main__":
    main()
