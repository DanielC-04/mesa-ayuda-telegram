import pandas as pd
import pytest

from src.preprocesar import anonimizar, cargar_tickets, main, preprocesar, preprocesar_lote


@pytest.mark.parametrize("dato", [
    "persona@example.com", "a.b+tag@dominio.cl",
])
def test_anonimiza_correos(dato):
    assert anonimizar(dato) == "<CORREO>"


@pytest.mark.parametrize("dato", [
    "12.345.678-5", "12345678-K", "rut: 123456785", "RUT 12345678k",
])
def test_anonimiza_rut(dato):
    salida = anonimizar(dato)
    assert "<RUT>" in salida
    if dato.lower().startswith("rut"):
        assert salida.lower().startswith(dato.split()[0].lower())


@pytest.mark.parametrize("dato", [
    "+56 9 1234 5678", "+56912345678", "912345678", "9 1234 5678",
    "+56 2 2345 6789", "22 345 6789", "2 2345 6789", "+56-9-1234-5678",
])
def test_anonimiza_telefonos(dato):
    assert anonimizar(dato) == "<FONO>"


@pytest.mark.parametrize("dato", [
    "$1.250.000", "15000", "12-10-2026", "2026-10-12", "192.168.100.200",
    "8.20", "pedido 42", "pedido 45678901", "ticket 2345678901",
])
def test_no_anonimiza_otros_numeros(dato):
    assert anonimizar(dato) == dato


def test_marcadores_dataset_y_saltos_br():
    texto = "<EMAIL> <email_address> <TEL_NUM> <name> <nombre> <acc_num> <order_num> <company> <company_name><br />hola"
    assert anonimizar(texto) == "<CORREO> <CORREO> <FONO> <NOMBRE> <NOMBRE> <CUENTA> <PEDIDO> <EMPRESA> <EMPRESA> hola"


def test_idempotencia():
    texto = "Mail a@b.cl y teléfono +56 9 1234 5678, rut 12345678-K"
    assert anonimizar(anonimizar(texto)) == anonimizar(texto)


@pytest.mark.parametrize("texto", ["a@b.cl", "+56 9 1234 5678", "12.345.678-5",
                                   "<EMAIL> <TEL_NUM> <name> <order_num> <company>",
                                   "<CORREO> <FONO> <RUT> <NOMBRE> <CUENTA> <PEDIDO> <EMPRESA>"])
def test_idempotencia_por_tipo_de_marcador(texto):
    assert anonimizar(anonimizar(texto)) == anonimizar(texto)


def test_rut_con_etiqueta_conservada():
    assert anonimizar("rut: 123456785") == "rut: <RUT>"


def test_no_borra_comparadores_de_precio():
    resultado = preprocesar("si el precio es < 100 y > 50 no funciona")
    assert "no" in resultado.split()
    assert "funcionar" in resultado.split()


def test_negacion_abreviaturas_y_lemas():
    resultado = preprocesar("Mi internet no funciona")
    assert "no" in resultado.split()
    assert "funcionar" in resultado.split()
    assert preprocesar("no funciona") != preprocesar("funciona")
    # "por" se expande antes y luego se elimina por ser preposición.
    assert preprocesar("xq toy sin msj, xfa") == "porque estar sin mensaje favor"
    for negacion in ("no", "ni", "nunca", "jamas", "tampoco", "sin", "nada", "nadie", "ningun", "ninguno"):
        assert negacion in preprocesar(negacion).split()


def test_tildes_se_quitan_y_enye_se_conserva():
    resultado = preprocesar("El niño pidió información")
    assert "niño" in resultado.split()
    assert "informacion" in resultado.split()
    assert "niño" in preprocesar("nin\u0303o pidio\u0301").split()


@pytest.mark.parametrize("dato", [None, float("nan"), "", "   "])
def test_entradas_vacias(dato):
    assert preprocesar(dato) == ""


def test_individual_lote_y_determinismo():
    textos = ["No puedo pagar", "¿Dónde está mi pedido?", "xq no funciona", None, float("nan"), "", "   "]
    assert preprocesar_lote(textos) == [preprocesar(t) for t in textos]
    assert preprocesar_lote(textos) == preprocesar_lote(textos)


def test_terminos_tecnicos_y_abreviaturas_como_palabra():
    resultado = preprocesar("wi-fi office365 mp3 4k xbox")
    assert "wifi" in resultado.split()
    assert "office365" in resultado.split()
    assert "mp3" in resultado.split()
    assert "4k" in resultado.split()
    assert "xbox" in resultado.split()


def test_stopwords_con_cliticos_y_negacion():
    resultado = preprocesar("quiero cambiarme de plan y devolverlo según la garantía")
    assert "yo" not in resultado.split()
    assert "segun" not in resultado.split()
    assert "sin" in preprocesar("sin garantía").split()


def _crear_csv(ruta, filas):
    pd.DataFrame(filas).to_csv(ruta, index=False, encoding="utf-8")
    return ruta


def test_carga_filtra_id_y_asunto_opcional(tmp_path):
    ruta = _crear_csv(tmp_path / "tickets.csv", {
        "subject": ["Consulta", None, "Ignorado"],
        "body": ["Detalle", "Solo cuerpo", "English"],
        "queue": ["Technical Support", "Billing and Payments", "Sales and Pre-Sales"],
        "priority": ["high", "low", "medium"],
        "language": ["en", " es ", "ES"],
    })
    antes = pd.read_csv(ruta).copy(deep=True)
    salida = cargar_tickets(ruta)
    assert salida.columns.tolist() == ["id", "texto", "area", "urgencia", "queue", "priority"]
    assert salida["id"].tolist() == [1, 2]
    assert salida["texto"].tolist() == ["Solo cuerpo", "Ignorado\nEnglish"]
    assert salida["area"].tolist() == ["facturación y pagos", "ventas"]
    pd.testing.assert_frame_equal(pd.read_csv(ruta), antes)


