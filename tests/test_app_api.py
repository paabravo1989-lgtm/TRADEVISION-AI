from fastapi.testclient import TestClient
from tradevision_app import app

def test_health_endpoint_is_paper_only():
    with TestClient(app) as client:
        response = client.get('/api/health')
        assert response.status_code == 200
        body = response.json()
        assert body['status'] == 'ok'
        assert body['paper_trading'] is True

def test_universe_contains_stocks_etfs_and_crypto():
    with TestClient(app) as client:
        response = client.get('/api/universe')
        assert response.status_code == 200
        classes = {item['class'] for item in response.json()}
        assert {'STOCK', 'ETF', 'CRYPTO'} <= classes

def test_crypto_scanner_does_not_start_automatically():
    with TestClient(app) as client:
        response = client.get('/api/crypto/status')
        assert response.status_code == 200
        assert response.json()['running'] is False

def test_paper_trade_validation_rejects_invalid_long():
    with TestClient(app) as client:
        response = client.post('/api/trades', json={
            'symbol': 'NVDA', 'asset_class': 'STOCK', 'side': 'LONG',
            'quantity': 1, 'entry': 100, 'stop': 105, 'target': 110
        })
        assert response.status_code == 400

def test_crypto_paper_api_is_available():
    with TestClient(app) as client:
        response = client.get('/api/crypto/status')
        assert response.status_code == 200
        assert 'paper' in response.json()
