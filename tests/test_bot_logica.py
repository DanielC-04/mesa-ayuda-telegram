import csv
from datetime import date

from bot.logica import (aviso_grupo, cargar_casos, eliminar_caso, guardar_casos, guardar_registro,
                        hash_chat, nombre_tema, nuevo_caso_id, planificar)


def base(**cambios):
    datos = {"accion": "responder_faq", "confirmar": False, "respuesta": "Respuesta FAQ",
             "area": "ventas", "prob_area": 0.91, "urgencia": "baja", "prob_critica": 0.02,
             "motivo": "coincide con una pregunta frecuente", "texto_anonimo": "Tengo <CORREO>"}
    datos.update(cambios)
    return datos


def test_plan_faq_sin_confirmacion():
    p = planificar(base(), "C-20261206-0001")
    assert p == {"mensaje_cliente": "Respuesta FAQ", "botones": False,
                 "aviso_grupo": None, "area_grupo": None, "derivado": False}


def test_plan_faq_con_confirmacion():
    p = planificar(base(confirmar=True), "C-20261206-0001")
    assert p["mensaje_cliente"].endswith("¿Te sirvió esta respuesta?")
    assert p["botones"] and p["aviso_grupo"] is None


def test_plan_sin_contenido():
    p = planificar(base(accion="derivar_persona", motivo="mensaje sin contenido"), "C-1")
    assert "describe" in p["mensaje_cliente"]
    assert p["aviso_grupo"] is None and not p["derivado"]


def test_plan_derivacion_critica():
    p = planificar(base(accion="derivar_persona", motivo="urgencia crítica", urgencia="crítica"), "C-1")
    assert p["area_grupo"] == "ventas" and p["derivado"]
    assert p["aviso_grupo"].startswith("🔴 CRÍTICO")


def test_plan_emergencia_se_avisa_como_critica_aunque_urgencia_sea_baja():
    p = planificar(base(accion="derivar_persona", urgencia="baja",
                        motivo="urgencia crítica: emergencia de seguridad o dinero"), "C-1")
    assert p["derivado"] and p["aviso_grupo"].startswith("🔴 CRÍTICO")


def test_plan_revisar_area():
    p = planificar(base(accion="derivar_persona", motivo="el modelo duda del área"), "C-1")
    assert p["aviso_grupo"].startswith("🟡 REVISAR ÁREA")


def test_plan_ticket():
    p = planificar(base(accion="crear_ticket", motivo="área identificada"), "C-20261206-0001")
    assert "C-20261206-0001" in p["mensaje_cliente"]
    assert p["aviso_grupo"].startswith("🎫 TICKET") and not p["derivado"]


def test_aviso_usa_solo_texto_anonimo_y_prefijo():
    r = base(texto_anonimo="correo <CORREO>", texto="ORIGINAL PRIVADO")
    texto = aviso_grupo(r, "C-1", "🎫 TICKET", "Dato extra")
    assert "correo <CORREO>" in texto and "ORIGINAL PRIVADO" not in texto
    assert texto.startswith("🎫 TICKET") and texto.endswith("Dato extra")


def test_csv_crea_y_agrega_sin_repetir_encabezado(tmp_path):
    ruta = tmp_path / "data" / "decisiones.csv"
    fila = {"caso_id": "C-1", "evento": "clasificacion", "chat_hash": "123456789abc"}
    guardar_registro(ruta, fila)
    guardar_registro(ruta, {**fila, "caso_id": "C-2"})
    with ruta.open(encoding="utf-8", newline="") as archivo:
        filas = list(csv.DictReader(archivo))
    assert len(filas) == 2
    assert [f["caso_id"] for f in filas] == ["C-1", "C-2"]


def test_hash_chat_es_corto_y_determinista():
    assert hash_chat(12345) == hash_chat("12345")
    assert len(hash_chat(12345)) == 12


def test_formato_id_caso():
    assert nuevo_caso_id(date(2026, 12, 6), 1) == "C-20261206-0001"


def test_tema_usa_cinco_palabras_y_limita_largo():
    nombre = nombre_tema("🔴", "C-1", "uno dos tres cuatro cinco seis")
    assert nombre == "🔴 C-1 · uno dos tres cuatro cinco"
    assert len(nombre_tema("🎫", "C-1", "x" * 200)) == 128


def test_casos_se_guardan_se_cargan_y_se_pueden_borrar(tmp_path):
    ruta = tmp_path / "registro" / "casos.json"
    casos = {"C-1": {"texto_original": "privado"}}
    guardar_casos(ruta, casos)
    assert cargar_casos(ruta) == casos
    recuperados = cargar_casos(ruta)
    eliminar_caso(ruta, recuperados, "C-1")
    assert cargar_casos(ruta) == {}


def test_csv_antiguo_se_rota_si_cambia_el_encabezado(tmp_path):
    ruta = tmp_path / "decisiones.csv"
    ruta.write_text("caso_id,evento\nC-1,clasificacion\n", encoding="utf-8")
    guardar_registro(ruta, {"caso_id": "C-2", "evento": "tomado"})
    respaldos = list(tmp_path.glob("decisiones_anterior_*.csv"))
    assert len(respaldos) == 1
    assert "C-1" in respaldos[0].read_text(encoding="utf-8")
    assert ruta.read_text(encoding="utf-8").startswith("fecha_hora,caso_id")


def test_mensaje_muy_largo():
    from bot.logica import es_muy_largo
    assert not es_muy_largo("a" * 2000)
    assert es_muy_largo("a" * 2001)


def test_contador_continua_desde_el_registro(tmp_path):
    from bot import logica
    ruta = tmp_path / "registro.csv"
    hoy = date(2026, 12, 6)
    assert logica.iniciar_contador(ruta, hoy) == 0
    for caso in ["C-20261206-0003", "C-20261206-0007", "C-20261205-0099"]:
        guardar_registro(ruta, {"caso_id": caso, "evento": "clasificacion"})
    assert logica.iniciar_contador(ruta, hoy) == 7
    assert logica.nuevo_caso_id(hoy) == "C-20261206-0008"


def test_pendientes_sin_cerrar(tmp_path):
    from bot.logica import pendientes_sin_cerrar
    ruta = tmp_path / "registro.csv"
    filas = [("C-1", "clasificacion", True), ("C-2", "clasificacion", True),
             ("C-2", "confirmacion", True), ("C-3", "clasificacion", False)]
    for caso, evento, confirmar in filas:
        guardar_registro(ruta, {"caso_id": caso, "evento": evento, "confirmar": confirmar})
    assert [f["caso_id"] for f in pendientes_sin_cerrar(ruta)] == ["C-1"]
