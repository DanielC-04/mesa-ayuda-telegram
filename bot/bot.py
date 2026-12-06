"""Handlers asincrónicos del bot de Telegram."""
import asyncio
import logging
import os
from pathlib import Path

import httpx
from dotenv import load_dotenv
from telegram import InlineKeyboardButton, InlineKeyboardMarkup, Update
from telegram.ext import Application, CallbackQueryHandler, CommandHandler, MessageHandler, filters

from bot.logica import (AREA_A_VARIABLE, MENSAJE_MUY_LARGO, MENSAJE_SOLO_TEXTO, aviso_grupo,
                        es_muy_largo, fila_registro, guardar_registro, hash_chat,
                        iniciar_contador, nuevo_caso_id, pendientes_sin_cerrar, planificar)

RAIZ = Path(__file__).resolve().parent.parent
RUTA_REGISTRO = RAIZ / "data" / "registro" / "decisiones.csv"
logger = logging.getLogger(__name__)


def cargar_configuracion():
    """Carga la configuración sin mostrar los valores sensibles."""
    load_dotenv(RAIZ / ".env")
    token = os.getenv("TELEGRAM_BOT_TOKEN", "").strip()
    if not token:
        raise RuntimeError("Falta TELEGRAM_BOT_TOKEN en el archivo .env")
    grupos = {}
    for area, variable in AREA_A_VARIABLE.items():
        valor = os.getenv(variable, "").strip()
        if not valor:
            raise RuntimeError(f"Falta {variable} en el archivo .env")
        try:
            grupos[area] = int(valor)
        except ValueError as error:
            raise RuntimeError(f"{variable} debe ser un ID numérico") from error
    return {"token": token, "api_url": os.getenv("API_URL", "http://127.0.0.1:8000").rstrip("/"),
            "grupos": grupos, "plazo": int(os.getenv("PLAZO_CONFIRMACION_MIN", "10"))}


async def inicio(update: Update, context):
    texto = ("Hola, soy Nexo Conecta. Puedo responder preguntas frecuentes o crear un ticket "
             "para que te ayude una persona. No envíes contraseñas ni datos de tarjetas.")
    await update.message.reply_text(texto)


ayuda = inicio


async def enviar_aviso(aplicacion, area, texto):
    """Envía el resumen anonimizado al grupo del área."""
    chat_id = aplicacion.bot_data["config"]["grupos"].get(area)
    if chat_id is not None:
        await aplicacion.bot.send_message(chat_id=chat_id, text=texto)


def registrar(resultado, caso, chat_hash, evento="clasificacion", confirmacion="", derivado=False):
    guardar_registro(RUTA_REGISTRO, fila_registro(
        resultado, caso, chat_hash, evento, confirmacion, derivado))


async def derivar_pendiente(aplicacion, caso_id, extra, confirmacion):
    """Deriva a una persona un caso crítico que esperaba confirmación.

    Recibe la aplicación (no el context) porque también la llama la tarea
    que espera el plazo, que no tiene context.
    """
    pendientes = aplicacion.bot_data["pendientes"]
    pendiente = pendientes.pop(caso_id, None)
    if pendiente is None:
        return
    resultado = pendiente["resultado"]
    # Solo los casos críticos piden confirmación, así que siempre son críticos.
    aviso = aviso_grupo(resultado, caso_id, "🔴 CRÍTICO", extra)
    await enviar_aviso(aplicacion, resultado.get("area"), aviso)
    await aplicacion.bot.send_message(chat_id=pendiente["chat_id"],
        text=f"Tu caso {caso_id} fue derivado a una persona del área.")
    registrar(resultado, caso_id, pendiente["chat_hash"], "confirmacion", confirmacion, True)


async def esperar_confirmacion(application, caso_id, minutos):
    await asyncio.sleep(minutos * 60)
    await derivar_pendiente(application, caso_id,
        f"El cliente no respondió en {minutos} minutos", "sin_respuesta")


