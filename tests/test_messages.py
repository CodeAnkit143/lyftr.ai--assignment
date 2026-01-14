import pytest
import json
import hmac
import hashlib
from fastapi.testclient import TestClient
import sys
import os

sys.path.insert(0, os.path.join(os.path.dirname(__file__), '..', 'app'))

os.environ['WEBHOOK_SECRET'] = 'testsecret'
os.environ['DATABASE_URL'] = 'sqlite:////tmp/test_messages.db'

from main import app
from models import init_db

client = TestClient(app)


def compute_signature(body: str, secret: str) -> str:
    return hmac.new(secret.encode(), body.encode(), hashlib.sha256).hexdigest()


@pytest.fixture(autouse=True)
def setup_db():
    init_db()
    # Insert test messages
    messages = [
        {"message_id": "msg1", "from": "+919876543210", "to": "+14155550100", "ts": "2025-01-15T09:00:00Z",
         "text": "First message"},
        {"message_id": "msg2", "from": "+919876543210", "to": "+14155550100", "ts": "2025-01-15T10:00:00Z",
         "text": "Second message"},
        {"message_id": "msg3", "from": "+911234567890", "to": "+14155550100", "ts": "2025-01-15T11:00:00Z",
         "text": "Third message"},
        {"message_id": "msg4", "from": "+911234567890", "to": "+14155550100", "ts": "2025-01-15T12:00:00Z",
         "text": "Fourth message hello"},
    ]

    for msg in messages:
        body = json.dumps(msg)
        signature = compute_signature(body, "testsecret")
        client.post("/webhook", content=body, headers={"Content-Type": "application/json", "X-Signature": signature})

    yield


def test_messages_basic_list():
    response = client.get("/messages")
    assert response.status_code == 200
    data = response.json()
    assert "data" in data
    assert "total" in data
    assert data["total"] == 4
    assert len(data["data"]) == 4


def test_messages_pagination():
    response = client.get("/messages?limit=2&offset=0")
    assert response.status_code == 200
    data = response.json()
    assert len(data["data"]) == 2
    assert data["limit"] == 2
    assert data["offset"] == 0
    assert data["total"] == 4


def test_messages_filter_by_from():
    response = client.get("/messages?from=%2B919876543210")
    assert response.status_code == 200
    data = response.json()
    assert data["total"] == 2
    for msg in data["data"]:
        assert msg["from"] == "+919876543210"


def test_messages_filter_by_since():
    response = client.get("/messages?since=2025-01-15T10:30:00Z")
    assert response.status_code == 200
    data = response.json()
    assert data["total"] == 2
    assert all(msg["ts"] >= "2025-01-15T10:30:00Z" for msg in data["data"])


def test_messages_filter_by_query():
    response = client.get("/messages?q=hello")
    assert response.status_code == 200
    data = response.json()
    assert data["total"] == 1
    assert "hello" in data["data"][0]["text"].lower()


def test_messages_ordering():
    response = client.get("/messages")
    assert response.status_code == 200
    data = response.json()
    timestamps = [msg["ts"] for msg in data["data"]]
    assert timestamps == sorted(timestamps)


def test_messages_limit_validation():
    response = client.get("/messages?limit=0")
    assert response.status_code == 422

    response = client.get("/messages?limit=101")
    assert response.status_code == 422


def test_messages_offset_validation():
    response = client.get("/messages?offset=-1")
    assert response.status_code == 422