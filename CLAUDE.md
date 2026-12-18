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

**Cierre acordado con el profesor (11/12): el viernes 18/12 se entrega el informe (máx. 5 páginas, PEP 2) y se hace la presentación final presencial (máx. 15 min, PEP 3) al terminar la clase. La asignatura se cierra antes del 30/12.**

- **Informe:** usar la plantilla `../Hoja-Oficio-2023.docx` (tamaño oficio 21,5 × 33 cm, márgenes 2,5/3 cm, membrete USACH de fondo en el encabezado, dirección en el pie, Calibri 12). Máximo 5 páginas.
- **Pautas del profesor para la presentación (15 min):** 1) para qué negocio es, en qué beneficia y «vender» el producto, no solo lo técnico; 2) cómo se hizo el proyecto y qué tecnologías se usaron, con un diagrama; 3) la parte técnica: cómo se entrenó el modelo y cómo funciona; 4) explicar brevemente la demo y cerrar.

**Plazo adelantado (5/12/2026): el proyecto completo debe estar listo el viernes 18/12.** Se comprimen las semanas 2 a 4:

| Fechas | Trabajo | Hito |
| --- | --- | --- |
| 30/11 – 5/12 | Entorno, corpus, anonimización, particiones, línea base, traducciones | Hecho |
| 6/12 – 9/12 | `src/entrenar.py` y `src/evaluar.py` (3 clasificadores × área y urgencia, validación cruzada), notebook `02_modelos.ipynb`, elegir modelo | Resultados contra las metas |
| 9/12 – 11/12 | `src/decidir.py` (urgencia → preguntas frecuentes → área, umbrales), `api/main.py` | API funcionando para el Taller 3 (11/12) |
| 12/12 – 14/12 | `bot/bot.py` conectado a la API, registro en CSV, prueba final con los 80 tickets propios | Bot funcionando |
| 15/12 – 16/12 | Análisis de errores, costo, informe, README | Informe listo |
| 17/12 | Ensayo de la demo y margen para imprevistos | — |
| 18/12 | Entrega | Proyecto listo |

