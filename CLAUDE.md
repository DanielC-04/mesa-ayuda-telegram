# Asistente de mesa de ayuda en Telegram — Proyecto PLN (USACH)

Proyecto individual de Daniel Carrasco para el Electivo 53549 "Machine Learning Especializado: Procesamiento del Lenguaje Natural" (USACH, Prof. Sebastián Osores Espina). El profesor aprobó la **Propuesta B (entorno local con GitHub)** el 1/12/2026 y pidió conversar detalles el viernes 4/12.

## Qué es el proyecto

Un bot de Telegram que recibe consultas de clientes de una empresa de servicios tecnológicos y:

1. Preprocesa el texto (minúsculas, tildes, abreviaturas como "xq", lematización con spaCy `es_core_news_sm`, anonimiza correos/teléfonos/RUT con marcadores `<CORREO>`, `<FONO>`, `<RUT>`). Las stopwords conservan la negación ("no funciona").
2. Vectoriza con TF-IDF (unigramas y bigramas).
3. Predice el **área** (soporte técnico, facturación y pagos, ventas, devoluciones, atención general) y la **urgencia** (baja, media, crítica), cada una con su probabilidad.
4. Decide: si la consulta se parece a una pregunta frecuente (similitud coseno ≥ umbral) responde con la respuesta del banco; si es crítica o el modelo duda, deriva a una persona; si no, crea el ticket en el área predicha.
5. Envía al grupo de Telegram del área un resumen anonimizado y guarda cada decisión en un registro.

## Reglas que no se pueden romper (requisitos del profesor)

- **Solo algoritmos deterministas**: Naive Bayes multinomial, Regresión Logística, SVM lineal (con `random_state=42`) y vecino más cercano por similitud coseno. Línea base: reglas por palabras clave.
- **Nada de modelos generativos (LLM)** para decidir ni para redactar respuestas. El bot solo elige entre respuestas ya escritas.
- Debe haber **PLN** real y **uso de APIs**: consume Telegram Bot API (y Kaggle API para datos) y expone una API propia con FastAPI (`POST /clasificar`).
- El profesor evalúa el **criterio**: por qué se eligió cada cosa, en qué se equivoca el modelo y cuánto cuesta. Explicar cada decisión al estudiante, no solo escribir código.

## Datos

