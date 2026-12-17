# Guion de demostración (4–6 minutos)
1. Presentar el objetivo: disponibilidad histórica agregada, no estados por tienda.
2. Explicar el dataset: 201 CSV, una métrica, timestamps como columnas.
3. Mostrar calidad: deduplicación, cobertura, huecos y ceros conservados.
4. Recorrer serie temporal, comparativa diaria y perfil horario.
5. Abrir el caso del 10 de febrero: caída observada y recuperación según umbral explícito.
6. Preguntar al asistente por promedio, anomalías y calidad.
7. Mostrar el fallback desactivando `GEMINI_API_KEY`.
8. Explicar el aislamiento: Python calcula; Gemini explica; API key solo backend.
9. Cerrar con limitaciones: sin granularidad por tienda ni atribución causal.
