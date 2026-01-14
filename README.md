# Lyftr AI - Backend Assignment: Containerized Webhook API

A production-grade FastAPI service for ingesting WhatsApp-like messages with HMAC signature validation, pagination, filtering, metrics, and structured logging.

## Features

- ✅ HMAC-SHA256 signature verification for webhook security
- ✅ Idempotent message ingestion with SQLite storage
- ✅ Paginated and filterable message listing
- ✅ Analytics endpoint with message statistics
- ✅ Prometheus-style metrics endpoint
- ✅ Structured JSON logging with request tracking
- ✅ Health check probes (liveness & readiness)
- ✅ 12-factor app configuration via environment variables
- ✅ Docker containerization with multi-stage builds

## Quick Start

### Prerequisites

- Docker & Docker Compose
- Make (optional, for convenience commands)

### Setup Used

**VSCode + Claude AI (claude.ai) + Python 3.11**

### Running the Service

1. **Set required environment variables:**

```bash
export WEBHOOK_SECRET="your-secret-key"
export DATABASE_URL="sqlite:////data/app.db"
export LOG_LEVEL="INFO"
```

2. **Start the service:**

```bash
make up
# or: docker compose up -d --build
```

3. **View logs:**

```bash
make logs
# or: docker compose logs -f api
```

4. **Stop the service:**

```bash
make down
# or: docker compose down -v
```

## API Endpoints

### Base URL
```
http://localhost:8000
```

### 1. POST /webhook

Ingest WhatsApp-like messages with HMAC signature verification.

**Request:**
```bash
# Compute HMAC-SHA256 signature
BODY='{"message_id":"m1","from":"+919876543210","to":"+14155550100","ts":"2025-01-15T10:00:00Z","text":"Hello"}'
SIGNATURE=$(echo -n "$BODY" | openssl dgst -sha256 -hmac "your-secret-key" | cut -d' ' -f2)

curl -X POST http://localhost:8000/webhook \
  -H "Content-Type: application/json" \
  -H "X-Signature: $SIGNATURE" \
  -d "$BODY"
```

**Response:**
```json
{"status": "ok"}
```

**Status Codes:**
- `200` - Message accepted (created or duplicate)
- `401` - Invalid or missing signature
- `422` - Validation error (invalid format)

### 2. GET /messages

List messages with pagination and filters.

**Query Parameters:**
- `limit` (int, default: 50, min: 1, max: 100) - Number of results per page
- `offset` (int, default: 0, min: 0) - Offset for pagination
- `from` (string, optional) - Filter by sender phone number
- `since` (string, optional) - Filter by timestamp (ISO-8601 UTC)
- `q` (string, optional) - Search in message text

**Examples:**
```bash
# Basic list
curl http://localhost:8000/messages

# Pagination
curl "http://localhost:8000/messages?limit=10&offset=0"

# Filter by sender
curl "http://localhost:8000/messages?from=%2B919876543210"

# Filter by timestamp
curl "http://localhost:8000/messages?since=2025-01-15T10:00:00Z"

# Search text
curl "http://localhost:8000/messages?q=hello"
```

**Response:**
```json
{
  "data": [
    {
      "message_id": "m1",
      "from": "+919876543210",
      "to": "+14155550100",
      "ts": "2025-01-15T10:00:00Z",
      "text": "Hello"
    }
  ],
  "total": 1,
  "limit": 50,
  "offset": 0
}
```

### 3. GET /stats

Get message analytics and statistics.

**Example:**
```bash
curl http://localhost:8000/stats
```

**Response:**
```json
{
  "total_messages": 123,
  "senders_count": 10,
  "messages_per_sender": [
    {"from": "+919876543210", "count": 50},
    {"from": "+911234567890", "count": 30}
  ],
  "first_message_ts": "2025-01-10T09:00:00Z",
  "last_message_ts": "2025-01-15T10:00:00Z"
}
```

### 4. GET /health/live

Liveness probe - returns 200 if the application is running.

```bash
curl http://localhost:8000/health/live
```

### 5. GET /health/ready

Readiness probe - returns 200 if database is ready and WEBHOOK_SECRET is set.

```bash
curl http://localhost:8000/health/ready
```

### 6. GET /metrics

Prometheus-style metrics endpoint.

**Example:**
```bash
curl http://localhost:8000/metrics
```

**Response:**
```
# HELP http_requests_total Total HTTP requests by path and status
# TYPE http_requests_total counter
http_requests_total{path="/webhook",status="200"} 15
http_requests_total{path="/webhook",status="401"} 2
# HELP webhook_requests_total Total webhook requests by result
# TYPE webhook_requests_total counter
webhook_requests_total{result="created"} 10
webhook_requests_total{result="duplicate"} 5
webhook_requests_total{result="invalid_signature"} 2
# HELP request_latency_ms_bucket Request latency in milliseconds
# TYPE request_latency_ms_bucket histogram
request_latency_ms_bucket{le="100"} 20
request_latency_ms_bucket{le="500"} 25
request_latency_ms_bucket{le="+Inf"} 25
request_latency_ms_count 25
request_latency_ms_sum 5234.56
```

## Design Decisions

### 1. HMAC Verification Implementation

- **Algorithm**: HMAC-SHA256 using the raw request body bytes
- **Secret Storage**: Environment variable `WEBHOOK_SECRET` (required at startup)
- **Verification**: Constant-time comparison using `hmac.compare_digest()` to prevent timing attacks
- **Failure Handling**: Returns 401 with JSON error, logs the event, does not insert to DB

