from fastapi.testclient import TestClient

from api.main import crear_app


class AsistenteFalso:
    def clasificar(self, texto):
        return {"texto_anonimo": texto, "area": "ventas", "prob_area": .87654,
                "urgencia": "baja", "prob_urgencia": .76543, "prob_critica": .01234,
                "accion": "crear_ticket", "motivo": "área identificada", "faq_id": None,
                "respuesta": None, "similitud_faq": .12345}


def test_salud_clasificar_y_validacion():
    with TestClient(crear_app(AsistenteFalso())) as cliente:
        assert cliente.get("/salud").json() == {"estado": "ok"}
        respuesta = cliente.post("/clasificar", json={"texto": "hola"})
        assert respuesta.status_code == 200
        assert respuesta.json()["prob_area"] == .877
        assert cliente.post("/clasificar", json={"texto": ""}).status_code == 422
