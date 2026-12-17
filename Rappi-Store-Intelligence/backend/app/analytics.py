from pathlib import Path
import json
import pandas as pd
import numpy as np
from datetime import date

DATA_DIR=Path(__file__).resolve().parents[1]/'data'/'processed'
class Analytics:
 def __init__(self,data_dir=DATA_DIR):
  self.data_dir=Path(data_dir)
  self.df=pd.read_csv(self.data_dir/'availability_clean.csv')
  self.df['timestamp']=pd.to_datetime(self.df['timestamp'])
  self.df['value']=pd.to_numeric(self.df['value'])
  self.quality=json.loads((self.data_dir/'data_quality.json').read_text(encoding='utf-8'))
  self.df=self.df.sort_values('timestamp')
 def filtered(self,start=None,end=None):
  d=self.df
  if start: d=d[d.timestamp.dt.strftime('%Y-%m-%d')>=start]
  if end: d=d[d.timestamp.dt.strftime('%Y-%m-%d')<=end]
  return d
 def summary(self,start=None,end=None):
  d=self.filtered(start,end)
  if d.empty: return {'count':0,'message':'No hay observaciones para el rango.'}
  s=d.value; daily=d.groupby('date').value.mean()
  return {'count':int(s.count()),'mean':float(s.mean()),'median':float(s.median()),'min':float(s.min()),'max':float(s.max()),'std':float(s.std()),'p05':float(s.quantile(.05)),'p95':float(s.quantile(.95)),'first':float(s.iloc[0]),'last':float(s.iloc[-1]),'change_abs':float(s.iloc[-1]-s.iloc[0]),'change_pct':float((s.iloc[-1]/s.iloc[0]-1)*100) if s.iloc[0] else None,'max_timestamp':str(d.loc[s.idxmax(),'timestamp']),'min_timestamp':str(d.loc[s.idxmin(),'timestamp']),'best_day':str(daily.idxmax()) if len(daily) else None,'worst_day':str(daily.idxmin()) if len(daily) else None,'period_start':str(d.timestamp.min()),'period_end':str(d.timestamp.max()),'observed_mean_not_time_weighted':True}
 def series(self,start=None,end=None,resolution='5min',limit=10000):
  d=self.filtered(start,end).set_index('timestamp')
  if resolution=='raw':
   d=d.iloc[::max(1,len(d)//limit)]
   return [{'timestamp':str(t),'value':float(r.value)} for t,r in d.iterrows()]
  freq={'1min':'1min','5min':'5min','1h':'1h'}.get(resolution)
  if not freq: raise ValueError('Resolución no permitida')
  a=d.value.resample(freq).agg(['mean','count']).reset_index()
  a.columns=['timestamp','value','observations']
  return [{'timestamp':str(r.timestamp),'value':None if pd.isna(r.value) else float(r.value),'observations':int(r.observations)} for r in a.itertuples()]
 def daily(self,start=None,end=None):
  d=self.filtered(start,end).groupby('date').value.agg(['mean','min','max','count']).reset_index()
  return [{'date':r.date,'mean':float(r['mean']),'min':float(r['min']),'max':float(r['max']),'observations':int(r['count']),'coverage_pct':round(r['count']/8640*100,2)} for _,r in d.iterrows()]
 def hourly(self,start=None,end=None):
  d=self.filtered(start,end).groupby('hour').value.agg(['mean','median','count']).reset_index()
  return [{'hour':int(r.hour),'mean':float(r['mean']),'median':float(r['median']),'observations':int(r['count'])} for _,r in d.iterrows()]
 def anomalies(self,limit=30):
  p=self.data_dir/'anomalies.csv'
  if not p.exists() or p.stat().st_size==0:return []
  d=pd.read_csv(p).sort_values('change_pct',key=lambda s:s.abs(),ascending=False).head(limit)
  return d.replace({np.nan:None}).to_dict(orient='records')
 def incident(self):
  d=self.df[(self.df.timestamp>='2026-02-10 15:00:00-05:00')&(self.df.timestamp<='2026-02-10 17:30:00-05:00')].copy()
  if d.empty:return {'confirmed':False,'message':'No hay datos suficientes para el intervalo.'}
  low=d.loc[d.value.idxmin()]; pre=d[d.timestamp<=low.timestamp]
  baseline=pre.loc[pre.value.idxmax()]
  after=d[d.timestamp>=low.timestamp]
  recovery=after[after.value>=baseline.value*.9]
  return {'confirmed':True,'baseline_value':float(baseline.value),'baseline_time':str(baseline.timestamp),'minimum_value':float(low.value),'minimum_time':str(low.timestamp),'drop_abs':float(baseline.value-low.value),'drop_pct':float((low.value/baseline.value-1)*100),'time_to_minimum_minutes':(low.timestamp-baseline.timestamp).total_seconds()/60,'recovery_90pct_time':str(recovery.iloc[0].timestamp) if len(recovery) else None,'recovery_minutes':(recovery.iloc[0].timestamp-low.timestamp).total_seconds()/60 if len(recovery) else None,'observations':len(d),'evidence':'Observaciones originales de la métrica agregada; zona horaria America/Bogota.'}

def get_engine(): return Analytics()
