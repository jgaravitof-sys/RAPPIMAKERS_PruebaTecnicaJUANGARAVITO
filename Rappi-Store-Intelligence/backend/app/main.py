
from fastapi import FastAPI, HTTPException
from fastapi.middleware.cors import CORSMiddleware
from pydantic import BaseModel, Field
from typing import Optional
import os
import httpx
import logging

from .analytics import Analytics


# ============================================================
# CONFIGURACIÓN DE LOGS
# ============================================================

logging.basicConfig(level=logging.INFO)
logger = logging.getLogger("rappi-chat")


# ============================================================
# CONFIGURACIÓN DE LA APLICACIÓN
# ============================================================

app = FastAPI(
    title="Rappi Store Intelligence API",
    version="1.0.0"
)

# Dominios autorizados para consumir el backend.
default_origins = [
    "http://localhost:5173",
    "http://127.0.0.1:5173",
    "https://rappimakers-prueba-tecnica-juangara.vercel.app",
]

env_origins = os.getenv("CORS_ORIGINS", "")

origins = list(dict.fromkeys(
    default_origins + [
        origin.strip().rstrip("/")
        for origin in env_origins.split(",")
        if origin.strip()
    ]
))

app.add_middleware(
    CORSMiddleware,
    allow_origins=origins,
    allow_credentials=False,
    allow_methods=["GET", "POST", "OPTIONS"],
    allow_headers=["Content-Type", "Authorization"],
)

# Motor analítico
engine = Analytics()


# ============================================================
# ENDPOINTS DE SALUD Y ANALÍTICA
# ============================================================

@app.get("/api/health")
def health():
    return {
        "status": "ok",
        "metric": engine.quality["metric"],
        "records": engine.quality["records_unique"],
        "ai_configured": bool(os.getenv("GEMINI_API_KEY"))
    }


@app.get("/api/quality")
def quality():
    return engine.quality


@app.get("/api/summary")
def summary(
    start: Optional[str] = None,
    end: Optional[str] = None
):
    return engine.summary(start, end)


@app.get("/api/series")
def series(
    start: Optional[str] = None,
    end: Optional[str] = None,
    resolution: str = "5min"
):
    try:
        return engine.series(start, end, resolution)
    except ValueError as e:
        raise HTTPException(status_code=400, detail=str(e))


@app.get("/api/daily")
def daily(
    start: Optional[str] = None,
    end: Optional[str] = None
):
    return engine.daily(start, end)


@app.get("/api/hourly")
def hourly(
    start: Optional[str] = None,
    end: Optional[str] = None
):
    return engine.hourly(start, end)


@app.get("/api/anomalies")
def anomalies(limit: int = 30):
    if not 1 <= limit <= 100:
        raise HTTPException(
            status_code=400,
            detail="limit debe estar entre 1 y 100"
        )

    return engine.anomalies(limit)


@app.get("/api/incident")
def incident():
    return engine.incident()


# ============================================================
# MODELO DEL CHATBOT
# ============================================================

class ChatRequest(BaseModel):
    message: str = Field(min_length=1, max_length=1000)
    start: Optional[str] = None
    end: Optional[str] = None


# ============================================================
# REGISTRO CERRADO DE HERRAMIENTAS
# ============================================================

def deterministic_tool(message, start, end):
    q = message.lower()

    if any(k in q for k in [
        "tienda individual",
        "tienda específica",
        "por tienda",
        "localidad",
        "ciudad",
        "causa",
        "por qué se desconect"
    ]):
        return "scope", {
            "answer": (
                "El dataset solo contiene la métrica agregada "
                "synthetic_monitoring_visible_stores. No incluye "
                "identificadores de tiendas, ciudades, localidades "
                "ni causas operativas; no es posible responder "
                "ese nivel de detalle."
            )
        }

    if any(k in q for k in [
        "10 de febrero",
        "10 febrero",
        "incidente",
        "evento principal",
        "caída del 10"
    ]):
        return "get_incident_details", engine.incident()

    if any(k in q for k in [
        "calidad",
        "cobertura",
        "faltan",
        "duplicad",
        "huecos",
        "nulos"
    ]):
        return "get_data_quality_report", engine.quality

    if any(k in q for k in [
        "anomal",
        "caída",
        "caidas",
        "caídas"
    ]):
        return "get_top_anomalies", {
            "items": engine.anomalies(10)
        }

    if any(k in q for k in [
        "por hora",
        "horario",
        "hora del día",
        "perfil horario",
        "pico"
    ]):
        return "get_hourly_profile", {
            "items": engine.hourly(start, end)
        }

    if any(k in q for k in [
        "día",
        "diario",
        "comparar días",
        "mayor promedio",
        "menor promedio"
    ]):
        return "compare_periods", {
            "items": engine.daily(start, end)
        }

    if any(k in q for k in [
        "máximo",
        "maximo",
        "mínimo",
        "minimo"
    ]):
        s = engine.summary(start, end)

        return "get_peak_and_minimum", {
            "max": s.get("max"),
            "max_timestamp": s.get("max_timestamp"),
            "min": s.get("min"),
            "min_timestamp": s.get("min_timestamp")
        }

    return "get_availability_summary", engine.summary(start, end)


