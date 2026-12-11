# Tickets de prueba 2

Conjunto de prueba sintético de 60 tickets en español, independiente de los datos de entrenamiento. Sirve para comparar de forma justa la **versión 1** del modelo con la **versión 2** (entrenada también con los tickets propios, que ya se usaron en la prueba final del 6/12).

## Reglas

- **Nunca** se usan para entrenar, elegir modelos ni fijar umbrales. Se miran una sola vez, al final, con las dos versiones a la vez.
- Nadie mira las predicciones del modelo sobre estos tickets antes de la comparación final.
- Sin datos personales reales: los correos, teléfonos y RUT son inventados.

## Columnas

- `id`: número entero único.
- `texto`: el mensaje del cliente.
- `area`: `soporte técnico`, `facturación y pagos`, `ventas`, `devoluciones` o `atención general`.
- `urgencia`: `baja`, `media` o `crítica`.
- `autor`: estilo de cliente (A–F). Sirve para ver si el modelo falla más con algún estilo.
- `notas`: observaciones sobre la etiqueta.

Si una etiqueta es claramente un error, se corrige **antes** de correr cualquier modelo y se explica en `notas`.

Guardar como **CSV UTF-8**. En Excel: *Guardar como → CSV UTF-8 (delimitado por comas)*.
