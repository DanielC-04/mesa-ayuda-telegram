# Tickets propios

Este archivo reúne mensajes escritos por el estudiante para la prueba final. Se mantienen aparte: nunca se usan para entrenar, elegir modelos ni fijar umbrales, porque eso haría que la evaluación final dejara de ser independiente.

La meta es cerca de 80 tickets (entre 60 y 100). Usa las áreas exactas `atención general`, `devoluciones`, `facturación y pagos`, `soporte técnico` y `ventas`; y las urgencias `baja`, `media` y `crítica`. Reparte los tickets de forma pareja: unos 16 por área (mínimo 10) y al menos 15 por urgencia. Así, un solo error no cambia demasiado el resultado de un área. Incluye casos críticos en todas las áreas, no solo en soporte técnico. Es distinto de Kaggle, donde hay muy pocos ejemplos de ventas y devoluciones. Incluye mensajes cortos y casuales, con abreviaturas, errores, sin tildes y frases como «no funciona».

Columnas: `id` es un número entero único; `texto` es el mensaje; `area` y `urgencia` son las etiquetas; `notas` explica decisiones o correcciones. Etiqueta cada mensaje antes de ver cualquier predicción y no cambies la etiqueta al conocer el resultado del modelo. Si detectas que una etiqueta está mal, corrígela y explica el motivo en `notas`.

Escribe mensajes propios: no copies tickets de Kaggle ni preguntas frecuentes, ni los parafrasees. Nunca pongas datos personales reales. Si pruebas anonimización, usa solo datos claramente inventados y anótalo en `notas`.

Puedes editar el CSV en VS Code o Excel. En Excel, guarda como **CSV UTF-8 (delimitado por comas)**. Si `texto` contiene comas, encierra ese campo entre comillas; Excel lo hace automáticamente. Valida con:

```powershell
python -m src.validar_datos
```