# ============================================================
# CHATBOT + GEMINI
# ============================================================

@app.post("/api/chat")
async def chat(req: ChatRequest):

    msg = req.message.strip()

    if not msg:
        raise HTTPException(
            status_code=400,
            detail="El mensaje no puede estar vacío."
        )

    if len(msg) > 1000:
        raise HTTPException(
            status_code=413,
            detail="Mensaje demasiado largo"
        )

    # Ejecutar primero la herramienta analítica de Python.
    tool, data = deterministic_tool(
        msg,
        req.start,
        req.end
    )

    # Las preguntas fuera del alcance del dataset
    # no necesitan consultar Gemini.
    if tool == "scope":
        return {
            "mode": "fallback",
            "tool": tool,
            "data": data,
            "answer": data["answer"]
        }

    # Configuración de Gemini.
    api_key = os.getenv("GEMINI_API_KEY")
    model = os.getenv("GEMINI_MODEL", "gemini-2.5-flash")

    # Si no hay API key, utilizar Python.
    if not api_key:
        logger.warning(
            "GEMINI_API_KEY no está configurada en el entorno."
        )

        return {
            "mode": "fallback",
            "tool": tool,
            "data": data,
            "answer": fallback_answer(tool, data),
            "warning": "No se encontró GEMINI_API_KEY en el backend."
        }

    # Instrucciones del asistente.
    system = (
        "Eres Rappi Data Assistant, un analista experto "
        "en inteligencia de datos y monitoreo de disponibilidad. "
        "Responde en español, de forma profesional, clara y precisa. "
        "Explica exclusivamente los resultados JSON suministrados "
        "por Python. No inventes cifras, no inventes causas "
        "operativas y no recalcules los indicadores. "
        "Si faltan datos, dilo explícitamente. "
        "El dataset contiene una serie temporal agregada y "
        "no contiene identificadores de tiendas individuales. "
        "Distingue entre correlación y causalidad. "
        "Ofrece conclusiones útiles basadas únicamente "
        "en los resultados proporcionados."
    )

    payload = {
        "system_instruction": {
            "parts": [
                {"text": system}
            ]
        },
        "contents": [
            {
                "role": "user",
                "parts": [
                    {
                        "text": (
                            f"Pregunta del usuario: {msg}\n\n"
                            f"Herramienta ejecutada por Python: {tool}\n\n"
                            f"Datos analíticos obtenidos:\n"
                            f"{str(data)[:18000]}"
                        )
                    }
                ]
            }
        ],
        "generationConfig": {
            "temperature": 0.2,
            "maxOutputTokens": 700
        }
    }

    # Consultar Gemini.
    try:

        logger.info(
            "Consultando Gemini. Modelo: %s | Herramienta: %s",
            model,
            tool
        )

        async with httpx.AsyncClient(timeout=30) as client:

            response = await client.post(
                f"https://generativelanguage.googleapis.com/"
                f"v1beta/models/{model}:generateContent",
                headers={
                    "x-goog-api-key": api_key
                },
                json=payload
            )

            response.raise_for_status()
            body = response.json()

        # Validar candidatos.
        candidates = body.get("candidates", [])

        if not candidates:
            logger.error(
                "Gemini no devolvió candidatos. Respuesta: %s",
                str(body)[:3000]
            )

            raise ValueError(
                "Gemini no devolvió una respuesta válida."
            )

        # Extraer texto generado.
        parts = (
            candidates[0]
            .get("content", {})
            .get("parts", [])
        )

        answer = "\n".join(
            part["text"]
            for part in parts
            if "text" in part
        ).strip()

        if not answer:
            logger.error(
                "Gemini devolvió una respuesta sin texto: %s",
                str(body)[:3000]
            )

            raise ValueError(
                "Gemini devolvió una respuesta vacía."
            )

        logger.info(
            "Gemini respondió correctamente. Modelo: %s",
            model
        )

        return {
            "mode": "ai",
            "tool": tool,
            "data": data,
            "answer": answer
        }

    except httpx.HTTPStatusError as e:

        status = e.response.status_code
        detail = e.response.text[:2000]

        logger.error(
            "Error HTTP de Gemini. Código: %s. Detalle: %s",
            status,
            detail
        )

        return {
            "mode": "fallback",
            "tool": tool,
            "data": data,
            "answer": fallback_answer(tool, data),
            "warning": (
                f"Gemini devolvió un error HTTP {status}. "
                "Consulta los logs del backend."
            )
        }

    except httpx.TimeoutException:

        logger.exception(
            "Tiempo de espera agotado al consultar Gemini."
        )

        return {
            "mode": "fallback",
            "tool": tool,
            "data": data,
            "answer": fallback_answer(tool, data),
            "warning": (
                "Gemini excedió el tiempo de respuesta. "
                "Se utilizó el motor numérico local."
            )
        }

    except Exception as e:

        logger.exception(
            "Error inesperado al consultar Gemini: %s",
            str(e)
        )

        return {
            "mode": "fallback",
            "tool": tool,
            "data": data,
            "answer": fallback_answer(tool, data),
            "warning": (
                "Gemini no pudo generar una respuesta. "
                "Se utilizó el motor numérico local."
            )
        }


