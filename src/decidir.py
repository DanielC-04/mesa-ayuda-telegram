"""Aplica las reglas aprobadas para clasificar y derivar consultas."""

import json
from pathlib import Path

import joblib
import numpy as np
from sklearn.metrics.pairwise import cosine_similarity

from src import preprocesar


RAIZ = Path(__file__).resolve().parent.parent

# Casos graves que siempre van a una persona, aunque calcen con una pregunta
# frecuente: seguridad de la cuenta y dinero. Están en forma lematizada.
EMERGENCIAS = [
    "hackear", "fraude", "estafa", "estafar", "robar", "suplantar", "tomar acceso",
    "perder dato", "filtrar", "emergencia",
]


def es_emergencia(texto_limpio):
    """Busca palabras o frases de emergencia completas en el texto limpio."""
    palabras = texto_limpio.split()
    for clave in EMERGENCIAS:
        partes = clave.split()
        largo = len(partes)
        if any(palabras[i:i + largo] == partes for i in range(len(palabras) - largo + 1)):
            return True
    return False


class Asistente:
    """Carga clasificadores, umbrales e índice local de preguntas frecuentes."""

    def __init__(self, models_dir=None, umbrales_path=None, area_path=None,
                 urgencia_path=None, faq_path=None):
        carpeta = Path(models_dir) if models_dir else RAIZ / "models"
        self.area = joblib.load(area_path or carpeta / "area.joblib")
        self.urgencia = joblib.load(urgencia_path or carpeta / "urgencia.joblib")
        self.faq = joblib.load(faq_path or carpeta / "faq.joblib")
        ruta_umbrales = Path(umbrales_path) if umbrales_path else carpeta / "umbrales.json"
        with ruta_umbrales.open(encoding="utf-8") as archivo:
            self.umbrales = json.load(archivo)

    def clasificar(self, texto):
        """Devuelve etiquetas, probabilidades y la acción recomendada."""
        anonimo = preprocesar.anonimizar(texto)
        limpio = preprocesar.preprocesar(anonimo)
        resultado = {"texto_anonimo": anonimo, "area": None, "prob_area": 0.0,
                     "urgencia": None, "prob_urgencia": 0.0, "prob_critica": 0.0,
                     "accion": "derivar_persona", "motivo": "mensaje sin contenido",
                     "faq_id": None, "respuesta": None, "similitud_faq": 0.0,
                     "confirmar": False}
        if not limpio:
            return resultado
        area_probs = self.area.predict_proba([limpio])[0]
        area_i = int(np.argmax(area_probs))
        urg_probs = self.urgencia.predict_proba([limpio])[0]
        urg_i = int(np.argmax(urg_probs))
        clases_urg = list(self.urgencia.classes_)
        p_critica = float(urg_probs[clases_urg.index("crítica")])
        consulta = self.faq["vectorizador"].transform([limpio])
        sims = cosine_similarity(consulta, self.faq["matriz"])[0]
        faq_i = int(np.argmax(sims)) if len(sims) else -1
        similitud = float(sims[faq_i]) if faq_i >= 0 else 0.0
        filas = self.faq["filas"]
        area = str(self.area.classes_[area_i])
        resultado.update(area=area, prob_area=float(area_probs[area_i]),
                         urgencia=str(clases_urg[urg_i]),
                         prob_urgencia=float(urg_probs[urg_i]), prob_critica=p_critica,
                         similitud_faq=similitud)
        calza_faq = faq_i >= 0 and similitud >= self.umbrales["umbral_faq"]
        if es_emergencia(limpio):
            # Las emergencias de seguridad o dinero van SIEMPRE a una persona,
            # aunque el modelo no las marque como críticas (corrección del
            # 11/12: antes solo se revisaba dentro de la rama crítica, y
            # «me hackearon la cuenta y cambiaron la clave» recibía una
            # respuesta frecuente). El motivo empieza con "urgencia crítica"
            # para que el bot lo avise con la marca de crítico.
            resultado.update(motivo="urgencia crítica: emergencia de seguridad o dinero")
        elif p_critica >= self.umbrales["umbral_critica"]:
            # Opción B (5/12): un crítico que calza con una pregunta frecuente
            # recibe la respuesta, pero con "confirmar": si al cliente no le
            # sirve o no contesta, el bot lo deriva a una persona.
            if calza_faq:
                faq_id, _, _, respuesta = filas[faq_i]
                resultado.update(accion="responder_faq", confirmar=True,
                                 motivo="urgencia crítica con pregunta frecuente: "
                                        "se deriva si no le sirve",
                                 faq_id=faq_id, respuesta=respuesta)
            else:
                resultado.update(motivo="urgencia crítica")
        elif calza_faq:
            faq_id, _, _, respuesta = filas[faq_i]
            resultado.update(accion="responder_faq", motivo="coincide con una pregunta frecuente",
                             faq_id=faq_id, respuesta=respuesta)
        elif resultado["prob_area"] < self.umbrales["umbral_duda_area"]:
            resultado.update(motivo="el modelo duda del área")
        else:
            resultado.update(accion="crear_ticket", motivo="área identificada")
        return resultado