def test_cola_desconocida(tmp_path):
    ruta = _crear_csv(tmp_path / "tickets.csv", {
        "subject": [""], "body": ["hola"], "queue": ["Unknown"],
        "priority": ["low"], "language": ["es"],
    })
    with pytest.raises(ValueError, match="Cola sin mapeo"):
        cargar_tickets(ruta)


def test_falta_columna(tmp_path):
    ruta = _crear_csv(tmp_path / "tickets.csv", {
        "subject": [""], "body": ["hola"], "queue": ["Technical Support"],
        "priority": ["low"],
    })
    with pytest.raises(ValueError, match="Faltan columnas requeridas.*language"):
        cargar_tickets(ruta)


@pytest.mark.parametrize("columna,valor", [("queue", None), ("priority", None), ("priority", "Urgent")])
def test_valores_invalidos_solo_fallan_en_espanol(tmp_path, columna, valor):
    fila = {"subject": [""], "body": ["hola"], "queue": ["Technical Support"],
            "priority": ["low"], "language": ["es"]}
    fila[columna] = [valor]
    ruta = _crear_csv(tmp_path / "tickets.csv", fila)
    with pytest.raises(ValueError, match="(cola|prioridad|Prioridad)"):
        cargar_tickets(ruta)
    fila["language"] = ["en"]
    _crear_csv(ruta, fila)
    assert cargar_tickets(ruta).empty


def test_main_escribe_columnas_requeridas_sin_texto_crudo(tmp_path):
    origen = _crear_csv(tmp_path / "entrada.csv", {
        "subject": ["hola"], "body": ["mi mail es a@b.cl"],
        "queue": ["Technical Support"], "priority": ["high"], "language": ["es"],
    })
    destino = tmp_path / "salida.csv"
    main(origen=origen, destino=destino)
    salida = pd.read_csv(destino)
    assert salida.columns.tolist() == ["id", "texto_anonimo", "texto_limpio", "area", "urgencia", "queue", "priority"]
    assert "a@b.cl" not in destino.read_text(encoding="utf-8")


@pytest.mark.parametrize("dato,esperado", [
    ("mi rut es 123456785", "mi rut es <RUT>"),
    ("rut 1234567k", "rut <RUT>"),
    ("RUT N° 123456785", "RUT N° <RUT>"),
    ("12.345.678 - 5", "<RUT>"),
    ("12.345.678–5", "<RUT>"),
])
def test_rut_escrito_como_en_un_chat(dato, esperado):
    assert anonimizar(dato) == esperado


@pytest.mark.parametrize("dato", [
    "+56 (9) 1234 5678", "(+56) 912345678", "+56.9.1234.5678", "0056912345678",
    "+56 32 234 5678", "+56 45 2 123456", "(2) 2345 6789", "56223456789",
])
def test_telefono_no_deja_digitos_visibles(dato):
    assert anonimizar(dato) == "<FONO>"


def test_telefono_junto_necesita_etiqueta():
    assert anonimizar("fono 22345678") == "fono <FONO>"
    assert anonimizar("mi teléfono es 223456789") == "mi teléfono es <FONO>"
    assert anonimizar("pedido 22345678") == "pedido 22345678"


@pytest.mark.parametrize("dato", [
    "+5978977976", "+59178977976", "+1 415 555 2671", "+56978977976",
])
def test_anonimiza_telefonos_internacionales(dato):
    assert "<FONO>" in anonimizar(dato)


@pytest.mark.parametrize("dato", ["+1234", "mi pedido 123456789"])
def test_no_anonimiza_prefijo_corto_ni_pedido(dato):
    assert anonimizar(dato) == dato


def test_abreviaturas_chilenas_de_chat():
    quisiera = preprocesar("qsiera saber")
    assert "querer" in quisiera.split() or "quisiera" in quisiera.split()
    assert "qseir" not in quisiera.split()
    assert preprocesar("kiero cambiar mi plan").startswith("querer")
    resultado = preprocesar("ns poq no anda")
    assert "no" in resultado.split()
    assert "porque" in resultado.split()


def test_otros_marcadores_del_dataset():
    assert anonimizar("<Company Name> <order_id> <ord_num>") == "<EMPRESA> <PEDIDO> <PEDIDO>"
    assert preprocesar("<Company Name>") == ""


def test_wifi_y_palabras_vacias_frecuentes():
    assert preprocesar("wi fi") == preprocesar("wi-fi") == preprocesar("wifi") == "wifi"
    assert preprocesar("al uno nuestro si") == ""


def test_negaciones_con_tilde_dentro_de_una_frase():
    terminos = preprocesar("ningún técnico vino y jamás llamaron").split()
    assert "ningun" in terminos
    assert "jamas" in terminos


def test_hola_no_llega_al_modelo():
    # spaCy lematiza 'hola' como 'holar' en contexto; no debe colarse.
    resultado = preprocesar("hola xq no me funciona el internet").split()
    assert "hola" not in resultado and "holar" not in resultado
    assert resultado[:2] == ["porque", "no"]
