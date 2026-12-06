"""Handlers asincrónicos del bot de Telegram."""
import asyncio
import logging
import os
from datetime import datetime
from pathlib import Path

import httpx
from dotenv import load_dotenv
from telegram import InlineKeyboardButton, InlineKeyboardMarkup, Update
from telegram.error import BadRequest, Forbidden, TelegramError
from telegram.ext import Application, CallbackQueryHandler, CommandHandler, MessageHandler, filters

from bot.logica import (AREA_A_VARIABLE, MENSAJE_MUY_LARGO, MENSAJE_SOLO_TEXTO,
                        aviso_grupo, cargar_casos, eliminar_caso, es_muy_largo,
                        fila_registro, guardar_casos, guardar_registro, hash_chat,
                        iniciar_contador, nombre_tema, nuevo_caso_id,
                        pendientes_sin_cerrar, planificar)
from src.preprocesar import anonimizar

RAIZ = Path(__file__).resolve().parent.parent
RUTA_REGISTRO = RAIZ / "data" / "registro" / "decisiones.csv"
RUTA_CASOS = RAIZ / "data" / "registro" / "casos_abiertos.json"
logger = logging.getLogger(__name__)


def cargar_configuracion():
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
    await update.message.reply_text(
        "Hola, soy Nexo Conecta. Puedo responder preguntas frecuentes o crear un ticket "
        "para que te ayude una persona. Usa /cerrar para cerrar tu caso. "
        "No envíes contraseñas ni datos de tarjetas.")


ayuda = inicio


def registrar(resultado, caso, chat_hash, evento="clasificacion", confirmacion="",
              derivado=False, agente_id=None, nota=""):
    guardar_registro(RUTA_REGISTRO, fila_registro(
        resultado, caso, chat_hash, evento, confirmacion, derivado,
        agente_hash=hash_chat(agente_id) if agente_id is not None else "", nota=nota))


async def publicar_caso(aplicacion, caso_id, resultado, chat_id, chat_hash_, texto_original,
                        prefijo, extra=""):
    area = resultado.get("area") or "atención general"
    grupo = aplicacion.bot_data["config"]["grupos"].get(area)
    if grupo is None:
        logger.warning("No hay grupo configurado para el área %s", area)
        return
    aviso = aviso_grupo(resultado, caso_id, prefijo, extra)
    emoji = prefijo.split()[0]
    teclado = InlineKeyboardMarkup([[
        InlineKeyboardButton("🙋 Lo tomo", callback_data=f"tomar:{caso_id}"),
        InlineKeyboardButton("✔️ Cerrar", callback_data=f"cerrar:{caso_id}")]])
    tema = None
    try:
        creado = await aplicacion.bot.create_forum_topic(
            chat_id=grupo, name=nombre_tema(emoji, caso_id, resultado.get("texto_anonimo", "")))
        tema = creado.message_thread_id
        mensaje = await aplicacion.bot.send_message(chat_id=grupo, text=aviso,
                                                    message_thread_id=tema, reply_markup=teclado)
    except TelegramError:
        logger.warning("No se pudo crear el tema del caso %s; se publica en el grupo", caso_id)
        tema = None
        mensaje = await aplicacion.bot.send_message(chat_id=grupo, text=aviso, reply_markup=teclado)
    caso = {"chat_id": chat_id, "chat_hash": chat_hash_, "area": area, "grupo_id": grupo,
            "tema_id": tema, "aviso_id": mensaje.message_id, "texto_original": texto_original,
            "texto_anonimo": resultado.get("texto_anonimo", ""), "agente_id": None,
            "agente_nombre": None, "abierto_en": datetime.now().astimezone().isoformat()}
    casos = aplicacion.bot_data["casos"]
    casos[caso_id] = caso
    guardar_casos(RUTA_CASOS, casos)
    registrar(resultado, caso_id, chat_hash_, "derivacion", derivado=True)


