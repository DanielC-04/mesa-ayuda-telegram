import pandas as pd
import pytest

from src import entrenar


@pytest.mark.parametrize("nombre", ["naive_bayes", "regresion_logistica", "svm_lineal"])
def test_pipeline_ajusta_y_predice(nombre):
    modelo = entrenar.crear_modelo(nombre)
    modelo.fit(["wifi lento", "boleta pago", "plan nuevo", "devolver producto"],
               ["soporte", "factura", "ventas", "devolucion"])
    assert len(modelo.predict(["wifi funciona"])) == 1


def test_modelo_reglas_recibe_tarea():
    modelo = entrenar.crear_modelo("reglas", tarea="urgencia")
    modelo.fit(["urgente"], ["crítica"])
    assert modelo.predict(["urgente"]) == ["crítica"]


def test_faq_solo_se_agrega_a_area(monkeypatch):
    monkeypatch.setattr(entrenar, "cargar_faq", lambda: [
        {"area": "ventas", "preguntas": ["consulta precio", "valor del plan"]}
    ])
    monkeypatch.setattr(entrenar.preprocesar, "preprocesar_lote", lambda xs: ["limpio"] * len(xs))
    datos = entrenar.datos_extra("area", False, True)
    assert datos["etiqueta"].tolist() == ["ventas", "ventas"]
    assert entrenar.datos_extra("urgencia", False, True).empty


def test_traducciones_solo_marcadas(monkeypatch):
    monkeypatch.setattr(entrenar, "cargar_traducciones", lambda: pd.DataFrame([
        {"texto_limpio": "traducido", "area": "ventas", "urgencia": "baja"}
    ]))
    extra = entrenar.datos_extra("area", True, False)
    assert extra.to_dict("records") == [{"texto_limpio": "traducido", "etiqueta": "ventas"}]