- *Multilingual Customer Support Tickets* (Kaggle, autor Tobias Bueck): columnas subject, body, answer, type, queue, priority, language. Filtrar solo español. Probablemente sintético: declararlo como limitación.
- *Classification of IT Support Tickets* (Zenodo, https://zenodo.org/records/7648117): 2.229 tickets reales, 7 categorías; usar los de español como prueba con datos reales (opcional si falta tiempo).
- Tickets propios: 60–100 mensajes en español de Chile escritos por el autor. **Solo para prueba final, nunca para entrenar.**
- Banco de 30–50 preguntas frecuentes con su respuesta, para la empresa ficticia.

## Evaluación

F1-macro (principal), recall de la clase "crítica", matriz de confusión, curva cobertura–precisión según el umbral, validación cruzada estratificada de 5 particiones, y prueba final con tickets propios y Zenodo. Es esperable que el rendimiento baje con datos propios; analizar esa caída.

## Stack y estructura

Windows, Python 3.11, VS Code con extensiones Python y Jupyter, entorno virtual `venv`, Git + GitHub.

```
data/            datos originales y procesados (no subir datos pesados a GitHub)
notebooks/       experimentos en Jupyter (se ven y se ejecutan en VS Code; también abren en Colab)
src/             preprocesar.py, entrenar.py, evaluar.py
api/main.py      API FastAPI que carga el modelo
bot/bot.py       bot de Telegram (python-telegram-bot)
models/          modelos guardados con joblib
requirements.txt versiones fijas
README.md        pasos de instalación y ejecución
.env             tokens (TELEGRAM_BOT_TOKEN, etc.) — NUNCA subir a GitHub
```

Librerías: pandas, scikit-learn, spaCy, joblib, fastapi, uvicorn, python-telegram-bot, python-dotenv, ipykernel, kaggle.

Flujo de trabajo: probar en un notebook y, cuando funcione, pasar la función a un `.py`. Commits pequeños y frecuentes con mensajes claros en español: el historial de GitHub es evidencia del trabajo y parte del portafolio.

## Plan

| Semana | Trabajo | Hito |
| --- | --- | --- |
| 1 (30/11 – 4/12) | Entorno, repositorio, descargar datos, filtrar español, limpiar, anonimizar, banco de preguntas y tickets propios | Repositorio y corpus listos |
| 2 (7/12 – 11/12) | TF-IDF, línea base de reglas, tres clasificadores, validación cruzada | Avance en el Taller 3 (11/12) |
| 3 (14/12 – 18/12) | Buscador de respuestas, umbral de confianza, API FastAPI, prueba con tickets propios | API funcionando |
| 4 (21/12 – 26/12) | Bot de Telegram conectado a la API, registro de decisiones, informe y defensa | Demo en vivo (PEP 3) |

Si falta tiempo, recortar en este orden: registro en CSV en vez de SQLite → Zenodo opcional → banco de 30 preguntas.

## Cómo trabajar con el estudiante

- Ir paso a paso y explicar en español simple qué hace cada paso y por qué.
- Antes de instalar algo o crear archivos grandes, decir qué se va a hacer.
- Mantener el código simple y comentado en español; el estudiante debe poder defenderlo.

## Acuerdos de trabajo

- **Git:** solo Daniel hace commits y push. Ningún agente ejecuta `git add`, `git commit` ni `git push`. Al terminar cada cambio se le indican los archivos, la razón, los comandos y el mensaje de cada commit atómico. Nunca agregar `Co-Authored-By` ni otra atribución a una IA en commits o PR.
- **Orquestación:** Claude divide las tareas, revisa y prueba; Codex programa tareas acotadas. Ambos pueden usar varios agentes, pero nunca dos editando el mismo archivo.
- **Entorno:** Daniel trabaja en VS Code con el `venv` de esta carpeta.
- **Rumbo:** mantener la propuesta aprobada. Cualquier cambio de fondo se consulta antes con Daniel y con el profesor.

## Datos: hallazgos del 1/12/2026 y temas pendientes

- El español de Kaggle está en `dataset-tickets-multi-lang3-4k.csv`. El archivo principal y el de 20k solo tienen inglés y alemán. Tiene **812 tickets en español** (high 338, medium 315, low 159), sin textos idénticos, pero con 46 pares muy parecidos (coseno TF-IDF de palabras y pares de palabras ≥ 0,8; 91 tickets), todos con la misma área y prioridad: mantenerlos en la misma partición. Kaggle declara que el dataset es sintético.
- **Roles:** Kaggle es para entrenar y hacer validación cruzada; los tickets propios y los de Zenodo son solo para la prueba final; los mensajes de Telegram son uso real, sin etiquetas, y el modelo no aprende solo de ellos.
- **Aprobado por el profesor (4/12/2026):** `high` = «crítica»; el bot revisa la urgencia antes que las preguntas frecuentes (lo crítico va a una persona); el mapeo de 10 colas a 5 áreas se mantiene; se puede **traducir tickets** de otros idiomas y **usar las preguntas frecuentes como datos de entrenamiento**, en ambos casos solo para entrenar (nunca en la parte que se evalúa).
- **Cambio de dominio:** Kaggle es largo, formal y de empresas; los tickets propios son cortos, de chat chileno y del hogar («boleta», «chip» y «celular» aparecen 0 veces en Kaggle). Mitigaciones previstas para la semana 2: trozos de palabra en TF-IDF, preguntas frecuentes y traducciones como datos extra, y versiones cortas de Kaggle. Zenodo queda como anexo opcional (categorías de informática interna, sin urgencia).
- **Notion:** apuntes, reuniones, plan semanal y bitácora de errores del PLN están en la página «Proyecto: Asistente de mesa de ayuda en Telegram».

## Estado al 1/12/2026

- **Fase 0:** lista, en 4 commits ya subidos a GitHub (repositorio privado).
- **Fase 1:** exploración y preprocesamiento en 8 commits subidos. Ya están el validador (`python -m src.validar_datos`), la plantilla y la guía de tickets propios, y un borrador de 40 preguntas frecuentes de «Nexo Conecta», ficticia y con todas en `revisada=no`. Hay 81 pruebas. Falta que Daniel haga los commits, escriba unos 80 tickets y revise las preguntas.
- **Preguntas frecuentes:** el bot solo usa `revisada=si` (`validar_datos.preguntas_faq`). Las filas 24 y 33 tratan de cobertura en áreas distintas; Daniel decide si unirlas. El plazo de 10 días de la fila 36 es ficticio.
- **Limitaciones:** la anonimización no detecta nombres ni direcciones escritos libremente. El texto para los modelos no incluye marcadores ni tokens que sean solo números.
- **Fase 2:** agrupar los tickets parecidos en la misma partición. Además de los 46 pares, revisar un texto que queda repetido después de la limpieza.
- **Con Codex:** darle su propia carpeta temporal para pytest puede fallar por permisos; Claude debe volver a ejecutar todas las pruebas. Parar un agente no cancela su tarea: usar `codex-companion.mjs cancel` desde PowerShell, en la carpeta del proyecto, y comprobar los procesos.
