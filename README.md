<p align="center"><img src="docs/logo-nexo-conecta.png" alt="Nexo Conecta" width="420"></p>

# Nexo Conecta Ayuda: asistente de mesa de ayuda en Telegram

Bot de Telegram que lee las consultas de los clientes de una empresa de servicios tecnológicos (ficticia), las clasifica por **área** y **urgencia** con procesamiento de lenguaje natural y decide qué hacer con cada una:

- responde al instante si la consulta se parece a una pregunta frecuente,
- deriva a una persona lo crítico, las emergencias y los casos en que el modelo duda,
- y en el resto crea el ticket en el grupo del área correspondiente.

Solo usa algoritmos deterministas (TF-IDF, regresión logística y similitud coseno). **No usa modelos generativos**: el bot nunca redacta respuestas, solo elige entre respuestas ya escritas y revisadas.

Proyecto final del electivo *Machine Learning Especializado: Procesamiento del Lenguaje Natural* (USACH, 2026).

[![Abrir en Colab](https://colab.research.google.com/assets/colab-badge.svg)](https://colab.research.google.com/github/DanielC-04/mesa-ayuda-telegram/blob/main/notebooks/PLN_Nexo_Conecta_Ayuda_Colab.ipynb) — el notebook reproduce todo el análisis con «Ejecutar todo» (unos 5 minutos).

**Uso de IA generativa:** en el desarrollo se usaron Claude (Anthropic) y Codex (OpenAI) como asistentes de programación y redacción, y Antigravity para generar el examen sintético de 60 tickets. El bot no usa IA generativa.

![Stack del proyecto](docs/diagrama_stack.png)

## Cómo funciona

1. **Anonimiza** el mensaje: correos, teléfonos y RUT se reemplazan por `<CORREO>`, `<FONO>` y `<RUT>`.
2. **Normaliza** el texto: minúsculas, tildes, abreviaturas de chat («xq», «xfa») y lematización con spaCy (`es_core_news_sm`). Conserva la negación («no funciona»).
3. **Vectoriza** con TF-IDF de palabras y pares de palabras.
4. **Predice** el área (soporte técnico, facturación y pagos, ventas, devoluciones, atención general) y la urgencia (baja, media, crítica) con regresión logística, cada una con su probabilidad.
5. **Decide**, en este orden:

| Paso | Condición | Acción |
| --- | --- | --- |
| 1 | Menciona una emergencia de seguridad o dinero (hackeo, fraude, estafa, robo…) | Persona, siempre |
| 2 | Probabilidad de crítica ≥ 0,34 | Persona; si calza con una pregunta frecuente, responde y pregunta «¿Te sirvió?» |
| 3 | Similitud coseno con una pregunta frecuente ≥ 0,50 | Responde con la respuesta del banco |
| 4 | Probabilidad del área < 0,36 | Persona (el modelo duda) |
| 5 | Ninguna de las anteriores | Crea el ticket en el área predicha |

Cada caso derivado abre un **tema** en el grupo de Telegram del área, con los botones «Lo tomo» y «Cerrar». El grupo solo ve el mensaje anonimizado; quien toma el caso recibe el original por privado y conversa con el cliente a través del bot, sin conocer su número. Al cerrar, el cliente califica la atención de 1 a 5. Cada decisión queda en un registro CSV que guarda un hash del chat, nunca su ID.

## Resultados

| Escenario | F1-macro área | F1-macro urgencia | Recall crítica |
| --- | --- | --- | --- |
| Validación cruzada en Kaggle, 5 particiones (versión 1) | 0,67 | 0,58 | 0,81 |
| 80 tickets propios en español de Chile (versión 1) | 0,75 | 0,59 | 0,79 |
| Examen nuevo de 60 tickets: línea base de reglas | 0,58 | 0,47 | 0,40 |
| Examen nuevo de 60 tickets: versión 1 | 0,66 | 0,54 | 0,65 |
| Examen nuevo de 60 tickets: **versión 2** | **0,80** | **0,65** | **0,70** |

- La **versión 2** se entrenó además con los 80 tickets propios y es la que usan la API y el bot. En el examen nuevo derivó 29 de 60 consultas a una persona (la versión 1, 38), y 23 de los 25 tickets que creó sola quedaron en el área correcta.
- En Kaggle la versión 2 casi no cambia (0,667 → 0,673): lo que aprendió fue el estilo de chat.
- Cada prueba final se corrió una sola vez y nunca se ajustó nada con esos datos.
- **Limitaciones:** los datos de Kaggle y el examen nuevo son sintéticos, el examen es chico (12 tickets por área) y los críticos escritos en chileno sin palabras clave («ayuden al tiro») se escapan. La anonimización no detecta nombres ni direcciones escritos libremente.

Los detalles están en `reports/`: `resultados_cv.csv` y `matrices/` (validación cruzada), `prueba_final/` (tickets propios), `prueba2/` (versión 1 contra versión 2) y las curvas de los umbrales.

## Estructura

```
api/main.py          API propia con FastAPI: GET /salud y POST /clasificar
bot/bot.py           bot de Telegram (python-telegram-bot): temas, botones y mensajero
bot/logica.py        decisiones del bot sin Telegram (probadas por separado)
src/preprocesar.py   limpieza, anonimización y lematización
src/particionar.py   particiones estratificadas, con los tickets casi repetidos juntos
src/traducir.py      traducción de tickets de otros idiomas con MarianMT (solo entrenamiento)
src/linea_base.py    línea base de reglas por palabras clave
src/entrenar.py      entrena los modelos de área, urgencia y preguntas frecuentes
src/evaluar.py       validación cruzada de los cuatro enfoques
src/umbrales.py      elige los umbrales con criterios fijados de antemano
src/decidir.py       reglas de decisión (clase Asistente)
src/prueba_final.py  prueba única con los tickets propios
src/version2.py      entrena la versión 2 (con los tickets propios)
src/comparar_versiones.py  compara la versión 1 y la 2 en el examen nuevo
data/faq/            40 preguntas frecuentes con su respuesta
data/propios/        80 tickets propios en español de Chile
data/prueba2/        examen nuevo de 60 tickets sintéticos
notebooks/           exploración de datos
reports/             resultados de las evaluaciones
tests/               148 pruebas automáticas (pytest)
```

`data/raw/`, `data/processed/`, `data/registro/` y `models/` no se suben a GitHub; se generan con los pasos de abajo.

## Instalación (Windows, PowerShell)

Requiere Python 3.11. Desde la carpeta del proyecto:

```powershell
py -3.11 -m venv venv
.\venv\Scripts\Activate.ps1
python -m pip install -r requirements.txt
python src/verificar_entorno.py
```

Si `py -3.11` no encuentra Python, `py -0p` lista las versiones instaladas. `requirements.txt` incluye el modelo de spaCy en español y PyTorch para CPU, que solo se usa para traducir los datos de entrenamiento.

## Reproducir el entrenamiento

Con las credenciales de Kaggle configuradas (fuera del repositorio), ejecuta en orden:

```powershell
kaggle datasets download tobiasbueck/multilingual-customer-support-tickets -f dataset-tickets-multi-lang3-4k.csv -p data/raw
python -m src.preprocesar          # data/processed/tickets_es.csv (812 tickets en español)
python -m src.particionar          # data/processed/particiones.csv
python -m src.traducir             # data/processed/tickets_traducidos.csv (tarda varios minutos)
python -m src.evaluar              # validación cruzada: reports/resultados_cv.csv
python -m src.entrenar --todo      # versión 1 en models/
python -m src.umbrales             # umbrales de la versión 1: models/umbrales.json
python -m src.version2             # versión 2 en models/v2/
```

La API y el bot cargan lo que haya en `models/`. Para usar la versión 2, guarda primero una copia de la versión 1 (la necesita `src.comparar_versiones`) y luego copia la 2:

```powershell
New-Item -ItemType Directory -Force models\v1
Copy-Item models\*.joblib, models\umbrales.json models\v1\
Copy-Item models\v2\* models\ -Force
```

Las pruebas finales (`python -m src.prueba_final` y `python -m src.comparar_versiones`) ya se corrieron una vez y sus resultados están en `reports/`. Los tickets de prueba no se deben usar para ajustar modelos ni umbrales.

## Ejecutar la API y el bot

1. Crea el bot con [@BotFather](https://t.me/BotFather) y cinco supergrupos de Telegram, uno por área, con **temas activados** y el bot como administrador con permiso para administrar temas.
2. Copia `.env.example` como `.env` y completa `TELEGRAM_BOT_TOKEN`, los cinco `CHAT_ID_*` de los grupos, `API_URL` (por defecto `http://127.0.0.1:8000`) y `PLAZO_CONFIRMACION_MIN` (minutos para responder «¿Te sirvió?», por defecto 10). **Nunca subas `.env` a GitHub.**
3. En una terminal, levanta la API:

```powershell
python -m uvicorn api.main:app
```

4. En otra terminal, inicia el bot:

```powershell
python -m bot.bot
```

Cada ejecutivo debe enviarle `/start` al bot por privado una vez, para que el bot pueda escribirle cuando tome un caso.

Para probar la API sin Telegram, abre `http://127.0.0.1:8000/docs` o envía un `POST /clasificar` con `{"texto": "me cobraron dos veces la boleta"}`.

## Pruebas

```powershell
python -m pytest
```

## Decisiones principales

- **Regresión logística** en vez de SVM: rinden casi igual (la diferencia es menor que la variación entre particiones), pero la regresión logística entrega probabilidades, que el bot necesita para saber cuándo duda.
- **F1-macro** como métrica principal, porque los datos están desbalanceados (soporte técnico es el 64 %).
- **Umbrales elegidos con criterios fijados antes de ver resultados:** detectar al menos el 80 % de los críticos, al menos 85 % de exactitud en los tickets que el bot crea solo y al menos 90 % de precisión en las preguntas frecuentes.
- **Sin fuga de datos:** los tickets casi repetidos quedan en la misma partición, y las traducciones y preguntas frecuentes solo se suman al lado de entrenamiento.
- **Privacidad por mínimo privilegio**, en línea con la Ley 21.719: anonimización antes de todo, y solo quien atiende el caso ve los datos del cliente.

## Datos

- [Multilingual Customer Support Tickets](https://www.kaggle.com/datasets/tobiasbueck/multilingual-customer-support-tickets) (Kaggle, Tobias Bueck): conjunto sintético; se usan las filas en español.
- 102 tickets traducidos del inglés, alemán y francés con MarianMT (Helsinki-NLP), solo para entrenar.
- 40 preguntas frecuentes de la empresa ficticia, escritas para el proyecto.
- 80 tickets propios en español de Chile y un examen de 60 tickets sintéticos, para las pruebas finales.

## Autor

Daniel Carrasco · Electivo 53549, Universidad de Santiago de Chile · Prof. Sebastián Osores Espina
