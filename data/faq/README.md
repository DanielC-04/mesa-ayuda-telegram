# Banco de preguntas frecuentes

Este banco contiene borradores de preguntas y respuestas rutinarias para el bot de ayuda de **Nexo Conecta**, una empresa ficticia de internet para el hogar, planes móviles y una tienda tecnológica en línea. No representa a una empresa real.

## Uso

El bot compara la consulta con las preguntas y sus variantes mediante TF-IDF y similitud coseno. Solo puede responder con una respuesta ya escrita de una fila cuyo campo `revisada` sea `si`; las filas con `no` no se usan. No genera respuestas nuevas.

## Columnas

- `id`: identificador de la fila.
- `area`: tema al que pertenece la pregunta.
- `pregunta`: forma principal de la consulta.
- `variantes`: otras formas de preguntar, separadas por ` | `.
- `respuesta`: borrador de respuesta fija que el bot podría seleccionar.
- `revisada`: estado de revisión; todas las filas empiezan en `no`.

## Revisión de cada fila

Lee la pregunta, sus variantes y la respuesta. Comprueba que la respuesta sea correcta para la política que se decida, que no prometa algo que no está confirmado y que no sea demasiado larga. Ajusta la redacción a tu criterio: tú eres responsable de la versión final. Cambia `revisada` a `si` solo después de revisarla y aprobarla; deja `no` mientras falte confirmar algo.

No uses estas FAQ para etiquetar ni redactar los tickets propios de prueba. Esos tickets deben mantenerse separados y servir solo para la prueba final del proyecto.

## Temas incluidos

- Soporte técnico: reinicio del router, wifi lento, clave wifi, datos móviles, acceso y recuperación de cuenta, correo, mantención y conexión.
- Facturación y pagos: boletas, vencimientos, medios de pago, pagos no reflejados, tarjeta, pago automático, cobros duplicados y acuerdos.
- Atención general: horarios, datos de contacto, cobertura, reclamos, atención presencial, solicitudes y contacto con una persona.
- Ventas: planes, cambios, portabilidad, teléfonos con plan y disponibilidad.
- Devoluciones: inicio y plazo de devolución, garantía, estado de reembolso, cambios y productos defectuosos.

## Políticas y derivación

El plazo de 10 días para solicitar una devolución (fila 36) es una política ficticia de ejemplo. Confírmalo antes de aprobar esa respuesta. Las demás condiciones de planes, cobertura, pagos, garantías y cambios también deben coincidir con la política que el proyecto defina.

Las emergencias críticas y los casos de caída total del servicio, seguridad, fraude, pérdida de datos o cuentas posiblemente tomadas deben derivarse a una persona. Este banco no debe responder esos casos automáticamente.
