#!/usr/bin/env python3
"""
Comprehensive API test script for the webhook API
Tests all endpoints with various scenarios
"""
import requests
import json
import hmac
import hashlib
import time
from datetime import datetime, timedelta

BASE_URL = "http://localhost:8000"
WEBHOOK_SECRET = "testsecret123"

def compute_signature(body: str) -> str:
    """Compute HMAC-SHA256 signature for webhook"""
    return hmac.new(
        WEBHOOK_SECRET.encode(),
        body.encode(),
        hashlib.sha256
    ).hexdigest()

def print_test(name: str):
    """Print test header"""
    print(f"\n{'='*60}")
    print(f"TEST: {name}")
    print(f"{'='*60}")

def print_result(status_code: int, response_data=None, success=True):
    """Print test result"""
    status = "[PASS]" if success else "[FAIL]"
    print(f"{status} - Status Code: {status_code}")
    if response_data:
        print(f"Response: {json.dumps(response_data, indent=2)}")
    print()

# Test 1: Health Check - Liveness
print_test("1. Health Check - Liveness Probe")
try:
    response = requests.get(f"{BASE_URL}/health/live")
    print_result(response.status_code, response.json(), response.status_code == 200)
except Exception as e:
    print(f"[FAIL] - Error: {e}\n")

# Test 2: Health Check - Readiness
print_test("2. Health Check - Readiness Probe")
try:
    response = requests.get(f"{BASE_URL}/health/ready")
    print_result(response.status_code, response.json(), response.status_code == 200)
except Exception as e:
    print(f"[FAIL] - Error: {e}\n")

# Test 3: POST /webhook - Valid message with correct signature
print_test("3. POST /webhook - Valid message with correct signature")
try:
    message = {
        "message_id": "msg_001",
        "from": "+919876543210",
        "to": "+14155550100",
        "ts": "2025-01-15T10:00:00Z",
        "text": "Hello, this is a test message!"
    }
    body = json.dumps(message)
    signature = compute_signature(body)
    
    response = requests.post(
        f"{BASE_URL}/webhook",
        json=message,
        headers={"X-Signature": signature}
    )
    print_result(response.status_code, response.json(), response.status_code == 200)
except Exception as e:
    print(f"[FAIL] - Error: {e}\n")

# Test 4: POST /webhook - Duplicate message (idempotency)
print_test("4. POST /webhook - Duplicate message (should return 200)")
try:
    message = {
        "message_id": "msg_001",  # Same message_id
        "from": "+919876543210",
        "to": "+14155550100",
        "ts": "2025-01-15T10:00:00Z",
        "text": "Hello, this is a test message!"
    }
    body = json.dumps(message)
    signature = compute_signature(body)
    
    response = requests.post(
        f"{BASE_URL}/webhook",
        json=message,
        headers={"X-Signature": signature}
    )
    print_result(response.status_code, response.json(), response.status_code == 200)
except Exception as e:
    print(f"[FAIL] - Error: {e}\n")

# Test 5: POST /webhook - Invalid signature (should return 401)
print_test("5. POST /webhook - Invalid signature (should return 401)")
try:
    message = {
        "message_id": "msg_002",
        "from": "+919876543210",
        "to": "+14155550100",
        "ts": "2025-01-15T10:05:00Z",
        "text": "This should fail"
    }
    
    response = requests.post(
        f"{BASE_URL}/webhook",
        json=message,
        headers={"X-Signature": "invalid_signature"}
    )
    print_result(response.status_code, response.json(), response.status_code == 401)
except Exception as e:
    print(f"[FAIL] - Error: {e}\n")

# Test 6: POST /webhook - Missing signature (should return 401)
print_test("6. POST /webhook - Missing signature (should return 401)")
try:
    message = {
        "message_id": "msg_003",
        "from": "+919876543210",
        "to": "+14155550100",
        "ts": "2025-01-15T10:10:00Z",
        "text": "No signature"
    }
    
    response = requests.post(
        f"{BASE_URL}/webhook",
        json=message
    )
    print_result(response.status_code, response.json(), response.status_code == 401)
except Exception as e:
    print(f"[FAIL] - Error: {e}\n")

# Test 7: POST /webhook - Invalid message format (should return 422)
print_test("7. POST /webhook - Invalid message format (should return 422)")
try:
    message = {
        "message_id": "",  # Empty message_id
        "from": "+919876543210",
        "to": "+14155550100",
        "ts": "2025-01-15T10:15:00Z",
        "text": "Invalid"
    }
    body = json.dumps(message)
    signature = compute_signature(body)
    
    response = requests.post(
        f"{BASE_URL}/webhook",
        json=message,
        headers={"X-Signature": signature}
    )
    print_result(response.status_code, response.json(), response.status_code == 422)
except Exception as e:
    print(f"[FAIL] - Error: {e}\n")

# Test 8: POST /webhook - Invalid phone format (should return 422)
print_test("8. POST /webhook - Invalid phone format (should return 422)")
try:
    message = {
        "message_id": "msg_004",
        "from": "919876543210",  # Missing +
        "to": "+14155550100",
        "ts": "2025-01-15T10:20:00Z",
        "text": "Invalid phone"
    }
    body = json.dumps(message)
    signature = compute_signature(body)
    
    response = requests.post(
        f"{BASE_URL}/webhook",
        json=message,
        headers={"X-Signature": signature}
    )
    print_result(response.status_code, response.json(), response.status_code == 422)
except Exception as e:
    print(f"[FAIL] - Error: {e}\n")