Recortes ya decididos por el plazo: registro en CSV (no SQLite); Zenodo fuera (solo si sobra tiempo); TF-IDF de trozos de palabra se prueba en una sola corrida, sin búsqueda de hiperparámetros. Daniel puede adelantar en paralelo lo que solo él puede hacer: crear el bot con BotFather (token en `.env`) y los grupos de Telegram por área.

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
- **Metas (fijadas el 5/12, antes de entrenar):** F1-macro de área ≥ 0,6; ninguna área con F1 < 0,4; recall de «crítica» ≥ 0,8; y superar claramente a la línea base de reglas. Las palabras clave de `src/linea_base.py` están aprobadas por Daniel y no se tocan después de ver resultados.
- **Semana 2 hecha (5/12):** `src/particionar.py` (45 grupos de casi repetidos; 5 particiones estratificadas por área+urgencia), `src/linea_base.py` (reglas), `src/traducir.py` (MarianMT de/en/fr; Kaggle trae el mismo ticket en varios idiomas, así que se descartan traducciones con coseno ≥ 0,4 contra el español: quedan 102 nuevas, ventas 32→70 y devoluciones 42→106; columna `usar_para_entrenar`). Sigue: tarea 3 `src/entrenar.py`, tarea 4 `src/evaluar.py`, notebook `02_modelos.ipynb`, Taller 3 el 11/12. Entrega final adelantada al 18/12 (ver Plan).
- **Modelos y umbrales (5/12):** regresión logística para área (español + traducciones + preguntas frecuentes) y urgencia (español + traducciones); el SVM era 0,035 mejor en área, dentro de la variación, pero no da probabilidades. Validación cruzada: área F1-macro 0,67 (atención general F1 0,38, no cumple), urgencia recall crítica con umbral. Umbrales en `models/umbrales.json`, elegidos con criterios fijados antes: crítica 0,33 (recall 0,81, precisión 0,63, deriva 54 % de Kaggle, donde 42 % es crítico), duda de área 0,37 (cobertura 72 %, exactitud 86 %), preguntas frecuentes 0,50 (precisión 91 %). `src/decidir.py` (clase `Asistente`) y `api/main.py` (`GET /salud`, `POST /clasificar`) funcionan; 120 pruebas.
- **Opción B (elegida por Daniel el 5/12, pendiente de confirmar con el profesor en el Taller 3):** si es crítica y calza con una pregunta frecuente, el bot responde con `confirmar=True` y botones «Me sirvió / No me sirvió»; deriva a una persona si no sirve o si no contesta. Las emergencias de seguridad o dinero (`EMERGENCIAS` en `decidir.py`: hackear, fraude, estafar, robar…) van siempre a una persona. En Kaggle solo 4 de 338 críticos calzan con una pregunta frecuente.
- **Bot (6/12):** `@nexo_conecta_ayuda_bot`, 5 supergrupos «Nexo • …» con sus IDs en `.env`. `bot/logica.py` (decisiones puras, probadas) y `bot/bot.py` (handlers; plazo de confirmación con `asyncio`, sin JobQueue). Registro en `data/registro/decisiones.csv` (ignorado por git; guarda hash del chat, nunca el ID). Se corre con la API en una terminal y `python -m bot.bot` en otra. 131 pruebas. Falta: prueba final con los 80 tickets propios, notebook `02_modelos.ipynb`, informe y README.
- **Mensajero con temas + privacidad por mínimo privilegio (decidido por Daniel el 6/12, mencionar al profesor el 11/12):** cada caso derivado abre un tema (hilo) en el grupo del área con botones «🙋 Lo tomo» y «✔️ Cerrar». El grupo solo ve texto anonimizado; quien toma el caso recibe por chat privado el mensaje original. El bot reenvía mensajes entre ejecutivo y cliente sin revelar identidades; al cerrar pide nota 1–5. Los casos abiertos (con el ID del chat del cliente) viven en `data/registro/casos_abiertos.json` y se borran al cerrar. Razón: en una empresa real el ejecutivo sí necesita la identidad, pero solo quien atiende el caso (necesidad de saber; Ley 21.719). Requiere temas activados en los 5 grupos, el bot como administrador y que cada ejecutivo haya enviado /start al bot. Configurado y probado en vivo por Daniel el 6/12 (funciona); 146 pruebas.
- **Prueba final con los 80 tickets propios (corrida una sola vez el 6/12; `python -m src.prueba_final`, resultados en `reports/prueba_final/`). NO volver a ajustar nada con estos tickets.** Área F1-macro 0,75 (reglas 0,67; validación cruzada 0,67), todas las áreas ≥ 0,4 (atención general 0,62). Urgencia F1 0,59 (igual que en validación cruzada); recall crítica con umbral 0,79 (19/24, falta 1 ticket para 0,8; fallan expresiones chilenas sin palabras clave: «al tiro», «si o si», «a entrao», «tira chispas»). Los 20 errores de área tenían prob < 0,37, así que todos fueron a «duda»; los 10 tickets creados solos tenían el área correcta. Derivados a persona 51/80 (37 por crítica, solo 19 lo eran). Preguntas frecuentes: 19 respondidas, todas del área correcta, ~5 poco pertinentes. Por qué el área no bajó: tickets balanceados (16 por área), escritos por el autor conociendo las categorías (sesgo optimista) y preguntas frecuentes en estilo chat; las reglas también suben de 0,39 a 0,67. Tickets propios: 16 palabras en promedio vs 122 en Kaggle.
- **Plan versión 2 (decidido el 6/12, contárselo al profesor en el Taller 3 del 11/12):** la v1 queda congelada como «experiencia». La v2 se entrena además con los 80 tickets propios (cambia lo aprobado: «solo prueba final»). Para medirla hay un examen nuevo en `data/prueba2/` (60 tickets generados el 11/12 con otra IA —Antigravity— simulando 6 clientes, porque no hubo suficientes personas; se declara como limitación; a esa IA no se le muestran los tickets propios ni las preguntas frecuentes). La v1 y la v2 se comparan una sola vez con ese mismo examen. Meta: tener los tickets nuevos cerca del 12/12.
- **Comparación v1 vs v2 (11/12, corrida una sola vez; `python -m src.version2` y `python -m src.comparar_versiones`, resultados en `reports/prueba2/`). NO volver a ajustar nada con `data/prueba2/`.** v1 congelada en `models/v1`, v2 en `models/v2` (umbrales v2: crítica 0,34, duda 0,36, FAQ 0,50). En el examen de 60: F1 área 0,66 → 0,80 (reglas 0,58); F1 urgencia 0,54 → 0,65 (reglas 0,47); recall crítica 0,65 → 0,70 (ninguna llega a 0,8); marcados críticos 21 (13 reales) → 14 (14 reales); derivados a persona 38 → 29; tickets creados solos con área correcta 14/16 → 23/25. La v2 arregla 10 errores de área y rompe 2. En validación cruzada con Kaggle casi no cambia (área 0,667 → 0,673), o sea, lo que aprendió es el estilo chat. Ojo: examen chico (12 por área) y sintético. El 11/12 Daniel aprobó pasar la v2 a `models/` (lo que usan la API y el bot); la v1 sigue guardada en `models/v1` para volver atrás.
- **Corrección de la regla de emergencias (11/12, aprobada por Daniel):** antes `es_emergencia` solo se revisaba dentro de la rama crítica, así que «me hackearon la cuenta y cambiaron la clave» (prob. crítica 0,32) recibía una respuesta frecuente. Ahora en `src/decidir.py` las emergencias se revisan primero y van siempre a una persona, con motivo «urgencia crítica: emergencia de seguridad o dinero» (el bot lo avisa como 🔴 CRÍTICO). 148 pruebas. Se volvió a medir sin ajustar nada: ninguna cifra cambia (las 3 emergencias de los conjuntos de prueba ya iban a una persona). Informe (sección 4.3) y diapositiva 9 actualizados.
- **Entregables (11/12):** informe en `../Informe/` (plantilla USACH, 5 páginas con portada; diagrama del stack hecho con la skill stack-diagram) y presentación de 13 diapositivas con notas del orador en `../Presentacion/`. Preguntas probables en Notion.
- **Enunciado oficial PEP 2 y 3 (llegó el 17/12, `../Presentacion/enunciado_pep2-3.pdf`):** manda sobre lo acordado de palabra. Presentación de **máx. 12 min + 5 min de preguntas**, sin demo; notebook **Colab ejecutable con «Ejecutar todo»** (15 %); declarar el uso de IA generativa en el informe y el notebook. Ajustes hechos el 17/12: informe reorganizado según la rúbrica (antecedentes, licencia CC BY 4.0, KPI, declaración de IA); diapositivas «Datos» y «Conclusiones para el negocio» en vez de proceso y demo; `notebooks/PLN_Nexo_Conecta_Ayuda_Colab.ipynb`, que clona el repositorio (Daniel lo hace público) e instala scikit-learn 1.9.1, porque otra versión cambia las particiones; `.gitignore` ahora permite versionar la copia de Kaggle y `tickets_traducidos.csv`. Guía de defensa en `../Presentacion/Guia_defensa.md`.
- **Notion:** apuntes, reuniones, plan semanal y bitácora de errores del PLN están en la página «Proyecto: Asistente de mesa de ayuda en Telegram».

