"""Prueba los flujos del bot con un Telegram falso, sin conexión a internet."""

import asyncio
from datetime import date
from types import SimpleNamespace

from telegram.error import BadRequest, Forbidden

import bot.bot as modulo
from bot import logica

GRUPO = -100
CLIENTE = 5
AGENTE = 77


class BotFalso:
    """Imita los métodos de Telegram que usa el bot y anota cada llamada."""

    def __init__(self, temas=True, privados_bloqueados=()):
        self.enviados = []
        self.temas = temas
        self.privados_bloqueados = set(privados_bloqueados)
        self.temas_cerrados = []
        self._siguiente = 1000

    async def send_message(self, chat_id, text, **opciones):
        if chat_id in self.privados_bloqueados:
            raise Forbidden("bot was blocked by the user")
        self._siguiente += 1
        self.enviados.append({"chat_id": chat_id, "text": text, **opciones})
        return SimpleNamespace(message_id=self._siguiente)

    async def create_forum_topic(self, chat_id, name):
        if not self.temas:
            raise BadRequest("the chat is not a forum")
        return SimpleNamespace(message_thread_id=55, name=name)

    async def close_forum_topic(self, chat_id, message_thread_id):
        self.temas_cerrados.append(message_thread_id)

    async def edit_message_reply_markup(self, **opciones):
        pass

    async def edit_message_text(self, **opciones):
        pass

    def a(self, chat_id):
        """Textos enviados a un chat."""
        return [m["text"] for m in self.enviados if m["chat_id"] == chat_id]


def aplicacion(tmp_path, monkeypatch, **opciones):
    monkeypatch.setattr(modulo, "RUTA_REGISTRO", tmp_path / "decisiones.csv")
    monkeypatch.setattr(modulo, "RUTA_CASOS", tmp_path / "casos_abiertos.json")
    bot = BotFalso(**opciones)
    return SimpleNamespace(bot=bot, bot_data={
        "config": {"grupos": {"soporte técnico": GRUPO}}, "pendientes": {}, "casos": {}})


RESULTADO = {"area": "soporte técnico", "texto_anonimo": "router caido <CORREO>",
             "prob_area": 0.9, "prob_critica": 0.6, "motivo": "urgencia crítica",
             "urgencia": "crítica", "accion": "derivar_persona"}


def abrir(app, caso="C-1"):
    asyncio.run(modulo.publicar_caso(app, caso, RESULTADO, CLIENTE, "hash",
                                     "router caido ana@correo.cl", "🔴 CRÍTICO"))
    return app.bot_data["casos"][caso]


def boton(app, datos, usuario=AGENTE, nombre="Pedro"):
    """Simula que alguien toca un botón; devuelve las respuestas emergentes."""
    respuestas = []

    async def answer(texto=None, show_alert=False):
        respuestas.append(texto)

    async def nada(**opciones):
        pass

    async def responder(texto):
        app.bot.enviados.append({"chat_id": "respuesta_boton", "text": texto})

    consulta = SimpleNamespace(
        data=datos, from_user=SimpleNamespace(id=usuario, first_name=nombre), answer=answer,
        edit_message_reply_markup=nada,
        message=SimpleNamespace(text="aviso", reply_markup=None, reply_text=responder))
    update = SimpleNamespace(callback_query=consulta)
    asyncio.run(modulo.confirmar(update, SimpleNamespace(application=app, bot=app.bot)))
    return respuestas


def mensaje_grupo(app, texto, usuario=AGENTE, tema=55):
    respuestas = []

    async def responder(t):
        respuestas.append(t)

    mensaje = SimpleNamespace(chat_id=GRUPO, text=texto, message_thread_id=tema,
                              reply_to_message=None, reply_text=responder,
                              from_user=SimpleNamespace(id=usuario, first_name="Pedro", is_bot=False))
    asyncio.run(modulo.grupo_mensaje(SimpleNamespace(effective_message=mensaje),
                                     SimpleNamespace(application=app)))
    return respuestas


def test_abrir_caso_crea_tema_y_guarda_el_caso(tmp_path, monkeypatch):
    app = aplicacion(tmp_path, monkeypatch)
    caso = abrir(app)
    assert caso["tema_id"] == 55 and caso["agente_id"] is None
    aviso, = app.bot.a(GRUPO)
    assert "router caido <CORREO>" in aviso and "ana@correo.cl" not in aviso
    assert "C-1" in logica.cargar_casos(tmp_path / "casos_abiertos.json")


def test_sin_temas_publica_en_el_grupo(tmp_path, monkeypatch):
    app = aplicacion(tmp_path, monkeypatch, temas=False)
    caso = abrir(app)
    assert caso["tema_id"] is None and len(app.bot.a(GRUPO)) == 1


def test_tomar_envia_el_original_solo_al_agente(tmp_path, monkeypatch):
    app = aplicacion(tmp_path, monkeypatch)
    abrir(app)
    boton(app, "tomar:C-1")
    privado, = app.bot.a(AGENTE)
    assert "ana@correo.cl" in privado and "Confidencial" in privado
    assert not any("ana@correo.cl" in t for t in app.bot.a(GRUPO))
    assert app.bot_data["casos"]["C-1"]["agente_id"] == AGENTE


