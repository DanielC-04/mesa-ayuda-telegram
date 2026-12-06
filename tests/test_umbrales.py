import numpy as np

from src.umbrales import elegir_umbral_area, elegir_umbral_critica


def test_umbral_critica_elige_mayor_t_que_cumple_recall():
    clases = ["baja", "crítica"]
    prob = np.array([[.9, .1], [.2, .8], [.1, .9]])
    t, curva = elegir_umbral_critica(["baja", "crítica", "crítica"], prob, clases)
    assert t == .8
    assert curva.loc[curva.t == t, "recall_critica"].iloc[0] == 1


def test_umbral_area_elige_menor_que_logra_meta():
    clases = ["a", "b"]
    prob = np.array([[.9, .1], [.8, .2], [.51, .49], [.1, .9]])
    t, curva = elegir_umbral_area(["a", "a", "b", "b"], prob, clases)
    assert t == .52
    assert curva.loc[curva.t == t, "exactitud_aceptados"].iloc[0] == 1
