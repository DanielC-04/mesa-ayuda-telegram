import csv

import pandas as pd
import pytest

from src import validar_datos as vd


def guardar_csv(ruta, encabezado, filas, encoding="utf-8"):
    with open(ruta, "w", newline="", encoding=encoding) as archivo:
        escritor = csv.writer(archivo)
        escritor.writerow(encabezado)
        escritor.writerows(filas)
    return ruta


def fila_ticket(**cambios):
    fila = {"id": "1", "texto": "no funciona el equipo", "area": "soporte técnico", "urgencia": "media", "notas": ""}
    fila.update(cambios)
    return fila


def guardar_tickets(ruta, filas, encabezado=None, encoding="utf-8"):
    columnas = encabezado or vd._COLUMNAS_TICKETS
    return guardar_csv(ruta, columnas, [[fila.get(columna, "") for columna in columnas] for fila in filas], encoding)


def test_csv_valido_y_coma_entre_comillas(tmp_path):
    ruta = guardar_tickets(tmp_path / "tickets.csv", [fila_ticket(texto="hola, no funciona")])
    errores, _, datos = vd.validar_tickets_propios(ruta)
    assert errores == []
    assert datos.loc[0, "texto"] == "hola, no funciona"


def test_solo_encabezado_es_vacio_pero_no_error(tmp_path):
    ruta = guardar_tickets(tmp_path / "vacio.csv", [])
    errores, avisos, datos = vd.validar_tickets_propios(ruta)
    assert errores == []
    assert datos.empty
    assert any("no hay tickets" in aviso for aviso in avisos)


@pytest.mark.parametrize("encabezado,esperado", [
    (["id", "texto", "area", "urgencia"], "faltan: notas"),
    (vd._COLUMNAS_TICKETS + ["extra"], "sobran: extra"),
])
def test_columnas_incorrectas(tmp_path, encabezado, esperado):
    ruta = guardar_tickets(tmp_path / "columnas.csv", [], encabezado)
    errores, _, datos = vd.validar_tickets_propios(ruta)
    assert any(esperado in error for error in errores)
    assert datos is None


@pytest.mark.parametrize("ids,fragmento", [
    (["4", "4"], "id duplicado"),
    (["abc"], "id no entero"),
])
def test_id_duplicado_o_no_entero(tmp_path, ids, fragmento):
    filas = [fila_ticket(id=valor) for valor in ids]
    ruta = guardar_tickets(tmp_path / "ids.csv", filas)
    errores, _, _ = vd.validar_tickets_propios(ruta)
    assert any(fragmento in error for error in errores)


def test_area_con_tilde_incorrecta_sugiere_forma_correcta(tmp_path):
    ruta = guardar_tickets(tmp_path / "area.csv", [fila_ticket(area="soporte tecnico")])
    errores, _, _ = vd.validar_tickets_propios(ruta)
    assert any("soporte tecnico" in error and "soporte técnico" in error for error in errores)


def test_texto_vacio(tmp_path):
    ruta = guardar_tickets(tmp_path / "texto.csv", [fila_ticket(texto=" ")])
    errores, _, _ = vd.validar_tickets_propios(ruta)
    assert any("texto vacío" in error for error in errores)


def test_acepta_bom_de_excel(tmp_path):
    ruta = guardar_tickets(tmp_path / "bom.csv", [fila_ticket()], encoding="utf-8-sig")
    errores, _, datos = vd.validar_tickets_propios(ruta)
    assert errores == []
    assert len(datos) == 1


def test_aviso_privacidad_no_repite_el_texto(tmp_path):
    texto = "escribe a inventado@example.invalid"
    ruta = guardar_tickets(tmp_path / "privado.csv", [fila_ticket(texto=texto)])
    _, avisos, _ = vd.validar_tickets_propios(ruta)
    aviso_privacidad = next(aviso for aviso in avisos if "Posibles datos personales" in aviso)
    assert "id 1" in aviso_privacidad
    assert texto not in aviso_privacidad


def test_avisa_conteo_bajo(tmp_path):
    ruta = guardar_tickets(tmp_path / "pocos.csv", [fila_ticket()])
    _, avisos, _ = vd.validar_tickets_propios(ruta)
    assert any("al menos 60" in aviso for aviso in avisos)


@pytest.mark.parametrize("revisada", ["quizás", "sí"])
def test_revisada_invalida(tmp_path, revisada):
    ruta = guardar_csv(tmp_path / "faq.csv", vd._COLUMNAS_FAQ, [["1", "ventas", "¿Cómo compro?", "", "En el sitio.", revisada]])
    errores, _, _ = vd.validar_faq(ruta)
    assert any("revisada inválida" in error for error in errores)


def test_preguntas_faq_omite_borradores_y_separa_variantes():
    datos = pd.DataFrame([
        {"id": "1", "area": "ventas", "pregunta": "¿Cómo compro?", "variantes": "¿Puedo comprar? |  | ¿Dónde pago?", "respuesta": "En el sitio.", "revisada": "si"},
        {"id": "2", "area": "ventas", "pregunta": "borrador", "variantes": "otra", "respuesta": "No usar", "revisada": "no"},
    ])
    assert vd.preguntas_faq(datos) == [{"id": "1", "area": "ventas", "preguntas": ["¿Cómo compro?", "¿Puedo comprar?", "¿Dónde pago?"], "respuesta": "En el sitio."}]


def test_main_codigos_de_salida(tmp_path, capsys):
    tickets = guardar_tickets(tmp_path / "tickets.csv", [])
    faq_ausente = tmp_path / "ausente.csv"
    assert vd.main(tickets, faq_ausente) == 0
    assert "No se encontró el archivo FAQ" in capsys.readouterr().out
    tickets_invalidos = guardar_tickets(tmp_path / "mal.csv", [fila_ticket(area="inventada")])
    assert vd.main(tickets_invalidos, faq_ausente) == 1


def test_plantilla_vacia_da_un_solo_aviso(tmp_path):
    ruta = tmp_path / "tickets.csv"
    ruta.write_text("id,texto,area,urgencia,notas" + chr(10), encoding="utf-8")
    errores, avisos, datos = vd.validar_tickets_propios(ruta)
    assert errores == []
    assert avisos == ["Todavía no hay tickets."]
    assert datos.empty
