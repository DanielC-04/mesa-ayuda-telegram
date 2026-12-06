"""Prueba la derivación por plazo vencido sin conectarse a Telegram."""

import asyncio
from types import SimpleNamespace

import bot.bot as modulo


class BotFalso:
    def __init__(self):
        self.enviados = []

    async def send_message(self, chat_id, text):
        self.enviados.append((chat_id, text))


def test_plazo_vencido_deriva_al_grupo_y_avisa_al_cliente(tmp_path, monkeypatch):
    monkeypatch.setattr(modulo, "RUTA_REGISTRO", tmp_path / "decisiones.csv")
    resultado = {"area": "soporte técnico", "texto_anonimo": "router caido <FONO>",
                 "motivo": "urgencia crítica con pregunta frecuente", "accion": "responder_faq"}
    app = SimpleNamespace(bot=BotFalso(), bot_data={
        "config": {"grupos": {"soporte técnico": -100}},
        "pendientes": {"C-1": {"resultado": resultado, "chat_hash": "abc", "chat_id": 5}},
    })
    asyncio.run(modulo.esperar_confirmacion(app, "C-1", 0))
    grupo, cliente = app.bot.enviados
    assert grupo[0] == -100 and "🔴 CRÍTICO" in grupo[1] and "router caido <FONO>" in grupo[1]
    assert cliente[0] == 5 and "C-1" in cliente[1]
    assert "C-1" not in app.bot_data["pendientes"]
    assert "sin_respuesta" in (tmp_path / "decisiones.csv").read_text(encoding="utf-8")


def test_al_reiniciar_deriva_pendientes_y_sigue_numeracion(tmp_path, monkeypatch):
    from datetime import date
    from bot import logica
    ruta = tmp_path / "decisiones.csv"
    monkeypatch.setattr(modulo, "RUTA_REGISTRO", ruta)
    hoy = f"C-{date.today():%Y%m%d}-"
    resultado = {"area": "ventas", "texto_anonimo": "plan <CORREO>", "prob_area": 0.8,
                 "prob_critica": 0.5, "motivo": "urgencia crítica", "confirmar": True}
    logica.guardar_registro(ruta, logica.fila_registro(resultado, hoy + "0004", "abc"))
    app = SimpleNamespace(bot=BotFalso(), bot_data={"config": {"grupos": {"ventas": -200}}})
    asyncio.run(modulo.al_iniciar(app))
    (grupo, texto), = app.bot.enviados
    assert grupo == -200 and "se reinició" in texto and "plan <CORREO>" in texto
    assert logica.pendientes_sin_cerrar(ruta) == []
    assert logica.nuevo_caso_id() == hoy + "0005"
    # Un segundo reinicio ya no vuelve a derivar el mismo caso.
    app.bot.enviados.clear()
    asyncio.run(modulo.al_iniciar(app))
    assert app.bot.enviados == []
