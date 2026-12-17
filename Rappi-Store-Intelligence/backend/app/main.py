from fastapi import FastAPI, HTTPException
from fastapi.middleware.cors import CORSMiddleware
from pydantic import BaseModel, Field
from typing import Optional
import os, re, httpx
from .analytics import Analytics

app=FastAPI(title='Rappi Store Intelligence API',version='1.0.0')
origins=[x.strip() for x in os.getenv('CORS_ORIGINS','http://localhost:5173').split(',') if x.strip()]
app.add_middleware(CORSMiddleware,allow_origins=origins,allow_credentials=False,allow_methods=['GET','POST'],allow_headers=['Content-Type','Authorization'])
engine=Analytics()
@app.get('/api/health')
def health(): return {'status':'ok','metric':engine.quality['metric'],'records':engine.quality['records_unique'],'ai_configured':bool(os.getenv('GEMINI_API_KEY'))}
@app.get('/api/quality')
def quality(): return engine.quality
@app.get('/api/summary')
def summary(start:Optional[str]=None,end:Optional[str]=None): return engine.summary(start,end)
@app.get('/api/series')
def series(start:Optional[str]=None,end:Optional[str]=None,resolution:str='5min'):
 try:return engine.series(start,end,resolution)
 except ValueError as e: raise HTTPException(400,str(e))
@app.get('/api/daily')
def daily(start:Optional[str]=None,end:Optional[str]=None): return engine.daily(start,end)
@app.get('/api/hourly')
def hourly(start:Optional[str]=None,end:Optional[str]=None): return engine.hourly(start,end)
@app.get('/api/anomalies')
def anomalies(limit:int=30):
 if not 1<=limit<=100: raise HTTPException(400,'limit debe estar entre 1 y 100')
 return engine.anomalies(limit)
@app.get('/api/incident')
def incident(): return engine.incident()

class ChatRequest(BaseModel):
 message:str=Field(min_length=1,max_length=1000)
 start:Optional[str]=None
 end:Optional[str]=None

# Closed tool registry: user text can select an intent but cannot supply executable code.
def deterministic_tool(message,start,end):
 q=message.lower()
 if any(k in q for k in ['tienda individual','tienda específica','por tienda','localidad','ciudad','causa','por qué se desconect']):
  return 'scope',{'answer':'El dataset solo contiene la métrica agregada synthetic_monitoring_visible_stores. No incluye identificadores de tiendas, ciudades, localidades ni causas operativas; no es posible responder ese nivel de detalle.'}
 if any(k in q for k in ['10 de febrero','10 febrero','incidente','evento principal','caída del 10']): return 'get_incident_details',engine.incident()
 if any(k in q for k in ['calidad','cobertura','faltan','duplicad','huecos','nulos']): return 'get_data_quality_report',engine.quality
 if any(k in q for k in ['anomal','caída','caidas','caídas']): return 'get_top_anomalies',{'items':engine.anomalies(10)}
 if any(k in q for k in ['por hora','horario','hora del día','perfil horario','pico']): return 'get_hourly_profile',{'items':engine.hourly(start,end)}
 if any(k in q for k in ['día','diario','comparar días','mayor promedio','menor promedio']): return 'compare_periods',{'items':engine.daily(start,end)}
 if any(k in q for k in ['máximo','maximo','mínimo','minimo']):
  s=engine.summary(start,end); return 'get_peak_and_minimum',{'max':s.get('max'),'max_timestamp':s.get('max_timestamp'),'min':s.get('min'),'min_timestamp':s.get('min_timestamp')}
 return 'get_availability_summary',engine.summary(start,end)

@app.post('/api/chat')
async def chat(req:ChatRequest):
 msg=req.message.strip()
 if len(msg)>1000: raise HTTPException(413,'Mensaje demasiado largo')
 tool,data=deterministic_tool(msg,req.start,req.end)
 if tool=='scope': return {'mode':'fallback','tool':tool,'data':data,'answer':data['answer']}
 api_key=os.getenv('GEMINI_API_KEY'); model=os.getenv('GEMINI_MODEL','gemini-2.5-flash')
 if not api_key:
  return {'mode':'fallback','tool':tool,'data':data,'answer':fallback_answer(tool,data)}
 system=('Eres Rappi Data Assistant. Explica exclusivamente los resultados JSON suministrados por Python. '
         'No recalcules, no inventes cifras ni causas. Si faltan datos, dilo. El dataset es una serie agregada, no contiene tiendas individuales.')
 payload={'system_instruction':{'parts':[{'text':system}]},'contents':[{'role':'user','parts':[{'text':f'Pregunta: {msg}\nHerramienta autorizada ejecutada por Python: {tool}\nResultado JSON: {str(data)[:18000]}'}]}], 'generationConfig':{'temperature':0.2,'maxOutputTokens':500}}
 try:
  async with httpx.AsyncClient(timeout=12) as client:
   response=await client.post(f'https://generativelanguage.googleapis.com/v1beta/models/{model}:generateContent',headers={'x-goog-api-key':api_key},json=payload)
   response.raise_for_status(); body=response.json()
  answer=body['candidates'][0]['content']['parts'][0]['text']
  return {'mode':'ai','tool':tool,'data':data,'answer':answer}
 except Exception:
  return {'mode':'fallback','tool':tool,'data':data,'answer':fallback_answer(tool,data),'warning':'Gemini no disponible; se utilizó el motor numérico local.'}

def fmt(n): return f'{n:,.0f}'.replace(',','.') if isinstance(n,(int,float)) else 'N/D'
def fallback_answer(tool,data):
 if tool=='get_incident_details':
  return (f"Evento del 10 de febrero (hora Colombia): referencia previa {fmt(data.get('baseline_value'))} a las {str(data.get('baseline_time'))[11:19]}, "
          f"mínimo {fmt(data.get('minimum_value'))} a las {str(data.get('minimum_time'))[11:19]}. Variación: {data.get('drop_pct',0):.2f}%. "
          f"Tiempo hasta el mínimo: {data.get('time_to_minimum_minutes',0):.1f} min. Recuperación al 90%: {data.get('recovery_90pct_time')}.")
 if tool=='get_data_quality_report':
  return f"Se procesaron {data['files_total']} archivos y {data['records_original']:,} registros originales. Hay {data['records_unique']:,} timestamps únicos, {data['duplicate_rows']:,} filas duplicadas y cobertura temporal de {data['temporal_coverage_pct']:.2f}%. Se detectaron {data['missing_expected_timestamps']:,} timestamps faltantes."
 if tool=='get_top_anomalies': return f"Python detectó {len(data.get('items',[]))} eventos de cambio abrupto en el conjunto priorizado. Consulta la tabla de anomalías para revisar timestamp, magnitud y variación."
 if tool=='get_hourly_profile': return 'Perfil horario calculado por Python: '+', '.join(f"{x['hour']:02d}:00 → {fmt(x['mean'])}" for x in data.get('items',[])[:8])
 if tool=='compare_periods': return 'Promedios diarios calculados por Python: '+', '.join(f"{x['date']}: {fmt(x['mean'])}" for x in data.get('items',[]))
 if tool=='get_peak_and_minimum': return f"Máximo: {fmt(data.get('max'))} ({data.get('max_timestamp')}); mínimo: {fmt(data.get('min'))} ({data.get('min_timestamp')})."
 return f"En el rango analizado hay {data.get('count',0):,} observaciones. Promedio: {fmt(data.get('mean'))}; mediana: {fmt(data.get('median'))}; máximo: {fmt(data.get('max'))}; mínimo: {fmt(data.get('min'))}. Período: {data.get('period_start')} a {data.get('period_end')}."