async def derivar_pendiente(aplicacion, caso_id, extra, confirmacion):
    pendiente = aplicacion.bot_data["pendientes"].pop(caso_id, None)
    if pendiente is None:
        return
    resultado = pendiente["resultado"]
    await publicar_caso(aplicacion, caso_id, resultado, pendiente["chat_id"],
                        pendiente["chat_hash"], pendiente["texto_original"], "🔴 CRÍTICO", extra)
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
    casos = context.application.bot_data["casos"]
    abierto = next(((cid, c) for cid, c in casos.items() if c.get("chat_id") == chat_id), None)
    if abierto:
        caso_id, caso = abierto
        if es_muy_largo(update.message.text):
            await update.message.reply_text(MENSAJE_MUY_LARGO)
            return
        anonimo = anonimizar(update.message.text)
        await context.application.bot.send_message(chat_id=caso["grupo_id"],
            message_thread_id=caso.get("tema_id"), text=f"💬 Cliente: {anonimo}")
        if caso.get("agente_id") is not None:
            await context.application.bot.send_message(chat_id=caso["agente_id"],
                text=f"💬 {caso_id} (original): {update.message.text}")
        registrar({"texto_anonimo": anonimo, "area": caso["area"]}, caso_id,
                  caso["chat_hash"], "mensaje_cliente", agente_id=caso.get("agente_id"))
        return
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
    caso_id = nuevo_caso_id()
    plan = planificar(resultado, caso_id)
    teclado = None
    if plan["botones"]:
        teclado = InlineKeyboardMarkup([[
            InlineKeyboardButton("✅ Me sirvió", callback_data=f"sirvio:{caso_id}"),
            InlineKeyboardButton("❌ No me sirvió", callback_data=f"nosirvio:{caso_id}")]])
        context.application.bot_data["pendientes"][caso_id] = {
            "resultado": resultado, "chat_hash": hash_chat(chat_id), "chat_id": chat_id,
            "texto_original": update.message.text}
        tarea = asyncio.create_task(esperar_confirmacion(
            context.application, caso_id, context.application.bot_data["config"]["plazo"]))
        context.application.bot_data["tareas"].add(tarea)
        tarea.add_done_callback(context.application.bot_data["tareas"].discard)
    await update.message.reply_text(plan["mensaje_cliente"], reply_markup=teclado)
    registrar(resultado, caso_id, hash_chat(chat_id), derivado=plan["derivado"])
    if plan["aviso_grupo"]:
        prefijo = plan["aviso_grupo"].split(" | ", 1)[0]
        await publicar_caso(context.application, caso_id, resultado, chat_id, hash_chat(chat_id),
                             update.message.text, prefijo)


async def no_es_texto(update: Update, context):
    await update.message.reply_text(MENSAJE_SOLO_TEXTO)


async def cerrar_caso(aplicacion, caso_id, cerrado_por="agente"):
    casos = aplicacion.bot_data["casos"]
    caso = casos.get(caso_id)
    if caso is None:
        return
    if caso.get("chat_id") is not None:
        teclado = InlineKeyboardMarkup([[InlineKeyboardButton(str(n), callback_data=f"nota:{caso_id}:{n}")
                                         for n in range(1, 6)]])
        await aplicacion.bot.send_message(chat_id=caso["chat_id"],
            text=f"Tu caso {caso_id} fue cerrado. ¿Cómo te atendimos?", reply_markup=teclado)
    if caso.get("tema_id") is not None:
        try:
            await aplicacion.bot.close_forum_topic(chat_id=caso["grupo_id"],
                                                    message_thread_id=caso["tema_id"])
        except TelegramError:
            pass
    await aplicacion.bot.send_message(chat_id=caso["grupo_id"], text="🔒 Caso cerrado",
        message_thread_id=caso.get("tema_id"), reply_to_message_id=caso.get("aviso_id"))
    try:
        await aplicacion.bot.edit_message_reply_markup(chat_id=caso["grupo_id"],
            message_id=caso["aviso_id"], reply_markup=None)
    except TelegramError:
        pass
    registrar({"texto_anonimo": caso["texto_anonimo"], "area": caso["area"]}, caso_id,
              caso["chat_hash"], "cierre", agente_id=caso.get("agente_id"))
    eliminar_caso(RUTA_CASOS, casos, caso_id)


