"""Pruebas pequeñas para la creación de grupos y particiones."""

import pandas as pd

from src.particionar import asignar_grupos, crear_particiones


def test_textos_parecidos_se_agrupan_y_distintos_se_separan():
    grupos = asignar_grupos([
        "No puedo iniciar sesion en mi cuenta",
        "No puedo iniciar sesion en mi cuenta urgente",
        "Quiero cambiar la dirección de despacho",
    ])
    assert grupos[0] == grupos[1]
    assert grupos[2] != grupos[0]


def _datos_sinteticos():
    filas = []
    areas = ["soporte", "ventas", "pagos"]
    for area in areas:
        for numero in range(10):
            filas.append({
                "id": f"{area}-{numero}",
                "texto_anonimo": f"{area} elemento{numero} marcador{numero}",
                "texto_limpio": f"limpio {area} {numero}",
                "area": area,
                "urgencia": "baja" if numero % 2 == 0 else "media",
            })
    return pd.DataFrame(filas)


def test_crea_particiones_deterministas_y_estratificadas():
    datos = _datos_sinteticos()
    primero = crear_particiones(datos, n_particiones=5, semilla=17)
    segundo = crear_particiones(datos, n_particiones=5, semilla=17)
    pd.testing.assert_frame_equal(primero, segundo)
    combinacion = datos[["id", "area"]].merge(primero, on="id")
    conteos = combinacion.groupby(["particion", "area"]).size()
    assert (conteos > 0).all()


def test_grupo_no_se_reparte_entre_particiones():
    datos = _datos_sinteticos()
    datos.loc[1, "texto_anonimo"] = datos.loc[0, "texto_anonimo"]
    resultado = crear_particiones(datos)
    assert resultado.groupby("grupo")["particion"].nunique().max() == 1


def test_textos_limpios_identicos_comparten_grupo():
    datos = _datos_sinteticos()
    datos.loc[1, "texto_limpio"] = datos.loc[0, "texto_limpio"]
    resultado = crear_particiones(datos)
    assert resultado.loc[0, "grupo"] == resultado.loc[1, "grupo"]
