from fastapi.testclient import TestClient
from app.main import app

client = TestClient(app)

def test_health_and_quality():
    assert client.get('/api/health').status_code == 200
    q = client.get('/api/quality').json()
    assert q['records_unique'] == 67141

def test_fallback_chat_without_gemini(monkeypatch):
    monkeypatch.delenv('GEMINI_API_KEY', raising=False)
    r = client.post('/api/chat', json={'message':'¿Qué ocurrió el 10 de febrero?'})
    assert r.status_code == 200
    assert r.json()['mode'] == 'fallback'
    assert '1.600.223' in r.json()['answer']

def test_scope_rejection():
    r = client.post('/api/chat', json={'message':'Dime la tienda individual con más ventas'})
    assert r.status_code == 200
    assert 'identificadores de tiendas' in r.json()['answer']

def test_anomalies_json_safe():
    r = client.get('/api/anomalies?limit=10')
    assert r.status_code == 200
    assert len(r.json()) <= 10
