"""API HTTP para clasificar consultas del asistente."""

from contextlib import asynccontextmanager
from typing import Literal

from fastapi import FastAPI, Request
from pydantic import BaseModel, Field

from src.decidir import Asistente


class Entrada(BaseModel):
    texto: str = Field(min_length=1, max_length=2000)


class Salida(BaseModel):
    texto_anonimo: str
    area: str | None
    prob_area: float
    urgencia: str | None
    prob_urgencia: float
    prob_critica: float
    accion: Literal["derivar_persona", "responder_faq", "crear_ticket"]
    motivo: str
    faq_id: str | int | None
    respuesta: str | None
    similitud_faq: float
    # True: el bot pregunta si la respuesta sirvió y deriva si no.
    confirmar: bool = False


def crear_app(asistente=None):
    """Crea la API; permite inyectar un asistente falso en pruebas."""
    @asynccontextmanager
    async def lifespan(app):
        if asistente is not None:
            app.state.asistente = asistente
        else:
            app.state.asistente = Asistente()
        yield

    app = FastAPI(lifespan=lifespan)

    @app.get("/salud")
    def salud():
        return {"estado": "ok"}

    @app.post("/clasificar", response_model=Salida)
    def clasificar(entrada: Entrada, request: Request):
        resultado = request.app.state.asistente.clasificar(entrada.texto)
        for campo in ("prob_area", "prob_urgencia", "prob_critica", "similitud_faq"):
            resultado[campo] = round(float(resultado[campo]), 3)
        return resultado

    return app


app = crear_app()
