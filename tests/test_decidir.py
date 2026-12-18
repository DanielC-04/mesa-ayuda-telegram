import numpy as np
from sklearn.feature_extraction.text import TfidfVectorizer

from src.decidir import Asistente


class ModeloFalso:
    def __init__(self, clases, probabilidades):
        self.classes_ = np.array(clases)
        self.probabilidades = probabilidades

    def predict_proba(self, textos):
        return np.array([self.probabilidades])


def _asistente(p_critica=.1, p_area=.9):
    area = ModeloFalso(["soporte técnico", "ventas"], [p_area, 1-p_area])
    urg = ModeloFalso(["baja", "crítica"], [1-p_critica, p_critica])
    vec = TfidfVectorizer(ngram_range=(1, 2)).fit(["internet reiniciar", "router clave"])
    matriz = vec.transform(["internet reiniciar"])
    faq = {"vectorizador": vec, "matriz": matriz,
           "filas": [(1, "soporte técnico", "reiniciar internet", "respuesta guardada") ]}
    asistente = object.__new__(Asistente)
    asistente.area = area
    asistente.urgencia = urg
    asistente.faq = faq
    asistente.umbrales = {"umbral_critica": .8, "umbral_duda_area": .7, "umbral_faq": .5}
    return asistente


def test_asistente_aplica_las_cuatro_ramas_y_prioriza_critica(monkeypatch):
    monkeypatch.setattr("src.decidir.preprocesar.preprocesar", lambda texto: texto.lower().strip())
    asistente = _asistente(p_critica=.9)
    assert asistente.clasificar("consulta aleatoria")["motivo"] == "urgencia crítica"
    asistente = _asistente(p_critica=.1)
    assert asistente.clasificar("internet reiniciar")["accion"] == "responder_faq"
    assert asistente.clasificar("internet reiniciar")["respuesta"] == "respuesta guardada"
    asistente = _asistente(p_area=.4)
    assert asistente.clasificar("consulta aleatoria")["motivo"] == "el modelo duda del área"
    asistente = _asistente()
    assert asistente.clasificar("consulta aleatoria")["accion"] == "crear_ticket"
    assert asistente.clasificar(" ")["motivo"] == "mensaje sin contenido"


def test_critica_con_faq_responde_y_pide_confirmar(monkeypatch):
    monkeypatch.setattr("src.decidir.preprocesar.preprocesar", lambda texto: texto.lower().strip())
    resultado = _asistente(p_critica=.9).clasificar("internet reiniciar")
    assert resultado["accion"] == "responder_faq"
    assert resultado["confirmar"] is True
    assert resultado["respuesta"] == "respuesta guardada"


def test_faq_normal_no_pide_confirmar(monkeypatch):
    monkeypatch.setattr("src.decidir.preprocesar.preprocesar", lambda texto: texto.lower().strip())
    assert _asistente(p_critica=.1).clasificar("internet reiniciar")["confirmar"] is False


def test_emergencia_va_a_persona_aunque_calce_faq(monkeypatch):
    monkeypatch.setattr("src.decidir.preprocesar.preprocesar", lambda texto: texto.lower().strip())
    resultado = _asistente(p_critica=.9).clasificar("internet reiniciar hackear")
    assert resultado["accion"] == "derivar_persona"
    assert resultado["motivo"].startswith("urgencia crítica")


def test_emergencia_va_a_persona_aunque_el_modelo_no_la_marque_critica(monkeypatch):
    # Caso real del 11/12: baja probabilidad de crítica y calza con una
    # pregunta frecuente, pero es un hackeo: debe ir a una persona.
    monkeypatch.setattr("src.decidir.preprocesar.preprocesar", lambda texto: texto.lower().strip())
    resultado = _asistente(p_critica=.1).clasificar("internet reiniciar hackear")
    assert resultado["accion"] == "derivar_persona"
    assert resultado["confirmar"] is False
    assert resultado["respuesta"] is None
    assert resultado["motivo"] == "urgencia crítica: emergencia de seguridad o dinero"


def test_es_emergencia_busca_palabras_y_frases_completas():
    from src.decidir import es_emergencia
    assert es_emergencia("cuenta hackear")
    assert es_emergencia("creer tomar acceso cuenta")
    assert not es_emergencia("hackeo router")
    assert not es_emergencia("tomar cafe acceso")
