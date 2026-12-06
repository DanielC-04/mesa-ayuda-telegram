from src.linea_base import (
    PALABRAS_AREA,
    PALABRAS_BAJA,
    PALABRAS_CRITICA,
    ReglasPalabrasClave,
    predecir,
    predecir_area,
    predecir_urgencia,
)
from src.preprocesar import preprocesar


def _limpio(texto):
    return preprocesar(texto)


def test_predicciones_de_area_con_frases_escritas_a_mano():
    casos = [
        ("me cobraron dos veces la boleta", "facturación y pagos"),
        ("quiero devolver el celular que compre", "devoluciones"),
        ("quiero contratar un plan", "ventas"),
        ("el wifi no funciona", "soporte técnico"),
        ("cual es el horario de atencion", "atención general"),
    ]
    for frase, esperado in casos:
        assert predecir_area(_limpio(frase)) == esperado


def test_predice_texto_sin_coincidencias():
    limpio = _limpio("xyzzy")
    assert predecir_area(limpio) == "soporte técnico"
    assert predecir_urgencia(limpio) == "media"


def test_predice_urgencia_critica_y_baja():
    assert predecir_urgencia(_limpio("me hackearon la cuenta")) == "crítica"
    assert predecir_urgencia(_limpio("solo una consulta")) == "baja"


def test_predice_lotes():
    textos = [_limpio("quiero contratar un plan"), _limpio("solo una consulta")]
    assert predecir(textos) == (["ventas", "atención general"], ["media", "baja"])


def test_adaptador_sklearn_fit_predict():
    textos = [_limpio("quiero contratar un plan"), _limpio("el wifi no funciona")]
    modelo = ReglasPalabrasClave(tarea="area").fit(textos, ["ventas", "soporte técnico"])
    assert modelo.classes_ == ["soporte técnico", "ventas"]
    assert modelo.predict(textos) == ["ventas", "soporte técnico"]


def test_todas_las_claves_son_formas_que_preprocesar_conserva():
    claves = [clave for lista in PALABRAS_AREA.values() for clave in lista]
    claves += PALABRAS_CRITICA + PALABRAS_BAJA
    for clave in claves:
        for palabra in clave.split():
            assert preprocesar(palabra) == palabra, palabra
