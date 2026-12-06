import pandas as pd

from src import evaluar


def _datos():
    filas = []
    for i in range(20):
        area = "ventas" if i % 2 else "soporte"
        urgencia = "crítica" if i % 3 == 0 else "baja"
        filas.append({"id": i, "texto_limpio": f"texto {area} palabra{i}",
                      "area": area, "urgencia": urgencia, "particion": i % 5})
    return pd.DataFrame(filas)


def _parchear(monkeypatch, extras=None):
    datos = _datos()
    monkeypatch.setattr(evaluar.pd, "read_csv", lambda *args, **kwargs:
                        datos.drop(columns="particion").copy() if "tickets_es" in str(args[0])
                        else datos[["id", "particion"]].copy())
    from src import entrenar
    monkeypatch.setattr(entrenar, "datos_extra", lambda *args: extras if extras is not None
                        else pd.DataFrame(columns=["texto_limpio", "etiqueta"]))


def test_extras_solo_entran_en_entrenamiento(monkeypatch):
    _parchear(monkeypatch, pd.DataFrame([{"texto_limpio": "solo extra", "etiqueta": "ventas"}]))
    original_predict = evaluar.entrenar.crear_modelo
    entrenamientos = []

    class Modelo:
        def fit(self, x, y):
            entrenamientos.append(list(x))
            self.clase = y[0]
            return self

        def predict(self, x):
            return ["ventas" for _ in x]

    monkeypatch.setattr(evaluar.entrenar, "crear_modelo", lambda *args: Modelo())
    monkeypatch.setattr(evaluar.joblib, "dump", lambda modelo, buffer: buffer.write(b"modelo"))
    salida = evaluar.validacion_cruzada("area", "reglas")
    assert len(entrenamientos) == 5
    assert all("solo extra" in x for x in entrenamientos)
    assert len(salida["predicciones"]) == 20
    monkeypatch.setattr(evaluar.entrenar, "crear_modelo", original_predict)


def test_reglas_cv_y_determinismo(monkeypatch):
    _parchear(monkeypatch)
    primero = evaluar.validacion_cruzada("area", "reglas")
    segundo = evaluar.validacion_cruzada("area", "reglas")
    assert primero["f1_macro"] == segundo["f1_macro"]
    assert primero["matriz_confusion"].shape == (2, 2)
