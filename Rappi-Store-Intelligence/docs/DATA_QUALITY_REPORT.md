# Data Quality Report

Informe generado sobre los CSV originales recibidos. Reproducir con `cd backend && python -m app.etl`.

## Resultados verificados

- Archivos CSV: **201**.
- Métrica: `synthetic_monitoring_visible_stores` (única métrica presente).
- Registros originales: **69.128**; válidos: **69.128**; timestamps únicos: **67.141**.
- Duplicados colapsados: **1.987 (2,874%)**. No hubo timestamps duplicados con valores conflictivos.
- Nulos, valores no numéricos y columnas timestamp inválidas: **0**.
- Valores negativos: **0**; valores iguales a cero: **6** (conservados).
- Período local: **2026-02-01 06:11:20** a **2026-02-11 15:00:00**, zona `America/Bogota`.
- Frecuencia modal: **10 segundos**.
- Malla esperada dentro del rango observado: **89.573**; timestamps faltantes: **22.432**; cobertura: **74,957%**.
- Intervalos con discontinuidad: **17**; mayor separación entre observaciones: **22.280 segundos** (6 h 11 min 10 s entre muestras).
- Media de valores observados: **3.208.766,74**; mediana: **3.542.039**; máximo: **6.198.472**; mínimo: **0**.
- Detector de cambios abruptos: MAD robusto sobre variación porcentual entre muestras, umbral efectivo mínimo del **10%**; 259 señales encontradas. Una señal no demuestra causa ni incidente por sí sola.

## Caso del 10 de febrero

Verificado en el rango local 15:00–17:30: referencia previa de **5.767.000** a las **15:18:40**; mínimo de **1.600.223** a las **16:17:50**; caída absoluta de **4.166.777** (**−72,25%**); tiempo desde referencia hasta mínimo de **59 min 10 s**. La serie vuelve al 90% del valor de referencia a las **16:41:40**, es decir, **23 min 50 s** después del mínimo. Esto describe la métrica agregada y no determina la causa.

## Tratamiento y limitaciones

- Los encabezados contienen GMT-0500; se normalizan a UTC y se presentan en `America/Bogota`.
- Los duplicados coincidentes se consolidan. Si existieran conflictos, el ETL conservaría la mediana y los reportaría; en esta ejecución no hubo conflictos.
- Los timestamps ausentes no se rellenan ni se convierten en cero.
- Los ceros se mantienen.
- La media se calcula sobre observaciones disponibles y no está ponderada por tiempo.
- El dataset es agregado: no hay IDs de tiendas, ciudades, ubicaciones, pedidos, ventas ni causas operativas.
- La cobertura global se calcula sobre la malla de 10 segundos entre el primer y último timestamp, no sobre días completos extrapolados.

Las cifras detalladas por día y los metadatos reproducibles están en `backend/data/processed/data_quality.json`.