## Estado al 1/12/2026

- **Fase 0:** lista, en 4 commits ya subidos a GitHub (repositorio privado).
- **Fase 1:** exploración y preprocesamiento en 8 commits subidos. Ya están el validador (`python -m src.validar_datos`), la plantilla y la guía de tickets propios, y un borrador de 40 preguntas frecuentes de «Nexo Conecta», ficticia y con todas en `revisada=no`. Hay 81 pruebas. Falta que Daniel haga los commits, escriba unos 80 tickets y revise las preguntas.
- **Preguntas frecuentes:** el bot solo usa `revisada=si` (`validar_datos.preguntas_faq`). Las filas 24 y 33 tratan de cobertura en áreas distintas; Daniel decide si unirlas. El plazo de 10 días de la fila 36 es ficticio.
- **Limitaciones:** la anonimización no detecta nombres ni direcciones escritos libremente. El texto para los modelos no incluye marcadores ni tokens que sean solo números.
- **Fase 2:** agrupar los tickets parecidos en la misma partición. Además de los 46 pares, revisar un texto que queda repetido después de la limpieza.
- **Con Codex:** darle su propia carpeta temporal para pytest puede fallar por permisos; Claude debe volver a ejecutar todas las pruebas. Parar un agente no cancela su tarea: usar `codex-companion.mjs cancel` desde PowerShell, en la carpeta del proyecto, y comprobar los procesos.
