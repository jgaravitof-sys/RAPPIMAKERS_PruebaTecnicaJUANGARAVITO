from pathlib import Path
from app.analytics import Analytics

def test_real_dataset_summary():
 a=Analytics(Path(__file__).resolve().parents[1]/'data'/'processed')
 s=a.summary()
 assert s['count']==67141
 assert s['min']==0
 assert s['max']==6198472

def test_incident_is_supported_by_data():
 a=Analytics(Path(__file__).resolve().parents[1]/'data'/'processed')
 x=a.incident()
 assert x['confirmed'] is True
 assert x['minimum_value']==1600223
 assert x['minimum_time'].startswith('2026-02-10 16:17:50')
