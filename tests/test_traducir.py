import pandas as pd

import src.traducir as traducir


def datos_ejemplo():
    return pd.DataFrame([
        {"subject": "Order <name>", "body": "Email <email> call <tel_num>",
         "queue": "Sales and Pre-Sales", "priority": "high", "language": "en"},
        {"subject": "Devolución", "body": "Pedido", "queue": "Returns and Exchanges",
         "priority": "low", "language": "de"},
        {"subject": "Ignorar", "body": "Español", "queue": "Sales and Pre-Sales",
         "priority": "medium", "language": "es"},
        {"subject": "Factura", "body": "Pago", "queue": "Billing and Payments",
         "priority": "medium", "language": "fr"},
        {"subject": "Otra", "body": "Cola", "queue": "Technical Support",
         "priority": "low", "language": "fr"},
    ])


def test_filtra_colas_idiomas_y_mapea_etiquetas(monkeypatch):
    monkeypatch.setattr(traducir, "preprocesar_lote", lambda textos: ["limpio"] * len(textos))

    def falso(textos, idioma):
        return textos

    salida = traducir.traducir_tickets(datos_ejemplo(), falso)
    por_id = salida.set_index("id_original")
    assert set(por_id.index) == {0, 1}
    assert por_id.loc[0, "area"] == "ventas"
    assert por_id.loc[1, "area"] == "devoluciones"
    assert por_id.loc[0, "urgencia"] == "crítica"
    assert por_id.loc[1, "urgencia"] == "baja"
    assert por_id.loc[0, "idioma_origen"] == "en"
    assert por_id.loc[1, "idioma_origen"] == "de"
    assert set(salida["queue"]) == {"Sales and Pre-Sales", "Returns and Exchanges"}


def test_marcadores_y_asunto_cuerpo(monkeypatch):
    monkeypatch.setattr(traducir, "preprocesar_lote", lambda textos: ["texto limpio"] * len(textos))
    recibidos = []

    def falso(textos, idioma):
        recibidos.extend(textos)
        return textos

    salida = traducir.traducir_tickets(datos_ejemplo().iloc[:1], falso)
    assert len(recibidos) == 2
    assert "Order ZXQMARCADOR0QXZ" in recibidos[0]
    assert "Email ZXQMARCADOR0QXZ call ZXQMARCADOR1QXZ" in recibidos[1]
    assert salida.loc[0, "texto_anonimo"] == "Order <NOMBRE>\nEmail <CORREO> call <FONO>"
    assert salida.attrs["marcadores_total"] == 3
    assert salida.attrs["marcadores_intactos"] == 3


def test_columnas_salida_y_facturacion_opcional(monkeypatch):
    monkeypatch.setattr(traducir, "preprocesar_lote", lambda textos: ["ok"] * len(textos))
    salida = traducir.traducir_tickets(datos_ejemplo(), lambda textos, idioma: textos,
                                       incluir_facturacion=True)
    assert salida.columns.tolist() == [
        "id_original", "idioma_origen", "texto_anonimo", "texto_limpio", "area",
        "urgencia", "queue", "priority", "origen",
    ]
    assert len(salida) == 3
    assert salida.iloc[2]["area"] == "facturación y pagos"
    assert set(salida["origen"]) == {"traducido"}


def test_restaura_tokens_deformados_por_el_traductor():
    from src.traducir import _restaurar_marcadores
    protegidos = [("ZXQMARCADOR0QXZ", "<NOMBRE>"), ("ZXQMARCADOR1QXZ", "<FONO>")]
    texto, intactos = _restaurar_marcadores("Hola ZXMARCADOR0QZ, llame al ZXQMARCADOR1QZZZZ1 o ZXQMARCADOR7QZ", protegidos)
    assert texto == "Hola <NOMBRE>, llame al <FONO> o "
    assert intactos == 2


def test_marcar_nuevos_descarta_gemelos_del_espanol_y_entre_traducciones():
    import pandas as pd
    from src.traducir import marcar_nuevos
    datos = pd.DataFrame({
        "texto_anonimo": ["quiero devolver mi impresora rota hoy",
                          "quiero devolver mi impresora rota hoy mismo",
                          "consulta por el precio del plan movil",
                          "ticket casi igual a uno en espanol"],
        "sim_max": [0.1, 0.1, 0.2, 0.9],
    })
    resultado = marcar_nuevos(datos)
    assert resultado["usar_para_entrenar"].tolist() == [True, False, True, False]
