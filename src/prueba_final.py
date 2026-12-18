"""Prueba final con los tickets propios: se corre UNA sola vez, al final.

Los 80 tickets propios nunca se usaron para entrenar, elegir modelo ni fijar
umbrales. Si después de ver estos resultados se cambiara algo del sistema,
esta prueba dejaría de ser honesta; por eso los resultados se guardan con fecha.
"""

import json
import sys
from datetime import datetime
from pathlib import Path

import pandas as pd
from sklearn.metrics import accuracy_score, confusion_matrix, f1_score, recall_score

from src import linea_base, preprocesar
from src.decidir import Asistente

RAIZ = Path(__file__).resolve().parent.parent
RUTA_TICKETS = RAIZ / "data" / "propios" / "tickets_propios.csv"
CARPETA = RAIZ / "reports" / "prueba_final"


def metricas(reales, predichas):
    """Métricas principales de una tarea, con F1 por clase."""
    clases = sorted(set(reales))
    return {
        "f1_macro": round(f1_score(reales, predichas, average="macro", zero_division=0), 3),
        "exactitud": round(accuracy_score(reales, predichas), 3),
        "f1_por_clase": {c: round(v, 3) for c, v in zip(
            clases, f1_score(reales, predichas, labels=clases, average=None, zero_division=0))},
    }


def evaluar(asistente, tickets):
    """Clasifica cada ticket con el sistema completo y con la línea base de reglas."""
    filas = []
    limpios = preprocesar.preprocesar_lote(tickets["texto"].tolist())
    for (_, ticket), limpio in zip(tickets.iterrows(), limpios):
        r = asistente.clasificar(ticket["texto"])
        filas.append({
            "id": ticket["id"], "texto_anonimo": r["texto_anonimo"],
            "area_real": ticket["area"], "area_modelo": r["area"], "prob_area": round(r["prob_area"], 3),
            "area_reglas": linea_base.predecir_area(limpio),
            "urgencia_real": ticket["urgencia"], "urgencia_modelo": r["urgencia"],
            "prob_critica": round(r["prob_critica"], 3),
            "urgencia_reglas": linea_base.predecir_urgencia(limpio),
            "accion": r["accion"], "confirmar": r["confirmar"], "motivo": r["motivo"],
            "faq_id": r["faq_id"], "similitud_faq": round(r["similitud_faq"], 3),
        })
    detalle = pd.DataFrame(filas)
    umbral = asistente.umbrales["umbral_critica"]
    # La decisión real del bot: es "crítica" si p(crítica) supera el umbral.
    critica_bot = ["crítica" if p >= umbral else "no" for p in detalle["prob_critica"]]
    real_critica = ["crítica" if u == "crítica" else "no" for u in detalle["urgencia_real"]]
    resumen = {
        "fecha": datetime.now().isoformat(timespec="seconds"),
        "n_tickets": len(detalle),
        "area_modelo": metricas(detalle["area_real"], detalle["area_modelo"]),
        "area_reglas": metricas(detalle["area_real"], detalle["area_reglas"]),
        "urgencia_modelo": metricas(detalle["urgencia_real"], detalle["urgencia_modelo"]),
        "urgencia_reglas": metricas(detalle["urgencia_real"], detalle["urgencia_reglas"]),
        "recall_critica_con_umbral": round(recall_score(
            real_critica, critica_bot, pos_label="crítica", zero_division=0), 3),
        "recall_critica_reglas": round(recall_score(
            detalle["urgencia_real"], detalle["urgencia_reglas"], labels=["crítica"],
            average="macro", zero_division=0), 3),
        "acciones": detalle["accion"].value_counts().to_dict(),
        "faq_con_confirmacion": int(detalle["confirmar"].sum()),
    }
    return detalle, resumen


def main():
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8")
    tickets = pd.read_csv(RUTA_TICKETS, encoding="utf-8-sig")
    detalle, resumen = evaluar(Asistente(), tickets)
    CARPETA.mkdir(parents=True, exist_ok=True)
    detalle.to_csv(CARPETA / "detalle.csv", index=False, encoding="utf-8")
    (CARPETA / "resumen.json").write_text(json.dumps(resumen, ensure_ascii=False, indent=2), encoding="utf-8")
    for tarea in ("area", "urgencia"):
        clases = sorted(set(detalle[f"{tarea}_real"]))
        matriz = confusion_matrix(detalle[f"{tarea}_real"], detalle[f"{tarea}_modelo"], labels=clases)
        pd.DataFrame(matriz, index=clases, columns=clases).to_csv(
            CARPETA / f"matriz_{tarea}.csv", encoding="utf-8")
    print(json.dumps(resumen, ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main()
