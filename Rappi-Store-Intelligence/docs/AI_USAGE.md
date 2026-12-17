# AI usage and guardrails

Gemini se usa solo para redactar una explicación de resultados que Python ya calculó. La selección de herramienta se hace mediante un registro cerrado de intenciones (resumen, perfiles, anomalías, calidad e incidente); no se aceptan nombres de funciones arbitrarias ni código del usuario. La API key permanece en el backend.

Si la clave no existe, el proveedor falla o vence el timeout, la API responde con cálculos locales. No se usa RAG porque la fuente es una serie tabular pequeña y estructurada que se consulta directamente con Pandas. No se atribuyen causas operativas ni se inventan tiendas individuales.

La implementación actual usa una selección determinista de herramientas por intención y una llamada Gemini de explicación; no ejecuta un ciclo autónomo de function-calling del LLM. Esto reduce superficie de ataque y garantiza que el modelo no pueda ejecutar herramientas no autorizadas.


## Alcance de la entrega

La API entrega respuestas convencionales HTTP; el canal SSE/streaming solicitado no quedó implementado. La respuesta determinista está disponible cuando no hay clave Gemini o falla la llamada (timeout de 12 s). La interfaz muestra el modo IA o fallback. Para producción se recomienda añadir SSE y circuit breaker persistente, junto con rate limiting por usuario/origen.