async def mensaje_texto(update: Update, context):
    if update.effective_chat.type != "private":
        return
    chat_id = update.effective_chat.id
    chat_hash = hash_chat(chat_id)
    if es_muy_largo(update.message.text):
        await update.message.reply_text(MENSAJE_MUY_LARGO)
        return
    try:
        async with httpx.AsyncClient(timeout=10.0) as cliente:
            respuesta = await cliente.post(context.application.bot_data["config"]["api_url"] + "/clasificar",
                                          json={"texto": update.message.text})
            respuesta.raise_for_status()
            resultado = respuesta.json()
    except (httpx.HTTPError, ValueError):
        logger.error("No se pudo consultar la API de clasificación")
        await update.message.reply_text("Lo siento, no pude procesar tu consulta ahora. Inténtalo más tarde.")
        return
    caso = nuevo_caso_id()
    plan = planificar(resultado, caso)
    teclado = None
    if plan["botones"]:
        teclado = InlineKeyboardMarkup([[
            InlineKeyboardButton("✅ Me sirvió", callback_data=f"sirvio:{caso}"),
            InlineKeyboardButton("❌ No me sirvió", callback_data=f"nosirvio:{caso}"),
        ]])
        context.application.bot_data["pendientes"][caso] = {
            "resultado": resultado, "chat_hash": chat_hash, "chat_id": chat_id}
        tarea = asyncio.create_task(esperar_confirmacion(
            context.application, caso, context.application.bot_data["config"]["plazo"]))
        context.application.bot_data["tareas"].add(tarea)
        tarea.add_done_callback(context.application.bot_data["tareas"].discard)
    await update.message.reply_text(plan["mensaje_cliente"], reply_markup=teclado)
    registrar(resultado, caso, chat_hash, derivado=plan["derivado"])
    if plan["aviso_grupo"]:
        await enviar_aviso(context.application, plan["area_grupo"], plan["aviso_grupo"])


async def no_es_texto(update: Update, context):
    """Responde a fotos, stickers, audios o archivos en vez de ignorarlos."""
    await update.message.reply_text(MENSAJE_SOLO_TEXTO)


async def al_iniciar(aplicacion):
    """Retoma el estado después de un reinicio usando el registro CSV."""
    iniciar_contador(RUTA_REGISTRO)
    # Los casos que esperaban los botones se perdieron al reiniciar: se derivan
    # ahora al grupo. Al cliente no se le puede avisar porque el registro solo
    # guarda el hash de su chat, no el ID (privacidad).
    for fila in pendientes_sin_cerrar(RUTA_REGISTRO):
        resultado = dict(fila)
        for campo in ("prob_area", "prob_critica"):
            resultado[campo] = float(fila.get(campo) or 0)
        aviso = aviso_grupo(resultado, fila["caso_id"], "🔴 CRÍTICO",
                            "El bot se reinició antes de que el cliente confirmara")
        await enviar_aviso(aplicacion, fila.get("area"), aviso)
        registrar(resultado, fila["caso_id"], fila.get("chat_hash", ""),
                  "confirmacion", "sin_respuesta", True)
        logger.info("Caso pendiente %s derivado tras el reinicio", fila["caso_id"])


async def confirmar(update: Update, context):
    consulta = update.callback_query
    await consulta.answer()
    accion, caso_id = consulta.data.split(":", 1)
    pendiente = context.application.bot_data["pendientes"].get(caso_id)
    if pendiente is None:
        await consulta.edit_message_reply_markup(reply_markup=None)
        await consulta.message.reply_text("Este caso ya fue cerrado")
        return
    if accion == "sirvio":
        context.application.bot_data["pendientes"].pop(caso_id, None)
        await consulta.edit_message_reply_markup(reply_markup=None)
        await consulta.message.reply_text("¡Gracias por confirmarlo!")
        registrar(pendiente["resultado"], caso_id, pendiente["chat_hash"],
                  "confirmacion", "sirvio", False)
    elif accion == "nosirvio":
        # derivar_pendiente ya le avisa al cliente su número de caso.
        await consulta.edit_message_reply_markup(reply_markup=None)
        await derivar_pendiente(context.application, caso_id,
            "El cliente indicó que la respuesta no le sirvió", "no_sirvio")


def main():
    """Arranca el bot y queda escuchando mensajes."""
    logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(message)s")
    # httpx escribe cada URL de Telegram, y la URL contiene el token: se silencia.
    logging.getLogger("httpx").setLevel(logging.WARNING)
    config = cargar_configuracion()
    aplicacion = Application.builder().token(config["token"]).post_init(al_iniciar).build()
    aplicacion.bot_data["config"] = config
    aplicacion.bot_data["pendientes"] = {}
    aplicacion.bot_data["tareas"] = set()
    aplicacion.add_handler(CommandHandler("start", inicio))
    aplicacion.add_handler(CommandHandler("ayuda", ayuda))
    aplicacion.add_handler(CallbackQueryHandler(confirmar, pattern=r"^(sirvio|nosirvio):"))
    aplicacion.add_handler(MessageHandler(filters.ChatType.PRIVATE & filters.TEXT & ~filters.COMMAND,
                                          mensaje_texto))
    aplicacion.add_handler(MessageHandler(filters.ChatType.PRIVATE & ~filters.TEXT & ~filters.COMMAND,
                                          no_es_texto))
    logger.info("Bot iniciado. Detén con Ctrl+C.")
    aplicacion.run_polling()


if __name__ == "__main__":
    main()