def test_tomar_sin_start_no_asigna(tmp_path, monkeypatch):
    app = aplicacion(tmp_path, monkeypatch, privados_bloqueados=[AGENTE])
    abrir(app)
    respuestas = boton(app, "tomar:C-1")
    assert app.bot_data["casos"]["C-1"]["agente_id"] is None
    assert "/start" in respuestas[0]


def test_caso_ya_tomado_por_otro(tmp_path, monkeypatch):
    app = aplicacion(tmp_path, monkeypatch)
    abrir(app)
    boton(app, "tomar:C-1")
    respuestas = boton(app, "tomar:C-1", usuario=88, nombre="Luisa")
    assert respuestas == ["Este caso ya lo tomó Pedro"]


def test_relay_agente_a_cliente_solo_si_tomo_el_caso(tmp_path, monkeypatch):
    app = aplicacion(tmp_path, monkeypatch)
    abrir(app)
    assert "Primero toca" in mensaje_grupo(app, "hola")[0]
    boton(app, "tomar:C-1")
    assert "lo atiende Pedro" in mensaje_grupo(app, "yo respondo", usuario=88)[0]
    mensaje_grupo(app, "Reinicia el router, por favor")
    assert app.bot.a(CLIENTE) == ["👩‍💼 Ejecutivo de soporte técnico: Reinicia el router, por favor"]


def test_cliente_con_caso_abierto_va_al_tema_anonimizado(tmp_path, monkeypatch):
    app = aplicacion(tmp_path, monkeypatch)
    abrir(app)
    boton(app, "tomar:C-1")

    async def responder(t):
        raise AssertionError("no debe clasificar ni responder al cliente")

    update = SimpleNamespace(effective_chat=SimpleNamespace(id=CLIENTE, type="private"),
                             message=SimpleNamespace(text="mi correo es ana@correo.cl",
                                                     reply_text=responder))
    asyncio.run(modulo.mensaje_texto(update, SimpleNamespace(application=app)))
    assert "💬 Cliente: mi correo es <CORREO>" in app.bot.a(GRUPO)
    assert any("ana@correo.cl" in t for t in app.bot.a(AGENTE))


def test_cerrar_borra_el_caso_y_pide_nota(tmp_path, monkeypatch):
    app = aplicacion(tmp_path, monkeypatch)
    abrir(app)
    boton(app, "tomar:C-1")
    assert boton(app, "cerrar:C-1", usuario=88) == ["Este caso lo atiende Pedro."]
    boton(app, "cerrar:C-1")
    assert app.bot_data["casos"] == {}
    assert logica.cargar_casos(tmp_path / "casos_abiertos.json") == {}
    assert app.bot.temas_cerrados == [55]
    assert "¿Cómo te atendimos?" in app.bot.a(CLIENTE)[-1]
    boton(app, "nota:C-1:5", usuario=CLIENTE)
    texto = (tmp_path / "decisiones.csv").read_text(encoding="utf-8")
    assert ",nota," in texto and texto.rstrip().endswith(",5")


def test_plazo_vencido_abre_caso_y_avisa_al_cliente(tmp_path, monkeypatch):
    app = aplicacion(tmp_path, monkeypatch)
    app.bot_data["pendientes"]["C-2"] = {"resultado": RESULTADO, "chat_hash": "abc",
                                         "chat_id": CLIENTE, "texto_original": "router caido"}
    asyncio.run(modulo.esperar_confirmacion(app, "C-2", 0))
    assert "🔴 CRÍTICO" in app.bot.a(GRUPO)[0] and "no respondió" in app.bot.a(GRUPO)[0]
    assert "C-2" in app.bot.a(CLIENTE)[0]
    assert "C-2" in app.bot_data["casos"] and "C-2" not in app.bot_data["pendientes"]
    assert "sin_respuesta" in (tmp_path / "decisiones.csv").read_text(encoding="utf-8")


def test_al_reiniciar_recupera_casos_y_deriva_pendientes(tmp_path, monkeypatch):
    app = aplicacion(tmp_path, monkeypatch)
    abrir(app, "C-9")
    app.bot.enviados.clear()
    hoy = f"C-{date.today():%Y%m%d}-"
    pendiente = dict(RESULTADO, confirmar=True)
    logica.guardar_registro(modulo.RUTA_REGISTRO, logica.fila_registro(pendiente, hoy + "0004", "abc"))
    app.bot_data["casos"] = {}
    asyncio.run(modulo.al_iniciar(app))
    assert "C-9" in app.bot_data["casos"]
    (aviso,) = app.bot.a(GRUPO)
    assert "se reinició" in aviso
    assert app.bot_data["casos"][hoy + "0004"]["chat_id"] is None
    assert logica.nuevo_caso_id() == hoy + "0005"
    app.bot.enviados.clear()
    asyncio.run(modulo.al_iniciar(app))
    assert app.bot.enviados == []
