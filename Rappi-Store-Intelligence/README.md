# Rappi Store Intelligence

Dashboard analítico para la métrica agregada `synthetic_monitoring_visible_stores`, con ETL reproducible, calidad de datos, series temporales, señales de anomalía y asistente conversacional con fallback numérico.

> El ZIP recibido contenía 201 CSV y no un repositorio preexistente. Este proyecto se creó desde cero preservando los CSV originales en `backend/data/raw/`.

## Arquitectura
- `backend/app/etl.py`: lectura de 201 CSV, parsing de encabezados GMT-0500, deduplicación trazable, agregaciones y reporte de calidad.
- `backend/app/analytics.py`: cálculos deterministas de Python/Pandas.
- `backend/app/main.py`: API FastAPI, CORS y chatbot con selección de herramientas permitidas.
- `frontend/`: React + TypeScript + Vite + Recharts.
- `backend/data/processed/`: CSV derivados y JSON de calidad generados por ETL.

## Requisitos
Python 3.11+, Node.js 20+ y npm.

## Instalación
```bash
cd backend
python -m venv .venv
# Windows: .venv\\Scripts\\activate
# macOS/Linux: source .venv/bin/activate
pip install -r requirements.txt
python -m app.etl
uvicorn app.main:app --reload --port 8000
```
En otra terminal:
```bash
cd frontend
npm install
cp .env.example .env
npm run dev
```
Frontend: http://localhost:5173 · API: http://localhost:8000 · Health: `/api/health`.

## Variables de entorno
Backend `.env` (no versionar): `GEMINI_API_KEY`, `GEMINI_MODEL` (por defecto `gemini-2.5-flash`), `CORS_ORIGINS`. Frontend `.env`: `VITE_API_URL`. La clave Gemini nunca se coloca en variables `VITE_`.

## Perfil verificado de esta entrega
- 201 archivos, 69.128 registros originales y 67.141 timestamps únicos.
- 1.987 duplicados sin conflictos; seis valores cero conservados.
- Cobertura temporal 74,957% sobre la malla de 10 s del rango observado.
- Incidente del 10/02: 5.767.000 a 15:18:40 hasta 1.600.223 a 16:17:50 (−72,25%); recuperación al 90% a 16:41:40.

## Datos y reglas
- Zona horaria: `America/Bogota`, derivada del `GMT-0500` presente en los encabezados originales.
- La frecuencia modal observada es 10 segundos.
- Duplicados con valores coincidentes se colapsan; conflictos se resumen por mediana y se reportan.
- Los timestamps ausentes permanecen ausentes. No se interpolan ni se convierten a cero.
- La media es sobre observaciones, no ponderada por tiempo.
- Las señales estadísticas no prueban incidentes ni causas.

## Pruebas
```bash
cd backend
pytest -q
```

## Estado de alcance y pendientes
La entrega incluye API HTTP convencional y fallback determinista; SSE/streaming y rate limiting por usuario no están implementados. No se ha desplegado en una cuenta externa ni se ha creado un repositorio público desde este entorno. Se incluyen Dockerfile y `render.yaml` como base de despliegue reproducible.

## Despliegue
Frontend compatible con Vercel y backend con Render mediante `backend/Dockerfile`. Configurar `VITE_API_URL` en frontend; `CORS_ORIGINS`, `GEMINI_API_KEY` y `GEMINI_MODEL` en backend. El despliegue público requiere credenciales y cuentas externas; no se afirma que exista una URL desplegada desde este entorno.
