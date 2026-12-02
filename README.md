# Mesa de ayuda en Telegram

Proyecto de PLN que clasifica consultas de clientes por área y urgencia, responde preguntas frecuentes con textos ya escritos y deriva el resto al equipo correspondiente. Usa algoritmos deterministas. El bot no usa modelos generativos.

## Estado

Fase 1 en curso: exploración, limpieza y anonimización de datos. Todavía no hay modelos entrenados, API ni bot.

## Carpetas

- `data/raw/`: datos originales descargados (no se suben a GitHub).
- `data/processed/`: datos limpios (no se suben a GitHub).
- `data/propios/`: tickets propios para la prueba final.
- `data/faq/`: preguntas frecuentes con sus respuestas.
- `notebooks/`: exploración y experimentos.
- `src/`: código de preparación, entrenamiento y evaluación.
- `api/`: futura API con FastAPI.
- `bot/`: futuro bot de Telegram.
- `models/`: modelos entrenados (no se suben a GitHub).
- `tests/`: pruebas automáticas.

## Qué datos se usan en cada etapa

| Etapa | Datos | ¿Tienen etiquetas? |
| --- | --- | --- |
| Entrenamiento y validación cruzada | Tickets de Kaggle en español | Sí |
| Prueba final (nunca para entrenar) | Tickets propios y tickets de Zenodo en español | Sí; se usan solo para comparar |
| Uso real | Mensajes nuevos de Telegram | No; el modelo las predice |

- **Kaggle:** [Multilingual Customer Support Tickets](https://www.kaggle.com/datasets/tobiasbueck/multilingual-customer-support-tickets), de Tobias Bueck. Es un conjunto sintético. Las filas en español están en `dataset-tickets-multi-lang3-4k.csv`.
- **Zenodo:** [Classification of IT Support Tickets](https://zenodo.org/records/7648117), de Leonardo Santiago Benitez Pereira.

## Instalación en Windows (PowerShell)

Se necesita Python 3.11. Desde la carpeta del proyecto, crea el entorno virtual:

```powershell
py -3.11 -m venv venv
```

Si aparece `No suitable Python runtime found`, ejecuta `py -0p` para ver las versiones instaladas. Si Python 3.11 se instaló con uv, usa el nombre que aparece en la lista; por ejemplo: `py -V:Astral/CPython3.11.16 -m venv venv`.

Activa el entorno, instala las dependencias (incluyen el modelo de spaCy) y comprueba la instalación:

```powershell
.\venv\Scripts\Activate.ps1
python -m pip install -r requirements.txt
python src/verificar_entorno.py
```

## Preparar los datos

Con las credenciales de Kaggle configuradas, descarga el archivo y genera el CSV limpio:

```powershell
kaggle datasets download tobiasbueck/multilingual-customer-support-tickets -f dataset-tickets-multi-lang3-4k.csv -p data/raw
python -m src.preprocesar
```

El resultado se guarda en `data/processed/tickets_es.csv`. Para explorar los datos, abre `notebooks/01_exploracion.ipynb` en VS Code y elige el entorno `venv`.

Las equivalencias de áreas y urgencias son provisorias. La anonimización detecta correos, RUT y teléfonos con formatos comunes, pero no nombres ni direcciones escritos libremente.

## Ejecutar las pruebas

```powershell
python -m pytest
```

## Configuración secreta

Más adelante, copia `.env.example` como `.env` y completa tus datos. Nunca subas `.env`, tokens ni credenciales a GitHub. Las credenciales de Kaggle se guardan en la configuración local de Kaggle, fuera de este repositorio.
