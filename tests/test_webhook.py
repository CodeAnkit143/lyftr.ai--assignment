import pytest
import json
import hmac
import hashlib
from fastapi.testclient import TestClient
import sys
import os

# Add app directory to path
sys.path.insert(0, os.path.join(os.path.dirname(__file__), '..', 'app'))

# Set environment variables before importing
os.environ['WEBHOOK_SECRET'] = 'testsecret'
os.environ['DATABASE_URL'] = 'sqlite:////tmp/test.db'

from main import app
from .models import init_db

client = TestClient(app)


def compute_signature(body: str, secret: str) -> str:
    return hmac.new(secret.encode(), body.encode(), hashlib.sha256).hexdigest()


@pytest.fixture(autouse=True)
def setup_db():
    init_db()
    yield


def test_webhook_valid_insert():
    body = json.dumps({
        "message_id": "m1",
        "from": "+919876543210",
        "to": "+14155550100",
        "ts": "2025-01-15T10:00:00Z",
        "text": "Hello"
    })

    signature = compute_signature(body, "testsecret")

    response = client.post(
        "/webhook",
        content=body,
        headers={
            "Content-Type": "application/json",
            "X-Signature": signature
        }
    )

    assert response.status_code == 200
    assert response.json() == {"status": "ok"}


def test_webhook_duplicate():
    body = json.dumps({
        "message_id": "m2",
        "from": "+919876543210",
        "to": "+14155550100",
        "ts": "2025-01-15T10:00:00Z",
        "text": "Duplicate test"
    })

    signature = compute_signature(body, "testsecret")

    # First call
    response1 = client.post(
        "/webhook",
        content=body,
        headers={
            "Content-Type": "application/json",
            "X-Signature": signature
        }
    )
    assert response1.status_code == 200

    # Second call (duplicate)
    response2 = client.post(
        "/webhook",
        content=body,
        headers={
            "Content-Type": "application/json",
            "X-Signature": signature
        }
    )
    assert response2.status_code == 200
    assert response2.json() == {"status": "ok"}


def test_webhook_invalid_signature():
    body = json.dumps({
        "message_id": "m3",
        "from": "+919876543210",
        "to": "+14155550100",
        "ts": "2025-01-15T10:00:00Z",
        "text": "Invalid signature test"
    })

    response = client.post(
        "/webhook",
        content=body,
        headers={
            "Content-Type": "application/json",
            "X-Signature": "invalidsignature123"
        }
    )

    assert response.status_code == 401
    assert response.json() == {"detail": "invalid signature"}


def test_webhook_missing_signature():
    body = json.dumps({
        "message_id": "m4",
        "from": "+919876543210",
        "to": "+14155550100",
        "ts": "2025-01-15T10:00:00Z",
        "text": "Missing signature test"
    })

    response = client.post(
        "/webhook",
        content=body,
        headers={"Content-Type": "application/json"}
    )

    assert response.status_code == 401


def test_webhook_invalid_e164():
    body = json.dumps({
        "message_id": "m5",
        "from": "919876543210",  # Missing +
        "to": "+14155550100",
        "ts": "2025-01-15T10:00:00Z",
        "text": "Invalid E164"
    })

    signature = compute_signature(body, "testsecret")

    response = client.post(
        "/webhook",
        content=body,
        headers={
            "Content-Type": "application/json",
            "X-Signature": signature
        }
    )

    assert response.status_code == 422


def test_webhook_invalid_timestamp():
    body = json.dumps({
        "message_id": "m6",
        "from": "+919876543210",
        "to": "+14155550100",
        "ts": "2025-01-15 10:00:00",  # Invalid format
        "text": "Invalid timestamp"
    })

    signature = compute_signature(body, "testsecret")

    response = client.post(
        "/webhook",
        content=body,
        headers={
            "Content-Type": "application/json",
            "X-Signature": signature
        }
    )

    assert response.status_code == 422