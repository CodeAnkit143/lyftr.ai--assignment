import pytest
import json
import hmac
import hashlib
from fastapi.testclient import TestClient
import sys
import os

sys.path.insert(0, os.path.join(os.path.dirname(__file__), '..', 'app'))

os.environ['WEBHOOK_SECRET'] = 'testsecret'
os.environ['DATABASE_URL'] = 'sqlite:////tmp/test_stats.db'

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
        {"message_id": "s1", "from": "+919876543210", "to": "+14155550100", "ts": "2025-01-15T09:00:00Z",
         "text": "msg1"},
        {"message_id": "s2", "from": "+919876543210", "to": "+14155550100", "ts": "2025-01-15T10:00:00Z",
         "text": "msg2"},
        {"message_id": "s3", "from": "+919876543210", "to": "+14155550100", "ts": "2025-01-15T11:00:00Z",
         "text": "msg3"},
        {"message_id": "s4", "from": "+911234567890", "to": "+14155550100", "ts": "2025-01-15T12:00:00Z",
         "text": "msg4"},
        {"message_id": "s5", "from": "+911234567890", "to": "+14155550100", "ts": "2025-01-15T13:00:00Z",
         "text": "msg5"},
    ]

    for msg in messages:
        body = json.dumps(msg)
        signature = compute_signature(body, "testsecret")
        client.post("/webhook", content=body, headers={"Content-Type": "application/json", "X-Signature": signature})

    yield


def test_stats_total_messages():
    response = client.get("/stats")
    assert response.status_code == 200
    data = response.json()
    assert data["total_messages"] == 5


def test_stats_senders_count():
    response = client.get("/stats")
    assert response.status_code == 200
    data = response.json()
    assert data["senders_count"] == 2


def test_stats_messages_per_sender():
    response = client.get("/stats")
    assert response.status_code == 200
    data = response.json()
    messages_per_sender = data["messages_per_sender"]

    assert len(messages_per_sender) == 2
    # Should be sorted by count desc
    assert messages_per_sender[0]["count"] >= messages_per_sender[1]["count"]

    # Sum should equal total
    total_from_senders = sum(sender["count"] for sender in messages_per_sender)
    assert total_from_senders == data["total_messages"]


def test_stats_first_last_message():
    response = client.get("/stats")
    assert response.status_code == 200
    data = response.json()

    assert data["first_message_ts"] == "2025-01-15T09:00:00Z"
    assert data["last_message_ts"] == "2025-01-15T13:00:00Z"


def test_stats_empty_db():
    # Create new test with empty DB
    os.environ['DATABASE_URL'] = 'sqlite:////tmp/test_stats_empty.db'
    from importlib import reload
    import models
    reload(models)
    models.init_db()

    response = client.get("/stats")
    assert response.status_code == 200
    data = response.json()

    assert data["total_messages"] == 0
    assert data["senders_count"] == 0
    assert data["messages_per_sender"] == []
    assert data["first_message_ts"] is None
    assert data["last_message_ts"] is None