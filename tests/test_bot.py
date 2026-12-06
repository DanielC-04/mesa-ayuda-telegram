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