async def comandos_cerrar(update: Update, context):
    chat_id = update.effective_chat.id
    caso = next((cid for cid, c in context.application.bot_data["casos"].items()
                 if c.get("chat_id") == chat_id), None)
    if caso:
        await cerrar_caso(context.application, caso, "cliente")
        await update.message.reply_text("Cerré tu caso.")
    else:
        await update.message.reply_text("No tienes un caso abierto.")


async def grupo_mensaje(update: Update, context):
    mensaje = update.effective_message
    if not mensaje or not mensaje.from_user or mensaje.from_user.is_bot:
        return
    for caso_id, caso in list(context.application.bot_data["casos"].items()):
        if mensaje.chat_id != caso["grupo_id"]:
            continue
        en_tema = caso.get("tema_id") is not None and mensaje.message_thread_id == caso["tema_id"]
        en_fallback = caso.get("tema_id") is None and mensaje.reply_to_message and \
            mensaje.reply_to_message.message_id == caso["aviso_id"]
        if not (en_tema or en_fallback):
            continue
        uid = mensaje.from_user.id
        if not mensaje.text:
            await mensaje.reply_text("Solo puedo reenviar mensajes de texto al cliente.")
        elif caso.get("agente_id") is None:
            await mensaje.reply_text("Primero toca 🙋 Lo tomo para atender este caso.")
        elif caso["agente_id"] != uid:
            await mensaje.reply_text(f"Este caso lo atiende {caso['agente_nombre']}.")
        elif caso.get("chat_id") is None:
            await mensaje.reply_text("No hay contacto con el cliente: el caso se recuperó tras un reinicio.")
        else:
            await context.application.bot.send_message(chat_id=caso["chat_id"],
                text=f"👩‍💼 Ejecutivo de {caso['area']}: {mensaje.text}")
            registrar({"texto_anonimo": anonimizar(mensaje.text), "area": caso["area"]}, caso_id,
                      caso["chat_hash"], "mensaje_agente", agente_id=uid)
        return


async def confirmar(update: Update, context):
    consulta = update.callback_query
    # Telegram acepta una sola respuesta (answer) por toque de botón; cada
    # rama responde una vez, con o sin mensaje emergente.
    partes = consulta.data.split(":")
    accion, caso_id = partes[:2]
    if accion == "nota":
        nota = partes[2]
        await consulta.answer()
        await consulta.edit_message_reply_markup(reply_markup=None)
        await consulta.message.reply_text("¡Gracias por tu opinión!")
        registrar({"texto_anonimo": "", "area": ""}, caso_id, hash_chat(consulta.from_user.id),
                  "nota", nota=nota)
        logger.info("Nota recibida para %s: %s", caso_id, nota)
        return
    if accion in ("tomar", "cerrar"):
        caso = context.application.bot_data["casos"].get(caso_id)
        if not caso:
            await consulta.answer("Este caso ya fue cerrado", show_alert=True)
            return
        uid, nombre = consulta.from_user.id, consulta.from_user.first_name
        if accion == "tomar":
            if caso.get("agente_id") is not None:
                await consulta.answer(f"Este caso ya lo tomó {caso['agente_nombre']}", show_alert=True)
                return
            try:
                await context.bot.send_message(chat_id=uid, text=(f"Caso {caso_id} · {caso['area']}\n\n"
                    f"Mensaje original: {caso['texto_original']}\n\nConfidencial: úsalo solo para atender este caso."))
            except (Forbidden, BadRequest):
                await consulta.answer("Primero envía /start al bot por privado", show_alert=True)
                await consulta.message.reply_text(f"{nombre}, primero abre un chat privado con el bot y envía /start; luego vuelve a tocar 🙋 Lo tomo.")
                return
            caso["agente_id"], caso["agente_nombre"] = uid, nombre
            guardar_casos(RUTA_CASOS, context.application.bot_data["casos"])
            await context.bot.edit_message_text(chat_id=caso["grupo_id"], message_id=caso["aviso_id"],
                text=consulta.message.text + f"\nTomado por {nombre}", reply_markup=consulta.message.reply_markup)
            await context.bot.send_message(chat_id=caso["grupo_id"], text=f"✅ Caso tomado por {nombre}",
                                           message_thread_id=caso.get("tema_id"))
            registrar({"texto_anonimo": caso["texto_anonimo"], "area": caso["area"]}, caso_id,
                      caso["chat_hash"], "tomado", agente_id=uid)
            await consulta.answer()
        else:
            if caso.get("agente_id") is not None and caso["agente_id"] != uid:
                await consulta.answer(f"Este caso lo atiende {caso['agente_nombre']}.", show_alert=True)
                return
            await cerrar_caso(context.application, caso_id)
            await consulta.answer()
        return
    await consulta.answer()
    pendiente = context.application.bot_data["pendientes"].get(caso_id)
    if pendiente is None:
        await consulta.edit_message_reply_markup(reply_markup=None)
        await consulta.message.reply_text("Este caso ya fue cerrado")
        return
    if accion == "sirvio":
        context.application.bot_data["pendientes"].pop(caso_id, None)
        await consulta.edit_message_reply_markup(reply_markup=None)
        await consulta.message.reply_text("¡Gracias por confirmarlo!")
        registrar(pendiente["resultado"], caso_id, pendiente["chat_hash"], "confirmacion", "sirvio")
    elif accion == "nosirvio":
        await consulta.edit_message_reply_markup(reply_markup=None)
        await derivar_pendiente(context.application, caso_id,
            "El cliente indicó que la respuesta no le sirvió", "no_sirvio")