### 2. Pagination Contract

- **Ordering**: Deterministic ordering by `ts ASC, message_id ASC` (oldest first)
- **Parameters**: 
  - `limit`: Controls page size (1-100, default 50)
  - `offset`: Skip N records
- **Total Count**: Always reflects total matching records for given filters, regardless of pagination
- **Filters**: Combine with AND logic (all filters must match)

### 3. Stats and Metrics

**Stats Endpoint (`/stats`):**
- Real-time SQL aggregations on the messages table
- Top 10 senders by message count (sorted descending)
- First/last message timestamps (null if no messages)
- Efficient for thousands of rows with indexed queries

**Metrics Endpoint (`/metrics`):**
- In-memory counters and histograms (thread-safe with locks)
- Tracks:
  - HTTP requests by path and status
  - Webhook outcomes (created, duplicate, invalid_signature, validation_error)
  - Request latency distribution (buckets: 100ms, 500ms, 1s, 5s, +Inf)
- Prometheus exposition format for easy integration

### 4. Idempotency Strategy

- **DB Level**: `message_id` as PRIMARY KEY (unique constraint)
- **App Level**: Check existence before insert using `message_exists()`
- **Behavior**: Same request with valid signature returns 200 whether it's new or duplicate
- **Duplicate Detection**: Tracked in logs (`dup: true`) and metrics (`result="duplicate"`)

### 5. Structured Logging

- **Format**: One JSON object per line for easy parsing (jq, log aggregation tools)
- **Required Fields**: `ts`, `level`, `request_id`, `method`, `path`, `status`, `latency_ms`
- **Webhook-Specific**: Adds `message_id`, `dup`, `result` for webhook requests
- **Request ID**: UUID generated per request for distributed tracing

## Project Structure

```
.
├── app/
│   ├── main.py              # FastAPI app, routes, middleware
│   ├── models.py            # Database initialization & health checks
│   ├── storage.py           # Data access layer (CRUD operations)
│   ├── logging_utils.py     # JSON logging configuration
│   ├── metrics.py           # Prometheus metrics collection
│   └── config.py            # Environment variable configuration
├── tests/
│   ├── test_webhook.py      # Webhook signature & validation tests
│   ├── test_messages.py     # Pagination & filtering tests
│   └── test_stats.py        # Statistics correctness tests
├── Dockerfile               # Multi-stage Docker build
├── docker-compose.yml       # Service orchestration
├── Makefile                 # Convenience commands
├── requirements.txt         # Python dependencies
└── README.md               # This file
```

## Running Tests

```bash
# Install test dependencies
pip install pytest

# Run all tests
make test
# or: pytest tests/ -v

# Run specific test file
pytest tests/test_webhook.py -v
```

## Environment Variables

| Variable | Required | Default | Description |
|----------|----------|---------|-------------|
| `WEBHOOK_SECRET` | Yes | - | HMAC secret for signature verification |
| `DATABASE_URL` | No | `sqlite:////data/app.db` | SQLite database path |
| `LOG_LEVEL` | No | `INFO` | Logging level (DEBUG, INFO, WARNING, ERROR) |

## Database Schema

```sql
CREATE TABLE messages (
    message_id TEXT PRIMARY KEY,
    from_msisdn TEXT NOT NULL,
    to_msisdn TEXT NOT NULL,
    ts TEXT NOT NULL,          -- ISO-8601 UTC string
    text TEXT,
    created_at TEXT NOT NULL    -- Server time ISO-8601
);

CREATE INDEX idx_from_msisdn ON messages(from_msisdn);
CREATE INDEX idx_ts ON messages(ts);
```

## Testing the Complete Flow

```bash
# 1. Start the service
export WEBHOOK_SECRET="testsecret"
make up

# 2. Wait for service to be ready
sleep 5

# 3. Check health
curl http://localhost:8000/health/ready

# 4. Send a message with valid signature
BODY='{"message_id":"test1","from":"+919876543210","to":"+14155550100","ts":"2025-01-15T10:00:00Z","text":"Test message"}'
SIG=$(echo -n "$BODY" | openssl dgst -sha256 -hmac "testsecret" | cut -d' ' -f2)
curl -X POST http://localhost:8000/webhook \
  -H "Content-Type: application/json" \
  -H "X-Signature: $SIG" \
  -d "$BODY"

# 5. List messages
curl http://localhost:8000/messages | jq

# 6. Check stats
curl http://localhost:8000/stats | jq

# 7. Check metrics
curl http://localhost:8000/metrics

# 8. View logs
make logs

# 9. Cleanup
make down
```

## Production Considerations

- **Database**: Currently uses SQLite for simplicity. For production, consider PostgreSQL with connection pooling
- **Scaling**: Stateless design allows horizontal scaling behind a load balancer
- **Metrics Storage**: In-memory metrics reset on restart. Consider external metrics storage (Prometheus)
- **Rate Limiting**: Add rate limiting middleware for production use
- **Authentication**: HMAC provides message authenticity; consider additional API authentication
- **Monitoring**: Integrate with observability platforms (Grafana, Datadog, etc.)

## License

This project is part of the Lyftr AI Backend Assignment.

---

**Author**: [Your Name]  
**Contact**: careers@lyftr.ai  
**Date**: January 2025