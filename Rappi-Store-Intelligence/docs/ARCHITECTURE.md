# Architecture

```mermaid
flowchart LR
  CSV[201 CSV originales] --> ETL[Python ETL / Pandas]
  ETL --> CLEAN[CSV limpio + agregaciones + quality JSON]
  CLEAN --> API[FastAPI / Analytics]
  API --> UI[React + Recharts]
  UI --> CHAT[Chat request]
  CHAT --> ROUTER[Allowlisted intent router]
  ROUTER --> PY[Python analytical tools]
  PY --> RESULT[Structured result]
  RESULT --> GEMINI[Gemini explanation, optional]
  RESULT --> FALLBACK[Deterministic fallback]
  GEMINI --> UI
  FALLBACK --> UI
```

Python es la fuente de verdad estadística. El agente no recibe acceso a archivos, terminal, SQL ni ejecución de código. Los datos son agregados y no contienen tienda individual.