async def al_iniciar(aplicacion):
    iniciar_contador(RUTA_REGISTRO)
    aplicacion.bot_data["casos"] = cargar_casos(RUTA_CASOS)
    existentes = set(aplicacion.bot_data["casos"])
    for fila in pendientes_sin_cerrar(RUTA_REGISTRO):
        if fila["caso_id"] in existentes:
            continue
        resultado = dict(fila)
        for campo in ("prob_area", "prob_critica"):
            resultado[campo] = float(fila.get(campo) or 0)
        await publicar_caso(aplicacion, fila["caso_id"], resultado, None,
            fila.get("chat_hash", ""), "", "🔴 CRÍTICO",
            "El bot se reinició antes de que el cliente confirmara")
        registrar(resultado, fila["caso_id"], fila.get("chat_hash", ""),
                  "confirmacion", "sin_respuesta", True)


def main():
    logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(message)s")
    logging.getLogger("httpx").setLevel(logging.WARNING)
    config = cargar_configuracion()
    aplicacion = Application.builder().token(config["token"]).post_init(al_iniciar).build()
    aplicacion.bot_data["config"] = config
    aplicacion.bot_data["pendientes"] = {}
    aplicacion.bot_data["tareas"] = set()
    aplicacion.bot_data["casos"] = {}
    privado = filters.ChatType.PRIVATE
    aplicacion.add_handler(CommandHandler(["start", "ayuda"], inicio, filters=privado))
    aplicacion.add_handler(CommandHandler("cerrar", comandos_cerrar, filters=privado))
    aplicacion.add_handler(CallbackQueryHandler(confirmar,
        pattern=r"^(sirvio|nosirvio|tomar|cerrar|nota):"))
    aplicacion.add_handler(MessageHandler(filters.ChatType.PRIVATE & filters.TEXT & ~filters.COMMAND,
                                          mensaje_texto))
    aplicacion.add_handler(MessageHandler(filters.ChatType.PRIVATE & ~filters.TEXT & ~filters.COMMAND,
                                          no_es_texto))
    aplicacion.add_handler(MessageHandler(filters.ChatType.GROUPS & ~filters.COMMAND, grupo_mensaje))
    logger.info("Bot iniciado. Detén con Ctrl+C.")
    aplicacion.run_polling()


if __name__ == "__main__":
    main()