# ============================================================
# RESPUESTAS DETERMINISTAS DEL CHATBOT
# ============================================================

def fmt(n):
    return (
        f"{n:,.0f}".replace(",", ".")
        if isinstance(n, (int, float))
        else "N/D"
    )


def fallback_answer(tool, data):

    if tool == "get_incident_details":
        return (
            f"Evento del 10 de febrero (hora Colombia): "
            f"referencia previa {fmt(data.get('baseline_value'))} "
            f"a las {str(data.get('baseline_time'))[11:19]}, "
            f"mínimo {fmt(data.get('minimum_value'))} "
            f"a las {str(data.get('minimum_time'))[11:19]}. "
            f"Variación: {data.get('drop_pct', 0):.2f}%. "
            f"Tiempo hasta el mínimo: "
            f"{data.get('time_to_minimum_minutes', 0):.1f} min. "
            f"Recuperación al 90%: "
            f"{data.get('recovery_90pct_time')}."
        )

    if tool == "get_data_quality_report":
        return (
            f"Se procesaron {data['files_total']} archivos "
            f"y {data['records_original']:,} registros originales. "
            f"Hay {data['records_unique']:,} timestamps únicos, "
            f"{data['duplicate_rows']:,} filas duplicadas "
            f"y cobertura temporal de "
            f"{data['temporal_coverage_pct']:.2f}%. "
            f"Se detectaron "
            f"{data['missing_expected_timestamps']:,} "
            f"timestamps faltantes."
        )

    if tool == "get_top_anomalies":
        return (
            f"Python detectó {len(data.get('items', []))} "
            "eventos de cambio abrupto en el conjunto priorizado. "
            "Consulta la tabla de anomalías para revisar "
            "timestamp, magnitud y variación."
        )

    if tool == "get_hourly_profile":
        return (
            "Perfil horario calculado por Python: "
            + ", ".join(
                f"{x['hour']:02d}:00 → {fmt(x['mean'])}"
                for x in data.get("items", [])[:8]
            )
        )

    if tool == "compare_periods":
        return (
            "Promedios diarios calculados por Python: "
            + ", ".join(
                f"{x['date']}: {fmt(x['mean'])}"
                for x in data.get("items", [])
            )
        )

    if tool == "get_peak_and_minimum":
        return (
            f"Máximo: {fmt(data.get('max'))} "
            f"({data.get('max_timestamp')}); "
            f"mínimo: {fmt(data.get('min'))} "
            f"({data.get('min_timestamp')})."
        )

    return (
        f"En el rango analizado hay "
        f"{data.get('count', 0):,} observaciones. "
        f"Promedio: {fmt(data.get('mean'))}; "
        f"mediana: {fmt(data.get('median'))}; "
        f"máximo: {fmt(data.get('max'))}; "
        f"mínimo: {fmt(data.get('min'))}. "
        f"Período: {data.get('period_start')} "
        f"a {data.get('period_end')}."
    )
