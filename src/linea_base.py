"""Clasificador de referencia basado en reglas de palabras clave."""

from sklearn.base import BaseEstimator, ClassifierMixin


# El orden también resuelve empates: soporte, facturación, devoluciones,
# ventas y atención general, en ese orden.
ORDEN_AREAS = (
    "soporte técnico",
    "facturación y pagos",
    "devoluciones",
    "ventas",
    "atención general",
)

PALABRAS_AREA: dict[str, list[str]] = {
    "soporte técnico": [
        "internet", "wifi", "router", "senal", "conexion", "lento",
        "caer", "error", "contrasena", "corte", "reiniciar", "instalar",
        "cobertura", "senal wifi",
    ],
    "facturación y pagos": [
        "boleta", "factura", "cobrar", "pago", "pagar", "deuda", "cargo",
        "tarjeta", "contar", "vencimiento", "monto", "transferencia",
        "cobro", "duplicado",
    ],
    "ventas": [
        "contratar", "plan", "precio", "comprar", "oferta", "cotizar",
        "portabilidad", "promocion", "descuento", "disponible", "equipo",
        "suscribir", "adquirir", "nuevo plan",
    ],
    "devoluciones": [
        "devolver", "devolucion", "reembolso", "garantia", "cambio",
        "producto", "reemplazo", "reparacion", "fallado", "danado",
        "pedido", "despachar", "devolver producto", "nota credito",
    ],
    "atención general": [
        "horario", "reclamar", "sucursal", "contacto", "informacion",
        "ayuda", "consulta", "ejecutivo", "atencion", "direccion",
        "solicitud", "persona", "numero telefono",
    ],
}

PALABRAS_CRITICA: list[str] = [
    "urgente", "caer", "caido", "hackear", "fraude", "robar",
    "emergencia", "bloquear", "sin servicio", "estafa", "tomar acceso",
    "perder dato", "filtrar", "seguridad", "total", "ahora mismo",
]

PALABRAS_BAJA: list[str] = [
    "consulta", "informacion", "duda", "saber", "cotizar", "horario",
    "curiosidad", "orientacion", "detalle", "disponible", "precio",
    "preguntar",
]


def _coincidencias(texto: str, palabra_clave: str) -> int:
    """Cuenta coincidencias exactas de palabras o frases contiguas."""
    palabras = texto.split()
    clave = palabra_clave.split()
    largo = len(clave)
    return sum(palabras[i:i + largo] == clave for i in range(len(palabras) - largo + 1))


def predecir_area(texto_limpio: str) -> str:
    """Elige el área con más coincidencias; los empates siguen ORDEN_AREAS."""
    puntajes = {
        area: sum(_coincidencias(texto_limpio, clave) for clave in PALABRAS_AREA[area])
        for area in ORDEN_AREAS
    }
    ganador = max(ORDEN_AREAS, key=lambda area: puntajes[area])
    # Soporte técnico es la clase más frecuente y sirve como valor por defecto.
    return ganador if puntajes[ganador] else "soporte técnico"


def predecir_urgencia(texto_limpio: str) -> str:
    """Da prioridad a señales críticas porque dejar pasar una emergencia cuesta más."""
    if any(_coincidencias(texto_limpio, clave) for clave in PALABRAS_CRITICA):
        return "crítica"
    if any(_coincidencias(texto_limpio, clave) for clave in PALABRAS_BAJA):
        return "baja"
    return "media"


def predecir(textos_limpios) -> tuple[list[str], list[str]]:
    """Predice área y urgencia para cada texto ya preprocesado."""
    textos = list(textos_limpios)
    return (
        [predecir_area(texto) for texto in textos],
        [predecir_urgencia(texto) for texto in textos],
    )


class ReglasPalabrasClave(BaseEstimator, ClassifierMixin):
    """Adaptador sklearn; fit no aprende reglas y solo registra las clases."""

    def __init__(self, tarea="area"):
        self.tarea = tarea

    def fit(self, X, y):
        """Guarda las clases observadas, sin ajustar las reglas a los datos."""
        if self.tarea not in {"area", "urgencia"}:
            raise ValueError("tarea debe ser 'area' o 'urgencia'")
        self.classes_ = sorted(set(y))
        return self

    def predict(self, X):
        """Aplica las reglas a textos limpios."""
        if not hasattr(self, "classes_"):
            raise AttributeError("El clasificador debe ejecutar fit antes de predict")
        funcion = predecir_area if self.tarea == "area" else predecir_urgencia
        return [funcion(texto) for texto in X]