# Test 9: POST /webhook - Multiple valid messages
print_test("9. POST /webhook - Multiple valid messages")
try:
    messages = [
        {
            "message_id": f"msg_{i:03d}",
            "from": f"+9198765432{i%10}",
            "to": "+14155550100",
            "ts": f"2025-01-15T{10+i%10:02d}:{i%60:02d}:00Z",
            "text": f"Message number {i}"
        }
        for i in range(10, 15)
    ]
    
    for msg in messages:
        body = json.dumps(msg)
        signature = compute_signature(body)
        response = requests.post(
            f"{BASE_URL}/webhook",
            json=msg,
            headers={"X-Signature": signature}
        )
        if response.status_code != 200:
            print(f"[FAIL] - Message {msg['message_id']} failed with status {response.status_code}")
            break
    else:
        print("[PASS] - All 5 messages created successfully\n")
except Exception as e:
    print(f"[FAIL] - Error: {e}\n")

# Test 10: GET /messages - Basic listing
print_test("10. GET /messages - Basic listing")
try:
    response = requests.get(f"{BASE_URL}/messages")
    data = response.json()
    print_result(response.status_code, data, response.status_code == 200)
    print(f"  Total messages: {data.get('total', 0)}")
except Exception as e:
    print(f"[FAIL] - Error: {e}\n")

# Test 11: GET /messages - Pagination
print_test("11. GET /messages - Pagination (limit=3, offset=0)")
try:
    response = requests.get(f"{BASE_URL}/messages?limit=3&offset=0")
    data = response.json()
    print_result(response.status_code, data, response.status_code == 200)
    print(f"  Returned {len(data.get('data', []))} messages")
except Exception as e:
    print(f"[FAIL] - Error: {e}\n")

# Test 12: GET /messages - Filter by sender
print_test("12. GET /messages - Filter by sender")
try:
    response = requests.get(f"{BASE_URL}/messages?from=%2B919876543210")
    data = response.json()
    print_result(response.status_code, data, response.status_code == 200)
    print(f"  Messages from +919876543210: {data.get('total', 0)}")
except Exception as e:
    print(f"[FAIL] - Error: {e}\n")

# Test 13: GET /messages - Filter by timestamp (since)
print_test("13. GET /messages - Filter by timestamp (since)")
try:
    since = "2025-01-15T10:10:00Z"
    response = requests.get(f"{BASE_URL}/messages?since={since}")
    data = response.json()
    print_result(response.status_code, data, response.status_code == 200)
    print(f"  Messages since {since}: {data.get('total', 0)}")
except Exception as e:
    print(f"[FAIL] - Error: {e}\n")

# Test 14: GET /messages - Search text
print_test("14. GET /messages - Search text (q=Message)")
try:
    response = requests.get(f"{BASE_URL}/messages?q=Message")
    data = response.json()
    print_result(response.status_code, data, response.status_code == 200)
    print(f"  Messages containing 'Message': {data.get('total', 0)}")
except Exception as e:
    print(f"[FAIL] - Error: {e}\n")

# Test 15: GET /messages - Combined filters
print_test("15. GET /messages - Combined filters")
try:
    response = requests.get(
        f"{BASE_URL}/messages",
        params={
            "from": "+919876543210",
            "since": "2025-01-15T10:00:00Z",
            "limit": 5
        }
    )
    data = response.json()
    print_result(response.status_code, data, response.status_code == 200)
except Exception as e:
    print(f"[FAIL] - Error: {e}\n")

# Test 16: GET /stats - Statistics
print_test("16. GET /stats - Statistics")
try:
    response = requests.get(f"{BASE_URL}/stats")
    data = response.json()
    print_result(response.status_code, data, response.status_code == 200)
    print(f"  Total messages: {data.get('total_messages', 0)}")
    print(f"  Unique senders: {data.get('senders_count', 0)}")
except Exception as e:
    print(f"[FAIL] - Error: {e}\n")

# Test 17: GET /metrics - Prometheus metrics
print_test("17. GET /metrics - Prometheus metrics")
try:
    response = requests.get(f"{BASE_URL}/metrics")
    print_result(response.status_code, None, response.status_code == 200)
    print("  Metrics preview (first 10 lines):")
    lines = response.text.split('\n')[:10]
    for line in lines:
        if line.strip():
            print(f"    {line}")
except Exception as e:
    print(f"[FAIL] - Error: {e}\n")

# Test 18: GET /messages - Invalid limit (should validate)
print_test("18. GET /messages - Invalid limit (should return 422)")
try:
    response = requests.get(f"{BASE_URL}/messages?limit=200")  # Exceeds max of 100
    print_result(response.status_code, response.json() if response.status_code != 200 else None, 
                 response.status_code == 422)
except Exception as e:
    print(f"[FAIL] - Error: {e}\n")

# Test 19: GET /messages - Invalid offset (should validate)
print_test("19. GET /messages - Invalid offset (should return 422)")
try:
    response = requests.get(f"{BASE_URL}/messages?offset=-1")  # Negative offset
    print_result(response.status_code, response.json() if response.status_code != 200 else None,
                 response.status_code == 422)
except Exception as e:
    print(f"[FAIL] - Error: {e}\n")

# Test 20: POST /webhook - Message without text (optional field)
print_test("20. POST /webhook - Message without text (optional field)")
try:
    message = {
        "message_id": "msg_no_text",
        "from": "+919876543210",
        "to": "+14155550100",
        "ts": "2025-01-15T11:00:00Z"
        # text is optional
    }
    body = json.dumps(message)
    signature = compute_signature(body)
    
    response = requests.post(
        f"{BASE_URL}/webhook",
        json=message,
        headers={"X-Signature": signature}
    )
    print_result(response.status_code, response.json(), response.status_code == 200)
except Exception as e:
    print(f"[FAIL] - Error: {e}\n")

print(f"\n{'='*60}")
print("TESTING COMPLETE")
print(f"{'='*60}\n")
